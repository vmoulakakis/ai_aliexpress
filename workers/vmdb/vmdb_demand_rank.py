"""Demand-first retrieval: transient multilingual vectors; persist a bounded research shortlist.
Similarity is retrieval relevance, not verified demand, SKU identity or purchase probability.
"""
import json, re, time, unicodedata
from datetime import datetime, timezone
from collections import Counter
import torch
from transformers import AutoModel, AutoTokenizer
from vmdb_feed_neural import call, MODEL, REVISION
from niche_compat import compatible_niches

def normalize_title(s):
    return " ".join(re.sub(r"[^\w]+"," ",unicodedata.normalize("NFKC",s or "").casefold()).split())

def recency(value):
    if not value:
        return 0.0
    try:
        dt=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        days=(datetime.now(timezone.utc)-dt).total_seconds()/86400
        return max(0.0,1.0-days/30) if days>=0 else 0.0
    except (ValueError,TypeError):
        return 0.0

def main():
    run=call("portfolio_start")
    if run["status"]!="running":
        print(json.dumps({"state":run["status"],"selected":run.get("selected",0)}))
        return
    run_id=run["run_id"]
    scanned=0
    compatibility_rejected=0
    try:
        evidence=run["demand"]
        if not evidence:
            call("portfolio_finish",run_id=run_id,state="completed",scanned=0,rows=[])
            print("No current demand evidence; no candidates admitted.")
            return
        torch.set_num_threads(4)
        tokenizer=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
        model=AutoModel.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,use_safetensors=True).eval()
        def embed(texts):
            out=[]
            for j in range(0,len(texts),32):
                inputs=tokenizer(texts[j:j+32],max_length=256,truncation=True,padding=True,return_tensors="pt")
                with torch.inference_mode():
                    v=model(**inputs).last_hidden_state
                    mask=inputs["attention_mask"].unsqueeze(-1).to(v.dtype)
                    out.append(torch.nn.functional.normalize((v*mask).sum(1)/mask.sum(1).clamp(min=1),p=2,dim=1))
            return torch.cat(out)
        queries=embed(["query: "+str(e["title"])+" | "+str(e["finding"]) for e in evidence])
        evidence_indices={}
        for index,e in enumerate(evidence):
            evidence_indices.setdefault(e["niche_key"],[]).append(index)
        candidates=[]
        cursor=""
        deadline=time.monotonic()+2100
        while True:
            if time.monotonic()>deadline or scanned>=200000:
                call("portfolio_finish",run_id=run_id,state="partial",scanned=scanned,rows=[],reason="scan_budget")
                print(json.dumps({"state":"partial","scanned":scanned}))
                return
            page=call("portfolio_page",run_id=run_id,cursor=cursor)
            rows=page["rows"]
            if not rows:
                break
            eligible=[]
            for r in rows:
                keys=compatible_niches(r.get("title"),r.get("category"))
                allowed=sorted(i for key in keys for i in evidence_indices.get(key,[]))
                if allowed:
                    eligible.append((r,allowed))
                else:
                    compatibility_rejected+=1
            if eligible:
                vectors=embed(["passage: "+str(r["title"])+" | "+str(r.get("category") or "") for r,_ in eligible])
                matrix=vectors@queries.T
            for row_i,(r,allowed) in enumerate(eligible):
                value,local_index=matrix[row_i,allowed].max(dim=0)
                similarity=min(1.,float(value.item()))
                if similarity<.80:
                    continue
                e=evidence[allowed[int(local_index.item())]]
                new_weight=.15 if r["network"]=="linkwise" else .05
                # Research priority only. Unknown first-seen has no freshness credit.
                priority=(1-new_weight)*similarity+new_weight*recency(r.get("first_seen_at"))
                if e["market_scope"]=="GR" and e["signal_kind"]=="purchase_intent":
                    priority+=.02
                if r.get("merchant_state")=="APPROVED":
                    priority+=.02
                candidates.append((priority,similarity,r,e))
            scanned+=len(rows)
            print(json.dumps({"scanned":scanned,"above_retrieval_floor":len(candidates),"compatibility_rejected":compatibility_rejected}),flush=True)
            nxt=page.get("next_cursor")
            if not nxt:
                break
            if nxt<=cursor:
                raise RuntimeError("nonadvancing_cursor")
            cursor=nxt
        candidates.sort(key=lambda t:(-t[0],-t[1],t[2]["product_key"]))
        merchants,niches,networks=Counter(),Counter(),Counter()
        titles=set(); selected=[]
        # A ceiling, never a quota. Exact normalized-title repeats per merchant only.
        for priority,score,r,e in candidates:
            network=r["network"]; merchant=(network,r["merchant_key"]); niche=(network,e["niche_key"])
            title_key=(merchant,normalize_title(r["title"]))
            if merchants[merchant]>=10 or niches[niche]>=30 or networks[network]>=150 or title_key in titles:
                continue
            selected.append({"product_key":r["product_key"],"source_fingerprint":r["source_fingerprint"],
                "network":network,"merchant_key":r["merchant_key"],"niche_key":e["niche_key"],
                "evidence_id":int(e["id"]),"similarity":score})
            merchants[merchant]+=1; niches[niche]+=1; networks[network]+=1; titles.add(title_key)
            if len(selected)>=300:
                break
        result=call("portfolio_finish",run_id=run_id,state="completed",scanned=scanned,rows=selected)
        print(json.dumps({"state":result["status"],"scanned":scanned,"selected":result["selected"],"compatibility_rejected":compatibility_rejected}))
    except Exception as exc:
        try:
            call("portfolio_finish",run_id=run_id,state="failed",scanned=scanned,rows=[],reason=type(exc).__name__)
        except Exception:
            pass
        raise

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("demand_rank_error",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
