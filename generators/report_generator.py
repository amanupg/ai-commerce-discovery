import os
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


def _score_color(score: int) -> str:
    if score >= 70:
        return "green"
    if score >= 40:
        return "yellow"
    return "red"


def _dedupe_recommendations(*rec_lists: list[str], limit: int = 8) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for rec_list in rec_lists:
        for r in rec_list:
            if r not in seen:
                seen.add(r)
                result.append(r)
            if len(result) >= limit:
                return result
    return result


class ReportGenerator:
    def __init__(
        self,
        store_data: dict,
        schema_result: dict,
        llms_result: dict,
        content_result: dict,
    ):
        self.store_name = store_data.get("store_name", "Unknown Store")
        self.store_url = store_data.get("store_url", "")
        self.schema_result = schema_result
        self.llms_result = llms_result
        self.content_result = content_result
        self.output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")

    def _compute_overall(self) -> int:
        return int(
            self.schema_result["score"] * 0.4
            + self.llms_result["score"] * 0.3
            + self.content_result["overall_score"] * 0.3
        )

    def _collect_actions(self) -> list[str]:
        return _dedupe_recommendations(
            self.schema_result.get("recommendations", []),
            self.llms_result.get("recommendations", []),
            self.content_result.get("recommendations", []),
        )

    def _print_terminal_report(
        self, overall: int, actions: list[str], generated_files: list[str]
    ) -> None:
        console = Console()

        console.print()
        console.print(Panel(
            f"[bold]{self.store_name}[/bold]\n{self.store_url}",
            title="AI Visibility Audit",
            border_style="blue",
        ))

        color = _score_color(overall)
        console.print()
        console.print(Panel(
            Text(str(overall), style=f"bold {color}", justify="center"),
            title="Overall AI Visibility Score",
            subtitle="out of 100",
            border_style=color,
            width=40,
        ))

        table = Table(show_header=True, header_style="bold")
        table.add_column("Dimension", min_width=20)
        table.add_column("Score", justify="right", min_width=10)

        for label, score in [
            ("Schema Markup", self.schema_result["score"]),
            ("LLMs / AI Access", self.llms_result["score"]),
            ("Content Quality", self.content_result["overall_score"]),
        ]:
            c = _score_color(score)
            table.add_row(label, f"[{c}]{score}/100[/{c}]")

        console.print()
        console.print(table)

        if actions:
            console.print()
            console.print("[bold]Priority Actions:[/bold]")
            for i, action in enumerate(actions, 1):
                console.print(f"  {i}. {action}")

        if generated_files:
            console.print()
            console.print("[bold]Files Generated:[/bold]")
            for f in generated_files:
                console.print(f"  - {Path(f).as_posix()}")

        console.print()

    def _save_markdown(
        self, overall: int, actions: list[str], generated_files: list[str]
    ) -> str:
        os.makedirs(self.output_dir, exist_ok=True)
        report_path = os.path.join(self.output_dir, "audit_report.md")

        lines = [
            f"## AI Visibility Audit: {self.store_name}",
            "",
            f"**Store URL:** {self.store_url}",
            "",
            f"### Overall Score: {overall}/100",
            "",
            "| Dimension | Score |",
            "|-----------|-------|",
            f"| Schema Markup | {self.schema_result['score']}/100 |",
            f"| LLMs / AI Access | {self.llms_result['score']}/100 |",
            f"| Content Quality | {self.content_result['overall_score']}/100 |",
            "",
        ]

        if actions:
            lines.append("### Priority Actions")
            lines.append("")
            for i, action in enumerate(actions, 1):
                lines.append(f"{i}. {action}")
            lines.append("")

        if generated_files:
            lines.append("### Files Generated")
            lines.append("")
            for f in generated_files:
                lines.append(f"- `{Path(f).as_posix()}`")
            lines.append("")

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

        return report_path

    def generate(self, generated_files: list[str] | None = None) -> dict:
        generated_files = generated_files or []
        overall = self._compute_overall()
        actions = self._collect_actions()

        self._print_terminal_report(overall, actions, generated_files)
        report_path = self._save_markdown(overall, actions, generated_files)

        return {"overall_score": overall, "report_path": report_path}


if __name__ == "__main__":
    from crawler.shopify_crawler import ShopifyCrawler
    from analyzers.schema_analyzer import SchemaAnalyzer
    from analyzers.llms_txt_analyzer import LlmsTxtAnalyzer
    from analyzers.content_analyzer import ContentAnalyzer
    from generators.schema_generator import SchemaGenerator
    from generators.llms_txt_generator import LlmsTxtGenerator

    store_data = ShopifyCrawler("https://www.allbirds.com").crawl()

    schema_result = SchemaAnalyzer(store_data["homepage_html"], store_data["products"]).analyze()
    llms_result = LlmsTxtAnalyzer(store_data["store_url"]).analyze()
    content_result = ContentAnalyzer(store_data["products"]).analyze()

    generated_files: list[str] = []
    generated_files.extend(SchemaGenerator(store_data).generate()["files_created"])
    generated_files.extend(LlmsTxtGenerator(store_data).generate()["files_created"])

    result = ReportGenerator(store_data, schema_result, llms_result, content_result).generate(
        generated_files=generated_files,
    )

    print(f"\nOverall score: {result['overall_score']}/100")
    print(f"Report saved: {result['report_path']}")
