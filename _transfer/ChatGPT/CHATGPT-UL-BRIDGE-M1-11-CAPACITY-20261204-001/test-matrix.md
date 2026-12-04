# Mandatory test design — NOT RUN

All 16 scenarios require failing negative controls (where applicable) and verified GREEN; use isolated fixtures; no real generation. Test IDs are proposed, not registered. No test code or exit codes yet. Reuse existing tests; define precise selectors after approved scope.

| ID | Stimulus | Oracle | Execution |
|---|---|---|---|
| CAP-01 | Idle 0/0/1, admission free, scope clear as agreed | Eligible unreserved only if identity/freshness/ACL all valid | NOT RUN |
| CAP-02 | Partial 1/0/2 | partial; deny M1-11, no POST even with residual engine capacity | NOT RUN |
| CAP-03 | Full 2/0/2 | busy/deny | NOT RUN |
| CAP-04 | Queue 0/1/2 | busy/deny | NOT RUN |
| CAP-05 | Unknown or zero capacity | unknown; no zero substitution | NOT RUN |
| CAP-06 | Missing, bool, negative, fractional counters | unknown; reject invalid values, not READY | NOT RUN |
| CAP-07 | Unresolved/UNKNOWN exact instance or ambiguous previous same slot | deny/unknown; no global claim; unrelated slot not blocked | NOT RUN |
| CAP-08 | Stale timestamp/cache or age exceeds agreed TTL | unknown; no stale approval | NOT RUN |
| CAP-09 | Instance changes during query | 409/unknown; no mismatched counters | NOT RUN |
| CAP-10 | Selected Manager loses connection | 503/unknown; bounded wait; no dispatch | NOT RUN |
| CAP-11 | Neighbor unavailable; selected Manager valid | Selected independent check succeeds within budget | NOT RUN |
| CAP-12 | Grant revoked/insufficient rights before or during | 403; no disclosure or positive response | NOT RUN |
| CAP-13 | Bridge launch/trust identity changes in flight | 409/unknown; late response discarded | NOT RUN |
| CAP-14 | Concurrent occupation after positive preflight | Producer atomic gate rejects 409/BUSY; no automatic retry | NOT RUN |
| CAP-15 | Old catalog/client/Studio; endpoint unsupported | v1 exact schema unchanged; new Studio fails closed | NOT RUN |
| CAP-16 | Read-only capacity query, positive/negative cases | Zero generation POST, no reservation, no journal mutation or model lifecycle change | NOT RUN |

Cross-cutting: verify counts/identity from one snapshot; exact authorization, journal/claims, no unexpected external network calls, bounded single-flight, no stale publication. Preserve old catalog/discovery/Manager/Client regressions; independent reviewer separate.
