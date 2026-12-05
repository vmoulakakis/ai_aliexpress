# CHG-20261205-embedding-commit

VMDB neural run 47451775831 attempt3, job145648015774 still stored zero vectors after the v9 read fix. Database worker cc1272c2-beda-4431-9e2d-85474616a2bf finished failed/worker_database_timeout; baseline remains3737 documents, latest embedding2026-12-04T23:17:15.593271Z. Supabase function logs prove SQLSTATE57014 on embed_commit at10:54:46,10:55:14,10:55:43UTC. This is a different stage from the earlier embed_batch timeout.

Goal: commit fresh model vectors within the existing25s write deadline while preserving SHA matching, normalization, upsert idempotency, run ownership and OIDC. Never claim product eligibility or pipeline health from stored vectors alone.
