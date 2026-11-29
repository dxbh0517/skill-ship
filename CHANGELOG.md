# Changelog

All notable changes to this skill are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-11-28

### Added
- Standalone `skills/ship/` layout with `skill.json`, trigger evals, CI and the vendored validator.
- PR title/description rules and the one-watcher wait loop inlined, so the skill no longer depends on other private skills.
- Harness notes for T3 Code, Claude Code, Codex and Cursor.
- `detect.py`: Android app detection; fixture tests for every detector.

### Fixed
- `detect.py` could print a database username or password as the "host" when the password contained `/` or `#`.
- `detect.py` crashed on a `package.json` that is not a JSON object; upstream remotes now drop credentials for any URL scheme.
