"""Direct merchant-page research; no tracking clicks, cart actions or bot bypass."""
import hashlib, ipaddress, json, re, socket, time
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser
import requests
from validity_parser import parse, describe_products
from vmdb_feed_neural import call, MODEL, REVISION

UA = "VMDBProductResearch/1.0"
DOMAINS = {"z-mall.gr", "paraxenies.gr", "parabita.com"}
SESSION = requests.Session()
SESSION.trust_env = False
SESSION.headers.update({"User-Agent": UA, "Accept": "text/html,text/plain"})
ROBOTS = {}

def host(url):
    p = urlparse(url)
    h = (p.hostname or "").lower()
    d = h.removeprefix("www.")
    if p.scheme != "https" or d not in DOMAINS or p.port not in (None, 443) or p.username or p.password:
        raise ValueError("unapproved_host")
    addresses = socket.getaddrinfo(h, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("nonpublic_address")
    return d

def fetch(url, domain, robot=False):
    for _ in range(4):
        if host(url) != domain:
            raise ValueError("cross_domain_redirect")
        if not robot and not allowed(url, domain):
            return 403, url, b"", "blocked"
        time.sleep(2)
        with SESSION.get(url, allow_redirects=False, stream=True, timeout=(10, 20)) as r:
            if r.status_code in (301,302,303,307,308):
                if not r.headers.get("Location"):
                    return r.status_code,url,b"","error"
                url = urljoin(url,r.headers["Location"])
                continue
            if r.status_code != 200:
                return r.status_code,url,b"","blocked" if r.status_code in (401,403,429) else "error"
            if not robot and "html" not in r.headers.get("Content-Type","").lower():
                return 200,url,b"","error"
            body=bytearray()
            for chunk in r.iter_content(65536):
                body.extend(chunk)
                if len(body)>2*1024*1024:
                    return 200,url,b"","error"
            return 200,url,bytes(body),"ok"
    return 0,url,b"","error"

def allowed(url, domain):
    if domain not in ROBOTS:
        p=urlparse(url)
        status,_,body,state=fetch("https://"+p.hostname+"/robots.txt",domain,True)
        if status==404:
            ROBOTS[domain]=True
        elif status==200 and state=="ok":
            rp=RobotFileParser()
            rp.parse(body.decode("utf-8",errors="replace").splitlines())
            ROBOTS[domain]=rp
        else:
            ROBOTS[domain]=False
    v=ROBOTS[domain]
    return v if isinstance(v,bool) else v.can_fetch(UA,url)

def main():
    import torch
    from transformers import AutoModel, AutoTokenizer
    data=call("validity_batch")
    rows=data["rows"]
    if not rows:
        print("No eligible verification samples");return
    torch.set_num_threads(4)
    tok=AutoTokenizer.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False)
    model=AutoModel.from_pretrained(MODEL,revision=REVISION,trust_remote_code=False,use_safetensors=True).eval()
    def embed(texts):
        inp=tok(texts,max_length=512,truncation=True,padding=True,return_tensors="pt")
        with torch.inference_mode():
            v=model(**inp).last_hidden_state; mask=inp["attention_mask"].unsqueeze(-1).to(v.dtype)
            return torch.nn.functional.normalize((v*mask).sum(1)/mask.sum(1).clamp(min=1),p=2,dim=1)
    demand=data.get("demand",[])
    q=embed(["query: "+str(x["title"])+" "+str(x["finding"]) for x in demand]) if demand else None
    vectors=embed(["passage: "+str(r["title"])+" "+str(r.get("category") or "") for r in rows])
    ranked=[]
    for i,r in enumerate(rows):
        if q is not None:
            v=(q @ vectors[i]).tolist();j=max(range(len(v)),key=v.__getitem__)
            score=v[j];evidence_id=demand[j]["id"]
        else: score=0;evidence_id=None
        ranked.append((r,score,evidence_id))
    # Three per merchant per run, with existing title match first; no artificial equal approval.
    selected=[]
    for merchant in sorted({str(r["program_id"]) for r,_,_ in ranked}):
        rr=sorted([x for x in ranked if str(x[0]["program_id"])==merchant],key=lambda x:(int(x[0]["demand_title_match"]),x[1]),reverse=True)
        selected.extend(rr[:3])
    counts={}
    for r,score,evidence_id in selected[:30]:
        ev={"final_url":r["direct_url"],"access_state":"error","http_status":0,"demand_similarity":score,"demand_evidence_id":evidence_id}
        try:
            domain=host(r["direct_url"])
            status,url,body,state=fetch(r["direct_url"],domain)
            ev.update(final_url=url,http_status=status,access_state=state)
            if state=="ok":
                ev.update(parse(body,[r.get("sku"),r.get("source_product_id")],url),page_sha256=hashlib.sha256(body).hexdigest())
                if ev.get("page_product_name"):
                    a,b=embed(["query: "+r["title"],"passage: "+ev["page_product_name"]])
                    ev["semantic_similarity"]=float(a@b)
        except Exception as exc:
            ev["error_type"]=type(exc).__name__
        try:
            result=call("validity_commit",product_key=r["product_key"],source_fingerprint=r["source_fingerprint"],evidence=ev)
            key=result.get("status","unknown")
        except Exception:
            key="commit_error"
        counts[key]=counts.get(key,0)+1
        print(json.dumps({"processed":sum(counts.values()),"outcomes":counts}),flush=True)
    if counts.get("commit_error",0):
        raise SystemExit(1)

def probe(url, expected):
    domain=host(url)
    status,final,body,state=fetch(url,domain)
    result={"probe_state":state,"http_status":status,"checkout_executed":False,"affiliate_click_executed":False}
    if state=="ok":
        result.update(parse(body,expected,final))
        result["product_refs"]=describe_products(body)
        result["page_sha256"]=hashlib.sha256(body).hexdigest()
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    try:
        import sys
        if len(sys.argv)>1:
            import argparse
            parser=argparse.ArgumentParser(description="Read-only approved-merchant structured-data probe")
            parser.add_argument("--probe",required=True)
            parser.add_argument("--expected-id",action="append",default=[])
            args=parser.parse_args()
            probe(args.probe,args.expected_id)
        else:
            main()
    except Exception as exc:
        print("validity_worker_error",type(exc).__name__,flush=True)
        raise SystemExit(1) from None
