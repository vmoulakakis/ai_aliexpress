# CHG-20261205-embedding-commit — plan

1. Review localized SQL and unchanged auth/vector gates.
2. Add gateway to Deno typecheck CI; validate diff and read-only source matching.
3. Merge only passing checked head. Deploy scoped gateway revision with original custom GitHub OIDC.
4. Do not interrupt the active downstream Linkwise feed. After enclosing run completes, request only failed embeddings retry; GitHub may also rerun dependencies. Never create overlapping feed runs.
5. Inspect action-level logs, neural_worker_runs state/processed and actual neural_documents rows; partial/zero results stay open.

Rollback: restore gateway source from main commit302619649b279d3f7c2e1c6efcd5f16db6c49ca4 (v9); no data rollback needed. Supabase write confirmation is required if the connector requests it; do not bypass approval with another route.
