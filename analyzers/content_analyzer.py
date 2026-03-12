import re

from bs4 import BeautifulSoup


_SPECIFICITY_RE = re.compile(
    r"\d+\s*(?:oz|ml|cm|mm|in|inch|inches|ft|lb|lbs|kg|g|%)"
    r"|(?:leather|cotton|wool|silk|polyester|nylon|linen|denim|suede|mesh|foam|rubber)",
    re.IGNORECASE,
)

_USE_CASE_RE = re.compile(
    r"perfect for|ideal for|designed for|great for|made for|built for",
    re.IGNORECASE,
)

_GENERIC_PHRASES = [
    "high quality", "premium", "best in class",
    "amazing", "excellent", "superior",
]


def _strip_html(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


def _score_product(product: dict) -> dict:
    body_html = product.get("body_html") or ""
    clean_text = _strip_html(body_html) if body_html else ""
    gaps: list[str] = []
    score = 0

    if len(clean_text) > 150:
        score += 20
    else:
        gaps.append(f"Description too short ({len(clean_text)} chars, need >150)")

    if _SPECIFICITY_RE.search(clean_text):
        score += 20
    else:
        gaps.append("No specific measurements, materials, or quantities mentioned")

    if _USE_CASE_RE.search(clean_text):
        score += 20
    else:
        gaps.append("Missing use-case language (e.g. 'perfect for', 'designed for')")

    generic_count = sum(1 for p in _GENERIC_PHRASES if p in clean_text.lower())
    if generic_count < 3:
        score += 20
    else:
        gaps.append(f"Too many generic buzzwords ({generic_count} found)")

    variants = product.get("variants") or []
    has_price = any(
        float(v.get("price", 0) or 0) > 0 for v in variants
    )
    if has_price:
        score += 20
    else:
        gaps.append("No variant with a non-zero price")

    return {
        "title": product.get("title", ""),
        "handle": product.get("handle", ""),
        "score": score,
        "gaps": gaps,
    }


class ContentAnalyzer:
    def __init__(self, products: list[dict]):
        self.products = products

    def analyze(self) -> dict:
        product_scores = [_score_product(p) for p in self.products]

        if product_scores:
            overall_score = sum(ps["score"] for ps in product_scores) // len(product_scores)
        else:
            overall_score = 0

        all_gaps: dict[str, int] = {}
        for ps in product_scores:
            for gap in ps["gaps"]:
                key = gap.split("(")[0].strip()
                all_gaps[key] = all_gaps.get(key, 0) + 1

        total = len(product_scores) or 1
        recommendations: list[str] = []
        for gap_prefix, count in sorted(all_gaps.items(), key=lambda x: -x[1]):
            pct = int(count / total * 100)
            recommendations.append(f"{pct}% of products: {gap_prefix}.")

        return {
            "product_scores": product_scores,
            "overall_score": overall_score,
            "recommendations": recommendations,
        }


if __name__ == "__main__":
    from crawler.shopify_crawler import ShopifyCrawler

    data = ShopifyCrawler("https://www.allbirds.com").crawl()
    result = ContentAnalyzer(data["products"]).analyze()

    print(f"Overall content score: {result['overall_score']}/100")
    print(f"Products analyzed: {len(result['product_scores'])}")

    if result["recommendations"]:
        print("\nTop recommendations:")
        for r in result["recommendations"]:
            print(f"  - {r}")

    bottom_3 = sorted(result["product_scores"], key=lambda x: x["score"])[:3]
    if bottom_3:
        print("\n3 lowest-scoring products:")
        for p in bottom_3:
            print(f"  [{p['score']}/100] {p['title']}")
            for g in p["gaps"]:
                print(f"           - {g}")
