@AGENTS.md

## Claude Code notes

- The multi-agent workflow is described in [WORKFLOW.md](WORKFLOW.md). Start it with `/coordinate <assignment-path> [task or stage]`, for example `/coordinate project/ run only the sample-replication pilot through S2`.
- The specialists `researcher`, `developer`, `reviewer` and `reporter` live in `.claude/agents/`. Those files, `.claude/skills/coordinate/SKILL.md`, `.github/agents/` and `agents/codex/` are generated. Edit `agents/roles/<role>.md` or the `ROLES` table in `agents/build_agents.py`, then run `python agents/build_agents.py`.
- The repository is synced by OneDrive. Keep environments, caches and scratch files outside it, or in Git-ignored paths.
