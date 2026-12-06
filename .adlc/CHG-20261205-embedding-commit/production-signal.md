# CHG-20261205-embedding-commit — production signal

Status: ΕΠΙΒΕΒΑΙΩΜΕΝΑ ΛΥΘΗΚΕ for the embedding read/commit timeout; downstream feed is a separate ongoing stage.

On2026-12-05, verified no active or queued neural run before deploying the already merged/tested PR17 source (main3cd2e2903d4c368531438c3f6980cc48af94cd42, CI47512377294). Gateway vmdb-feed-neural-gateway-v1 version10 ACTIVE exactly matches this source. Existing GitHub OIDC, model/vector/content-SHA validation, storage guard and25s write deadline remain unchanged. Current source is materialized once per commit; LOCAL enable_nestloop=off/jit=off apply only to embedding batch/commit.

Requested rerun only for failed embedding job145675553785 of run47519771829, after attempt1 completed. GitHub started attempt2 and its dependent stages; no parallel feed or cancellation was performed. Embedding job145719692443 is completed/success. Canonical worker31aeae1a-074c-44e3-9fec-6dfb3c2bbab9, github_run_id47519771829:2, completed with reason no_pending_current_documents and processed42. Started2026-12-05T15:12:36.581147Z, finished2026-12-05T15:13:29.682464Z.

Real persisted data verified: neural_documents_v1 increased3737→3779 (+42); latest embedded_at2026-12-05T15:13:00.600009Z. This is a real successful vector write, not just green CI. It does NOT certify product/merchant eligibility. Do not retry this successful embedding incident or cancel/restart the downstream feed. Inspect that separate feed's actual terminal state later.

Previous failures: attempt3 of47451775831 and attempt1 of47519771829 used gatewayv9 and timed out in embed_commit (SQLSTATE57014), processed0. Old failure emails are superseded by this verified attempt2. Rollback source302619649b279d3f7c2e1c6efcd5f16db6c49ca4 (v9) is available if a genuine regression is observed.


## Downstream feed terminal evidence — 2026-12-05

GitHub run47519771829 attempt2 finished success, including linkwise-stream job145720198343. The DATA outcome is PARTIAL, not a fully ingested/eligible portfolio. Canonical run e7b5291c-73d6-4259-b4e8-63ce55a31638 started15:13:44.594388Z and finished15:53:55.109477Z: statepartial, termination_reasonruntime_budget, scanned64951, accepted0, eur_eligible0. Diagnostics: gate_rejected64951, validity_rejected64089, stock_rejected26957, route_rejected0, identity_rejected0 (categories overlap). Logs contain no transport/runtime errors; the existing40-minute budget ended this scan.

Read-only source investigation: stored Linkwise rows40250, latest_observed2026-12-04T21:31:35.625Z;38182 have no expiry,1724 have future valid_to, and zero satisfy current stock/validity/route gates together. Merchant validity checks total27:9blocked withHTTP403 and18needs_review withHTTP200. The latter have Product-count0(9checks) or5–7(9checks), so the current exactly-one-Product parser stops before claiming identity/stock/orderability. Multiple nodes may be variants or recommendations; no safe primary/variant identity was proved. Do not loosen these gates or promote HOLD to approved merely to fill the queue.

Commercial supply remains OPEN/PARTIAL. The bounded worker starts a fresh snapshot scan from the beginning; blindly repeating the same prefix is not a verified remedy. Further work needs targeted source/primary-product evidence and bounded validation, without touching the now-successful embeddings stage or fabricating current offers. No merchant/product was approved, no post created, no credentials changed and no new provider/cost introduced in this check. Existing PISIPOUK/Commerce provider blockers unchanged.

## 2026-12-06 — subsequent scheduled feed remains partial

Observed terminal GitHub run47649039401 attempt1, source commit f8754d81258aeeb90e170f64c1865f9707cfbba0; linkwise-stream job146083023858 reports partial/scanned99751/accepted0/explicit_eur0. Independent database readback confirms canonical run `c3839dda-db9f-4953-bf20-51c8d402adf8`, statepartial, termination_reasonruntime_budget, finished2026-12-06T13:12:24.983607Z, scanned99751/accepted0/eur_eligible0. Diagnostics gate_rejected99751, validity_rejected98886, stock_rejected26907 (overlapping), route_rejected0, identity_rejected0. GitHub success is not verified commercial supply. Status remains ΜΕΡΙΚΩΣ; existing exact source/merchant identity blocker remains open. No manual rerun, concurrent feed, deployment, product approval, or change to the already-resolved embedding incident was performed.
