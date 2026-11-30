# skill-ship

[![skills.sh](https://skills.sh/b/dxbh0517/skill-ship)](https://skills.sh/dxbh0517/skill-ship)

An agent skill that takes finished work all the way out: opens the PR, gets
checks green, merges, then runs the repo's post-merge steps (deploy, database
migration on the right database, update the local container, sync an upstream
PR, start an app build) and verifies each one. One request, one finished
outcome, no "now redeploy" follow-ups.

Part of [dxbh-skills](https://github.com/dxbh0517/dxbh-skills). Browse all skills at
[skills.dxbh.dev](https://skills.dxbh.dev).

## What it does

1. Reads `.ship.md` at the repo root (checks before the PR, ordered post-merge
   steps, things never to do). No ship file → runs `scripts/detect.py` and
   proposes one.
2. Pre-flight: rebase on the base, read the full diff, drop stray files, run
   the repo's checks.
3. Opens or reuses a PR with a problem-first description.
4. Waits with one watcher, fixes failed checks and real review findings, and
   merges once the gate passes (green on the latest head, no open findings,
   not behind or conflicted).
5. Runs each post-merge step and verifies it: deployment for the merge SHA is
   READY, the migration ran against the expected provider, the container is
   healthy, the upstream PR has the commits, the app build started.

Say "full stop" to stop at the merge gate with the PR ready and unmerged.

## Install

```sh
# 1. skills CLI
npx skills add dxbh0517/skill-ship

# 2. hub installer
git clone https://github.com/dxbh0517/dxbh-skills && ./dxbh-skills/install.sh ship

# 3./4. manual: clone and symlink into your harness's skills folder
git clone https://github.com/dxbh0517/skill-ship
ln -s "$PWD/skill-ship/skills/ship" ~/.claude/skills/ship   # Claude Code
# or ~/.agents/skills/ship, ~/.cursor/skills/ship, ~/.codex/skills/ship
```

## Triggers

"ship it", "create a PR and merge it", "PR and merge if checks pass", "merge
and deploy", "merge and update the local version", "push the migration",
"redeploy".

Not for reviewing a PR or triaging its comments (pr-triage), auditing
features (feature-audit) or responsive layouts (responsive-qa), or
multi-model orchestration (signalbox). Each works alongside ship if installed.

## Requirements

- `git`, `gh` (authenticated), Python 3.8+ for the detector.
- Whatever CLIs the repo's deploy and migration steps use (`vercel`, `prisma`,
  `docker`, …). The detector uses `docker ps` only if it finds a compose file.
- Harnesses: Claude Code, Codex, Cursor, T3 Code.

## Privacy

`scripts/detect.py` reads `.env*` files (skipping `.example`, `.sample`,
`.template`) to tell which database provider each `DATABASE_URL`-style
variable points at. It prints the provider and host only, never usernames,
passwords or tokens, and strips credentials from the `upstream` remote URL.
Nothing is sent over the network. Scratch files go to the harness scratchpad
or `${TMPDIR:-/tmp}/ship/`.

## Development

```sh
python3 tools/check_skill.py
python3 -m unittest discover -s tests -v
```

## License

MIT
