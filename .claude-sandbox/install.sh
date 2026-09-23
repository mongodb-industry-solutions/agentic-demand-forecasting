#!/usr/bin/env bash
# Install the shared Claude Code sandbox config.
#
#   bash install.sh              # merge into ~/.claude/settings.json
#   bash install.sh --dry-run    # show what would change, write nothing
#   bash install.sh --show       # print the current sandbox config and exit
#
# Preserves every other setting you already have. Writes a .bak first.
# Safe to run more than once — it replaces the sandbox key, nothing else.

set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SRC_DIR/sandbox.json"
DEST="${CLAUDE_SETTINGS:-$HOME/.claude/settings.json}"

DRY_RUN=0
case "${1:-}" in
  --dry-run) DRY_RUN=1 ;;
  --show)    cat "$SRC"; exit 0 ;;
  --help|-h) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  "")        ;;
  *)         echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac

die() { echo "error: $*" >&2; exit 1; }

[ -f "$SRC" ] || die "sandbox.json not found next to install.sh (looked in $SRC_DIR)"

# ---------------------------------------------------------------- JSON backend
# Pick one tool and use it for every JSON operation, so parsing and writing
# never disagree. Override with CLAUDE_SANDBOX_JSON_TOOL for testing.
# CLAUDE_SANDBOX_JSON_TOOL=none simulates a machine with no JSON tool.
TOOL="${CLAUDE_SANDBOX_JSON_TOOL:-auto}"
if [ "$TOOL" = auto ]; then
  TOOL=""
  for candidate in jq python3 node; do
    if command -v "$candidate" >/dev/null 2>&1; then TOOL="$candidate"; break; fi
  done
fi
[ "$TOOL" = none ] && TOOL=""

# json_valid FILE     -> exit 0 if FILE parses as JSON
# json_merge OUT      -> write merge of $DEST + sandbox key of $SRC to OUT
case "$TOOL" in
  jq)
    json_valid() { jq -e . "$1" >/dev/null 2>&1; }
    json_merge() { jq -s '.[0] + {sandbox: .[1].sandbox}' "$DEST" "$SRC" > "$1"; }
    ;;
  python3)
    json_valid() { python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$1" >/dev/null 2>&1; }
    json_merge() {
      python3 -c '
import json, sys
dest, src, out = sys.argv[1:4]
with open(dest) as f: cur = json.load(f)
with open(src)  as f: cur["sandbox"] = json.load(f)["sandbox"]
with open(out, "w") as f:
    json.dump(cur, f, indent=2); f.write("\n")
' "$DEST" "$SRC" "$1"
    }
    ;;
  node)
    json_valid() { node -e 'JSON.parse(require("fs").readFileSync(process.argv[1],"utf8"))' "$1" >/dev/null 2>&1; }
    json_merge() {
      node -e '
const fs = require("fs");
const [dest, src, out] = process.argv.slice(1);
const cur = JSON.parse(fs.readFileSync(dest, "utf8"));
cur.sandbox = JSON.parse(fs.readFileSync(src, "utf8")).sandbox;
fs.writeFileSync(out, JSON.stringify(cur, null, 2) + "\n");
' "$DEST" "$SRC" "$1"
    }
    ;;
  "")
    cat >&2 <<EOF
error: this installer needs one of jq, python3, or node to merge JSON.
None was found on your PATH.

  macOS 15+ ........ jq is built in; check your PATH includes /usr/bin
  macOS (Homebrew) . brew install jq
  Debian/Ubuntu .... sudo apt install jq

Or merge by hand: copy the "sandbox" key from
  $SRC
into the top-level object of
  $DEST
EOF
    exit 1
    ;;
  *)
    die "CLAUDE_SANDBOX_JSON_TOOL=$TOOL is not one of: jq, python3, node"
    ;;
esac

json_valid "$SRC" || die "$SRC is not valid JSON — re-download it"

# ------------------------------------------------------------- fresh install
# Nothing to preserve, so no merge and no JSON tool strictly needed.
if [ ! -s "$DEST" ]; then
  if [ "$DRY_RUN" = 1 ]; then
    echo "would create $DEST with the sandbox config (no existing settings found)"
    exit 0
  fi
  mkdir -p "$(dirname "$DEST")"
  cp "$SRC" "$DEST"
  echo "created $DEST"
  echo
  echo "Next: restart Claude Code, then run  bash verify.sh"
  exit 0
fi

# -------------------------------------------------------------------- merge
json_valid "$DEST" ||
  die "$DEST exists but is not valid JSON.
Fix it (a trailing comma or comment is the usual cause) or move it aside, then re-run.
Nothing was changed."

TMP="$(mktemp "${TMPDIR:-/tmp}/claude-sandbox.XXXXXX")"
trap 'rm -f "$TMP"' EXIT

json_merge "$TMP" || die "merge failed; $DEST unchanged"
[ -s "$TMP" ]      || die "merge produced an empty file; $DEST unchanged"
json_valid "$TMP"  || die "merge produced invalid JSON; $DEST unchanged"

if [ "$DRY_RUN" = 1 ]; then
  echo "would write this to $DEST (via $TOOL):"
  echo
  cat "$TMP"
  echo
  echo "existing settings preserved; nothing written (--dry-run)"
  exit 0
fi

cp "$DEST" "$DEST.bak"
cat "$TMP" > "$DEST"

echo "sandbox config installed (via $TOOL)"
echo "  settings: $DEST"
echo "  backup:   $DEST.bak"
echo
echo "Next: restart Claude Code, then run  bash verify.sh"
