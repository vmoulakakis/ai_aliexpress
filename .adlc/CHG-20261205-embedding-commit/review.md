# CHG-20261205-embedding-commit — review

Authorized routine repair under technical-maintenance request. Scoped to two planner settings and one materialized read projection inside existing bounded insert, plus CI coverage. OIDC issuer/audience/repo/ref/workflow/event/run checks, run lock, expected model, vector validation, current content SHA and25s writes preserved. No new inference service or cost.

Evidence comes from current live version9, exact failed attempt3, sanitized Supabase action logs and measured read-only SQL. A full workflow retry was not requested; downstream feed is now running and must be allowed to finish. Deployment and new persisted vectors remain unverified until real canary completes.
