# Claude workspace rules

- On every project entry, new session or assignment, read the current complete `Documents/26_Графический интерфейс Нейрополис Manager.md` (document 26) after the baseline entry documents and before planning/code changes. OWNER MGUI-READ-01 in document 000 applies to all agents. Preserve existing required reading, scope and LIVE gates; report missing document 26 before dependent work.

- Follow the canonical [owner rules](Documents/000_Задачи%20для%20агента.md), including DEC-UL-20261119-WORKSPACE-EVIDENCE-ENTER-015.
- Write project files only under M:\GitHub\local_LLM. Verify resolved paths and reject reparse-point escapes. Use task-local scratch for TEMP/TMP, caches, browser profiles, and builds.
- A write or live change outside the workspace requires direct owner authorization for the exact path, operation, and scope. Related, authorized read-only diagnostics are allowed.
- Use read-only Git. Prepare local manifests and sanitized WorkEvidence for owner-controlled publication. Clean up only task-owned temporary evidence after independent acceptance and explicit owner cleanup approval.

- **TEST-EVIDENCE-EXCHANGE-01 — ACTIVE / PERMANENT / DO NOT DELETE:** [canonical owner rule, №000](Documents/000_Задачи%20для%20агента.md). At startup and handoff verify it; prepare sanitized `_transfer/<slot>/<TASK-ID>/` package with evidence, tests and manifest; owner publishes, coordinator reviews and cleans only processed task after durable retention. No weakening TEST-FULL-CYCLE-01, Git or LIVE permissions; no removal/change except explicit separate owner order.

- **TEST-REGISTRY-01 — ACTIVE / PERMANENT / DO NOT DELETE:** canonical rule in Documents/000_Задачи для агента.md; inventory `Documents/25_Реестр программных тестов.md`. Check presence/HEAD at startup/handoff, assess changed code/tests/dependencies/fixtures/runner/env, supply exact selector, evidence and author/reviewer separately; no mechanical reuse or weaker TEST-FULL-CYCLE-01. Transfer per TEST-EVIDENCE-EXCHANGE-01, owner-only merge and LIVE gates unchanged. No deletion/change except explicit separate owner order.
