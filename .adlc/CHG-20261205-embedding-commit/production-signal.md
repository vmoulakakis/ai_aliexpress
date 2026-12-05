# CHG-20261205-embedding-commit — production signal

Status: ΕΠΙΒΕΒΑΙΩΜΕΝΑ ΛΥΘΗΚΕ for the embedding read/commit timeout; downstream feed is a separate ongoing stage.

On2026-12-05, verified no active or queued neural run before deploying the already merged/tested PR17 source (main3cd2e2903d4c368531438c3f6980cc48af94cd42, CI47512377294). Gateway vmdb-feed-neural-gateway-v1 version10 ACTIVE exactly matches this source. Existing GitHub OIDC, model/vector/content-SHA validation, storage guard and25s write deadline remain unchanged. Current source is materialized once per commit; LOCAL enable_nestloop=off/jit=off apply only to embedding batch/commit.

Requested rerun only for failed embedding job145675553785 of run47519771829, after attempt1 completed. GitHub started attempt2 and its dependent stages; no parallel feed or cancellation was performed. Embedding job145719692443 is completed/success. Canonical worker31aeae1a-074c-44e3-9fec-6dfb3c2bbab9, github_run_id47519771829:2, completed with reason no_pending_current_documents and processed42. Started2026-12-05T15:12:36.581147Z, finished2026-12-05T15:13:29.682464Z.

Real persisted data verified: neural_documents_v1 increased3737→3779 (+42); latest embedded_at2026-12-05T15:13:00.600009Z. This is a real successful vector write, not just green CI. It does NOT certify product/merchant eligibility. Do not retry this successful embedding incident or cancel/restart the downstream feed. Inspect that separate feed's actual terminal state later.

Previous failures: attempt3 of47451775831 and attempt1 of47519771829 used gatewayv9 and timed out in embed_commit (SQLSTATE57014), processed0. Old failure emails are superseded by this verified attempt2. Rollback source302619649b279d3f7c2e1c6efcd5f16db6c49ca4 (v9) is available if a genuine regression is observed.
