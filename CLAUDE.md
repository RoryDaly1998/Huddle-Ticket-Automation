# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

Slack huddle summaries → LLM-extracted action items → de-duplicated against the channel's GitHub Project → added as **draft items**.

The only deployed implementation is the **n8n workflows** in `n8n/` (set up per [README.md](README.md)). A Python/AWS rewrite lives under `src/`, `tests/`, `contract-schemas/`, `prompts/` and `scripts/`; Terraform does not exist yet.

The code implements the target design's seven Lambdas: `slack_webhook` and `ticket_generator_webhook` (API Gateway entry points), `process_summary`, `process_tickets` and `setup_project` (asynchronously invoked workers), `process_failed_events` (fed by `failed_events_queue`) and `process_stuck_jobs` (EventBridge Scheduler, every 15 minutes). Their pydantic models, in `src/python_common/contracts/`, are generated from `contract-schemas/`; hand-written behaviour beside them is in `src/python_common/contract_support/`.

## Where to look

- [architecture.md](docs/architecture.md): the target design and the source of truth. Contracts and naming are §8, failures §5.5.
- [decisions.md](docs/decisions.md): the decision log, with alternatives and rationale. Decisions are cited by number, so numbers never change.
- [python-refactor-plan.md](docs/python-refactor-plan.md): the migration work list, open items, and the infra contract Terraform must meet.
- [call_sequences.md](docs/call_sequences.md): every exchange, in order, with its contract, for each flow's correct run. It is derived from the architecture and `contract-schemas/`; if they disagree, the architecture wins and this file is fixed to match.

## Commands

Run manually (no CI yet): `uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run pytest --cov`. Regenerate the contract models after changing a schema with `uv run python scripts/generate_models.py`. Build the Lambda zips with `uv run python scripts/build.py`. The user commits; never commit.

## CodeGraph

Use `codegraph_explore` for changes that span several modules. For a small fix or a single-file edit, read and edit the file directly.

## Rules

- **Schema naming:** `<operation>_to_<destination>` in snake_case: what the payload is, then who receives it (`add_tickets_to_github`, `ticket_ids_to_process_tickets`). Destinations are Lambda names, `db_<table>`, `slack`/`github`, or a vendor role (`ticket_generator`, `embedder`, `duplicate_judge`). `confirm_receipt_to_<destination>` only when nothing in the body is used. One schema per call; a queue is never a destination. Details in architecture §8.
- **Generated models:** pydantic models are generated from the JSON Schemas and committed; never edit them by hand. Change the schema and regenerate. A class's name is its schema's name in PascalCase.
- **Unit tests only:** pytest with fakes and inline test data; no shared fixture or vector files.
- **Never store huddle transcripts or summary text** in our storage (DynamoDB, including `failed_events_store`, and logs). The only exception is Lambda's own copy of a failed manual-path payload in `failed_events_queue`.
- **Failures take one path (architecture §5.5):** only server-side failures enter it.
  - Workers never mark a job `failed` or post failure messages. A permanent error is sent to `failed_events_queue` and the worker returns; a retryable one releases the lease and is re-raised for Lambda's retries.
  - Entry points never send to the queue: a problem a retry cannot fix is answered directly (a 4xx or a private Slack reply); only unexpected or transient errors answer 5xx, so the sender retries.
  - Only `process_failed_events` fails jobs and messages users, once. Nothing moves a job out of `failed` or `completed`.
- **No partial-success handling:** steps are idempotent and a failure fails the whole run; a retry redoes it.
- **Retry timing is coupled:** the workers' 10-minute maximum event age and the 30-minute stuck-job cutoff depend on each other. Change them together.
- **Entry points must answer fast:** Slack within 3 s, OpenAI with a quick 2xx. Do slow work in an asynchronously invoked Lambda. Verify signatures over the raw request body. Each route loads only what it needs.
