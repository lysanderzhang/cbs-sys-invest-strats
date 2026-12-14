# Run course assignments with agents

Open the **repository root** as the workspace. Give the coordinator a repository-relative assignment path, such as `homework7/` or `project/`. Each active assignment keeps its requirements and approved methods in `SPEC.md`, and its current work and evidence in `PROGRESS.md`. The coordinator owns both. The [course environment policy](AGENTS.md) applies to every assignment and every harness.

When you start or reopen an assignment that lacks these files, create them as needed from the assignment handout, README and existing evidence. Give the spec stable acceptance IDs. In the ledger, record the task ID, owner, state, evidence and next action. For an example, and for the final project's sample-replication pilot, see [the final project spec](project/SPEC.md) and [its progress ledger](project/PROGRESS.md).

## Roles and where they live

The five roles are written once, without harness-specific language, in [`agents/roles/`](agents/roles/). [`agents/build_agents.py`](agents/build_agents.py) renders them into each harness's format. Edit only the role files or the script's `ROLES` table, then run:

```sh
python agents/build_agents.py          # regenerate every adapter
python agents/build_agents.py --check  # confirm nothing is stale
```

| Role | Claude Code | VS Code Copilot | Codex |
| --- | --- | --- | --- |
| Coordinator | `/coordinate` skill in `.claude/skills/coordinate/`, run in the main session | `.github/agents/coordinator.agent.md` | `agents/codex/coordinator.toml` (reference for the main chat) |
| Researcher, developer, reviewer, reporter | Subagents in `.claude/agents/` | `.github/agents/*.agent.md` | `agents/codex/*.toml` |

The coordinator runs in the main session in every harness. You see its progress directly, and it alone writes `SPEC.md` and `PROGRESS.md`. Specialists cannot launch further agents. The reviewer has no file-editing tools in Claude Code and is instructed to stay read-only elsewhere.

## Launch the workflow

**Claude Code** (CLI, VS Code extension or desktop). If `.claude/agents/` is missing, run `python agents/build_agents.py` once. Start a session at the repository root. `CLAUDE.md` loads `AGENTS.md` automatically. Then run:

```text
/coordinate <assignment-path> <requested-task-or-stage>
```

For example, `/coordinate project/ run only the sample-replication pilot through S2`, or `/coordinate homework7/ review the monthly risk-parity rebalancing`. `/agents` lists the specialists. `.claude/settings.json` blocks `uv sync` and virtual-environment creation.

**VS Code Copilot Chat.** Choose the Copilot harness and select `coordinator` from the agent dropdown.

**Codex extension.** To register the specialists, copy them into `.codex/agents/` and start a fresh session:

```sh
mkdir -p .codex/agents
cp -i agents/codex/{researcher,developer,reviewer,reporter}.toml .codex/agents/
```

Then use this starter prompt in the main chat:

```text
Act as the coordinator for <assignment-path>. Follow WORKFLOW.md and
agents/roles/coordinator.md. Read the assignment's SPEC.md and PROGRESS.md
and work on <requested-task-or-stage>. Delegate the independent work needed
for this scope. Verify evidence and update the assignment ledger.
```

**Any other harness.** Use the starter prompt above. If the harness can launch generic subagents, give each one the matching `agents/roles/<role>.md` body plus the dispatch block below.

## Model defaults

| Role | Claude Code | Codex |
| --- | --- | --- |
| Coordinator | session model | `gpt-6.2-sol`, `medium` |
| Researcher | `opus`, effort `high` | `gpt-6.2-sol`, `high` |
| Developer | `opus`, effort `medium` | `gpt-6.2-sol`, `medium` |
| Reviewer | `opus`, effort `medium` | `gpt-6.2-sol`, `medium` |
| Reporter | `opus`, effort `medium` | `gpt-6.2-sol`, `medium` |

For a material unresolved review finding, send only that finding and its evidence to a second review on a stronger model at high effort. In Claude Code, the coordinator relaunches `reviewer` with the model override `fable`. In Codex, use `gpt-6.3-astra` at `high` in a separate session or unpinned subagent, because the reviewer TOML pins Sol. Model availability depends on the client and plan. Change the defaults in the `ROLES` table of `agents/build_agents.py`.

## Dispatch and resume

- Read the current task, its spec criteria and the referenced evidence. Inspect only the source pages, workbook slices and paths needed to resolve it.
- Use one writer per path, and schedule only independent work in parallel. Assign researcher memos, developer code and results, and reporter sources to exact paths within the selected assignment, following its existing layout where there is one. The reviewer runs read-only checks and returns findings to the coordinator.
- Keep raw logs and tables in their artifacts. For a numerical run, record the rerun command, input identifier or hash, configuration, output paths and check outcomes beside the results. Record evidence in `PROGRESS.md`, and recheck the relevant artifacts on resume. Reopen any verified criterion whose inputs, code or specification have changed.
- Specialists start without the coordinator's conversation, so every dispatch must be self-contained.
- When comparing a single-agent run with this workflow, use the same acceptance criteria. Track elapsed time, interventions and total usage across all agents where available.

```text
Dispatch
Assignment path
Task ID and goal
Spec criteria and input paths
Allowed write paths
Acceptance checks and expected evidence

Return
Task ID and verdict or completion status
Artifact paths and validation evidence
Material findings or blockers
```
