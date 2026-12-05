"""Bounded public seller evidence probes, not seller approval.
No affiliate click, login, proxy rotation or access-control bypass.
"""
import json, hashlib, re, urllib.robotparser
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from vmdb_feed_neural import call

AGENT="VMDB-ResearchBot/1.0"
BASE="https://www.aliexpress.com"
def robots(session):
    try:
        r=session.get(BASE+"/robots.txt",timeout=(10,15),allow_redirects=False)
        if r.status_code!=200:
            return None,"robots_unavailable"
        p=urllib.robotparser.RobotFileParser()
        p.parse(r.text.splitlines())
        return p,None
    except requests.RequestException:
        return None,"robots_transport_error"

def check(session,p,url,reason):
    evidence={"source_url":url,"state":"access_unavailable","diagnostic":reason or "robots_disallowed","identity_verified":False,"seller_metrics_verified":False}
    if p is None or not p.can_fetch(AGENT,url):
        return evidence
    try:
        with session.get(url,timeout=(10,20),stream=True,allow_redirects=False) as response:
            evidence["http_status"]=response.status_code
            if response.status_code!=200:
                evidence["diagnostic"]="store_http_"+str(response.status_code)
                return evidence
            data=bytearray()
            for chunk in response.iter_content(16384):
                data.extend(chunk)
                if len(data)>1000000:
                    evidence["diagnostic"]="body_limit"
                    return evidence
        html=data.decode("utf-8","replace")
        soup=BeautifulSoup(html,"html.parser")
        title=soup.title.get_text(" ",strip=True)[:300] if soup.title else ""
        if re.search(r"captcha|security verification|access denied|robot check|sign in",title,re.I):
            evidence["diagnostic"]="access_challenge"
            return evidence
        canonical=soup.find("link",rel="canonical")
        href=canonical.get("href","") if canonical else ""
        evidence.update(state="needs_evidence",diagnostic="page_observed_no_authoritative_seller_metrics",page_title=title,canonical_matches=href.rstrip("/")==url.rstrip("/"),content_sha256=hashlib.sha256(data).hexdigest())
        # Store only explicitly shop-scoped structured evidence, never product reviews.
        observations=[]
        def walk(v):
            if isinstance(v,list):
                for x in v: walk(x)
            elif isinstance(v,dict):
                types=v.get("@type",[])
                if isinstance(types,str): types=[types]
                source=v.get("url")
                if isinstance(source,str) and source.rstrip("/")==url.rstrip("/") and any(t in ("Store","OnlineStore","Organization") for t in types):
                    observations.append({k:v[k] for k in ("@type","name","url","aggregateRating","foundingDate") if k in v})
                if "@graph" in v: walk(v["@graph"])
        for tag in soup.find_all("script",type="application/ld+json")[:20]:
            try: walk(json.loads(tag.string or tag.get_text()))
            except (ValueError,TypeError): pass
        evidence["shop_structured_observations"]=observations[:2]
        if len(json.dumps(evidence,ensure_ascii=False))>8000:
            evidence.pop("shop_structured_observations",None)
        return evidence
    except requests.RequestException:
        evidence["state"]="failed";evidence["diagnostic"]="public_page_transport_error"
        return evidence

def main():
    rows=call("seller_review_batch")["rows"]
    session=requests.Session()
    session.headers.update({"User-Agent":AGENT,"Accept":"text/html,text/plain"})
    p,reason=robots(session)
    outcomes={}
    for row in rows:
        shop=str(row["shop_id"])
        url=BASE+"/store/"+shop
        if not shop.isdigit() or row.get("source_url")!=url:
            raise RuntimeError("invalid_store_identity")
        e=check(session,p,url,reason)
        result=call("seller_review_commit",id=int(row["id"]),shop_id=shop,evidence=e)
        k=result["status"]
        outcomes[k]=outcomes.get(k,0)+1
        print(json.dumps({"shop_id":shop,"state":k,"stored":result["stored"],"diagnostic":e["diagnostic"]}),flush=True)
    print(json.dumps({"reviewed_attempts":len(rows),"outcomes":outcomes,"approved_sellers":0,"classification":"evidence_only"}))

if __name__=="__main__":
    main()
