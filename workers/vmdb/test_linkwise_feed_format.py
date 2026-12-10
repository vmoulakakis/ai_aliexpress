import tempfile,unittest
from pathlib import Path
from workers.vmdb.linkwise_feed_format import feed_format,csv_rows,FeedFormatError

class FeedFormats(unittest.TestCase):
    def test_allowed(self):
        for fmt in ("csv","json"):
            self.assertEqual(feed_format("https://affiliate.linkwi.se/feeds/example/feed."+fmt),fmt)
    def test_disallowed(self):
        for u in ("http://affiliate.linkwi.se/feeds/a/feed.csv","https://evil.example/feeds/a/feed.csv","https://affiliate.linkwi.se.evil.example/feeds/a/feed.csv","https://user@affiliate.linkwi.se/feeds/a/feed.csv","https://affiliate.linkwi.se:123/feeds/a/feed.csv","https://affiliate.linkwi.se/feeds/a/../feed.csv","https://affiliate.linkwi.se/feeds/a/feed.xml"):
            with self.assertRaises(FeedFormatError):feed_format(u)
    def rows(self,s):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"feed.csv"
            p.write_text(s,encoding="utf-8-sig")
            return list(csv_rows(p))
    def test_semicolon(self):
        rows=self.rows('product_id;product_name;tracking_url;price;in_stock;availability;gtin;shipping;program_id;sku\n01;"Example; Model";https://example.test/;120,50;;available;0012345678905;0;123;SKU01\n')
        self.assertEqual(rows[0]["product_id"],"01")
        self.assertEqual(rows[0]["gtin"],"0012345678905")
        self.assertEqual(rows[0]["shipping"],"0")
        self.assertNotIn("in_stock",rows[0])
    def test_comma(self):
        rows=self.rows("product_id,product_name,tracking_url,price\n1,Model,https://example.test,100\n")
        self.assertEqual(rows[0]["price"],"100")
    def test_missing_header(self):
        with self.assertRaises(FeedFormatError):self.rows("id,title\n1,test\n")
    def test_duplicate_header(self):
        with self.assertRaises(FeedFormatError):self.rows("product_id,product_name,tracking_url,product_id\n1,test,url,2\n")
if __name__=="__main__":unittest.main()
