# Process

The README is the spec: the owner approves it, and AI makes the code match it.

| Step | Who | What happens | Ends with |
| --- | --- | --- | --- |
| 1. Define intent | Owner + AI | Interview on what the data is for and what to ingest | PR with the README's Intent and Data ingest sections. Tickets for steps 2 and 3 |
| 2. Build ingest | AI | Builds the load and runs it in dev | PR |
| 3. Profile | AI | Explores the data in a notebook. Drafts the README's other sections | PR with Open questions in the README |
| 4. Define business rules | Owner + AI | Interview on each question, with the notebook open | Questions replaced by rules, in the same PR. Tickets for steps 5 and 6 |
| 5. Build transform | AI | Builds the dbt models to match the README | PR |
| 6. Build export | AI | Builds the export to match the README, if there is one | PR |
| Launch | Owner + AI | Adds the schedule file, does the first prd runs, then turns the schedule on | Two PRs |

There's no separate review step: each PR is the review. Before the first prd run, ask about history once more, because
history that wasn't kept can't be rebuilt.

## Open questions

A temporary last section in the README. Each question has an ID, what was found and a suggested answer:

```
## Open questions

- **T1. Should policies with no benefit category be kept?**
  - **Found:** 3% of rows have none, mostly from before 2000
  - **Suggested:** keep them, labeled "Unknown"
```

- **Only ask what would change the output.** Make smaller choices yourself, and list them in the PR.
- **The `Open questions` check fails until they're all answered.** That's on purpose, and not something for an agent to
  fix. It keeps questions off `main`, so building never starts from an unfinished README.

## Build PRs

List every business rule the PR covers, with a status:

| Status | Meaning |
| --- | --- |
| **Met** | Built as written. Name the test that fails if the rule is broken |
| **Needs decision** | The data raised something the README doesn't cover. Give a question and a suggestion |
| **Blocked** | Couldn't be built as written. Say why |

**Never change a business rule in a build PR on your own.** Otherwise AI could rewrite the README to match its code. Once
the owner decides, change the README in the same PR, in its own commit.

## Tickets

Each ticket is one PR of work, made from a template in `.github/ISSUE_TEMPLATE/`.

| Title | Label | For |
| --- | --- | --- |
| `[AI] <pipeline>: <skill>` | `ai-task` | Work an agent can do alone |
| `[Human] <task>` | `human-task` | Anything only the owner can do, such as granting access |

Two more labels say why something is waiting: `waiting-for-owner`, for an interview or a decision, and `blocked`, for a
question in its comments. Only people with write access can add labels, so `ai-task` also marks a ticket as trusted.

**One ticket per pipeline at a time,** because every branch writes to the same dev dataset. Different pipelines can run in
parallel.

## Protected paths

A PR that changes one of these waits for the owner's approval. A path is protected if it defines the rules or affects
every pipeline. The pattern is in `.github/workflows/pr-manual-approval-gate.yml`, so change both together.

| Protected | Why |
| --- | --- |
| `standards/` | The written standards, templates and conformance tests |
| `infrastructure/` | Terraform. Stricter than the rest: agents don't change it, and only the owner applies it |
| `.github/` | Checks, the approval gate and schedules |
| `.agents/`, `.claude/` | Skills and agent settings |
| `shared/`, `.dlt/`, `conftest.py` | Affect every pipeline, and include the block on writing to prd |
| `pipelines/*/README.md` | The business rules |
| `README.md`, `AGENTS.md` (root) | What the project is, and the instructions agents follow |
| `Makefile`, `pyproject.toml`, `.python-version`, `.gitignore`, `.sqlfluff`, `.sqlfluffignore` | Commands, dependencies and tool settings |

**Open:** the rest of `pipelines/`, `notebooks/`, `docs/` and `uv.lock`, which is generated from `pyproject.toml`.

The gate prevents accidents, not misuse: agents use the owner's GitHub login, so never approve or merge anything yourself.
