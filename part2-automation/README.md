# Part 2 — API Automation

## What's in here

| Folder | What it is |
|---|---|
| `mocks/` | Bruno collection that registers the IDV and FX mocks with MockServer. Run this first. |
| `bruno-collection/` | Bruno E2E collection that tests the sandbox API. One folder per flow. |
| `sql/` | SQL checks against the sandbox database. |

## How to run

1. Start the sandbox and MockServer from the repo copy of the sandbox:
   ```bash
   cd mm-sandbox
   docker compose up -d --build
   ```
2. Open both collections in Bruno (`part2-automation/mocks` and `part2-automation/bruno-collection`).
3. Run the **mocks** collection with the Collection Runner. The first request resets MockServer, so it's safe to run again.
4. Run the **bruno-collection** collection with the Collection Runner.

If the containers get restarted, the mocks are lost and step 3 has to be run again.

To run everything from the command line instead, including the SQL checks, see [Running Part 2](../README.md#running-part-2) in the top-level README.

### Expected result

Everything passes except the `lockedRate` check in `success-flow` steps 6 and 7. That one fails on purpose, because the API returns a different rate after the transfer is created (see "What didn't match the API reference").

## What I mocked and why

Both providers run on the one MockServer instance from the sandbox's `docker-compose.yml`. Each one has a general success expectation, plus failure expectations that match on something specific in the request. The failure expectations have a higher `priority`, so they win over the general success match.

| Mock | Matches on | Returns |
|---|---|---|
| IDV verified | Any `POST /verify` | `200 {"result": "verified"}` |
| IDV rejected | `POST /verify` where name is `rejected` | `200 {"result": "rejected", "reason": "document_mismatch"}` |
| IDV timeout | `POST /verify` where name is `timeout` | Waits 10 seconds before responding |
| FX success | Any `GET /rate` | `200 {"rate": 129.4567, ...}` |
| FX failure | `GET /rate` where `to` is `NGN` | `503` |

**IDV: rejection and timeout.** I did both. A rejection is a normal business outcome that changes the customer's state, so it was the most important one to cover. I added the timeout because I wanted to see what the sandbox does when a provider is slow rather than down. The sandbox only waits 5 seconds for a provider, so a 10 second delay makes it give up and return a 502. The status code in the mock (504) never actually reaches the sandbox.

**FX: 503.** I went with a 503 for FX because it's quick and predictable, and the IDV timeout already covers how the sandbox handles a slow provider. A second timeout would have added 5 seconds to every run without telling me anything new.

## Test flows

Every flow creates its own customer, so the flows don't depend on each other. The state is checked after each step, not just at the end.

| Flow | What it covers |
|---|---|
| `success-flow` | Create customer → verify → create transfer → transfer is pending → transfer completes after the settlement delay |
| `idv-rejected-flow` | Customer is rejected by IDV, the rejection reason is stored, and a transfer for them is refused (409) |
| `idv-timeout-flow` | IDV times out, the sandbox returns 502, the customer stays pending, and a transfer for them is refused (409) |
| `fx-failure-flow` | FX returns 503, the sandbox returns 502, and no transfer is created |
| `settlement-failure-flow` | A transfer of 1000 settles as `failed`, and a transfer of 999.99 settles as `completed` |

## What didn't match the API reference

- **Field names.** The reference says `kyc_status`, but the API returns `kycStatus`. Most fields are camelCase, but `created_at` is snake_case.

- **The locked rate changes.** `POST /transfers` returns the rate exactly as the FX provider sent it (`129.4567`). The database stores it rounded to 2 decimals (`129.46`), and `GET /transfers/:id` returns the rounded value. So the same transfer shows two different locked rates. For a rate lock feature, that looks like a real bug.

- **Settlement can fail.** The reference only says the status "resolves after a short delay". In practice, transfers of 1000 or more end as `failed`, and smaller ones end as `completed`. This comes from `SETTLEMENT_FAILURE_THRESHOLD=1000` in the compose file and isn't documented.

- **Settlement only happens when the transfer is read.** The status is only updated when someone calls `GET /transfers/:id` after the delay. If nobody reads it, the database still says `pending_settlement`.

- **Undocumented fields and endpoints.** The responses include `fee` (2% of the amount), `kycReason` and `created_at`, none of which are in the reference. There's also a `GET /health` endpoint.

- **The fee is rounded.** The fee is rounded to 2 decimals, which isn't documented. A 999.99 transfer is charged `20.0`, not the exact 2% (`19.9998`).

- **Error responses aren't documented.**
  - A transfer for an unverified customer returns `409` with `"customer is not verified"`.
  - A provider that doesn't respond in time gives `502` with `"... provider unreachable"`.
  - A provider that returns an error gives `502` with `"... provider returned an error"` and the provider's status code.

## Assumptions

- The rate should not change after it's locked. That's why the `lockedRate` check expects the same value on every request, and why it fails.
- The customer names `rejected` and `timeout`, and the currency `NGN`, are only test triggers for the mocks.
- The FX mock returns the same rate for every currency.
- The settlement wait is 9 seconds, based on `SETTLEMENT_DELAY_SECONDS=8` in the compose file.
- The fee is 2% of the amount. This matches the platform fee in the Part 1 spec and what the API returned.
- The happy path uses USD to KES, to match the Kenya corridor used in the brief.
- The other flows use USD to ZAR. The corridor doesn't affect what they test, because the FX mock returns the same rate for every currency. Only the happy path needed to match a Rate Lock corridor.

## Data-layer check

- The first query validates the `settlement-failure-flow` at the data layer.
- The second query backs up the weak check in `fx-failure-flow` step 6 (in the API collection). It proves no transfer record was created in the data layer.
- Both queries `SELECT` all records from the `transfers` table for the `customer_id`.
- The queries are in [sql/query.sql](sql/query.sql), with comments on what each one proves.
- The customer IDs are from my own run, because the database isn't committed. To reproduce, replace them with the `customerID` values from your run.

### Evidence

```sql
SELECT *
FROM transfers
WHERE customer_id = '3e20e3fb9a0a';
```

![SQLite query result: the 1000.00 transfer is failed and the 999.99 transfer is completed](sql/settlement-query.png)

![Bruno GET /transfers/:id response for the 1000.00 transfer, status failed](sql/settlement-1000.png)

![Bruno GET /transfers/:id response for the 999.99 transfer, status completed](sql/settlement-999.99.png)

```sql
SELECT *
FROM transfers
WHERE customer_id = 'be3bb27fcc86';
```

![SQLite query result: the transfers table returns no rows](sql/fx-failure-query.png)

![Bruno GET /transfers/:id response for the non-existent transfer, status 404 not found](sql/fx-failure-error.png)

## Not covered

- Validation errors (missing fields, invalid amounts, negative amounts).
- `404`s for unknown customer and transfer IDs (other than the FX failure flow).

## Time spent

Regarding running over the 55 minutes recommended time. I spent roughly 7 hours on this to thoroughly understand the project in order to put my best work forward in terms of validating the feature. This is how I approach my work in the real world as well. I might take longer to get work out but I prefer being thorough over anything else, especially in the fintech industry.
