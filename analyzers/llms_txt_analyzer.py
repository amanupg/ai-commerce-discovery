import httpx


AI_BOTS = ["GPTBot", "ClaudeBot", "PerplexityBot", "Googlebot-Extended"]

_RECOMMENDATIONS = {
    "llms_txt": "Create a /llms.txt file describing your store, products, and policies in plain text for LLMs.",
    "ai_txt": "Create an /ai.txt file with AI-specific permissions and preferred content summaries.",
    "blocked_bots": "Unblock {bots} in robots.txt to allow AI-powered search engines to index your content.",
}


def _parse_blocked_bots(robots_text: str) -> list[str]:
    """Parse robots.txt and return AI bots that have a blanket Disallow: / rule."""
    blocked: set[str] = set()
    current_agents: list[str] = []
    in_group = False

    for raw_line in robots_text.splitlines():
        line = raw_line.split("#", 1)[0].strip()

        if not line:
            current_agents = []
            in_group = False
            continue

        if line.lower().startswith("user-agent:"):
            if in_group:
                current_agents = []
            agent = line.split(":", 1)[1].strip()
            current_agents.append(agent)
            in_group = False
        elif line.lower().startswith("disallow:"):
            in_group = True
            path = line.split(":", 1)[1].strip()
            if path == "/":
                for agent in current_agents:
                    if agent in AI_BOTS:
                        blocked.add(agent)
        else:
            in_group = True

    return sorted(blocked)


class LlmsTxtAnalyzer:
    TIMEOUT = 10.0
    HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AIVisibilityBot/1.0)"}

    def __init__(self, store_url: str):
        self.store_url = store_url.rstrip("/")

    def _check_url_exists(self, client: httpx.Client, path: str) -> bool:
        try:
            resp = client.get(f"{self.store_url}{path}")
            return resp.status_code == 200
        except httpx.RequestError:
            return False

    def _fetch_robots_txt(self, client: httpx.Client) -> str | None:
        try:
            resp = client.get(f"{self.store_url}/robots.txt")
            if resp.status_code == 200:
                return resp.text
        except httpx.RequestError:
            pass
        return None

    def analyze(self) -> dict:
        with httpx.Client(headers=self.HEADERS, timeout=self.TIMEOUT, follow_redirects=True) as client:
            has_llms_txt = self._check_url_exists(client, "/llms.txt")
            has_ai_txt = self._check_url_exists(client, "/ai.txt")

            robots_text = self._fetch_robots_txt(client)
            blocked_bots = _parse_blocked_bots(robots_text) if robots_text else []

        allows_all = len(blocked_bots) == 0
        score = (40 if has_llms_txt else 0) + (20 if has_ai_txt else 0) + (40 if allows_all else 0)

        recommendations: list[str] = []
        if not has_llms_txt:
            recommendations.append(_RECOMMENDATIONS["llms_txt"])
        if not has_ai_txt:
            recommendations.append(_RECOMMENDATIONS["ai_txt"])
        if blocked_bots:
            recommendations.append(
                _RECOMMENDATIONS["blocked_bots"].format(bots=", ".join(blocked_bots))
            )

        return {
            "has_llms_txt": has_llms_txt,
            "has_ai_txt": has_ai_txt,
            "blocked_bots": blocked_bots,
            "allows_all_ai_bots": allows_all,
            "score": score,
            "recommendations": recommendations,
        }


if __name__ == "__main__":
    import json

    result = LlmsTxtAnalyzer("https://www.allbirds.com").analyze()
    print(json.dumps(result, indent=2))
