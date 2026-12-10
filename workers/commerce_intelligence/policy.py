"""Shared, fail-closed commerce decision contract. No network or paid inference.
Only evidence adapters may construct verified inputs; unknown is not false or zero.
A recommendation compares the exact same product identity, destination and variant.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, Iterable

EU = frozenset("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
D = Decimal

@dataclass(frozen=True)
class Offer:
    offer_id: str
    network: str
    seller_id: str
    product_key: str  # canonical exact SKU/variant, not a title or vector alone
    destination: str
    warehouse: Optional[str]
    price: Optional[Decimal]
    shipping: Optional[Decimal]
    import_cost: Optional[Decimal]  # incremental VAT/duty/fees, not VAT already included
    commission: Optional[Decimal]
    score: Optional[Decimal]
    shield_approved: Optional[bool]
    listing_published_at: Optional[datetime]
    evidence_at: Optional[datetime]
    identity_verified: bool = False
    listing_date_verified: bool = False
    relist_cleared: bool = False
    shipping_verified: bool = False
    landed_cost_verified: bool = False
    commission_verified: bool = False
    stock_verified: bool = False
    tracking_verified: bool = False
    category_allowed: bool = False
    demand_verified: bool = False
    gap_verified: bool = False
    opportunity_score: Optional[Decimal] = None

@dataclass(frozen=True)
class Policy:
    min_price: Decimal = D("50")
    min_commission: Decimal = D("15")
    min_trust: Decimal = D("80")
    min_killer_score: Decimal = D("90")
    max_listing_days: int = 7
    max_evidence_hours: int = 24
    # Explicit approved import budget required. Never infer zero tax from free shipping.
    max_china_import_eur: Optional[Decimal] = None
    max_china_import_fraction: Optional[Decimal] = None

def valid_money(value):
    return isinstance(value, Decimal) and value.is_finite() and value >= 0

def valid_score(value):
    return valid_money(value) and value <= 100

def within(value, now, delta):
    return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None and timedelta(0) <= now-value <= delta

def decision(o: Offer, p: Policy, now: datetime):
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("timezone-aware now required")
    hold, reject = [], []
    def required(value, reason):
        if value is not True: hold.append(reason)
    for value, reason in [(o.identity_verified,"EXACT_PRODUCT_IDENTITY_REQUIRED"),(o.listing_date_verified,"SOURCE_LISTING_DATE_REQUIRED"),(o.relist_cleared,"RELIST_CHECK_REQUIRED"),(o.shipping_verified,"GR_SHIPPING_REQUIRED"),(o.landed_cost_verified,"LANDED_COST_REQUIRED"),(o.commission_verified,"COMMISSION_QUOTE_REQUIRED"),(o.stock_verified,"STOCK_REQUIRED"),(o.tracking_verified,"TRACKING_REQUIRED"),(o.demand_verified,"DEMAND_EVIDENCE_REQUIRED"),(o.gap_verified,"MARKET_GAP_EVIDENCE_REQUIRED")]:
        required(value,reason)
    if not all((o.offer_id,o.product_key,o.seller_id)): hold.append("IDENTIFIERS_REQUIRED")
    if o.destination != "GR": reject.append("DESTINATION_NOT_GR")
    if not o.category_allowed: reject.append("CATEGORY_NOT_ALLOWED")
    if o.shield_approved is not True: hold.append("SELLER_OR_MERCHANT_SHIELD_REQUIRED")
    if not valid_score(o.score): hold.append("TRUST_SCORE_REQUIRED")
    elif o.score < p.min_trust: reject.append("TRUST_BELOW_MINIMUM")
    if not valid_score(o.opportunity_score): hold.append("OPPORTUNITY_SCORE_REQUIRED")
    elif o.opportunity_score < p.min_killer_score: reject.append("OPPORTUNITY_BELOW_MINIMUM")
    if not within(o.evidence_at, now, timedelta(hours=p.max_evidence_hours)): hold.append("FRESH_EVIDENCE_REQUIRED")
    if not within(o.listing_published_at, now, timedelta(days=p.max_listing_days)):
        if o.listing_date_verified and isinstance(o.listing_published_at,datetime) and o.listing_published_at.tzinfo is not None and o.listing_published_at < now-timedelta(days=p.max_listing_days): reject.append("LISTING_TOO_OLD")
        else: hold.append("VERIFIED_RECENT_LISTING_REQUIRED")
    for value, threshold, missing, low in [(o.price,p.min_price,"PRICE_REQUIRED","PRICE_BELOW_MINIMUM"),(o.commission,p.min_commission,"COMMISSION_REQUIRED","COMMISSION_BELOW_MINIMUM")]:
        if not valid_money(value): hold.append(missing)
        elif value < threshold: reject.append(low)
    landed = None
    if all(valid_money(v) for v in (o.price,o.shipping,o.import_cost)) and o.landed_cost_verified:
        landed=o.price+o.shipping+o.import_cost
    else: hold.append("VERIFIED_TOTAL_COST_REQUIRED")
    lane=None
    if o.network == "aliexpress":
        if o.warehouse in EU: lane="ALI_EU"
        elif o.warehouse == "CN":
            lane="ALI_CN"
            if o.shipping != D("0"): reject.append("CHINA_FREE_SHIPPING_REQUIRED") if valid_money(o.shipping) else hold.append("CHINA_SHIPPING_UNKNOWN")
            if not valid_money(p.max_china_import_eur) or not valid_money(p.max_china_import_fraction):
                hold.append("CHINA_IMPORT_BUDGET_NOT_CONFIGURED")
            elif valid_money(o.import_cost) and valid_money(o.price) and (o.import_cost>p.max_china_import_eur or o.import_cost>o.price*p.max_china_import_fraction):
                reject.append("CHINA_IMPORT_COST_TOO_HIGH")
        else: hold.append("WAREHOUSE_NOT_VERIFIED")
    elif o.network == "linkwise": lane="LINKWISE"
    else: reject.append("UNSUPPORTED_NETWORK")
    return {"status":"REJECT" if reject else "HOLD" if hold else "PASS","reasons":tuple(reject+hold),"lane":lane,"landed_eur":landed}

def best_offers(offers: Iterable[Offer], policy: Policy, now: datetime):
    """One trusted winner per lane per exact product; best overall among eligible lanes.
    EU wins exact price ties. Trust is gated first and then used as tie-breaker.
    Distinct sellers are counted even when held, not confused with listing count.
    """
    grouped={}
    for o in offers:
        if not o.identity_verified or not o.product_key: continue
        grouped.setdefault(o.product_key,[]).append(o)
    result={}
    for key, rows in grouped.items():
        lanes={}
        suppliers={o.seller_id for o in rows if o.network=="aliexpress" and o.seller_id}
        for o in rows:
            d=decision(o,policy,now)
            if d["status"]!="PASS": continue
            lane=d["lane"]
            sort_key=(d["landed_eur"],-o.score,-o.opportunity_score,o.offer_id)
            if lane not in lanes or sort_key<lanes[lane][0]: lanes[lane]=(sort_key,o)
        winners={k:v[1] for k,v in lanes.items()}
        overall=min(winners.values(),key=lambda o:(decision(o,policy,now)["landed_eur"],0 if decision(o,policy,now)["lane"]=="ALI_EU" else 1,-o.score,o.offer_id),default=None)
        result[key]={"winners":winners,"best_overall":overall,"distinct_ali_sellers":len(suppliers),"seller_research_target_met":len(suppliers)>=10}
    return result
