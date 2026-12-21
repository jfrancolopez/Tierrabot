# TierraBot

Read `git status -sb`, docs/STATUS.md and docs/decisions.md before changing anything. Resume at first unmet gate. Preserve unrelated edits. Keep README as command index. Update evidence and next tests after each slice. Never put local keys, maps or telemetry in Git.

Use main locally. No push, deployment, upload to hardware or energizing without explicit authorization. The only hardware mode is read-only. Never change protocol/uno.json silently: require a prominent power-off migration note. Distinguish emulation from measured results.

Read docs/TierraBot-Master-Prompt.md, docs/AUDIT.md and docs/ROADMAP.md for scope. Use `make doctor`, `make docker-test`, `make docker-check` and `make firmware` on trusted code. Docker tests require no host browser libraries. Treat skipped checks as open. Never run unreviewed PRs on the LAN. Use disposable test data and keep release locks fail-closed.
