import copy,json,unittest
from validity_parser import parse

URL='https://parabita.com/products/target-coat'
SKU='012620700309_002_18'


def product(sku=SKU,url=URL):
    return {'@type':'Product','name':'Target coat','sku':sku,'url':url,
        'offers':{'@type':'Offer','availability':'https://schema.org/InStock',
                  'priceCurrency':'EUR','price':'109.90'}}


def html(nodes,disabled=False):
    return '<script type="application/ld+json">'+json.dumps({'@graph':nodes})+'</script><button '+('disabled' if disabled else '')+'>Προσθήκη στο καλάθι</button>'


class ValidityParserTests(unittest.TestCase):
    def test_existing_single_product_is_preserved(self):
        r=parse(html([product()]))
        self.assertTrue(r['product_offer_unambiguous']);self.assertEqual(r['page_identifiers'],[SKU])

    def test_main_variant_selected_by_exact_identity_and_page(self):
        nodes=[product('OTHER123','https://parabita.com/products/other'),product(),product('DIFFERENT456',URL)]
        r=parse(html(nodes),[SKU],URL)
        self.assertTrue(r['product_offer_unambiguous'])
        self.assertEqual(r['primary_selection'],'exact_identifier_and_page')
        self.assertEqual(r['page_product_count'],3)
        self.assertEqual(r['page_identifiers'],[SKU]);self.assertEqual(r['price'],'109.90')

    def test_matching_recommendation_on_wrong_page_is_not_selected(self):
        r=parse(html([product(SKU,'https://parabita.com/products/recommendation'),product('OTHER123',URL)]),[SKU],URL)
        self.assertFalse(r['product_offer_unambiguous'])

    def test_sku_prefix_is_not_variant_identity(self):
        r=parse(html([product('012620700309_002',URL),product('OTHER123',URL)]),[SKU],URL)
        self.assertFalse(r['product_offer_unambiguous'])

    def test_multiple_candidates_with_same_identity_remain_ambiguous(self):
        a=product();b=copy.deepcopy(a);b['offers']['price']='99.00'
        self.assertFalse(parse(html([a,b]),[SKU],URL)['product_offer_unambiguous'])

    def test_missing_page_binding_cannot_select_multiple_products(self):
        a=product();del a['url']
        self.assertFalse(parse(html([a,product('OTHER123')]),[SKU],URL)['product_offer_unambiguous'])

    def test_query_and_fragment_only_ids_are_not_page_proof(self):
        for value in ['#product','?variant=123']:
            with self.subTest(value=value):
                self.assertFalse(parse(html([product(SKU,value),product('OTHER123')]),[SKU],URL)['product_offer_unambiguous'])

    def test_multiple_offers_still_block(self):
        a=product();a['offers']=[a['offers'],dict(a['offers'],price='99.00')]
        self.assertFalse(parse(html([a,product('OTHER123')]),[SKU],URL)['product_offer_unambiguous'])

    def test_missing_currency_stock_or_purchase_controls_never_inferred(self):
        a=product();del a['offers']['priceCurrency'];del a['offers']['availability']
        r=parse(html([a,product('OTHER123')],disabled=True),[SKU],URL)
        self.assertEqual(r['currency'],'');self.assertEqual(r['availability'],'')
        self.assertFalse(r['order_control_present'])

    def test_explicit_mismatching_product_url_wins_over_offer_url(self):
        a=product(SKU,'https://other.example/products/target-coat');a['offers']['url']=URL
        self.assertFalse(parse(html([a,product('OTHER123')]),[SKU],URL)['product_offer_unambiguous'])

    def test_no_context_does_not_pick_first_of_multiple_products(self):
        self.assertFalse(parse(html([product(),product('OTHER123')]))['product_offer_unambiguous'])

    def test_redirected_page_cannot_borrow_original_product(self):
        self.assertFalse(parse(html([product(),product('OTHER123')]),[SKU],'https://parabita.com/products/different')['product_offer_unambiguous'])


if __name__=='__main__':unittest.main()
