# MM Sandbox API

A small service mimicking a slice of our remittance flow: customers, identity verification, and transfers with FX rate locking. Used for internal testing and interview exercises.

## Running it

```
docker-compose up
```

This starts the sandbox API on `localhost:4000` and a MockServer instance on `localhost:1080`. The sandbox reads `IDV_PROVIDER_URL` and `FX_PROVIDER_URL` from the environment to know where to send its outbound calls — both default to the bundled MockServer instance, distinguished by path. You'll need to register expectations on MockServer before the sandbox can do anything useful; see `docker-compose.yml` for the exact URLs it's configured to call.

Data is persisted to a SQLite file at `./data/sandbox.db` (bind-mounted from the container, so it's readable directly on your host).

## Endpoints

| Method | Path | Notes |
|---|---|---|
| POST | `/customers` | body: `{name, email, country}` → `201`, `kyc_status: "pending"` |
| POST | `/customers/:id/verify` | calls the IDV provider → `kyc_status` becomes `"verified"` or `"rejected"` |
| POST | `/transfers` | body: `{customerId, amount, sendCurrency, receiveCurrency}`. Requires a verified customer. Calls the FX provider to lock a rate. |
| GET | `/transfers/:id` | `status` starts as `"pending_settlement"`, then resolves after a short delay |
| GET | `/customers/:id` | current customer state |
| GET | `/health` | liveness check |

## Dependencies

The sandbox calls out to two providers it doesn't implement itself:

- **Identity verification** — `POST {IDV_PROVIDER_URL}/verify`
- **FX rate** — `GET {FX_PROVIDER_URL}/rate?from=...&to=...`

Neither exists anywhere as a real service — they need to be mocked for the sandbox to do anything past customer creation.
