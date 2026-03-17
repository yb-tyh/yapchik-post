"""
weekly_brainstorm.py
--------------------
Researches current Jewish/Israeli news and generates 5 meme ideas with
ready-to-paste Gemini image generation prompts.

Usage:
    py tools/weekly_brainstorm.py
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from research_topic import run_research

load_dotenv()

TOPICS = ["jewish news this week", "israel news this week"]


def generate_meme_ideas(research_data: dict, client: OpenAI) -> list[dict]:
    today = datetime.now().strftime("%B %d, %Y")

    findings = []
    for f in research_data.get("findings", [])[:20]:
        title = f.get("title", "")
        content = f.get("content", "")[:300]
        date = f.get("published_date", "")
        if title or content:
            findings.append({"title": title, "content": content, "date": date})

    prompt = f"""Today is {today}. You are the editor of The Yapchik Post — a weekly humor newsletter for religious English-speaking Jews (Modern Orthodox, Haredi, Religious Zionist, Yeshivish).

Here are this week's top news stories:
{json.dumps(findings, indent=2)}

Generate 5 meme ideas for the newsletter. For each, pick a well-known meme format and apply it to a specific current news story — not generic, actually about something that happened this week.

Rules:
- Deadpan, understated humor. Not try-hard.
- No exclamation points. No emoji.
- The caption should read like something a person would actually say, not a joke setup.
- The Gemini prompt should describe the image in enough detail to generate it — include meme format, text overlays, visual style, the specific news reference.

Return JSON only:
[
  {{
    "concept": "One sentence: what the meme shows and why it's funny",
    "meme_format": "Name of the meme template (e.g. This is Fine, Drake, Distracted Boyfriend)",
    "caption": "Deadpan one-liner for the newsletter. No exclamation points.",
    "gemini_prompt": "Detailed image generation prompt to paste into Gemini. Describe the meme format, what text appears on each panel/section, the specific current event being referenced, and the visual style."
  }}
]"""

    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
    response = client.chat.completions.create(
        model=model,
        max_tokens=2500,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return json.loads(raw)


def main():
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("ERROR: OPENROUTER_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    base_dir = Path(__file__).parent.parent
    tmp_dir = base_dir / ".tmp"
    tmp_dir.mkdir(exist_ok=True)

    client = OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")

    print("\nResearching current Jewish/Israeli news...")
    all_findings = []
    all_stats = []

    for topic in TOPICS:
        data = run_research(topic, max_queries=5)
        all_findings.extend(data.get("findings", []))
        all_stats.extend(data.get("key_stats", []))

    combined = {
        "topic": "Jewish and Israeli news this week",
        "findings": all_findings,
        "key_stats": all_stats[:15],
    }

    print("\nGenerating meme ideas...")
    ideas = generate_meme_ideas(combined, client)

    date_str = datetime.now().strftime("%Y-%m-%d")
    ideas_path = tmp_dir / f"meme_ideas_{date_str}.json"
    ideas_path.write_text(json.dumps(ideas, indent=2, ensure_ascii=False), encoding="utf-8")

    sep = "-" * 62
    print(f"\n{'=' * 62}")
    print(f"  THE YAPCHIK POST — WEEKLY MEME IDEAS  ({date_str})")
    print(f"{'=' * 62}")

    for i, idea in enumerate(ideas, 1):
        print(f"\nIDEA {i}: {idea.get('concept', '')}")
        print(sep)
        print(f"Format:  {idea.get('meme_format', '')}")
        print(f"Caption: {idea.get('caption', '')}")
        print(f"\n  -- GEMINI PROMPT (paste into gemini.google.com) --")
        print(f"\n  {idea.get('gemini_prompt', '')}")
        print()

    print(f"{'=' * 62}")
    print(f"\n[OK] Saved to: {ideas_path}")
    print(f"\nNext steps:")
    print(f"  1. Pick your favourite idea(s)")
    print(f"  2. Paste the Gemini prompt into gemini.google.com -> image generation")
    print(f"  3. Download the image")
    print(f"  4. Give the image to Claude: py tools/build_newsletter.py <slug> --meme <path>")


if __name__ == "__main__":
    main()
