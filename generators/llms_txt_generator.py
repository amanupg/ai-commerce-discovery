import os


_ROBOTS_AI_TEMPLATE = """User-agent: GPTBot
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Googlebot-Extended
Allow: /
""".lstrip()


class LlmsTxtGenerator:
    def __init__(self, store_data: dict):
        self.store_data = store_data
        self.store_url = store_data["store_url"]
        self.output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")

    def _build_llms_txt(self) -> str:
        name = self.store_data.get("store_name", "Store")
        meta = self.store_data.get("meta_description", "")
        tagline = meta if meta else f"Discover {name} products"

        lines = [
            f"# {name}",
            "",
            f"> {tagline}",
            "",
            "## Products",
        ]

        products = (self.store_data.get("products") or [])[:10]
        for p in products:
            title = p.get("title", "Untitled")
            handle = p.get("handle", "")
            lines.append(f"- {title}: {self.store_url}/products/{handle}")

        lines += [
            "",
            "## About",
            f"- Homepage: {self.store_url}",
            f"- Search: {self.store_url}/search",
            "",
        ]

        return "\n".join(lines)

    def generate(self) -> dict:
        os.makedirs(self.output_dir, exist_ok=True)
        files_created: list[str] = []

        llms_path = os.path.join(self.output_dir, "llms.txt")
        with open(llms_path, "w", encoding="utf-8") as f:
            f.write(self._build_llms_txt())
        files_created.append(llms_path)

        robots_path = os.path.join(self.output_dir, "robots_ai_snippet.txt")
        with open(robots_path, "w", encoding="utf-8") as f:
            f.write(_ROBOTS_AI_TEMPLATE)
        files_created.append(robots_path)

        return {"files_created": files_created}


if __name__ == "__main__":
    from crawler.shopify_crawler import ShopifyCrawler

    data = ShopifyCrawler("https://www.allbirds.com").crawl()
    result = LlmsTxtGenerator(data).generate()

    print("Files created:")
    for path in result["files_created"]:
        print(f"  {path}")

    llms_path = result["files_created"][0]
    print(f"\nFirst 10 lines of {os.path.basename(llms_path)}:")
    with open(llms_path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= 10:
                break
            print(f"  {line.rstrip()}")
