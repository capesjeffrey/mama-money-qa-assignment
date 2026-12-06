# Part 1 — Critical Thinking & Questioning

## 1. Five questions before writing test cases

> List the five questions you'd ask before writing a single test case, in priority order, with a one-line reason for each.

1. **Which fee rule is the source of truth: spec v0.3 or the Slack change?**

   *Reason:* The company is about to charge customers based on a rule nobody has approved.

2. **If the lock expires, is the $10 platform fee charged at lock time refunded?**

   *Reason:* The spec only says the $2 lock fee is non-refundable, but the example charges $12 upfront.

3. **How is the R1000 threshold evaluated against the USD transfer: which rate converts the transfer amount, and is it the send or receive amount?**

   *Reason:* The threshold is in ZAR but amounts and fees are in USD, so we cannot define expected results for any threshold test until the conversion rule is specified.

4. **When does the 24-hour lock window start and end, and what happens to a transfer that's in progress when the lock expires?**

   *Reason:* The spec says the lock lasts "up to 24 hours" and the fee is lost on expiry, but doesn't define the start point or the boundary, so we can't test expiry without it.

5. **Should the system charge the lock fee if the transfer is equal to R1000?**

   *Reason:* The Slack message makes the lock free "under R1000" and charges "above that", leaving exactly R1000 undefined.

---

## 2. Riskiest untested assumption

> What's the single riskiest untested assumption in this feature as it currently stands, and why?

**Assumption:** The team is assuming the Slack message replaces the spec, even though the change was never added to the spec, and the spec itself hasn't been reviewed by Compliance.

**Why:**

- The main reason I'd consider this the riskiest assumption is that every test derived from it could be wrong, and those tests would still pass against the wrong rule.
- The fee is a non-refundable amount and therefore cannot simply be undone; a customer whose lock expires before performing the transfer loses the fee.
- The staging implementation is incorrect, matching neither the spec nor the Slack message.

---

## 3. What's actually implemented?

> Based on the staging observation, what do you think is actually implemented right now? How would you go about confirming it?

*What I think is actually implemented:*

The $50 (R900) transfer was charged and the $1,500 (R27,000) transfer was not, so the comparison seems inverted. What I can't tell from two data points is whether it compares the ZAR converted amount or the raw USD amount against 1000.

*How I'd confirm:*

- To check whether it converts to ZAR first, I'd run tests transferring amounts, which when converted would be below ($55=R990) and above ($56=R1008) the threshold with the rate lock in place. If the fee flips between these, it's converting to ZAR.
- To check whether it compares the raw USD amount, I'd run tests transferring amounts for $999.99 & $1,000.01 with the rate lock in place. If the fee flips between these, it's comparing raw USD.
- Verify the lock fee config for staging; either via the codebase (merge request) or database, or wherever it may be set.
- Verify whether the platform fee was charged per transfer.

Only once I have sufficient evidence would I present my findings to the developer and/or PM verifying the behaviour experienced in staging.