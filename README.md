# ai-commerce-discovery

A CLI tool that audits any Shopify store's AI discoverability and generates
ready-to-use fix files the merchant can drop straight into their store.

## The Problem

Merchants who built great SEO over years are invisible to AI shopping agents.
ChatGPT, Perplexity, and Claude-powered shopping tools don't rank pages —
they cite structured sources. If your store lacks schema markup, a crawlable
AI permissions file, and semantically rich descriptions, you simply don't exist
to these agents.

This tool makes that gap visible in one command and generates the files to fix it.

## What It Audits

| Dimension | What It Checks | Weight |
|---|---|---|
| Schema Markup | Product, Offer, AggregateRating, Organization, WebSite JSON-LD | 40% |
| LLMs / AI Access | llms.txt, ai.txt, GPTBot/ClaudeBot/PerplexityBot in robots.txt | 30% |
| Content Quality | Description length, specificity, use-case language, no filler phrases | 30% |

## Output Files

All files are saved to `./output/` and are ready to use with no editing required.

| File | Purpose |
|---|---|
| `schema_product_{handle}.json` | JSON-LD Product schema — paste into Shopify product page template |
| `schema_homepage.json` | Organization + WebSite schema — paste into theme.liquid |
| `llms.txt` | AI-readable store summary — upload to store root as `/llms.txt` |
| `robots_ai_snippet.txt` | robots.txt additions to allow GPTBot, ClaudeBot, PerplexityBot |
| `audit_report.md` | Full markdown report with scores and prioritized action items |

## Setup
```bash
git clone https://github.com/YOUR_USERNAME/ai-commerce-discovery.git
cd ai-commerce-discovery
python -m venv venv

# Windows
.\venv\Scripts\Activate.ps1

# Mac/Linux
source venv/bin/activate

pip install -r requirements.txt
```

## Usage
```bash
python main.py audit --url https://www.allbirds.com
```
```bash
python main.py audit --url https://example.myshopify.com --output-dir ./my-output
```

## Sample Output
```
╭─────────────────────────────── AI Visibility Audit ────────────────────────────────╮
│ Allbirds: Comfortable, Sustainable Shoes & Apparel                                 │
│ https://www.allbirds.com                                                           │
╰────────────────────────────────────────────────────────────────────────────────────╯
╭──── Overall AI Visibility Score ─────╮
│                  35                  │
╰───────────── out of 100 ─────────────╯
┏━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Dimension            ┃      Score ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ Schema Markup        │      0/100 │
│ LLMs / AI Access     │     40/100 │
│ Content Quality      │     78/100 │
└──────────────────────┴────────────┘
Priority Actions:
  1. Add Product schema (JSON-LD) to product pages
  2. Add AggregateRating schema to display star ratings to AI agents
  3. Create /llms.txt describing your store for LLMs
  ...
```

Even a well-known brand like Allbirds scores 35/100 — strong content,
but zero schema markup and no AI discovery files.

## Architecture
```
crawler/
  shopify_crawler.py     Sitemap-based product discovery (sitemap_products_1.xml
                         → per-product .json endpoints). More reliable than
                         /products.json which large brands lock down.

analyzers/
  schema_analyzer.py     Parses JSON-LD from homepage HTML, checks for 5 schema types
  llms_txt_analyzer.py   Checks /llms.txt, /ai.txt, and robots.txt bot rules
  content_analyzer.py    Scores product descriptions on 5 content quality signals

generators/
  schema_generator.py    Produces valid schema.org JSON-LD files per product
  llms_txt_generator.py  Generates llms.txt and robots_ai_snippet.txt
  report_generator.py    Rich terminal report + audit_report.md
```

**Key design decisions:**
- Sitemap crawling over `/products.json` — works on stores that lock down the API endpoint
- Per-product `.json` endpoint is always public on Shopify regardless of store settings
- Analyzers are stateless and independently testable — each takes plain data, returns a dict
- Generators write files only, return paths — no side effects beyond output directory
- All network calls use httpx with `follow_redirects=True` and per-request error handling so one blocked endpoint never crashes the pipeline

## Requirements

- Python 3.10+
- Works on any public Shopify store
- No API keys required