-- Read-only studio evidence audit; latest bounded commercial candidates per source.
-- Source listing dates and complete landed cost are NOT inferred from first_seen_at or valid_from.
with
ali_base as materialized (
 select o.id, o.product_candidate_id, o.seller_source_id,o.price_eur,o.shipping_eur,o.warehouse_country,o.observed_at
 from public.ai_product_offers o
 join public.ai_product_candidates c on c.id=o.product_candidate_id
 where c.source_key='aliexpress' and o.price_eur>=50 and o.expected_commission_eur>=15
 order by o.observed_at desc nulls last,o.id limit 250
),
lw_base as materialized (
 select o.id,o.merchant_profile_id,o.in_stock,o.valid_to,o.linkwise_route
 from public.commerce_feed_eligible_offers o
 where o.source_key='linkwise' and o.price_eur>=50 and o.expected_commission_eur>=15 and o.is_active
 order by o.last_seen_at desc nulls last,o.id limit 250
),
ali as (
 select 'AliExpress'::text as network,count(*) as sampled_offers,count(distinct b.seller_source_id) as distinct_sellers,
 count(*) filter(where g.decision->>'approved'='true') as trust_pass,
 count(*) filter(where b.warehouse_country is not null and b.shipping_eur is not null) as basic_logistics_present,
 null::bigint as stock_and_validity_present
 from ali_base b left join public.ai_seller_shield_offers_v2 g on g.offer_id=b.id
),
lw as (
 select 'Linkwise'::text as network,count(*) as sampled_offers,count(distinct b.merchant_profile_id) as distinct_sellers,
 count(*) filter(where g.decision->>'approved'='true') as trust_pass,
 null::bigint as basic_logistics_present,
 count(*) filter(where b.in_stock is true and b.valid_to>now()) as stock_and_validity_present
 from lw_base b left join public.ai_linkwise_merchant_offer_gate_v1 g on g.offer_id=b.id
)
select *, 'UNVERIFIED_LISTING_DATE_AND_LANDED_COST_MAPPING' as next_gate from ali
union all
select *, 'UNVERIFIED_LISTING_DATE_AND_LANDED_COST_MAPPING' as next_gate from lw;
