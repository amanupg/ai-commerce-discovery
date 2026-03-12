import json

from bs4 import BeautifulSoup


IDEAL_TYPES = {"Product", "Organization", "WebSite", "AggregateRating", "Offer"}

_RECOMMENDATIONS = {
    "Product": "Add Product schema (JSON-LD) to product pages with name, description, image, and offers.",
    "Organization": "Add Organization schema to the homepage with name, logo, url, and sameAs social links.",
    "WebSite": "Add WebSite schema with a SearchAction so search engines can show a sitelinks searchbox.",
    "AggregateRating": "Add AggregateRating schema to product pages to display star ratings in search results.",
    "Offer": "Add Offer schema inside Product markup with price, priceCurrency, and availability.",
}


def _collect_types(obj: dict | list) -> set[str]:
    """Recursively walk a parsed JSON-LD object and collect every @type value."""
    found: set[str] = set()
    if isinstance(obj, dict):
        raw = obj.get("@type")
        if isinstance(raw, str):
            found.add(raw)
        elif isinstance(raw, list):
            found.update(raw)
        for value in obj.values():
            if isinstance(value, (dict, list)):
                found |= _collect_types(value)
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                found |= _collect_types(item)
    return found


class SchemaAnalyzer:
    def __init__(self, homepage_html: str, products: list[dict]):
        self.homepage_html = homepage_html
        self.products = products

    def _extract_jsonld_types(self) -> set[str]:
        soup = BeautifulSoup(self.homepage_html, "html.parser")
        all_types: set[str] = set()
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue
            all_types |= _collect_types(data)
        return all_types

    def analyze(self) -> dict:
        found_types = self._extract_jsonld_types()

        has = {
            "has_product_schema": "Product" in found_types,
            "has_org_schema": bool(found_types & {"Organization", "LocalBusiness"}),
            "has_website_schema": "WebSite" in found_types,
            "has_aggregate_rating": "AggregateRating" in found_types,
            "has_offer_schema": "Offer" in found_types,
        }

        present_count = sum(has.values())
        missing = sorted(IDEAL_TYPES - found_types)
        score = int(present_count / len(IDEAL_TYPES) * 100)

        recommendations = [_RECOMMENDATIONS[t] for t in missing if t in _RECOMMENDATIONS]

        return {
            **has,
            "found_types": sorted(found_types),
            "missing": missing,
            "score": score,
            "recommendations": recommendations,
        }


if __name__ == "__main__":
    from crawler.shopify_crawler import ShopifyCrawler

    data = ShopifyCrawler("https://www.allbirds.com").crawl()
    result = SchemaAnalyzer(data["homepage_html"], data["products"]).analyze()

    print(f"Schema score: {result['score']}/100")
    print(f"Found types:  {result['found_types']}")
    print(f"Missing:      {result['missing']}")
    if result["recommendations"]:
        print("\nRecommendations:")
        for r in result["recommendations"]:
            print(f"  - {r}")
