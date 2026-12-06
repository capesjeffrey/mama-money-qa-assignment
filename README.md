# mama-money-qa-assignment

| Part | Location |
|---|---|
| 1. Critical thinking & questioning | [part1-critical-thinking/NOTES.md](part1-critical-thinking/NOTES.md) |
| 2. API automation (Bruno) | [part2-automation/](part2-automation/) |
| 3. Sprint testing & coordination | [part3-coordination/RESPONSES.md](part3-coordination/RESPONSES.md) |

Parts 1 and 3 are written answers and need no setup. Only Part 2 has anything to run.

## Running Part 2

Run all commands from the repo root.

The sandbox provided with the assignment is in [mm-sandbox/](mm-sandbox/), unchanged apart from moving its `.gitignore` rules to the root `.gitignore`. Its `docker-compose.yml` starts the sandbox API on `localhost:4000` and MockServer on `localhost:1080`, with both provider URLs pointing at MockServer.

Requires Docker, Node 22+ and `sqlite3`.

```bash
# 1. Start the sandbox and MockServer
cd mm-sandbox
docker compose up -d --build
cd ..

# 2. Install the Bruno CLI
npm install -g @usebruno/cli@4.4.0

# 3. Register MockServer expectations, then run the E2E collection
(cd part2-automation/mocks && bru run)
(cd part2-automation/bruno-collection && bru run)

# 4. Run the SQL checks against the sandbox database
sqlite3 -readonly -header -column mm-sandbox/data/sandbox.db < part2-automation/sql/query.sql

# 5. Stop everything
(cd mm-sandbox && docker compose down -v)
```

The E2E run is expected to report failures. The `lockedRate` check in `success-flow` steps 6 and 7 fails on purpose, because the API returns a different rate after the transfer is created. See the [Part 2 README](part2-automation/README.md) for why, and for how to run the collections in the Bruno app instead of the CLI.
