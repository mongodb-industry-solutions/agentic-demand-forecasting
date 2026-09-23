# CLAUDE.md

Conventions and security policy for AI coding agents (Claude Code, and any
compatible agent) working in this repository.

This file is **advisory** — it tells you *why* the rules exist and how to
work productively within them. The actual enforcement lives in
`.claude/settings.json` (permission denies) and OS-level file permissions.
Where this file and `settings.json` overlap, `settings.json` is the source of
truth.

---

## Security posture

This repository handles application secrets and connects to production
infrastructure. AI agents operating here follow the principle of **least
privilege**: read only what the task requires, execute only what has been
explicitly permitted, and never surface credentials in chat, logs, commits,
or generated files.

If a task appears to require reading a denied file or running a denied
command, **stop and ask the human operator** rather than looking for a
workaround.

---

## Files you must not read or modify

The following paths are denied at the tool level. Do not attempt to bypass
these restrictions with shell commands, alternative tools, or creative
path expressions.

### Application secrets
- `.env`, `.env.*` (any variant: `.env.local`, `.env.production`, etc.)
- Anything under `secrets/`, at any depth
- `*.pem`, `*.key`, `*.pfx`, `*.p12` — private keys and certificates
- `credentials`, `credentials.json` — cloud and service credential files
- `id_rsa`, `id_rsa.pub` — SSH keys

### Shell and environment configuration
- `.bashrc`, `.bash_profile`, `.bash_login`, `.profile`
- `.zshrc`, `.zprofile`, `.zshenv`
- `.bash_history`, `.zsh_history`

### Tool credential stores
- `.ssh/**` — SSH keys, known hosts, config
- `.aws/**` — AWS credentials and config
- `.kube/config` — Kubernetes cluster credentials
- `.docker/config.json` — Docker registry auth
- `.netrc` — HTTP credentials
- `.npmrc`, `.pypirc` — package registry tokens
- `.gitconfig` — may contain URLs with embedded tokens

Reads and edits on all of the above are denied. If you need a value from one
of these files (e.g. an environment variable name), ask the operator to
provide the specific piece of information you need — do not attempt to read
the file.

---

## Commands you must not run

### Cluster and secret tooling
Blanket-denied. Do not invoke these under any circumstance, including inside
compound commands (`&&`, `;`, `|`, subshells, xargs, etc.):

- `kubectl` — all subcommands
- `helm` — all subcommands
- `ksec`
- `kubeseal`

If a task requires cluster interaction, produce the exact command the human
should run themselves and explain what it will do. Do not execute it.

### Environment and secret introspection
Denied because they surface secret values from the process environment or
`.env`-shaped files:

- `printenv`, `env` (with no arguments)
- `export` (setting values)
- `cat`, `less`, `more`, `head`, `tail` targeting any `.env*` path

---

## How to work productively within these rules

**When you need a config value**, ask the operator by name:
> "This task needs `DATABASE_URL`. Can you tell me the format (not the
> value) so I can wire it in correctly?"

**When you need to run a cluster command**, produce the command in a code
block and hand it off:
> "To apply this change, run: `kubectl apply -f deployment.yaml -n staging`.
> I've prepared the manifest at `k8s/deployment.yaml` — review before
> applying."

**When you need to add new config keys**, edit `.env.example` (which is
*not* denied — it holds keys with placeholder values, no real secrets) and
document the key in the README. Never write real values into example files.

**When debugging shell/PATH issues**, describe what you'd want to check and
ask the operator to paste the relevant snippet. Do not attempt to read shell
configs directly.

---

## Secret handling conventions

- **Never commit real secrets.** `.env` is gitignored; keep it that way.
- **`.env.example` is the contract.** Every environment variable the app
  reads must appear in `.env.example` with a placeholder value and a short
  comment describing what it is.
- **Reference secrets by name, not value.** In code, docs, commit messages,
  and chat: say `STRIPE_API_KEY`, never the actual key.
- **If you encounter what looks like a real secret in a file** (including
  in diffs, logs, or search results), stop, do not repeat the value back,
  and flag it to the operator so it can be rotated.
- **Generated files must not contain secrets.** When scaffolding config,
  Dockerfiles, CI workflows, etc., use placeholder references
  (`${DATABASE_URL}`) and document where the real value should come from
  (secrets manager, CI variable, etc.).

---

## Cluster and deployment conventions

Because `kubectl` and `helm` are denied, the workflow is:

1. You (the agent) prepare or modify manifests, values files, or Helm
   charts as regular file edits.
2. You produce the exact command(s) the operator should run, with flags
   and target namespace/context spelled out.
3. The operator runs them and pastes back output if further work is
   needed.

Do not attempt to inspect cluster state, list pods, read secrets objects,
or apply changes yourself.

---

## Handling denied-operation errors

If a tool call is blocked by a permission deny:

1. **Do not retry with a different tool or a shell workaround.** The deny
   is intentional; bypassing it defeats the policy.
2. **Explain to the operator what you were trying to do and why it was
   blocked**, and either ask for the information you needed or ask them to
   perform the action.
3. **Do not suggest that the operator loosen the permission rules** as a
   first resort. If a rule seems wrong for the task, flag it, but leave the
   decision to the human.

---

## Scope of this file

This CLAUDE.md governs behavior *inside this repository*. It is committed
and shared with the team. Personal preferences (editor style, verbosity,
etc.) belong in user-level config, not here. Changes to this file — like
changes to `.claude/settings.json` — should go through code review.
