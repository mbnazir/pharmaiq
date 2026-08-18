# Gate 0 — Field Validation

## Decision

Do not start production catalog, inventory, POS, expiry, synchronization, reporting, or AI modules
until this gate passes. The web application currently contains disposable workflow prototypes only.
They have no API or persistence by design.

## Exit criteria

- 15–20 interviews with pharmacy owners, counter operators, and purchase/stock operators.
- At least 10 of the first 15 participants independently confirm the same top-three operational
  pains.
- Three complete live observations: a sale, purchase receiving, and expiry handling.
- Five written pilot commitments.
- At least two pharmacies explicitly accept a price of PKR 2,000 or more per month.
- A verified seed catalog of 1,000 SKUs with source and last-verification date.

None of these criteria may be replaced by simulated interviews, opinions from software teams, or
verbal enthusiasm.

## Research protocol

### Before each visit

1. Obtain consent to observe the workflow and record timings. Do not photograph customer or patient
   information.
2. Record pharmacy size, employee count, software currently used, internet reliability, approximate
   daily bills, and whether loose units are sold.
3. Ask the operator to demonstrate the current process before showing PharmaIQ.

### Observe first

For each workflow, record:

- start and end time;
- every system, register, paper slip, calculator, and person involved;
- interruptions and workarounds;
- fields the operator knows versus fields copied from packaging or an invoice;
- errors caught during the task and how they are corrected;
- what happens when power or internet is unavailable.

Do not teach the participant a “correct” process. The objective is to expose real friction.

### Prototype test

Use the three navigation items in the Gate 0 prototype. Ask the participant to think aloud and
complete the task without coaching. Record:

- completion time;
- wrong clicks and backtracking;
- labels they misunderstand;
- missing information they need;
- steps that do not match their workflow;
- whether they trust the displayed totals and why.

## Interview questions

1. Walk me through the last difficult sale, purchase receipt, or expiry return.
2. What causes the longest customer wait at the counter?
3. How do you find an alternate brand or generic when stock is unavailable?
4. How are loose tablets and pack conversions handled?
5. How do you know which batch should be sold first?
6. What invoice details are retyped, ignored, or corrected?
7. How are bonus units and supplier schemes recorded?
8. How do you discover stock expiring in 30, 60, or 90 days?
9. What prevents or delays a supplier return or credit note?
10. What breaks when internet or electricity is unavailable?
11. Which report do you actually use to make a weekly decision?
12. What would have to be true for you to replace the current system?
13. What would stop you from paying PKR 2,000–5,000 per month?
14. Who makes the purchase decision and who can block deployment?

## Evidence log

Create one row per participant:

| Field | Required evidence |
| --- | --- |
| Participant | Anonymous ID and role |
| Pharmacy | City, employee band, daily-bill band |
| Current process | Software/manual tools and workflow notes |
| Top three pains | Participant's words, ranked after interview |
| Observed workflow | Sale, receiving, expiry, or none |
| Prototype result | Time, errors, confusion, missing steps |
| Commercial signal | Rejected / interested / written pilot / deposit |
| Accepted monthly price | Exact PKR amount, not a range |
| Follow-up | Owner and date |

## Scope-freeze decision

After the evidence is collected, rank candidate problems using frequency, financial impact, time
cost, operational risk, and willingness to pay. Freeze the MVP around the repeated observed
friction. Do not add a feature because a participant merely says it would be “nice.”

If fewer than two pharmacies accept PKR 2,000 or more, the commercial proposition has failed its
current form. Change the segment, problem, or pricing before funding the build.
