# CHG-20261205-embedding-commit — spec

The neural source expands a union of evidence and a deeply joined catalog view. The commit joins an incoming JSON batch directly to that expanded source. Materialize the exact current source projection once per transaction, then join incoming workspace/document/content SHA against it. Preserve vector384 validation, near-unit norm, source freshness and conflict key. No schema, model, credentials or grants change.

Use enable_nestloop=off and jit=off only for embed_batch/embed_commit. Disabling nested loops can introduce artificial planner costs above30billion; disable JIT locally so that penalty does not trigger avoidable compilation. Keep read deadline60s and ALL write deadlines25s. Bound incoming vectors64, worker budget and storage guard unchanged.

Read-only production SQL verification: unchanged batch query with JIT disabled returned34 pending rows in10.117s; exact proposed materialized commit join projection for those34 keys returned34 rows in11.938s. These prove source/plan behavior, not a successful write. Real accepted>0 plus updated embedded_at is required after deployment.
