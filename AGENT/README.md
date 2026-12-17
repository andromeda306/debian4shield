# Project handoff index

Root [AGENTS.md](../AGENTS.md) supplies automatically discoverable agent
instructions. This directory holds the concise current handoff; the detailed
chronological record remains [DEBIAN_PORT.md](../DEBIAN_PORT.md).

| File | Purpose |
|---|---|
| [STATUS.md](STATUS.md) | Current verified state and active work |
| [DECISIONS.md](DECISIONS.md) | Decisions and their rationale |
| [ASSUMPTIONS.md](ASSUMPTIONS.md) | Evidence-driven corrections and unverified assumptions |
| [BACKUPS.md](BACKUPS.md) | Backup locations, checks and limitations |
| [TESTS.md](TESTS.md) | Reproducible checks, failures, passes and limits |
| [RECOVERY.md](RECOVERY.md) | Restoration evidence, constraints and blockers |
| [NEXT.md](NEXT.md) | Ordered remaining work and acceptance gates |
| [RUNBOOK.md](RUNBOOK.md) | Build/test commands and environment notes |

Keep these files consistent. Update current state here; append command history
in DEBIAN_PORT.md. Files under ignored `build/` are evidence/artifacts available
in this workspace, not a substitute for tracked handoff records.

Deployment and research: [first hardware session](../debian/DEPLOYMENT.md),
[live debugging](../debian/LIVE_DEBUG.md), [upstream audit](../debian/UPSTREAM_AUDIT.md),
[GPU roadmap](../debian/GPU_ROADMAP.md), [NVIDIA inputs](NVIDIA_DOWNLOADS.md),
[current release](RELEASE.md).

Current a04 candidate assessment: [BOARD_A04.md](../debian/BOARD_A04.md).
Staged manual device procedure: [HARDWARE_SESSION.md](../debian/HARDWARE_SESSION.md).
The agent remains Linux-host only; approved device commands are user-run in
native Windows. Communicating over Fastboot is not proof of write capability.

Web console implementation, deployment limits and tests: [WEB_CONSOLE.md](../debian/WEB_CONSOLE.md). Uses Ghostty-derived browser WASM and an unprivileged PTY service.
