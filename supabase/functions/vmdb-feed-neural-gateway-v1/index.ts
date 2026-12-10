import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import postgres from "npm:postgres@3.4.5";
import {createRemoteJWKSet,jwtVerify} from "npm:jose@6.1.0";
const ISSUER="https://token.actions.githubusercontent.com",AUD="vmdb-feed-neural-v1",REPO="vmoulakakis/ai_aliexpress",REF=REPO+"/.github/workflows/vmdb-feed-neural.yml@refs/heads/main";
const MODEL="intfloat/multilingual-e5-small@d829207ab28e6a5fb3aafb5d4c44111b8146db32";
const JWKS=createRemoteJWKSet(new URL(ISSUER+"/.well-known/jwks"));
const reply=(v:unknown,status=200)=>Response.json(v,{status,headers:{"cache-control":"private,no-store","x-content-type-options":"nosniff"}});
async function auth(req:Request){try{const a=req.headers.get("authorization")||"";if(!a.startsWith("Bearer "))return null;const {payload:p}=await jwtVerify(a.slice(7),JWKS,{issuer:ISSUER,audience:AUD});if(String(p.repository_id)!=="1377347382"||p.repository!==REPO||p.ref!=="refs/heads/main"||p.workflow_ref!==REF||!["push","schedule","workflow_dispatch"].includes(String(p.event_name))||!/^\d+$/.test(String(p.run_id))||!/^\d+$/.test(String(p.run_attempt)))return null;return String(p.run_id)+":"+String(p.run_attempt)}catch{return null}}
const uuid=(x:unknown)=>typeof x==="string"&&/^[a-f0-9-]{36}$/.test(x);
const s=(x:any,n=1000)=>typeof x==="string"||typeof x==="number"||typeof x==="boolean"?String(x).trim().slice(0,n):"";
const price=(x:any)=>{const a=s(x,40);return /^\d+(?:[.,]\d+)?$/.test(a)&&Number(a.replace(",","."))<1e10?Number(a.replace(",",".")):null};
const stock=(x:any)=>["y","yes","true","1","available","in stock","instock","in_stock"].includes(s(x).toLowerCase())?true:["n","no","false","0","out of stock","outofstock","out_of_stock","unavailable"].includes(s(x).toLowerCase())?false:null;
const date=(x:any)=>{let a=Date.parse(s(x));return s(x)&&Number.isFinite(a)?new Date(a).toISOString():null};
Deno.serve(async req=>{
 if(req.method!=="POST")return reply({error:"method_not_allowed"},405);const runKey=await auth(req);if(!runKey)return reply({error:"unauthorized"},401);
 let b:any;try{const raw=await req.text();if(new TextEncoder().encode(raw).length>2100000)return reply({error:"body_limit"},413);b=JSON.parse(raw);if(!b||typeof b!=="object")throw Error()}catch{return reply({error:"invalid_request"},400)}
 const db=Deno.env.get("SUPABASE_DB_URL");if(!db)return reply({error:"db_missing"},503);const sql=postgres(db,{max:1,prepare:false,connect_timeout:6,ssl:"require"});
 try{const result=await sql.begin(async tx=>{
 // These two read-only views currently take 32-47s on the production dataset.
 // Keep their deadline below the worker's 75s HTTP timeout; retain the tighter
 // transaction deadline for every write, auth boundary and other action.
 if(b.action==="embed_batch"||b.action==="validity_batch"){
 await tx`set local statement_timeout='60s'`;
 }else{
 await tx`set local statement_timeout='25s'`;
 }
 // Expanded catalog joins can otherwise repeat work under nested loops.
 // Read-only validity_batch probe: 30 rows in 44.56s under its 60s cap.
 // Keep planner settings local; no deadlines, gates or write scope change.
 if(b.action==="embed_batch"||b.action==="embed_commit"||b.action==="validity_batch"){
 await tx`set local enable_nestloop='off'`;
 await tx`set local jit='off'`;
 }
 if(b.action==="feed_start"){
 await tx`select pg_advisory_xact_lock(846120291)`;
 const slot=b.feed_slot??"full";if(!["full","tech"].includes(slot))return {error:"invalid_feed_slot"};
 const source=slot==="tech"?"configured_feed":"programs_all";
 const secretName=slot==="tech"?"vmdb_linkwise_tech_feed_url_v1":"socialmarket_linkwise_cd104_full_feed_url_v1";
 const [existing]=await tx`select id from affiliate_os_private.linkwise_live_runs_v2 where source_key=${source} and http_meta->>'github_run_id'=${runKey} and state='running' limit 1`;
 const [capacity]=await tx`select pg_database_size(current_database())::bigint bytes`;if(Number(capacity.bytes)>450*1024*1024)return {error:"storage_guard"};
 const [sec]=await tx`select decrypted_secret from vault.decrypted_secrets where name=${secretName}`;if(!sec?.decrypted_secret)return {error:"feed_missing"};
 let u:URL;try{u=new URL(sec.decrypted_secret)}catch{return {error:"invalid_feed"}}
 if(u.protocol!=="https:"||u.hostname!=="affiliate.linkwi.se"||u.port||!u.pathname.startsWith("/feeds/")||!/\/feed\.(json|csv)$/.test(u.pathname)||u.username||u.password||u.hash)return {error:"invalid_feed"};
 let id=existing?.id;if(!id){const [r]=await tx`insert into affiliate_os_private.linkwise_live_runs_v2(source_key,http_meta) values(${source},jsonb_build_object('github_run_id',${runKey}::text,'worker','github_stream_v2','feed_slot',${slot}::text)) returning id`;id=r.id}
 return {run_id:id,feed_url:sec.decrypted_secret};
 }
 if(b.action==="feed_batch"||b.action==="feed_finish"){
 if(!uuid(b.run_id))return {error:"invalid_run"};
 const [r]=await tx`select id,source_key,scanned,accepted,eur_eligible,diagnostics from affiliate_os_private.linkwise_live_runs_v2 where id=${b.run_id} and state='running' and http_meta->>'github_run_id'=${runKey} for update`;if(!r)return {error:"run_not_found"};
 if(b.action==="feed_finish"){
 const state=b.state==="completed"?"completed":b.state==="partial"?"partial":"failed";const reason=s(b.reason,100).replace(/[^a-z0-9_]/gi,"_")||"worker_exit";
 await tx`update affiliate_os_private.linkwise_live_runs_v2 set state=${state},termination_reason=${reason},finished_at=now(),heartbeat_at=now() where id=${r.id}`;
 if(r.source_key==="programs_all")await tx`update affiliate_os_private.refresh_state set cycle_id=${r.id},status=${state},cursor_offset=${r.scanned},scanned=${r.scanned},accepted=${r.accepted},snapshot_tag=null,lease_token=null,lease_until=null,last_error=case when ${state}='failed' then ${reason} else null end,updated_at=now(),completed_at=case when ${state}='completed' then now() else null end where id=1 and status<>'running'`;
 return {status:state,scanned:r.scanned,accepted:r.accepted,explicit_eur:r.eur_eligible};
 }
 const offset=Number(b.scanned);if(!Number.isSafeInteger(offset)||offset<0||!Array.isArray(b.rows)||b.rows.length<1||b.rows.length>250)return {error:"invalid_batch"};
 if(offset===Number(r.scanned))return {status:"duplicate",accepted:r.accepted};
 if(offset!==Number(r.scanned)+b.rows.length)return {error:"offset_mismatch"};
 const [cap]=await tx`select pg_database_size(current_database())::bigint bytes`;if(Number(cap.bytes)>450*1024*1024)return {error:"storage_guard"};
 const rows=new Map<string,any>(), rejected=new Map<string,any>();let missing=0,eur=0,gateRejected=0,stockRejected=0,expiryRejected=0,routeRejected=0;
 for(const x of b.rows){if(!x||typeof x!=="object"||Array.isArray(x)){missing++;continue}
 const id=s(x.product_id,200),title=s(x.product_name||x.model_name,1000),link=s(x.tracking_url,8192);
 const suppliedProgram=s(x.program_id,30);let program=suppliedProgram,domain=null,route="route_review";
 try{const u=new URL(link);const m=/^\/z\/([1-9][0-9]*)-0\/(CD[0-9]+)\/$/.exec(u.pathname);if(u.protocol==="https:"&&u.hostname==="go.linkwi.se"&&m){program=m[1];const dst=new URL(u.searchParams.get("lnkurl")||"");if(["https:","http:"].includes(dst.protocol)&&!dst.username&&!dst.password){domain=dst.hostname;route=m[2]==="CD104"?"expected_cd104_route":"other_publisher_route"}}}catch{}
 if(!id||!title||!/^\d+$/.test(program)||(suppliedProgram&&suppliedProgram!==program)){missing++;continue}
 const available=stock(x.in_stock??x.availability),until=date(x.valid_to),from=date(x.valid_from);
 const routeOK=route==="expected_cd104_route"&&!!domain&&!!link;
 const stockOK=available===true,expiryOK=!!until&&Date.parse(until)>Date.now()&&(!x.valid_from||(!!from&&Date.parse(from)<=Date.now()));
 if(!routeOK||!stockOK||!expiryOK){gateRejected++;if(!routeOK)routeRejected++;if(!stockOK)stockRejected++;if(!expiryOK)expiryRejected++;rejected.set(program+"|"+id,{program_id:program,source_product_id:id,reported_stock:available,valid_to:until,route_state:route,tracking_url:link,merchant_domain:domain});rows.delete(program+"|"+id);continue}
 rejected.delete(program+"|"+id);
 const cur=s(x.currency,10).toUpperCase()||null,pr=price(x.price);if(cur==="EUR"&&pr!==null)eur++;
 rows.set(program+"|"+id,{source_key:r.source_key,program_id:program,source_product_id:id,title,category:s(x.category,500)||null,reported_price:pr,reported_currency:cur,reported_stock:stock(x.in_stock??x.availability),merchant_domain:domain,tracking_url:link,route_state:route,valid_to:date(x.valid_to),raw_payload:tx.json(x),run_id:r.id,observed_at:new Date().toISOString()});
 }
 const rr=[...rows.values()], invalid=[...rejected.values()];
 if(invalid.length)await tx`with bad as(select * from jsonb_to_recordset(${tx.json(invalid)}::jsonb) b(program_id text,source_product_id text,reported_stock boolean,valid_to timestamptz,route_state text,tracking_url text,merchant_domain text)) update affiliate_os_private.linkwise_live_raw_v2 t set reported_stock=b.reported_stock,valid_to=b.valid_to,route_state='gate_rejected',tracking_url=b.tracking_url,merchant_domain=b.merchant_domain from bad b where t.source_key=${r.source_key} and t.program_id=b.program_id and t.source_product_id=b.source_product_id and t.reported_stock is true and t.valid_to>now() and t.route_state='expected_cd104_route'`;
 if(rr.length)await tx`insert into affiliate_os_private.linkwise_live_raw_v2 ${tx(rr)} on conflict(source_key,program_id,source_product_id) do update set title=excluded.title,category=excluded.category,reported_price=excluded.reported_price,reported_currency=excluded.reported_currency,reported_stock=excluded.reported_stock,merchant_domain=excluded.merchant_domain,tracking_url=excluded.tracking_url,route_state=excluded.route_state,valid_to=excluded.valid_to,raw_payload=excluded.raw_payload,run_id=excluded.run_id,observed_at=excluded.observed_at`;
 const diag={...(r.diagnostics||{}),identity_rejected:Number(r.diagnostics?.identity_rejected||0)+missing,gate_rejected:Number(r.diagnostics?.gate_rejected||0)+gateRejected,stock_rejected:Number(r.diagnostics?.stock_rejected||0)+stockRejected,validity_rejected:Number(r.diagnostics?.validity_rejected||0)+expiryRejected,route_rejected:Number(r.diagnostics?.route_rejected||0)+routeRejected,duplicate_in_batch:Number(r.diagnostics?.duplicate_in_batch||0)+Math.max(0,b.rows.length-missing-gateRejected-rr.length)};
 await tx`update affiliate_os_private.linkwise_live_runs_v2 set scanned=${offset},accepted=accepted+${rr.length},eur_eligible=eur_eligible+${eur},diagnostics=${tx.json(diag)},heartbeat_at=now() where id=${r.id}`;
 return {status:"accepted",scanned:offset,accepted:Number(r.accepted)+rr.length};
 }
 if(b.action==="validity_batch"){
 const rows=await tx`select product_key,program_id,source_product_id,title,category,sku,brand,reported_price,merchant_domain,tracking_url,source_fingerprint,demand_title_match,merchant_queue_rank from affiliate_os_private.linkwise_validity_review_queue_v1 order by merchant_queue_rank,program_id limit 90`;
 const domains=new Set(["www.z-mall.gr","z-mall.gr","www.paraxenies.gr","paraxenies.gr","parabita.com","www.parabita.com"]);
 const out=[];
 for(const x of rows){try{const u=new URL(x.tracking_url);const d=new URL(u.searchParams.get("lnkurl")||"");if(u.hostname!=="go.linkwi.se"||d.protocol!=="https:"||!domains.has(d.hostname)||d.hostname.replace(/^www\./,"")!==x.merchant_domain.replace(/^www\./,"")||d.username||d.password||d.port)continue;d.hash="";for(const k of [...d.searchParams.keys()])if(/^(utm_|gclid$|fbclid$|aff_|affiliate)/i.test(k))d.searchParams.delete(k);const {tracking_url,...rest}=x;out.push({...rest,direct_url:d.toString()})}catch{}}
 const demand=await tx`select e.id,e.niche_key,n.title,e.finding,e.signal_kind,e.market_scope from affiliate_os_private.radar_evidence_v1 e join affiliate_os_private.niche_hypotheses_v1 n using(niche_key) where e.recheck_after>now() and e.signal_kind in ('purchase_intent','pain') order by (e.market_scope='GR') desc,e.id limit 30`;
 return {rows:out,demand};
 }
 if(b.action==="validity_commit"){
 const key=s(b.product_key,250),fingerprint=s(b.source_fingerprint,32);
 const [x]=await tx`select * from affiliate_os_private.linkwise_validity_candidates_v1 where product_key=${key} and source_fingerprint=${fingerprint}`;
 if(!x)return {error:"candidate_changed"};
 const raw=b.evidence;if(!raw||typeof raw!=="object"||JSON.stringify(raw).length>12000)return {error:"invalid_evidence"};
 const direct=new URL(new URL(x.tracking_url).searchParams.get("lnkurl")||"");
 const u=new URL(s(raw.final_url||direct.toString(),8192));
 const domains=new Set(["www.z-mall.gr","z-mall.gr","www.paraxenies.gr","paraxenies.gr","parabita.com","www.parabita.com"]);
 if(u.protocol!=="https:"||!domains.has(u.hostname)||u.hostname.replace(/^www\./,"")!==direct.hostname.replace(/^www\./,"")||u.username||u.password||u.port)return {error:"invalid_destination"};
 u.hash="";for(const k of [...u.searchParams.keys()])if(/^(utm_|gclid$|fbclid$|aff_|affiliate)/i.test(k))u.searchParams.delete(k);
 const similarity=typeof raw.semantic_similarity==="number"&&Number.isFinite(raw.semantic_similarity)&&Math.abs(raw.semantic_similarity)<=1?raw.semantic_similarity:null;
 const ids=Array.isArray(raw.page_identifiers)?raw.page_identifiers.filter((v:any)=>typeof v==="string").slice(0,20):[];
 const expected=[x.sku,x.source_product_id].filter((v:any)=>typeof v==="string"&&v.trim().length>=4).map((v:string)=>v.trim().toLowerCase());
 const exact=ids.some((v:string)=>expected.includes(v.trim().toLowerCase()));
 const identity=exact&&similarity!==null&&similarity>=.80&&raw.product_offer_unambiguous===true;
 const availability=s(raw.availability,100).split("/").pop()?.toLowerCase()||"";
 const stocked=availability==="instock"&&raw.product_offer_unambiguous===true;
 const orderable=raw.order_control_present===true;
 const observedPrice=s(raw.currency,10).toUpperCase()==="EUR"?price(raw.price):null;
 const pageExpiry=raw.price_valid_until?date(raw.price_valid_until):null;
 const validityType=raw.price_valid_until?(pageExpiry?"dated_offer":"unknown"):raw.product_offer_unambiguous===true?"catalog_no_expiry":"unknown";
 const httpOK=raw.http_status===200&&raw.access_state==="ok";
 const outcome=raw.access_state==="blocked"?"blocked":raw.access_state==="error"?"error":httpOK&&["outofstock","soldout","discontinued"].includes(availability)?"unavailable":httpOK&&identity&&stocked&&orderable&&observedPrice!==null&&observedPrice>=80&&(validityType==="catalog_no_expiry"||(pageExpiry&&Date.parse(pageExpiry)>Date.now()))?"verified":"needs_review";
 const evidence={...raw,github_run_id:runKey,method:"direct_public_product_page_jsonld_e5_v1",exact_identifier_match:exact,checkout_executed:false,affiliate_click_executed:false};
 const result=await tx`insert into affiliate_os_private.linkwise_validity_checks_v1(product_key,source_program_id,source_product_id,source_fingerprint,source_url,outcome,identity_verified,semantic_similarity,stock_verified,online_order_available,observed_price_eur,page_valid_to,validity_type,evidence,verified_until) values(${x.product_key},${x.program_id},${x.source_product_id},${fingerprint},${u.toString()},${outcome},${identity},${similarity},${stocked},${orderable},${observedPrice&&observedPrice>0?observedPrice:null},${pageExpiry},${validityType},${tx.json(evidence)},now()+interval '24 hours') on conflict do nothing returning id`;
 return {status:outcome,stored:result.length,exact_identifier_match:exact};
 }
 if(b.action==="seller_review_batch"){
 const rows=await tx`select j.id,j.shop_id,j.priority from vmdb_workspace.supplier_review_jobs_v1 j join affiliate_os_private.ali_seller_first_registry_v1 s on s.shop_id=j.shop_id where j.next_check_at<=now() and s.seller_state='HOLD_RESEARCH' and j.last_worker_run_id is distinct from ${runKey} order by j.priority desc,j.id limit 10`;
 return {rows:rows.map(x=>({...x,source_url:"https://www.aliexpress.com/store/"+x.shop_id}))};
 }
 if(b.action==="seller_review_commit"){
 const shop=s(b.shop_id,100),id=Number(b.id),raw=b.evidence;
 if(!/^\d+$/.test(shop)||!Number.isSafeInteger(id)||!raw||typeof raw!=="object"||JSON.stringify(raw).length>12000)return {error:"invalid_review"};
 const source="https://www.aliexpress.com/store/"+shop;
 if(raw.source_url!==source)return {error:"invalid_source"};
 const state=raw.state==="access_unavailable"?"access_unavailable":raw.state==="needs_evidence"?"needs_evidence":"failed";
 const http=Number.isInteger(raw.http_status)&&raw.http_status>=100&&raw.http_status<=599?raw.http_status:null;
 const note=s(raw.diagnostic,400);
 const rows=await tx`update vmdb_workspace.supplier_review_jobs_v1 set state=${state},attempts=attempts+1,last_checked_at=now(),next_check_at=now()+interval '7 days',diagnostic=${note},last_worker_run_id=${runKey},source_url=${source},http_status=${http},last_evidence=${tx.json(raw)} where id=${id} and shop_id=${shop} and last_worker_run_id is distinct from ${runKey} returning id`;
 return {status:state,stored:rows.length};
 }
 if(b.action==="portfolio_start"){
 const [r]=await tx`insert into vmdb_workspace.demand_match_runs_v2(github_run_id,model) values(${runKey},${MODEL}) on conflict(github_run_id) do update set github_run_id=excluded.github_run_id returning id,state,scanned,selected`;
 if(r.state!=="running")return {status:r.state,run_id:r.id,scanned:r.scanned,selected:r.selected};
 const demand=await tx`select e.id,e.niche_key,n.title,n.decision_gap,e.finding,e.signal_kind,e.market_scope from affiliate_os_private.radar_evidence_v1 e join affiliate_os_private.niche_hypotheses_v1 n using(niche_key) where n.enabled and e.recheck_after>now() and e.collected_at<=now() and e.signal_kind in ('purchase_intent','pain') order by (e.market_scope='GR') desc,(e.signal_kind='purchase_intent') desc,e.id limit 100`;
 return {run_id:r.id,status:r.state,model:MODEL,demand};
 }
 if(b.action==="portfolio_page"||b.action==="portfolio_finish"){
 if(!uuid(b.run_id))return {error:"invalid_run"};
 const [r]=await tx`select id,state,scanned,selected from vmdb_workspace.demand_match_runs_v2 where id=${b.run_id} and github_run_id=${runKey} for update`;
 if(!r)return {error:"run_not_found"};
 if(r.state!=="running")return b.action==="portfolio_finish"?{status:r.state,scanned:r.scanned,selected:r.selected}:{error:"run_finished"};
 if(b.action==="portfolio_page"){
 const cursor=s(b.cursor,250);
 const rows=await tx`select product_key,network,product_id,merchant_key,title,category,reference_price,currency,illustrative_commission_eur,first_seen_at,merchant_state,source_fingerprint from vmdb_workspace.demand_match_input_v2 where product_key>${cursor} order by product_key limit 200`;
 return {rows,next_cursor:rows.length===200?rows[rows.length-1].product_key:null};
 }
 const scanned=Number(b.scanned),state=b.state==="completed"?"completed":b.state==="partial"?"partial":"failed";
 if(!Number.isSafeInteger(scanned)||scanned<0||scanned>200000||!Array.isArray(b.rows)||b.rows.length>300)return {error:"invalid_result"};
 if(state==="completed"){
 const seen=new Set<string>(),merchants=new Map<string,number>(),niches=new Map<string,number>();
 const data=[];
 for(const x of b.rows){
 if(typeof x.product_key!=="string"||x.product_key.length>250||seen.has(x.product_key)||!/^[a-f0-9]{32}$/.test(x.source_fingerprint||"")||!Number.isSafeInteger(Number(x.evidence_id))||Number(x.evidence_id)<1||typeof x.similarity!=="number"||!Number.isFinite(x.similarity)||x.similarity<.80||x.similarity>1||!["linkwise","aliexpress"].includes(x.network)||typeof x.merchant_key!=="string"||x.merchant_key.length>200||typeof x.niche_key!=="string"||x.niche_key.length>100)return {error:"invalid_match"};
 seen.add(x.product_key);
 const m=x.network+"|"+x.merchant_key,n=x.network+"|"+x.niche_key;
 merchants.set(m,(merchants.get(m)||0)+1);niches.set(n,(niches.get(n)||0)+1);
 if(merchants.get(m)!>10||niches.get(n)!>30)return {error:"allocation_violation"};
 data.push({product_key:x.product_key,network:x.network,merchant_key:x.merchant_key,niche_key:x.niche_key,evidence_id:Number(x.evidence_id),source_fingerprint:x.source_fingerprint,similarity:x.similarity,research_rank:data.length+1});
 }
 const inserted=await tx`with current_inputs as materialized (select product_key,network,merchant_key,source_fingerprint,first_seen_at from vmdb_workspace.demand_match_input_v2), incoming as (select * from jsonb_to_recordset(${tx.json(data)}::jsonb) d(product_key text,network text,merchant_key text,niche_key text,evidence_id bigint,source_fingerprint text,similarity numeric,research_rank int))
 insert into vmdb_workspace.demand_match_shortlist_v2(run_id,product_key,network,merchant_key,niche_key,evidence_id,source_fingerprint,similarity,research_rank,first_seen_at)
 select ${r.id},i.product_key,i.network,i.merchant_key,i.niche_key,i.evidence_id,i.source_fingerprint,i.similarity,i.research_rank,d.first_seen_at
 from incoming i join current_inputs d using(product_key,network,merchant_key,source_fingerprint)
 join affiliate_os_private.radar_evidence_v1 e on e.id=i.evidence_id and e.niche_key=i.niche_key and e.recheck_after>now() and e.collected_at<=now() and e.signal_kind in ('purchase_intent','pain')
 join affiliate_os_private.niche_hypotheses_v1 n on n.niche_key=i.niche_key and n.enabled returning product_key`;
 await tx`update vmdb_workspace.demand_match_runs_v2 set state='completed',scanned=${scanned},selected=${inserted.length},finished_at=now(),diagnostics=jsonb_build_object('submitted',${data.length}::int,'source_changed',${data.length-inserted.length}::int,'similarity_floor',0.80,'max_per_merchant',10,'max_per_niche',30,'classification','research_only') where id=${r.id}`;
 return {status:"completed",scanned,selected:inserted.length};
 }
 await tx`update vmdb_workspace.demand_match_runs_v2 set state=${state},scanned=${scanned},finished_at=now(),diagnostics=jsonb_build_object('reason',${s(b.reason,100)}::text) where id=${r.id}`;
 return {status:state,scanned,selected:0};
 }
 if(b.action==="embed_start"){
 const [r]=await tx`insert into vmdb_workspace.neural_worker_runs_v1(github_run_id) values(${runKey}) on conflict(github_run_id) do update set github_run_id=excluded.github_run_id returning id,state,processed`;
 if(r.state!=="running")return {error:"run_already_finished"};return {run_id:r.id,processed:r.processed,model:MODEL};
 }
 if(b.action==="embed_batch"||b.action==="embed_commit"||b.action==="embed_finish"){
 if(!uuid(b.run_id))return {error:"invalid_run"};const [r]=await tx`select id,processed from vmdb_workspace.neural_worker_runs_v1 where id=${b.run_id} and github_run_id=${runKey} and state='running' for update`;if(!r)return {error:"run_not_found"};
 if(b.action==="embed_finish"){const state=b.state==="completed"?"completed":b.state==="partial"?"partial":"failed";await tx`update vmdb_workspace.neural_worker_runs_v1 set state=${state},reason=${s(b.reason,100).replace(/[^a-z0-9_]/gi,"_")},finished_at=now() where id=${r.id}`;return {status:state,processed:r.processed}}
 if(b.action==="embed_batch"){
 const [cap]=await tx`select pg_database_size(current_database())::bigint bytes`;if(Number(cap.bytes)>450*1024*1024)return {error:"storage_guard"};
 const rows=await tx`select d.workspace_id,d.document_key,d.source_kind,d.title,d.content,d.content_sha from vmdb_workspace.neural_source_v1 d where not exists(select 1 from vmdb_workspace.neural_documents_v1 e where e.workspace_id=d.workspace_id and e.document_key=d.document_key and e.model=${MODEL} and e.content_sha=d.content_sha) order by d.priority,d.workspace_id,d.document_key limit 64`;return {rows};
 }
 if(!Array.isArray(b.rows)||b.rows.length<1||b.rows.length>64)return {error:"invalid_vectors"};
 const rr=[];for(const x of b.rows){if(!uuid(x.workspace_id)||typeof x.document_key!=="string"||x.document_key.length>250||!/^[a-f0-9]{32}$/.test(x.content_sha||"")||!Array.isArray(x.embedding)||x.embedding.length!==384||x.embedding.some((v:any)=>typeof v!=="number"||!Number.isFinite(v)||Math.abs(v)>1))return {error:"invalid_vector"};const norm=Math.sqrt(x.embedding.reduce((a:number,v:number)=>a+v*v,0));if(norm<.98||norm>1.02)return {error:"vector_norm"};rr.push({workspace_id:x.workspace_id,document_key:x.document_key,content_sha:x.content_sha,embedding_text:JSON.stringify(x.embedding)})}
 const inserted=await tx`with current_source as materialized (
 select workspace_id,document_key,source_kind,title,content_sha from vmdb_workspace.neural_source_v1
 ), incoming as (select * from jsonb_to_recordset(${tx.json(rr)}::jsonb) i(workspace_id uuid,document_key text,content_sha text,embedding_text text))
 insert into vmdb_workspace.neural_documents_v1(workspace_id,document_key,source_kind,title,content_sha,model,embedding)
 select d.workspace_id,d.document_key,d.source_kind,d.title,d.content_sha,${MODEL},i.embedding_text::extensions.vector(384) from current_source d join incoming i using(workspace_id,document_key,content_sha)
 on conflict(workspace_id,document_key,model) do update set content_sha=excluded.content_sha,source_kind=excluded.source_kind,title=excluded.title,embedding=excluded.embedding,embedded_at=now() returning document_key`;
 await tx`update vmdb_workspace.neural_worker_runs_v1 set processed=processed+${inserted.length} where id=${r.id}`;
 return {status:"stored",accepted:inserted.length};
 }
 return {error:"unknown_action"};
 });return reply(result,result.error?400:200)}catch(e){
 const candidate=e&&typeof e==="object"&&"code" in e?e.code:undefined;
 const code=typeof candidate==="string"&&/^[A-Z0-9]{5}$/.test(candidate)?candidate:"unknown";
 const action=typeof b.action==="string"&&/^[a-z_]{1,40}$/.test(b.action)?b.action:"invalid";
 console.error(JSON.stringify({event:"vmdb_worker_database_error",action,sqlstate:code}));
 return reply({error:code==="57014"?"worker_database_timeout":"worker_database_error"},503)
 }finally{await sql.end({timeout:2})}
});
