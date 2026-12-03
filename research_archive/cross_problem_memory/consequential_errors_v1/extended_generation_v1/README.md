# Extended generation sensitivity run

This isolated run uses the frozen six Bayes evaluation questions and exact fixed memories from the parent experiment. The only request change is `max_tokens=8192` instead of `4096`. Temperature is 0.6, seeds are 42 and 43, and the requested thinking budget remains 2048. Each problem/seed group contains all three conditions. Responses are written atomically and compatible caches are reused on resume.

The runner checks the loaded 2B model and live `/slots` context. Each used slot must fit 8192 generated tokens, the longest tokenized prompt, and 64 chat-template margin tokens. No inference is sent if capacity is insufficient. The server is user managed.

From the repository root, after confirming the server has sufficient per-slot context:

```powershell
python -m cross_problem_memory.consequential_errors_v1.extended_generation_v1.run --workers 2
```

Original datasets, responses, audits, and results remain in the parent directory.

The completed 36-request run and manual recurrence audit are summarized in
[`poster_report.md`](poster_report.md). Exact condition and problem metrics are in
[`results.json`](results.json), response-level classifications are in
[`recurrence_audit.json`](recurrence_audit.json), and full reasoning and final text
are in `evaluation_responses/`. `settings_audit.json` records the observed
thinking-token check; `runtime_progress.json` records elapsed time and throughput.

To regenerate only the audit and report from cached responses:

```powershell
python -m cross_problem_memory.consequential_errors_v1.extended_generation_v1.audit_settings
python -m cross_problem_memory.consequential_errors_v1.extended_generation_v1.build_audit
python -m cross_problem_memory.consequential_errors_v1.extended_generation_v1.analyze
```
