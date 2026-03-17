"""
research_topic.py
-----------------
Takes a topic string, runs targeted Tavily searches, and saves structured
research findings to .tmp/research_<slug>.json

Usage:
    python tools/research_topic.py "AI in healthcare 2025"
    python tools/research_topic.py "AI in healthcare 2025" --queries 8
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()

MAX_QUERIES = 7
RESULTS_PER_QUERY = 5


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    return text[:60]


def build_queries(topic: str) -> list[str]:
    """Build a set of targeted search queries from the topic, recency-first."""
    year = datetime.now().year
    return [
        f"{topic} breaking news today",
        f"{topic} latest updates this week",
        f"{topic} news {year}",
        f"{topic} what happened",
        f"{topic} analysis {year}",
        f"{topic} key developments",
        f"{topic} expert reaction",
    ]


def run_research(topic: str, max_queries: int = MAX_QUERIES) -> dict:
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("ERROR: TAVILY_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    client = TavilyClient(api_key=api_key)
    queries = build_queries(topic)[:max_queries]

    print(f"\nResearching: {topic!r}")
    print(f"Running {len(queries)} queries...\n")

    findings = []
    key_stats = []
    notable_quotes = []
    seen_urls = set()

    for i, query in enumerate(queries, 1):
        print(f"  [{i}/{len(queries)}] {query}")
        try:
            response = client.search(
                query=query,
                search_depth="advanced",
                max_results=RESULTS_PER_QUERY,
                include_answer=True,
                days=7,  # Only return results from the last 7 days
            )
        except Exception as e:
            print(f"    WARNING: Query failed — {e}", file=sys.stderr)
            continue

        # Top-level answer summary
        if response.get("answer"):
            findings.append({
                "type": "summary",
                "query": query,
                "content": response["answer"],
                "source_url": None,
                "date": None,
            })

        # Individual result articles
        for result in response.get("results", []):
            url = result.get("url", "")
            if url in seen_urls:
                continue
            seen_urls.add(url)

            content = result.get("content", "").strip()

            # Heuristic: pull out lines that look like stats
            for line in content.split("."):
                line = line.strip()
                if any(c in line for c in ["%", "$", " billion", " million", " trillion"]) and len(line) > 20:
                    key_stats.append({"stat": line, "source": url})

            # Heuristic: pull quoted text
            quotes = re.findall(r'"([^"]{40,200})"', content)
            for q in quotes:
                notable_quotes.append({"quote": q, "source": url})

            findings.append({
                "type": "article",
                "title": result.get("title", ""),
                "content": content[:800],
                "source_url": url,
                "published_date": result.get("published_date"),
            })

    # Deduplicate stats and quotes
    seen_stats = set()
    deduped_stats = []
    for s in key_stats:
        if s["stat"] not in seen_stats:
            seen_stats.add(s["stat"])
            deduped_stats.append(s)

    output = {
        "topic": topic,
        "slug": slugify(topic),
        "researched_at": datetime.now().isoformat(),
        "queries_run": queries,
        "total_sources": len(seen_urls),
        "findings": findings,
        "key_stats": deduped_stats[:15],
        "notable_quotes": notable_quotes[:8],
    }

    return output


def save_results(data: dict, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    slug = data["slug"]
    output_path = output_dir / f"research_{slug}.json"
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Research a topic using Tavily")
    parser.add_argument("topic", help="The newsletter topic to research")
    parser.add_argument("--queries", type=int, default=MAX_QUERIES, help="Number of search queries to run (default: 7)")
    args = parser.parse_args()

    base_dir = Path(__file__).parent.parent
    tmp_dir = base_dir / ".tmp"

    data = run_research(args.topic, max_queries=args.queries)

    output_path = save_results(data, tmp_dir)

    print(f"\n[OK] Research complete")
    print(f"  Sources collected: {data['total_sources']}")
    print(f"  Key stats found:   {len(data['key_stats'])}")
    print(f"  Notable quotes:    {len(data['notable_quotes'])}")
    print(f"  Saved to:          {output_path}")
    print(f"\nNext step: run tools/generate_infographics.py \"{data['slug']}\"")


if __name__ == "__main__":
    main()
