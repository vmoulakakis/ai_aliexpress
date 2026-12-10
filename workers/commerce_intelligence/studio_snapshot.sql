-- Internal operator only; read-only snapshot, no public API or grants.
-- Run on VMDB with existing authorized read-only access. No secrets in output.
with
ali_states as (select seller_state,count(*) as sellers from affiliate_os_private.ali_seller_first_registry_v1 group by 1),
lw_states as (select research_state,count(*) as merchants from affiliate_os_private.linkwise_merchant_research_priority_v1 group by 1),
job_states as (select state,count(*) as jobs from vmdb_workspace.supplier_review_jobs_v1 group by 1),
matches as (select network,count(*) as matched,max(created_at) as latest from vmdb_workspace.demand_match_shortlist_v2 where run_id=(select run_id from vmdb_workspace.demand_match_shortlist_v2 order by created_at desc limit 1) group by 1),
ali_queue as (select shop_id,store_name,listings,recent_premium,unverified_feedback_signal,seller_state,research_priority from affiliate_os_private.ali_seller_first_queue_v1 order by research_priority desc nulls last,shop_id limit 25),
lw_queue as (select program_id,merchant_name,merchant_domain,feed_listings,preliminary_price80,program_approved,tracking_verified,research_state from affiliate_os_private.linkwise_merchant_research_priority_v1 order by preliminary_price80 desc nulls last,program_id limit 25),
neural as (select count(*) documents,max(embedded_at) last_embedded,count(distinct model) models from vmdb_workspace.neural_documents_v1),
demand as (select count(*) current_evidence,count(distinct niche_key) niches from affiliate_os_private.radar_evidence_v1 where recheck_after>now() and collected_at<=now()),
forecasts as (select count(*) forecasts,max(forecasted_at) last_forecast from public.ai_demand_forecasts where market_code='GR')
select jsonb_build_object(
 'generated_at',now(),'classification','internal_read_only_snapshot',
 'ali_states',coalesce((select jsonb_agg(to_jsonb(a) order by seller_state) from ali_states a),'[]'::jsonb),
 'lw_states',coalesce((select jsonb_agg(to_jsonb(a) order by research_state) from lw_states a),'[]'::jsonb),
 'job_states',coalesce((select jsonb_agg(to_jsonb(a) order by state) from job_states a),'[]'::jsonb),
 'matches',coalesce((select jsonb_agg(to_jsonb(a) order by network) from matches a),'[]'::jsonb),
 'ali_queue',coalesce((select jsonb_agg(to_jsonb(a) order by research_priority desc nulls last,shop_id) from ali_queue a),'[]'::jsonb),
 'lw_queue',coalesce((select jsonb_agg(to_jsonb(a) order by preliminary_price80 desc nulls last,program_id) from lw_queue a),'[]'::jsonb),
 'neural',(select to_jsonb(a) from neural a),'demand',(select to_jsonb(a) from demand a),'forecasts',(select to_jsonb(a) from forecasts a),
 'publication',jsonb_build_object('status','UNVERIFIED','reason','No live unified evidence adapter or policy publication run; research matches are not verified offers.')
) as studio_snapshot;
