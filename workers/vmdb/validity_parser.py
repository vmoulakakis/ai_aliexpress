"""Strict structured-product parsing; never infer stock, currency or variant identity."""
import json,re
from urllib.parse import urlparse,urljoin
from bs4 import BeautifulSoup

def identifiers(product):
    return {str(product[k]).strip().lower() for k in ("sku","mpn","gtin","gtin13","gtin14","productID")
            if isinstance(product.get(k),(str,int)) and len(str(product[k]).strip())>=4}


def same_product_page(product, page_url):
    if not page_url:
        return False
    target=urlparse(page_url)
    # An explicit product URL wins; never replace a contradictory URL with an offer URL.
    links=[product.get("url")] if product.get("url") else [product.get("@id")]
    if not any(isinstance(v,str) and v for v in links):
        offers=product.get("offers",[])
        offers=[offers] if isinstance(offers,dict) else offers
        links=[o.get("url") for o in offers if isinstance(o,dict)] if isinstance(offers,list) else []
    for value in links:
        if not isinstance(value,str) or not value or value.startswith(("#","?")):
            continue
        try:
            u=urlparse(urljoin(page_url,value))
            if (u.scheme=="https" and not u.username and not u.password and u.port in (None,443)
                and (u.hostname or "").removeprefix("www.").lower()==(target.hostname or "").removeprefix("www.").lower()
                and u.path.rstrip("/")==target.path.rstrip("/")):
                return True
        except ValueError:
            pass
    return False


def walk(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():
            yield from walk(v)
    elif isinstance(x,list):
        for v in x:
            yield from walk(v)

def kind(x,t):
    types=x.get("@type",[])
    return t in ([types] if isinstance(types,str) else types)

def parse(body, expected_identifiers=(), page_url=None):
    soup=BeautifulSoup(body,"html.parser")
    products=[]
    for tag in soup.find_all("script",type="application/ld+json"):
        try:
            products.extend(x for x in walk(json.loads(tag.get_text())) if kind(x,"Product"))
        except (ValueError,TypeError):
            continue
    unique={json.dumps(x,sort_keys=True,ensure_ascii=False):x for x in products}
    products=list(unique.values())
    total=len(products)
    selection="single_product"
    if total!=1:
        wanted={str(v).strip().lower() for v in expected_identifiers if isinstance(v,(str,int)) and len(str(v).strip())>=4}
        matches=[p for p in products if wanted.intersection(identifiers(p)) and same_product_page(p,page_url)]
        if len(matches)!=1:
            return {"product_offer_unambiguous":False,"page_product_count":total,"primary_matches":len(matches)}
        products=matches
        selection="exact_identifier_and_page"
    p=products[0]; o=p.get("offers",[])
    if isinstance(o,dict): o=[o]
    if not isinstance(o,list) or len(o)!=1 or not isinstance(o[0],dict) or not kind(o[0],"Offer"):
        return {"product_offer_unambiguous":False,"page_product_count":1}
    o=o[0]
    ids=[str(p[k])[:150] for k in ("sku","mpn","gtin","gtin13","gtin14","productID") if isinstance(p.get(k),(str,int))]
    control=False
    for b in soup.select("button, input[type=submit], [role=button]"):
        if b.has_attr("disabled") or b.has_attr("hidden") or b.get("aria-disabled")=="true" or b.get("aria-hidden")=="true" or b.get("type")=="hidden":
            continue
        if any(a.has_attr("hidden") or a.get("aria-hidden")=="true" for a in b.parents if getattr(a,"attrs",None) is not None):
            continue
        label=" ".join([b.get_text(" ",strip=True),str(b.get("value","")),str(b.get("aria-label",""))]).lower()
        if re.search(r"add to (cart|basket)|προσθήκη\s+στο\s+καλάθι|προσθεσε\s+στο\s+καλαθι|πρόσθεσε\s+στο\s+καλάθι",label):
            control=True;break
    return {"product_offer_unambiguous":True,"page_product_count":total,"primary_selection":selection,"page_product_name":str(p.get("name",""))[:300],"page_identifiers":ids,"availability":str(o.get("availability",""))[:100],"currency":str(o.get("priceCurrency",""))[:10],"price":str(o.get("price",""))[:40],"price_valid_until":str(o.get("priceValidUntil",""))[:80],"order_control_present":control}


def describe_products(body):
    """Bounded public structured-data diagnostics; never used as approval evidence."""
    soup=BeautifulSoup(body,"html.parser")
    refs=[];seen=set()
    for tag in soup.find_all("script",type="application/ld+json"):
        try:
            for node in walk(json.loads(tag.get_text())):
                if not kind(node,"Product"):
                    continue
                key=json.dumps(node,sort_keys=True,ensure_ascii=False)
                if key in seen:
                    continue
                seen.add(key)
                offers=node.get('offers',[])
                offers=[offers] if isinstance(offers,dict) else offers
                refs.append({'identifiers':sorted(identifiers(node))[:8],
                    'url':str(node.get('url',''))[:300], 'id':str(node.get('@id',''))[:300],
                    'offer_count':len(offers) if isinstance(offers,list) else None,
                    'offer_urls':[str(o.get('url',''))[:300] for o in offers[:3] if isinstance(o,dict)] if isinstance(offers,list) else []})
                if len(refs)>=10:
                    return refs
        except (ValueError,TypeError):
            continue
    return refs
