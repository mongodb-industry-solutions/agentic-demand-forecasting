# Claude Code sandbox config

Shared sandbox settings for Claude Code. Blocks Claude from reading credentials,
restricts network egress to an allowlist, and prevents shell-profile tampering.

## Install

```bash
bash install.sh --dry-run    # optional: see exactly what would change
bash install.sh              # merge into ~/.claude/settings.json
# ...restart Claude Code...
bash verify.sh               # confirm it took effect
```

That is the whole process. Details, if you want them:

- **Your other settings survive.** Only the `sandbox` key is replaced. A backup
  is written to `~/.claude/settings.json.bak`.
- **Safe to re-run.** Idempotent, so running it twice changes nothing extra.
- **No hard dependency.** Uses whichever of `jq`, `python3`, or `node` it finds
  (macOS 15+ ships `jq`). With no existing settings file it needs none of them.
  If it can't find a tool, it prints manual merge steps instead of guessing.
- **It refuses to write anything questionable.** If your existing
  `settings.json` is malformed, or if the merge would produce invalid JSON, it
  stops and leaves your file untouched.

`bash install.sh --help` lists the flags. `bash install.sh --show` prints the
config without installing.

### Verifying

`verify.sh` checks that the config landed, and flags exported secrets the
sandbox cannot protect (see below). It ends by asking you to have Claude run
`cat ~/.kube/config` — that should be **denied**. If it succeeds, you skipped the
restart.

### If you change these files

`bash test-install.sh` exercises every install path — all three JSON backends,
fresh install, re-run, malformed input, `--dry-run`, missing tool, bad flag —
against throwaway directories. Run it before sharing changes. 27 checks, and it
touches nothing outside a temp dir.

## What it does

**`enabled: true` / `allowUnsandboxedCommands: false`**
All Bash commands run sandboxed, with no escape hatch.

**`network.allowedDomains`**
Egress allowlist. Everything not listed is unreachable. The eight defaults cover
Anthropic APIs, telemetry, npm, PyPI, and GitHub — nothing internal.

**`filesystem.denyRead`**
Credential stores Claude cannot read: `~/.ssh`, `~/.aws`, `~/.gnupg`,
`~/.config/gcloud`, `~/.docker`, `~/.kube`, `~/.npmrc`, `~/.netrc`,
`~/.config/gh`.

**`filesystem.denyWrite`**
Shell profiles and `~/.claude/settings.json`, so Claude cannot establish
persistence. Note this constrains Bash only — Claude's file-edit tool can still
write these paths.

Claude Code adds more denials on top by default (`**/.env`, `*.pem`, `*.key`,
`**/terraform.tfstate`, `~/.git-credentials`, `~/Library/Keychains`). You do not
need to list those.

Writes are **allowlist-based**, not denylist-based: only the working directory,
`$TMPDIR`, and a few log paths are writable. Anything outside is read-only.

## Consequences — read before installing

**No pushes or PRs.** Every git credential path is denied (`~/.ssh`,
`~/.git-credentials`, `~/Library/Keychains`, `~/.config/gh`). Claude can commit
locally; you publish. Run `gh pr create` yourself, or in Claude Code prefix with
`!` to run it in your own shell: `! gh pr create ...`

**No cluster access.** `~/.kube` is unreadable and no API server is in the
allowlist, so `kubectl` and `helm install/upgrade/get` fail. Local chart work
still works: `helm lint ./chart`, `helm template ./chart`.

**Helm repos fail** even offline, because `helm repo add|update` and
`helm dependency update` write to `~/Library/Caches/helm` and
`~/Library/Preferences/helm`, which are outside the write allowlist. To allow
chart authoring with dependencies:

```json
"filesystem": {
  "allowWrite": ["~/Library/Caches/helm", "~/Library/Preferences/helm"]
},
"network": {
  "allowedDomains": ["...existing...", "charts.helm.sh", "<your-artifactory-host>"]
}
```

**Extend `allowedDomains` for your team.** The defaults have no internal hosts —
expect blocks on Artifactory, the Atlas API, and internal registries.
