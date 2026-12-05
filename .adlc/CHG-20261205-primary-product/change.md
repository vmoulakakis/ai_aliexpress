# CHG-20261205-primary-product

## Intent / baseline

The Linkwise feed run47519771829attempt2 is partial/runtime_budget:64951scanned,0accepted. Do not equate clean workflow termination with eligible offers. Separate merchant-page checks contain18needs_review:9with0Productnodes and9with5–7Productnodes. Existing parser rejects every multi-Product page, including pages that can encode size variants or recommendations. Direct first-party page inspection confirms a distinct product page with variants and a recommendation section; cached website text does not prove current price or stock.

## Spec / guardrails

Extract the pure parser so it can be tested without loading model weights. On a multi-Product page, select a node ONLY when exactly one Product matches BOTH an exact source SKU/identifier of at least4characters AND an explicit same-merchant product-page URL/path. Never strip variant suffixes, select the first node, infer currency/stock, or let a conflicting Product URL borrow an offer's URL. Ambiguous nodes, missing page binding, multiple offers and missing evidence remain unverified. Keep all existing server exact-ID/E5>=0.80/stock/orderability/EUR>=80/expiry checks and merchant/robots/SSRF/redirect guards. No auth, grants, expiry gate, price or commission change. No automatic product/post approval.

## Plan / tests / review

Twelve deterministic tests cover legitimate variant selection and misleading recommendations, duplicate identity, SKU prefixes, missing context, conflicting URL, redirected pages, missing price/currency/stock/purchase controls and multi-offer ambiguity. Add a branch-only bounded live read-only canary using the existing approved merchant allowlist/robots checks, without model inference, DB writes, affiliate clicks, checkout or secrets. CLI probe mode bypasses only inference/DB calls; it does not bypass access restrictions. A blocked or unresolved probe stays explicitly blocked/unverified rather than inventing eligibility.

Review before merge: verify minimal selection rule and unchanged downstream commercial gates; inspect CI and actual canary output. Only a source-matched fresh run can prove production validations. Existing pipeline push triggers may start its normal bounded evaluation on merge; do not create a parallel run or retry successful embeddings independently.

## Rollback / production signal

Restore previous worker parser and import from maindd604733fba7923e7561e17cc680d95a78104931; no schema/data rollback. Status: TESTED LOCAL12tests; CI and live read-only canary pending. Eligible products/merchants remain0until real canonical evidence proves otherwise.
