# CHG-20261208-validity-batch

Intent / baseline: thread1a2564d6282f9dcc reports run48085500072, semantic-validity job147550866124 failed on main3aa14ae9115a3195832aa20d767693639d3abc61. Actual gateway v10 exactly matches main source. Function logs show validity_batch SQLSTATE57014 at2026-12-08T14:57:10.425Z,14:58:13.343Z,14:59:17.421Z. Embeddings succeeded and are not part of this incident.

Spec / plan: extend the existing transaction-local enable_nestloop=off/jit=off settings to validity_batch only. Keep the existing60s read cap,25s write cap, source fingerprints, exact identities, thresholds, queue ordering/limits, OIDC/grants, provider and all commercial gates unchanged. No schema/index/migration or provider key transfer. Rollback: redeploy exact main3aa14ae source (gatewayv10).

Validation: EXPLAIN of the original queue read shows expanded nested-loop joins and correlated catalog work. A BEGIN READ ONLY transaction with statement_timeout55s, enable_nestloopoff,jitoff executed the exact gateway SELECT with EXPLAIN ANALYZE TIMINGOFF, returning30rows in44558.955ms (planning45.607ms), followed byROLLBACK. This is query execution evidence, not product verification or a successful production worker. No increased deadline or DB data mutation. CI48102733686 Python compilation and Deno typecheck SUCCESS; post-merge CI48102883353 SUCCESS.

Review / authorization: routine reversible planner-scoped repair authorized by user. No new provider/cost/privilege; no authentication weakening. Production canary must observe validity outcomes/DB checks at the deployed version. Avoid rerunning the whole neural DAG or its successful embedding stage merely to test this fix.

Other outcomes: latest feed DBa51b5cd5-92e9-4d1d-ae35-932854aede6c isPARTIAL,100051scanned,0accepted,0eur_eligible, finished2026-12-08T15:36:56.639429Z. Deep shortlist48096156397/job147582709623 has known no_ai_provider_configured. Green marketplace48096155761/job147582709508 contains401 selection errors; not verified research success. No product approved or post created.

Production signal: VERIFIED FIX for the observed validity_batch timeout on the first subsequent scheduled production execution.44.6s leaves limited headroom; continued monitoring is required. Performance can vary with source growth; this change does not establish authoritative variant binding (PR18 remains separate).

## Production verification — 2026-12-09 19:53 Athens

PR19 merged as506f01c847da5230e6ad1830298b0a830a8d5186 and deployed on2026-12-08 as vmdb-feed-neural-gateway-v1 v11 ACTIVE, exact source match verified at deployment. The next scheduled VMDB run48358670512 uses this commit. semantic-validity job148504803241 completed SUCCESS and actual logs report processed9: needs_review6,blocked3. Independent DB readback confirms all9 checks persisted between2026-12-09T17:21:49.277683Z and17:22:27.686305Z. identity_verified0,stock_verified0. This verifies recovery from the previously observed batch timeout; it does not certify products or fix PR18 variant binding.

Final incident status: ΕΠΙΒΕΒΑΙΩΜΕΝΑ ΛΥΘΗΚΕ for the observed validity_batch timeout, based on a real successful worker plus persisted outcomes. Commercial supply remains unresolved. Downstream linkwise-stream job148506194671 is still in_progress at verification; do not cancel, duplicate, deploy code changes, or infer its terminal outcome. No manual rerun, new approval, product certification or post was created.
