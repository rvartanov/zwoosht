# Working rules for coding agents

Zwoosht: Turns a Zwift Ride handlebar into a controller for MyWhoosh and a Bluetooth keyboard with media keys. Exposure tier: internal
(security baseline, "How to read it").

## Way of working
- One change, one branch, one small pull request off a fresh `origin/main`. Merge only with
  every CI check green for the head commit; an empty check list is not green.
- Never `git add -A` blindly; read `git status` before each commit. English in code, commits and
  pull requests; user-facing text in Dutch and English through the i18n catalogs.
- A change in behaviour, settings, commands or install steps updates every doc that describes it
  (README in both languages, `docs/`, this file, examples) and adds a line under `## Unreleased` in
  `CHANGELOG.md`, in the same pull request; nothing to update: say so there. Docs are neutral:
  present tense, nothing about one install. Never write a version number by hand.
- Tests first for new behaviour; synthetic test data only.

## Neutral names (rule 2b)
- Code, comments, tests, examples, defaults, interface texts, docs, commits and pull requests name
  no person, no agent and no machine of a real install. Use the role or the kind: `person-a`,
  `agent-a`, `server-a`, "the maintainer". What belongs to one install is a setting with a neutral
  default. A comment gives the reason, not who asked for it. Authorship in `LICENSE` and package
  metadata may stay.

## Privacy and secrets
- Nothing personal or sensitive in code, tests, docs, commits, issues or pull requests: no health
  data, account or activity ids, names, places, hostnames, IPs, ports of a real install, e-mail
  addresses, tokens or other secrets. Use made-up examples (`https://example.test`).
- Secrets live in the app's encrypted store or in Secrets Service, never in Git or logs.

## Security (baseline rule 3d)
- CI runs lint, tests, gitleaks over the full history and a dependency audit of the lock file;
  Dependabot updates dependencies and GitHub Actions; Actions are pinned to a full commit SHA;
  workflows declare `permissions:`. Pull requests are also checked for private
  identifiers and for names.
- Sign-in for people (public apps): passkeys, and a second step with a password. Several
  second-step methods can be on at once (passkey, authenticator code, mail code); sign-in asks for
  the authenticator code by default with a "send a code by mail instead" link; a pending setup
  survives a reload or app switch until confirmed (interface rule 47, reference VibeSynergy #548).
- Failed sign-ins are throttled and logged for fail2ban; cookies `HttpOnly`, `Secure`,
  `SameSite`; CSRF protection on state changes; CSP without `unsafe-inline`/`unsafe-eval` scripts.
- Post-quantum by default (rule 3f, baseline §1a): TLS in and out offers `X25519MLKEM768` (do not
  narrow the curve or group list), SSH uses `mlkem768x25519-sha256`
  (or `sntrup761x25519-sha512`, also with the older `@openssh.com` suffix), backups use 256-bit symmetric
  keys or age post-quantum recipients; new encryption at rest uses 256-bit keys.
- Agents and scripts get their own short-lived, scoped token; the actor comes from the token.
- Security-relevant events go to the audit log, without secret values.
- Pull requests that touch access, sign-in, secrets, migrations or exposure get a second-opinion
  review before merge.

## Notifications (rule 1p)
- Follow one-ops `docs/notifications.md`: one `notify` step, the app's own list is complete, push and
  mail carry only a title and a link, quiet hours and limits apply, agents get a signed wake.
  Inside MVD use MVD's core; do not build a second sender.

## Checks to run
```bash
uv sync --locked
uv run ruff check && uv run ruff format --check
uv run mypy
uv run pytest
```

## Where things live
- `src/zwoosht/`: the app; `static/`: the page,
  `static/ds/`: the design system, copied, never edited. `tests/`: the tests. `tools/`: checks that CI runs. `docs/`: documentation.
- [SECURITY.md](SECURITY.md): reporting a security problem privately; names the exposure tier.
- `docs/standards.md`: which version of the shared standards was last applied and where this
  project differs, with the reason. Update it with the change that follows a new rule (format:
  one-ops `docs/rounds.md`, "Standards applied"; the repo sweep reports a repository that is behind).
