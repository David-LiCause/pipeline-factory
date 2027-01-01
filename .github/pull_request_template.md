<!-- The owner reads only the sections above Details, not the code: one minute, about 120 words plus the tables. Keep
     every section, in this order, and delete these comments. -->

## Status: <!-- 🔴 Not ready, 🟡 Needs your decision or 🟢 Ready to merge -->
<!-- Don't judge this yourself. Use the first that matches, and update it whenever something changes:
     🔴 Not ready: a check fails, a rule is Blocked, a dev run that testing.md asks for failed or wasn't run, or
        something only the owner can give is missing. These don't count: "Manual approval" waiting, and "Open
        questions" failing before the interview.
     🟡 Needs your decision: a rule is Needs decision, protected files changed, a metric got worse, the work differs
        from the ticket, or there's something to do before or after merging.
     🟢 Ready to merge: none of the above. -->

Closes #<issue>
<!-- No ticket: delete this line. Stacked, on the same line: ". **Stack:** merge after #41." -->

## What changed
<!-- One or two sentences: what's different for someone using the data, not how the code works. -->

## Business rules
<!-- Every rule this covers, in the README's words. If no pipeline changed, write "None" instead of the table.
     Met: name the test that fails if the rule is broken. Needs decision or Blocked: say why in a few words. -->

| Rule | Status | Proof or reason |
| --- | --- | --- |
| | | |

## Metrics
<!-- Paste the output of `make metrics name=<pipeline>`, run after the dev run. Fill in Before from the pipeline's last
     pull request, or write "New". If no pipeline changed, write "None" instead of the table. -->

| | Result | Before |
| --- | --- | --- |
| **Cost per run** | | |
| **Python coverage** | | |
| **Models tested** | | |
| **Keys tested** | | |

## Next step
<!-- 🔴 "**Blocked by:**", then what it is and who has to fix it.
     🟡 "**Decide:**", then a numbered list. Make each a question that can be answered in a few words, and end it with
        "*Suggested: <answer>.*"
     🟢 "Nothing needed. Ready to merge." -->

**After merging:** <!-- "nothing", or what the owner has to run or delete, such as a full reload. Merging is deploying -->

<details>
<summary><b>Details (optional)</b></summary>

<!-- Nothing here may be news: anything that affects the status is already above. -->

### Dev runs
<!-- One line each: the command, and the row counts or the error. For anything not run, say why. -->

### Assumptions
<!-- One line each: small choices that neither the README nor the ticket settles. One that changes the output is a
     Needs decision rule instead. -->

### Checks
<!-- Anything else that was checked, and how. -->

</details>
