# Call sequences

Every exchange between two services, in order, for each flow's correct run. Use it while building to check that a Lambda makes the right calls, in the right order, with the right contracts.

## How to read the tables

- **One row per message.** A request and its response are separate rows, each with its own schema. An inbound request to an entry point is answered later, after other calls; its notes say at which step.
- **From → To** names a Lambda, a table (`jobs`, `channel_project_link`, `embeddings`, `failed_events_store`), a vendor (`Slack`, `GitHub`) or a vendor role (`ticket_generator`, `embedder`, `duplicate_judge`). `Lambda service` is AWS handling an invocation. An asynchronous hand-off is two hops: the caller sends the payload to the Lambda service, which answers 202 and later delivers the same payload to the target.
- **Schema** is the contract's name. A message with no schema shows its call instead, followed by *(no schema)*: an AWS API call or response whose shape is AWS's own.
- **SSM rows** happen only on a cold start: each parameter is fetched just before its first use and then cached in the execution environment. For brevity, each Lambda's parameters are grouped at its start.
- **Left out:** work inside a Lambda (such as verifying a signature, which every entry point does over the raw body before reading it), CloudWatch logging, IAM and KMS, and Lambda's own retries. A retry repeats the same rows.

## Contents

1. [Slack Events URL handshake](#1-slack-events-url-handshake)
2. [Channel setup (`/setup`)](#2-channel-setup-setup)
3. [Huddle summary posted](#3-huddle-summary-posted)
4. [Manual summary (`/meetingsummary`)](#4-manual-summary-meetingsummary)
5. [Tickets generated to draft items](#5-tickets-generated-to-draft-items)
6. [Stuck-job check](#6-stuck-job-check)
7. [A failure reaches the user](#7-a-failure-reaches-the-user)
8. [Orders this file chose](#8-orders-this-file-chose)

## 1. Slack Events URL handshake

**Trigger:** the Events request URL is set in the Slack app (first deployment, step 5 in [architecture §12](architecture.md#12-infrastructure-and-deployment)). **Ends:** Slack marks the URL verified.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | Slack → `slack_webhook` | `url_verification_to_slack_webhook` | `POST /events`, routed by reading it as `event_type_to_slack_webhook`. Answered at step 4 |
| 2 | `slack_webhook` → SSM | `GetParameter` *(no schema)* | Signing secret. Cold start only |
| 3 | SSM → `slack_webhook` | `GetParameter` response *(no schema)* | |
| 4 | `slack_webhook` → Slack | `url_verification_to_slack` | HTTP 200 answering step 1: the challenge, echoed |

## 2. Channel setup (`/setup`)

Two requests from Slack, with the user filling in the modal in between. Nothing waits for the user.

### 2a. The command opens the modal

**Trigger:** a user runs `/setup` in a channel. **Ends:** the setup modal is open.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | Slack → `slack_webhook` | `setup_command_to_slack_webhook` | `POST /setup`, form-encoded. Answered at step 6 |
| 2 | `slack_webhook` → SSM | `GetParameter` *(no schema)* | Signing secret, bot token. Cold start only |
| 3 | SSM → `slack_webhook` | `GetParameter` response *(no schema)* | |
| 4 | `slack_webhook` → Slack | `setup_form_to_slack` | `views.open`, inside the `trigger_id` window. `private_metadata` holds `{"channel_id": ...}`; `callback_id` is `setup_project` |
| 5 | Slack → `slack_webhook` | `confirm_receipt_to_slack_webhook` | `ok` is true |
| 6 | `slack_webhook` → Slack | `confirm_receipt_to_slack` | HTTP 200 answering step 1, empty body |

### 2b. The submission links the project

**Trigger:** the user submits the modal. **Ends:** the channel is linked to the project and a confirmation is posted in the channel.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | Slack → `slack_webhook` | `setup_form_to_slack_webhook` | `POST /modals`, form-encoded with a JSON `payload` field, routed by reading it as `interaction_type_to_slack_webhook`. Answered at step 6 |
| 2 | `slack_webhook` → SSM | `GetParameter` *(no schema)* | Signing secret. Cold start only |
| 3 | SSM → `slack_webhook` | `GetParameter` response *(no schema)* | |
| 4 | `slack_webhook` → Lambda service | `handoff_to_setup_project` | `Invoke` with `InvocationType=Event` |
| 5 | Lambda service → `slack_webhook` | `Invoke` response *(no schema)* | 202. Step 6 happens only after this |
| 6 | `slack_webhook` → Slack | `confirm_receipt_to_slack` | HTTP 200 answering step 1, empty body; closes the modal |
| 7 | Lambda service → `setup_project` | `handoff_to_setup_project` | The queued event, passed unchanged as the handler's `event`, usually within a second or two. It can arrive before step 6 |
| 8 | `setup_project` → SSM | `GetParameter` *(no schema)* | GitHub PAT, bot token. Cold start only |
| 9 | SSM → `setup_project` | `GetParameter` response *(no schema)* | |
| 10 | `setup_project` → GitHub | `check_project_writeable_to_github` | `POST /graphql` |
| 11 | GitHub → `setup_project` | `check_project_writeable_to_setup_project` | `viewerCanUpdate` is true |
| 12 | `setup_project` → GitHub | `check_repo_visible_to_github` | `POST /graphql` |
| 13 | GitHub → `setup_project` | `check_repo_visible_to_setup_project` | A repository is returned: the bot already has access, so skip to step 20 |
| 14 | `setup_project` → GitHub | `check_repo_invite_to_github` | Only if step 13 found no repository. `GET /user/repository_invitations`, once per page; later pages follow the `Link` header |
| 15 | GitHub → `setup_project` | `check_repo_invite_to_setup_project` | An invitation's `repository.full_name` matches the repo URL |
| 16 | `setup_project` → GitHub | `accept_repo_invite_to_github` | Only after step 15. `PATCH /user/repository_invitations/{id}` |
| 17 | GitHub → `setup_project` | `accept_repo_invite_to_setup_project` | 204, no body |
| 18 | `setup_project` → GitHub | `check_repo_visible_to_github` | Only after step 17 |
| 19 | GitHub → `setup_project` | `check_repo_visible_to_setup_project` | The repository is now returned |
| 20 | `setup_project` → `channel_project_link` | `add_project_to_db_channel_project_link` | `UpdateItem`: creates the row or replaces only `project_id` |
| 21 | `channel_project_link` → `setup_project` | `UpdateItem` response *(no schema)* | |
| 22 | `setup_project` → Slack | `send_message_to_slack` | `chat.postMessage`: confirmation in the channel |
| 23 | Slack → `setup_project` | `confirm_receipt_to_lambdas` | |

**Afterwards:** `channel_project_link` has a row for the channel with the project's node ID. The repository is checked but not stored.

**Other correct endings:**

- **Unusable URLs:** `slack_webhook` answers step 1 with `setup_errors_to_slack` instead. The modal stays open and nothing is invoked.
- **The bot cannot write to the project, or cannot see the repo and has no invitation:** `setup_project` explains in the channel with `send_message_to_slack` and writes no link. This is not a failure.

## 3. Huddle summary posted

**Trigger:** Slackbot shares a huddle summary canvas in a channel. **Ends:** the job is `generating`, waiting for OpenAI. [Flow 5](#5-tickets-generated-to-draft-items) continues it.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | Slack → `slack_webhook` | `automatic_summary_to_slack_webhook` | `POST /events`: a `file_shared` event with `user_id` `USLACKBOT`, routed by reading it as `event_type_to_slack_webhook`. Answered at step 8 |
| 2 | `slack_webhook` → SSM | `GetParameter` *(no schema)* | Signing secret, bot token. Cold start only |
| 3 | SSM → `slack_webhook` | `GetParameter` response *(no schema)* | |
| 4 | `slack_webhook` → Slack | `file_info_to_slack` | `files.info` |
| 5 | Slack → `slack_webhook` | `file_info_to_slack_webhook` | The file is a huddle summary canvas. The share gives the reply thread: the sharing message's `thread_ts`, or its `ts` |
| 6 | `slack_webhook` → Lambda service | `handoff_to_process_summary` (huddle) | `Invoke` with `InvocationType=Event`. `job_id` is the `file_id` |
| 7 | Lambda service → `slack_webhook` | `Invoke` response *(no schema)* | 202. Step 8 happens only after this |
| 8 | `slack_webhook` → Slack | `confirm_receipt_to_slack` | HTTP 200 answering step 1, empty body, inside Slack's 3 seconds |
| 9 | Lambda service → `process_summary` | `handoff_to_process_summary` | The queued event, passed unchanged as the handler's `event`, usually within a second or two. It can arrive before step 8 |
| 10 | `process_summary` → SSM | `GetParameter` *(no schema)* | Bot token, OpenAI API key, generation model. Cold start only |
| 11 | SSM → `process_summary` | `GetParameter` response *(no schema)* | |
| 12 | `process_summary` → `jobs` | `add_job_to_db_jobs` | Conditional `PutItem` claiming the job: status `received`, source `huddle`, `claimed_at` set |
| 13 | `jobs` → `process_summary` | `PutItem` response *(no schema)* | The condition held: the job is new |
| 14 | `process_summary` → Slack | `canvas_content_to_slack` | `canvases.getContent` |
| 15 | Slack → `process_summary` | `canvas_content_to_process_summary` | The summary, as markdown. Never logged or stored |
| 16 | `process_summary` → `channel_project_link` | `linked_project_to_db_channel_project_link` | Consistent `GetItem` on the key `channel_id` |
| 17 | `channel_project_link` → `process_summary` | `linked_project_to_process_summary` | The channel has a project |
| 18 | `process_summary` → `channel_project_link` | `linked_project_to_db_channel_project_link` | Conditional `UpdateItem` setting only `last_summary_at` |
| 19 | `channel_project_link` → `process_summary` | `UpdateItem` response *(no schema)* | |
| 20 | `process_summary` → `ticket_generator` | `summary_to_ticket_generator` | `POST /v1/responses`: background mode, `store=true`. The prompt and the ticket format are read from the zip, not fetched |
| 21 | `ticket_generator` → `process_summary` | `receipt_id_to_process_summary` | The response ID |
| 22 | `process_summary` → `jobs` | `update_job_to_db_jobs` | Conditional `UpdateItem`: status `generating`, with `response_id`, `project_id` and `thread_ts` |
| 23 | `jobs` → `process_summary` | `UpdateItem` response *(no schema)* | |

**Afterwards:** a `jobs` row in `generating` with a `response_id`, and `last_summary_at` updated on the channel's link. Nothing has been posted in Slack yet.

**Other correct endings:**

- **The file is not from Slackbot:** answered at step 8 with no `files.info` call, and no job is created.
- **The file is not a huddle summary:** answered at step 8 after step 5, and no job is created.
- **A huddle too short to summarise:** the canvas at step 15 matches Slack's fixed wording, so the job is marked `completed`. Nothing is posted, the link is not touched and no generation starts.
- **No project linked:** step 17 returns no row, so `process_summary` posts a message asking the user to run `/setup` (`send_message_to_slack`) and marks the job `completed`.

## 4. Manual summary (`/meetingsummary`)

**Trigger:** a user runs `/meetingsummary <summary text>`. **Ends:** the job is `generating`. [Flow 5](#5-tickets-generated-to-draft-items) continues it.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | Slack → `slack_webhook` | `manual_summary_to_slack_webhook` | `POST /meeting_summary`, form-encoded. Answered at step 6 |
| 2 | `slack_webhook` → SSM | `GetParameter` *(no schema)* | Signing secret. Cold start only. This route needs no bot token |
| 3 | SSM → `slack_webhook` | `GetParameter` response *(no schema)* | |
| 4 | `slack_webhook` → Lambda service | `handoff_to_process_summary` (manual) | `Invoke` with `InvocationType=Event`. `job_id` is the hex SHA-256 of `channel_id:trigger_id`. Carries the summary text, `command_ts` and `job_reference` |
| 5 | Lambda service → `slack_webhook` | `Invoke` response *(no schema)* | 202. Step 6 happens only after this |
| 6 | `slack_webhook` → Slack | `summary_response_to_slack` | HTTP 200 answering step 1: `in_channel`, with the text marker `(job <reference>)`. Slack then posts it in the channel |
| 7 | Lambda service → `process_summary` | `handoff_to_process_summary` | The queued event, passed unchanged as the handler's `event`, usually within a second or two. It can arrive before step 6 |
| 8 | `process_summary` → SSM | `GetParameter` *(no schema)* | Bot token, OpenAI API key, generation model. Cold start only |
| 9 | SSM → `process_summary` | `GetParameter` response *(no schema)* | |
| 10 | `process_summary` → `jobs` | `add_job_to_db_jobs` | Conditional `PutItem` claiming the job: status `received`, source `manual` |
| 11 | `jobs` → `process_summary` | `PutItem` response *(no schema)* | The condition held: the job is new |
| 12 | `process_summary` → Slack | `conversation_history_to_slack` | `conversations.history` from `oldest` = `command_ts`, paging with `cursor`. `process_summary` can start before Slack has posted the acknowledgement, so steps 12 and 13 may repeat until the job marker appears |
| 13 | Slack → `process_summary` | `conversation_history_to_process_summary` | Holds the acknowledgement with the job marker. Its `ts` becomes the reply thread |
| 14 | `process_summary` → `channel_project_link` | `linked_project_to_db_channel_project_link` | Consistent `GetItem` on the key `channel_id` |
| 15 | `channel_project_link` → `process_summary` | `linked_project_to_process_summary` | The channel has a project |
| 16 | `process_summary` → `channel_project_link` | `linked_project_to_db_channel_project_link` | Conditional `UpdateItem` setting only `last_summary_at` |
| 17 | `channel_project_link` → `process_summary` | `UpdateItem` response *(no schema)* | |
| 18 | `process_summary` → `ticket_generator` | `summary_to_ticket_generator` | `POST /v1/responses`. The summary text from the hand-off is the input |
| 19 | `ticket_generator` → `process_summary` | `receipt_id_to_process_summary` | The response ID |
| 20 | `process_summary` → `jobs` | `update_job_to_db_jobs` | Conditional `UpdateItem`: status `generating`, with `response_id`, `project_id` and `thread_ts` |
| 21 | `jobs` → `process_summary` | `UpdateItem` response *(no schema)* | |

**Afterwards:** the acknowledgement is in the channel, and the `jobs` row is in `generating` with `thread_ts` set to the acknowledgement's `ts`.

**Other correct endings:**

- **Blank text:** answered at step 6 with an `ephemeral` `summary_response_to_slack`, and nothing is invoked.
- **The acknowledgement never appears in history:** replies go to the channel instead of a thread (no `thread_ts`).
- **No project linked:** as in flow 3, `process_summary` asks the user to run `/setup` and marks the job `completed`.

## 5. Tickets generated to draft items

The second half of flows 3 and 4, and the recovery path of flow 6.

**Trigger:** OpenAI finishes the background response and calls the webhook. **Ends:** the drafts are in the project, the thread has a reply, and the job is `completed`.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | `ticket_generator` → `ticket_generator_webhook` | `completion_notice_to_ticket_generator_webhook` | `POST /tickets_generated`: event type `response.completed`, with Standard Webhooks headers. Answered at step 6 |
| 2 | `ticket_generator_webhook` → SSM | `GetParameter` *(no schema)* | Webhook secret. Cold start only |
| 3 | SSM → `ticket_generator_webhook` | `GetParameter` response *(no schema)* | |
| 4 | `ticket_generator_webhook` → Lambda service | `handoff_to_process_tickets` | `Invoke` with `InvocationType=Event`: `{response_id, event_type}` |
| 5 | Lambda service → `ticket_generator_webhook` | `Invoke` response *(no schema)* | 202. Step 6 happens only after this |
| 6 | `ticket_generator_webhook` → `ticket_generator` | `confirm_receipt_to_ticket_generator` | HTTP 200 answering step 1, empty body |
| 7 | Lambda service → `process_tickets` | `handoff_to_process_tickets` | The queued event, passed unchanged as the handler's `event`, usually within a second or two. It can arrive before step 6 |
| 8 | `process_tickets` → SSM | `GetParameter` *(no schema)* | OpenAI, GitHub, embeddings and judge keys, bot token, and the String settings (models, dimensions, K, minimum similarity, threshold). Cold start only |
| 9 | SSM → `process_tickets` | `GetParameter` response *(no schema)* | |
| 10 | `process_tickets` → `jobs` | `find_job_to_db_jobs` | `Query` on `response_id-index` |
| 11 | `jobs` → `process_tickets` | `found_job_to_lambdas` | The job waiting on this response, with its channel, thread and project |
| 12 | `process_tickets` → `jobs` | `update_job_to_db_jobs` | Conditional `UpdateItem`: `generating` → `finishing`, sets `finishing_started_at` |
| 13 | `jobs` → `process_tickets` | `UpdateItem` response *(no schema)* | The condition held. A duplicate delivery fails here and stops |
| 14 | `process_tickets` → `ticket_generator` | `get_tickets_to_ticket_generator` | `GET /v1/responses/{response_id}` |
| 15 | `ticket_generator` → `process_tickets` | `tickets_to_process_tickets` | Status `completed`. The output text holds the tickets in the `ticket_format_to_ticket_generator` format |
| 16 | `process_tickets` → GitHub | `existing_tickets_to_github` | `POST /graphql`, once per page: a null cursor first, then each `endCursor` |
| 17 | GitHub → `process_tickets` | `existing_tickets_to_process_tickets` | Issues and DraftIssues only, unarchived. Steps 16 and 17 repeat until the last page |
| 18 | `process_tickets` → `embeddings` | `find_embeddings_to_db_embeddings` | `Query`, once per page |
| 19 | `embeddings` → `process_tickets` | `cached_embeddings_to_process_tickets` | One per row. Rows whose hash, model or dimensions differ are misses |
| 20 | `process_tickets` → `embedder` | `embed_tickets_to_embedder` | `POST /v1/embeddings`, once per batch: the cache misses and every new ticket |
| 21 | `embedder` → `process_tickets` | `embeddings_to_process_tickets` | |
| 22 | `process_tickets` → `embeddings` | `ticket_embeddings_to_db_embeddings`, `delete_embeddings_to_db_embeddings` | `BatchWriteItem`: writes the misses, refreshes TTLs under 90 days, and deletes rows for items no longer in the project. Only after step 17 has returned every page |
| 23 | `embeddings` → `process_tickets` | `BatchWriteItem` response *(no schema)* | |
| 24 | `process_tickets` → `duplicate_judge` | `tickets_to_duplicate_judge` | `POST /v1/decisions`, in parallel, one per new ticket with a non-empty shortlist, so a run can make none |
| 25 | `duplicate_judge` → `process_tickets` | `duplicate_results_to_process_tickets` | |
| 26 | `process_tickets` → GitHub | `add_tickets_to_github` | `POST /graphql`: one request creating every kept ticket as a draft, with a `## Summary` section. Skipped if every ticket is a duplicate |
| 27 | GitHub → `process_tickets` | `ticket_ids_to_process_tickets` | The new item IDs |
| 28 | `process_tickets` → `embeddings` | `ticket_embeddings_to_db_embeddings` | `BatchWriteItem`: the new drafts' vectors, under their new item IDs |
| 29 | `embeddings` → `process_tickets` | `BatchWriteItem` response *(no schema)* | |
| 30 | `process_tickets` → Slack | `send_message_to_slack` | `chat.postMessage` in the job's thread: the drafts created and the duplicates dropped |
| 31 | Slack → `process_tickets` | `confirm_receipt_to_lambdas` | |
| 32 | `process_tickets` → `jobs` | `update_job_to_db_jobs` | Conditional `UpdateItem`: status `completed` |
| 33 | `jobs` → `process_tickets` | `UpdateItem` response *(no schema)* | |

**Afterwards:**

- **GitHub:** one draft per kept ticket in the project.
- **Slack:** the reply is in the thread (or the channel, if there is no thread).
- **`jobs`:** the job is `completed`.
- **`embeddings`:** has a row for every current project item, including the new drafts.

## 6. Stuck-job check

**Trigger:** EventBridge Scheduler's `check_for_stuck_jobs`, every 15 minutes. **Ends:** usually with nothing to do.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | EventBridge Scheduler → `process_stuck_jobs` | Scheduled event *(no schema)* | Nothing in it is read |
| 2 | `process_stuck_jobs` → `jobs` | `check_stuck_jobs_to_db_jobs` | `Scan`, every page: statuses `received`, `generating` and `finishing`, created more than 30 minutes ago |
| 3 | `jobs` → `process_stuck_jobs` | `stuck_jobs_to_process_stuck_jobs` | One per row. **The correct run returns no rows and stops here** |

**Recovering a lost webhook:** a stuck job in `generating` whose response has completed continues as follows.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 4 | `process_stuck_jobs` → SSM | `GetParameter` *(no schema)* | OpenAI API key. Cold start only |
| 5 | SSM → `process_stuck_jobs` | `GetParameter` response *(no schema)* | |
| 6 | `process_stuck_jobs` → `ticket_generator` | `check_response_finished_to_ticket_generator` | `GET /v1/responses/{response_id}` |
| 7 | `ticket_generator` → `process_stuck_jobs` | `finished_responses_to_process_stuck_jobs` | Status `completed`, with output in the ticket format |
| 8 | `process_stuck_jobs` → Lambda service | `handoff_to_process_tickets` | `Invoke` with `InvocationType=Event`; `event_type` is `response.completed` |
| 9 | Lambda service → `process_stuck_jobs` | `Invoke` response *(no schema)* | 202 |
| 10 | Lambda service → `process_tickets` | `handoff_to_process_tickets` | The queued event, passed unchanged as the handler's `event`. `process_tickets` then runs [flow 5](#5-tickets-generated-to-draft-items) from step 8 |

Any other stuck job goes to `failed_events_queue` with `runtime_error_to_process_failed_events` (reason `stuck_<status>`) and continues in [flow 7](#7-a-failure-reaches-the-user).

## 7. A failure reaches the user

The correct path when something has failed for good ([architecture §5.5](architecture.md#55-failures)).

**Trigger:** a message arrives in `failed_events_queue`. **Ends:** the job is `failed`, the failure is logged once, and the user is told once.

| # | From → To | Schema | Notes |
|---|---|---|---|
| 1 | Worker → `failed_events_queue` | `runtime_error_to_process_failed_events` | `SendMessage` from `process_summary`, `process_tickets`, `setup_project` or `process_stuck_jobs` |
| 2 | `failed_events_queue` → Worker | `SendMessage` response *(no schema)* | The worker then returns normally |
| 1′ | Lambda service → `failed_events_queue` | `service_error_to_process_failed_events` | Instead of steps 1 and 2, when a worker's async invocation fails for good |
| 3 | `failed_events_queue` → `process_failed_events` | `queued_errors_to_process_failed_events` | Delivered by the SQS event source mapping. Each record's body is one of the two messages above |
| 4 | `process_failed_events` → SSM | `GetParameter` *(no schema)* | Bot token. Cold start only |
| 5 | SSM → `process_failed_events` | `GetParameter` response *(no schema)* | |
| 6 | `process_failed_events` → `jobs` | `find_job_to_db_jobs` | Only for a service error from `process_tickets`, whose payload holds a `response_id` rather than a job ID. `Query` on `response_id-index` |
| 7 | `jobs` → `process_failed_events` | `found_job_to_lambdas` | Only after step 6 |
| 8 | `process_failed_events` → `jobs` | `update_job_to_db_jobs` | Conditional `UpdateItem` returning `ALL_NEW`: status `failed` with `error`. Refused if the job is `completed`. Skipped for a `setup_project` failure, which has no job |
| 9 | `jobs` → `process_failed_events` | `failed_job_to_process_failed_events` | The job as it now stands, with its channel and thread |
| 10 | `process_failed_events` → `failed_events_store` | `failed_events_to_db_failed_events_store` | Conditional `PutItem`, `message_sent` false |
| 11 | `failed_events_store` → `process_failed_events` | `PutItem` response *(no schema)* | The condition held: the row is new. If it existed, the run ends here without posting |
| 12 | `process_failed_events` → Slack | `send_message_to_slack` | `chat.postMessage`, in the thread if known, otherwise the channel |
| 13 | Slack → `process_failed_events` | `confirm_receipt_to_lambdas` | |
| 14 | `process_failed_events` → `failed_events_store` | `mark_message_sent_to_db_failed_events_store` | Conditional `UpdateItem`: `message_sent` true |
| 15 | `failed_events_store` → `process_failed_events` | `UpdateItem` response *(no schema)* | |
| 16 | `process_failed_events` → Lambda service | Function result *(no schema)* | Success |
| 17 | Lambda service → `failed_events_queue` | `DeleteMessage` *(no schema)* | The event source mapping deletes the handled message |

**Afterwards:** the job is `failed` with its reason, and `failed_events_store` has one row with `message_sent` true. The user has one message.

## 8. Orders this file chose

The architecture does not fix these orders. This file picks one; change it here if the code settles differently.

- **Manual path, flow 4 steps 12 to 15:** the acknowledgement is found before the project lookup, so that the "run `/setup`" reply for a channel with no project can go in its thread.
- **Setup, flow 2b steps 12 to 19:** the repository is checked first, and the invitations are read only if the bot cannot see it. This is the n8n workflow's order. The architecture says only "accept a pending repo invitation if present".
