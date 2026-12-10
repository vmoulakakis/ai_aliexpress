# Linkwise private feed import — tech (GR)

## Operator setup
1. In Linkwise edit the tech feed. Select **My programs**, JSON (preferred) or CSV (UTF-8).
2. Include product_id, lw_product_id, product_name, model_name, brand_name, category, description, sku, part_number, barcode, gtin, variations, site_url, tracking_url, program_id, program_name, in_stock, availability, currency, price, full_price, discount, shipping, valid_from, valid_to, image_url, extra_images, and custom fields where supplied.
3. Save the feed. Keep the generated private HTTPS URL out of source, chat, logs, Actions inputs and browser storage.
4. In the VMDB Supabase Vault create/update only the named secret vmdb_linkwise_tech_feed_url_v1 with the generated URL. Do not overwrite socialmarket_linkwise_cd104_full_feed_url_v1.
5. After the reviewed gateway is deployed, manually run VMDB Feed and Multilingual Neural Intelligence on main and select feed_slot=tech. The first run is capped at 2,000 source records. Existing scheduled full imports remain unchanged.

## Guardrails
- Fixed HTTPS origin affiliate.linkwi.se and /feeds/.../feed.json or /feed.csv; redirects prohibited.
- Existing GitHub OIDC authorization boundary is retained. The gateway retrieves the URL from Vault only after authorization.
- CSV preserves textual identifiers and skips blank cells; JSON streamed without loading the complete feed in memory.
- Use the existing configured_feed source key; full feed rows and full feed refresh state are not updated by the tech run.
- Source records are not certified products. Stock, current offer validity and publisher tracking route must pass the existing ingestion gate. Program IDs supplied in the feed must agree with the tracking route. Missing or conflicting evidence stays outside the eligible catalog.
- Warehouse, original product release/listing date, exact SKU/GTIN match, current Greek delivery cost, merchant trust, verified affiliate approval and commission, and actual market demand must be verified before publication. valid_from is not a product launch date.
- No new paid APIs. No schema migration. No public admin write endpoint. No new seller or merchant approval from feed values alone.
- Read-only Studio remains read-only. URL entry is in the authenticated Vault dashboard; import is through the existing GitHub Actions interface. A direct Studio write form requires a separately authenticated operator control and review of the complete Studio source.

## Verification
Review pull request CI, verify deployed gateway revision, then a real tech feed canary. Check source_key, scanned/accepted counts and reasons; record database readback and distinguish partial (canary limit) from completed. Never report verified killer products merely from imported rows.
