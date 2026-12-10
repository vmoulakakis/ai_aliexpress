"""Bounded CSV/JSON input helpers for trusted Linkwise feed URLs.
Feed values are source claims, never seller, shipping, commission or publication proof.
"""
import csv
import json
import re
from urllib.parse import urlsplit

class FeedFormatError(ValueError):
    pass

def feed_format(url):
    try:
        p=urlsplit(url)
        if p.scheme!="https" or p.hostname!="affiliate.linkwi.se" or p.port not in (None,443) or p.username or p.password or p.fragment:
            raise FeedFormatError("invalid_feed_host")
        if not p.path.startswith("/feeds/") or not re.fullmatch(r"/feeds/[A-Za-z0-9_./%~-]+/feed\.(json|csv)",p.path) or any(t in (".","..") for t in p.path.split("/")):
            raise FeedFormatError("invalid_feed_path")
        return p.path.rsplit(".",1)[-1]
    except (ValueError,TypeError):
        raise FeedFormatError("invalid_feed_url") from None

def csv_rows(path):
    csv.field_size_limit(600000)
    with open(path,"r",encoding="utf-8-sig",newline="") as file:
        sample=file.read(16384)
        file.seek(0)
        if not sample.strip():
            raise FeedFormatError("empty_feed")
        try:
            dialect=csv.Sniffer().sniff(sample,delimiters=",;\t")
        except csv.Error:
            raise FeedFormatError("invalid_csv_delimiter") from None
        reader=csv.DictReader(file,dialect=dialect,strict=True)
        headers=[str(x).strip().lower() for x in (reader.fieldnames or [])]
        if len(headers)!=len(set(headers)) or not {"product_id","tracking_url"}.issubset(headers) or not ({"product_name","model_name"}&set(headers)):
            raise FeedFormatError("missing_or_duplicate_csv_columns")
        reader.fieldnames=headers
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise FeedFormatError("malformed_csv_row")
            # Empty strings are missing, not negative evidence; allow availability fallback.
            yield {k:v for k,v in row.items() if v.strip()}

def snapshot_rows(path,fmt):
    if fmt=="csv":
        yield from csv_rows(path)
        return
    if fmt!="json":
        raise FeedFormatError("unsupported_feed_format")
    import ijson
    with open(path,"rb") as raw:
        head=raw.read(4096).lstrip()
        raw.seek(0)
        if head.startswith(b"["):
            prefix="item"
        else:
            m=re.match(rb'\{\s*"(products|items|data)"\s*:\s*\[',head)
            if not m:
                raise FeedFormatError("unsupported_feed_shape")
            prefix=m.group(1).decode()+".item"
        yield from ijson.items(raw,prefix,use_float=True)
