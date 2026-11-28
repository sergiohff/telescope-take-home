# Wave 4: critic (2:45-3:00, agent type: critic, read-only)

MODE: AUDIT. Do not query the warehouse. Do not edit anything.

Try to refute: "this ranked shortlist is a correct, defensible output of a pipeline that
runs end to end against the real warehouse."

Read:
- contracts/
- sql/
- pipeline/
- output/report.md, output/scored_markets.csv, output/robustness.csv, output/synthesis.md
- every output/signals/*_notes.md
- logs/query_log.csv

Check, most important first:
1. **Can someone else run it?**
   - Does `pipeline/run_all` (or the README steps) reproduce every output from SQL alone?
   - Any hard-coded values, manual edits, or local-only files?
2. **Do the top 5 survive scrutiny?** For each, look for:
   - a tiny n_basis
   - a review campaign
   - a domain-match failure
   - a definition applied inconsistently between pillars
3. **Warehouse etiquette:** any query in the log that pulled a large result or scanned a large table.
4. **Contract drift:** signals computed differently from contracts/signal-output.md.
5. **Walkthrough exposure:** the 3 questions an interviewer will ask that the README doesn't answer.

Return: findings ranked most-severe first, each with the evidence (file:line or a number) and
a specific fix that fits in 15 minutes. Then a list of what is solid. At most 600 words.
