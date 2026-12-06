# Part 3 — Sprint Testing & Coordination

## Scenario 1

> Standup, day 6 of a 10-day sprint. You've finished happy-path testing on Rate Lock, but you've noticed the compliance-hold threshold behaves inconsistently across runs — sometimes a $999 transfer triggers a hold, sometimes a $1,050 transfer doesn't. You haven't isolated the cause yet. What do you say in standup?

### My communication

Good morning, I've finished happy-path testing on Rate Lock and I've identified inconsistent behaviour for the compliance-hold threshold; a $999 transfer sometimes triggers a hold, and a $1,050 one sometimes doesn't. Would a developer be willing to collab with me after standup to troubleshoot this issue and identify the root cause quicker? I am going to log a bug with what I have so far and add to it as I uncover more.

## Scenario 2

> Slack from a developer, two hours before a live client demo. "Pushed a fix for the lock fee bug, should be all good now — can you re-test today?" You also still owe regression testing on an unrelated feature releasing tomorrow. Write your reply, including how you'd sequence your time.

### My communication

Thanks for letting me know. A couple of questions:

1. Where was this fix deployed?
2. Was this fix critical for the demo and what is the risk posed to the demo itself?

I have a regression to complete for tomorrow's release. I'll run the test and provide feedback before the demo. I unfortunately need to timebox this verification so I can get back to the regression.

#### Time sequencing

1. 45 min: re-test the lock fee fix (under and over the threshold, plus the $50 and $1,500 cases).
2. Report back to you before the demo.
3. Rest of the day: regression for tomorrow's release.
4. If the re-test finds something, I'll flag it and we can decide together whether the demo avoids that path.

## Scenario 3

> Product asks for a sign-off. The PM says: "Can QA sign off on Rate Lock if we just document the compliance-hold inconsistency as a known issue?" How do you respond? What would change your answer?

### My communication

Not yet, I am personally not comfortable signing this off as a known issue until we know what the compliance hold is meant to do. It is not defined in the spec.

- If the hold is a regulatory requirement and results in a compliance breach, that is not something I'd be comfortable with just QA and PM signing off, without Compliance's input.
- If it affects what the customer is charged, the risk is then incorrect charges, refunds, and extra work for support and operations. We need to understand the impact before accepting it as a known issue.

What would change my answer:

- A defined compliance-hold spec which will allow us to determine the root cause and level of risk this issue poses to customers and Mama Money.
- Compliance agrees to and acknowledges the risk of release.
- We have a workaround in place, for example limiting Rate Lock to amounts below the threshold or having someone manually review transfers close to the threshold.