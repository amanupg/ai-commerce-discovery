import xml.etree.ElementTree as ET

import httpx
from html.parser import HTMLParser


class _MetaParser(HTMLParser):
    """Minimal HTML parser to extract <title> and <meta name="description">."""

    def __init__(self):
        super().__init__()
        self.title = ""
        self.meta_description = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            attrs_dict = dict(attrs)
            if attrs_dict.get("name", "").lower() == "description":
                self.meta_description = attrs_dict.get("content", "")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


class ShopifyCrawler:
    HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AIVisibilityBot/1.0)"}
    TIMEOUT = 15.0
    _SITEMAP_NS = {"ns": "http://www.sitemaps.org/schemas/sitemap/0.9"}

    def __init__(self, store_url: str):
        self.store_url = store_url.rstrip("/")

    def _fetch_homepage(self, client: httpx.Client) -> str:
        resp = client.get(self.store_url)
        resp.raise_for_status()
        return resp.text

    def _parse_sitemap_urls(self, xml_text: str) -> list[str]:
        root = ET.fromstring(xml_text)
        urls = []
        for loc in root.findall(".//ns:loc", self._SITEMAP_NS):
            if loc.text:
                urls.append(loc.text.strip())
        return urls

    def _fetch_product_json(self, client: httpx.Client, product_url: str) -> dict | None:
        json_url = product_url.rstrip("/") + ".json"
        try:
            resp = client.get(json_url)
            resp.raise_for_status()
            p = resp.json().get("product", {})
        except (httpx.HTTPStatusError, httpx.RequestError, ValueError):
            return None

        variants = [{"price": v.get("price")} for v in p.get("variants", [])]
        images = [img.get("src") for img in p.get("images", [])]
        return {
            "title": p.get("title", ""),
            "body_html": p.get("body_html", ""),
            "handle": p.get("handle", ""),
            "variants": variants,
            "images": images,
            "product_type": p.get("product_type", ""),
            "tags": p.get("tags", []),
        }

    def _resolve_product_sitemap_url(self, client: httpx.Client) -> str | None:
        """Fetch sitemap index and find the product sitemap URL (which may have query params)."""
        try:
            resp = client.get(f"{self.store_url}/sitemap.xml")
            resp.raise_for_status()
            urls = self._parse_sitemap_urls(resp.text)
            for url in urls:
                if "sitemap_products" in url:
                    return url
        except (httpx.HTTPStatusError, httpx.RequestError, ET.ParseError):
            pass
        return None

    def _fetch_products_via_sitemap(self, client: httpx.Client) -> list[dict]:
        sitemap_url = self._resolve_product_sitemap_url(client)
        if not sitemap_url:
            return []

        try:
            resp = client.get(sitemap_url)
            resp.raise_for_status()
            product_urls = self._parse_sitemap_urls(resp.text)[:20]
        except (httpx.HTTPStatusError, httpx.RequestError, ET.ParseError):
            return []

        products = []
        for url in product_urls:
            product = self._fetch_product_json(client, url)
            if product is not None:
                products.append(product)
        return products

    def _parse_html_meta(self, html: str) -> tuple[str, str]:
        parser = _MetaParser()
        parser.feed(html)
        return parser.title.strip(), parser.meta_description.strip()

    def crawl(self) -> dict:
        with httpx.Client(headers=self.HEADERS, timeout=self.TIMEOUT, follow_redirects=True) as client:
            try:
                homepage_html = self._fetch_homepage(client)
            except (httpx.HTTPStatusError, httpx.RequestError) as exc:
                raise RuntimeError(
                    f"Failed to fetch homepage for {self.store_url}: {exc}"
                ) from exc

            store_name, meta_description = self._parse_html_meta(homepage_html)
            products = self._fetch_products_via_sitemap(client)

        return {
            "store_url": self.store_url,
            "store_name": store_name,
            "products": products,
            "homepage_html": homepage_html,
            "meta_description": meta_description,
            "products_source": "sitemap",
        }


if __name__ == "__main__":
    for url in ["https://www.gymshark.com", "https://www.allbirds.com"]:
        print(f"\n--- {url} ---")
        crawler = ShopifyCrawler(url)
        data = crawler.crawl()
        print(f"Store name: {data['store_name']}")
        print(f"Products found: {len(data['products'])}")
        print(f"Source: {data['products_source']}")
        if data["products"]:
            print(f"First product: {data['products'][0]['title']}")
