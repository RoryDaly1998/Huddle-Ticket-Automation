# Schemas

Each `.schema.json` file is a JSON Schema for one exchange between two parts of the system: Lambda to Lambda, Lambda to database, or Lambda to an outside API. The schemas are the contracts: a Lambda can be rewritten (Rust is planned) without changing the others.

The design these follow is in [architecture.md](../docs/architecture.md) §8: naming, layout and the full list of schemas. In short:

- **One schema per call.** A request and its response are separate schemas.
- **Named `<operation>_to_<destination>`**: what the payload is, then who receives it (`add_tickets_to_github`, then `ticket_ids_to_process_tickets`). A response is `confirm_receipt_to_<destination>` only when nothing in its body is used.
- **Models are generated from these files.** The pydantic models are generated and committed, never edited by hand; a class's name is its schema's name in PascalCase. After changing a schema, run `uv run python scripts/generate_models.py` from the repository root: it rewrites `src/python_common/contracts/`, one module per schema, named after it. What a schema cannot express (cross-field checks, the embed text, vector bytes, keeping payloads out of `repr`) is hand-written in `src/python_common/contract_support/`.
- **Layout:** `contract-schemas/internal/{lambda_to_lambda,lambda_to_db}` and `contract-schemas/external/{slack,github,ticket_generator,embedder,duplicate_judge}`.

## Diagram

[`service_contract_architecture.drawio`](../docs/diagrams/service_contract_architecture.drawio) (exported as [`service_contract_architecture.svg`](../docs/diagrams/service_contract_architecture.svg)) draws every contract as a labelled arrow: solid for a request or message, dashed for a response. Its key says how a schema carried inside another call is shown and which are not drawn because no Lambda makes the call. Open it with the Draw.io Integration extension for VS Code, or with File > Open at [app.diagrams.net](https://app.diagrams.net/).
