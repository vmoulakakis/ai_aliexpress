import unittest
from dataclasses import replace
from datetime import datetime,timedelta,timezone
from decimal import Decimal as D
from workers.commerce_intelligence.policy import Offer,Policy,decision,best_offers

NOW=datetime(2026,12,10,tzinfo=timezone.utc)
P=Policy(max_china_import_eur=D("10"),max_china_import_fraction=D(".05"))
BASE=Offer("o1","aliexpress","s1","sku-exact","GR","DE",D("100"),D("0"),D("0"),D("15"),D("94"),True,NOW-timedelta(days=2),NOW,True,True,True,True,True,True,True,True,True,True,True,D("95"))
class Contract(unittest.TestCase):
    def test_base(self): self.assertEqual(decision(BASE,P,NOW)["status"],"PASS")
    def test_missing_listing(self): self.assertEqual(decision(replace(BASE,listing_published_at=None),P,NOW)["status"],"HOLD")
    def test_old_listing(self): self.assertEqual(decision(replace(BASE,listing_published_at=NOW-timedelta(days=8)),P,NOW)["status"],"REJECT")
    def test_relist(self): self.assertEqual(decision(replace(BASE,relist_cleared=False),P,NOW)["status"],"HOLD")
    def test_unknown_tax(self): self.assertEqual(decision(replace(BASE,warehouse="CN",import_cost=None),P,NOW)["status"],"HOLD")
    def test_china_unconfigured(self): self.assertEqual(decision(replace(BASE,warehouse="CN"),Policy(),NOW)["status"],"HOLD")
    def test_china_good(self): self.assertEqual(decision(replace(BASE,warehouse="CN",import_cost=D("4")),P,NOW)["status"],"PASS")
    def test_china_high_tax(self): self.assertEqual(decision(replace(BASE,warehouse="CN",import_cost=D("6")),P,NOW)["status"],"REJECT")
    def test_china_paid_shipping(self): self.assertEqual(decision(replace(BASE,warehouse="CN",shipping=D("1")),P,NOW)["status"],"REJECT")
    def test_commission(self): self.assertEqual(decision(replace(BASE,commission=D("14.99")),P,NOW)["status"],"REJECT")
    def test_unverified_commission(self): self.assertEqual(decision(replace(BASE,commission_verified=False),P,NOW)["status"],"HOLD")
    def test_missing_trust(self): self.assertEqual(decision(replace(BASE,score=None),P,NOW)["status"],"HOLD")
    def test_wrong_identity(self): self.assertEqual(decision(replace(BASE,identity_verified=False),P,NOW)["status"],"HOLD")
    def test_stale_evidence(self): self.assertEqual(decision(replace(BASE,evidence_at=NOW-timedelta(hours=25)),P,NOW)["status"],"HOLD")
    def test_price(self): self.assertEqual(decision(replace(BASE,price=D("49.99")),P,NOW)["status"],"REJECT")
    def test_nan(self): self.assertEqual(decision(replace(BASE,price=D("NaN")),P,NOW)["status"],"HOLD")
    def test_winners(self):
        cn=replace(BASE,offer_id="cn",seller_id="cn",warehouse="CN",price=D("85"),import_cost=D("4"))
        lw=replace(BASE,offer_id="lw",seller_id="lw",network="linkwise",warehouse=None,price=D("95"))
        held=replace(BASE,offer_id="held",seller_id="held",price=D("55"),shield_approved=False)
        r=best_offers([BASE,cn,lw,held],P,NOW)["sku-exact"]
        self.assertEqual(set(r["winners"]),{"ALI_EU","ALI_CN","LINKWISE"})
        self.assertEqual(r["best_overall"].offer_id,"cn")
        self.assertEqual(r["distinct_ali_sellers"],3)
    def test_identity_separate(self):
        other=replace(BASE,offer_id="o2",product_key="another-variant")
        self.assertEqual(len(best_offers([BASE,other],P,NOW)),2)
    def test_eu_tie(self):
        cn=replace(BASE,offer_id="cn",warehouse="CN")
        self.assertEqual(best_offers([BASE,cn],P,NOW)["sku-exact"]["best_overall"].offer_id,"o1")
if __name__=="__main__": unittest.main()
