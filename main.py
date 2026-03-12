import sys
import io

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from crawler.shopify_crawler import ShopifyCrawler
from analyzers.schema_analyzer import SchemaAnalyzer
from analyzers.llms_txt_analyzer import LlmsTxtAnalyzer
from analyzers.content_analyzer import ContentAnalyzer
from generators.schema_generator import SchemaGenerator
from generators.llms_txt_generator import LlmsTxtGenerator
from generators.report_generator import ReportGenerator

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
console = Console()


@click.group()
def cli():
    pass


@cli.command()
@click.option("--url", prompt="Store URL", help="Shopify store URL to audit.")
@click.option("--output-dir", default="./output", help="Directory for generated files.")
def audit(url: str, output_dir: str):
    """Run a full AI visibility audit on a Shopify store."""
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:

        task = progress.add_task("Crawling store...", total=None)
        store_data = ShopifyCrawler(url).crawl()
        product_count = len(store_data.get("products", []))

        if product_count == 0:
            progress.stop()
            console.print("[yellow]Warning: 0 products found — continuing with homepage-only audit.[/yellow]")
            progress.start()

        progress.update(task, description="Analyzing schemas...")
        schema_result = SchemaAnalyzer(store_data["homepage_html"], store_data["products"]).analyze()

        progress.update(task, description="Analyzing AI access...")
        llms_result = LlmsTxtAnalyzer(store_data["store_url"]).analyze()

        progress.update(task, description="Analyzing content...")
        content_result = ContentAnalyzer(store_data["products"]).analyze()

        progress.update(task, description="Generating schemas...")
        schema_gen = SchemaGenerator(store_data)
        schema_gen.output_dir = output_dir
        schema_files = schema_gen.generate()["files_created"]

        progress.update(task, description="Generating llms.txt...")
        llms_gen = LlmsTxtGenerator(store_data)
        llms_gen.output_dir = output_dir
        llms_files = llms_gen.generate()["files_created"]

        generated_files = schema_files + llms_files

        progress.update(task, description="Generating report...")

    report_gen = ReportGenerator(store_data, schema_result, llms_result, content_result)
    report_gen.output_dir = output_dir
    report_gen.generate(generated_files=generated_files)


if __name__ == "__main__":
    cli()
