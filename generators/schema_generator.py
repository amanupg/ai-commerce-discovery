import json
import os

from bs4 import BeautifulSoup


def _strip_html(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


class SchemaGenerator:
    def __init__(self, store_data: dict):
        self.store_data = store_data
        self.store_url = store_data["store_url"]
        self.output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")

    def _build_product_schema(self, product: dict) -> dict:
        schema: dict = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": product.get("title", ""),
            "description": _strip_html(product.get("body_html") or ""),
            "url": f"{self.store_url}/products/{product.get('handle', '')}",
            "sku": product.get("handle", ""),
        }

        images = product.get("images") or []
        if images:
            schema["image"] = images[0]

        variants = product.get("variants") or []
        if variants:
            schema["offers"] = {
                "@type": "Offer",
                "price": str(variants[0].get("price", "0")),
                "priceCurrency": "USD",
                "availability": "https://schema.org/InStock",
            }

        return schema

    def _build_homepage_schemas(self) -> list[dict]:
        return [
            {
                "@context": "https://schema.org",
                "@type": "Organization",
                "name": self.store_data.get("store_name", ""),
                "url": self.store_url,
                "description": self.store_data.get("meta_description", ""),
            },
            {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": self.store_data.get("store_name", ""),
                "url": self.store_url,
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": f"{self.store_url}/search?q={{search_term_string}}",
                    "query-input": "required name=search_term_string",
                },
            },
        ]

    def _write_json(self, path: str, data: dict | list) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def generate(self) -> dict:
        os.makedirs(self.output_dir, exist_ok=True)
        files_created: list[str] = []

        homepage_path = os.path.join(self.output_dir, "schema_homepage.json")
        self._write_json(homepage_path, self._build_homepage_schemas())
        files_created.append(homepage_path)

        products = self.store_data.get("products") or []
        for product in products:
            handle = product.get("handle", "unknown")
            path = os.path.join(self.output_dir, f"schema_product_{handle}.json")
            self._write_json(path, self._build_product_schema(product))
            files_created.append(path)

        return {
            "files_created": files_created,
            "product_count": len(products),
        }


if __name__ == "__main__":
    from crawler.shopify_crawler import ShopifyCrawler

    data = ShopifyCrawler("https://www.allbirds.com").crawl()
    result = SchemaGenerator(data).generate()

    print(f"Files created: {len(result['files_created'])}")
    print(f"Products: {result['product_count']}")
    if result["files_created"]:
        print(f"First file: {result['files_created'][0]}")
