-- Data-layer checks against mm-sandbox/data/sandbox.db
--
-- The customer IDs below are from my own run. The database isn't committed,
-- so to reproduce, run the Bruno collection and replace them with the
-- customerID values from your run.

-- 1. settlement-failure-flow
-- Proves the settlement statuses returned by GET /transfers/:id are what's
-- stored: the 1000 transfer is 'failed' and the 999.99 transfer is 'completed'.
SELECT *
FROM transfers
WHERE customer_id = '3e20e3fb9a0a';

-- 2. fx-failure-flow
-- Proves no transfer row was saved when the FX provider returned 503.
-- Expected result: no rows.
SELECT *
FROM transfers
WHERE customer_id = 'be3bb27fcc86';
