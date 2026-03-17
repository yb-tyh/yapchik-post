"""
build_newsletter.py
-------------------
Takes newsletter content (as JSON) + SVG infographics, fills the MJML template,
compiles it to email-safe HTML, and saves the final output.

Usage:
    python tools/build_newsletter.py "<slug>"

The script looks for:
  - .tmp/research_<slug>.json        (from research_topic.py)
  - .tmp/infographics_<slug>/        (from generate_infographics.py)
  - .tmp/content_<slug>.json         (you create this, or the script will prompt Claude to make it)

Output:
  - newsletters/YYYY-MM-DD-<slug>/index.html
  - newsletters/YYYY-MM-DD-<slug>/plain.txt
  - newsletters/YYYY-MM-DD-<slug>/content.json
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

NEWSLETTER_NAME = "The Yapchik Post"
WEBSITE_URL = "https://yourdomain.com"
MAILING_ADDRESS = "123 Main Street, Your City, ST 00000"


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    return text[:60]


def rank_stories_by_relevance(research_data: dict, client: OpenAI) -> list[dict]:
    """Use LLM to pick the 3 most current and relevant stories from research findings."""
    today = datetime.now().strftime("%B %d, %Y")
    findings_summary = []
    for f in research_data.get("findings", [])[:20]:
        findings_summary.append({
            "title": f.get("title", ""),
            "date": f.get("published_date", "unknown"),
            "excerpt": f.get("content", "")[:300],
            "source": f.get("source_url", ""),
        })

    prompt = f"""Today is {today}. Below are news articles collected about: {research_data['topic']}

ARTICLES:
{json.dumps(findings_summary, indent=2)}

Your job: pick the 3 most newsworthy stories to cover in today's newsletter.
Prioritize: (1) most recent, (2) still unresolved/ongoing, (3) most impactful.
Deprioritize: old events that are settled/over, background context, analysis of past events.

For each chosen story, write a 1-sentence summary of what happened and why it matters now.

Return JSON only:
[
  {{"story_summary": "...", "why_relevant_now": "...", "source_url": "..."}},
  {{"story_summary": "...", "why_relevant_now": "...", "source_url": "..."}},
  {{"story_summary": "...", "why_relevant_now": "...", "source_url": "..."}}
]"""

    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
    response = client.chat.completions.create(
        model=model,
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return json.loads(raw)


def generate_content_with_claude(research_data: dict, client: OpenAI) -> dict:
    """Ask Claude to synthesize research into structured newsletter content."""
    print("  Ranking stories by relevance...")
    top_stories = rank_stories_by_relevance(research_data, client)
    for i, s in enumerate(top_stories, 1):
        print(f"    Story {i}: {s['story_summary'][:80]}...")

    print("  Writing newsletter content...")

    today = datetime.now().strftime("%B %d, %Y")
    stories_text = "\n".join(
        f"STORY {i}: {s['story_summary']}\nWhy relevant now: {s['why_relevant_now']}\nSource: {s['source_url']}"
        for i, s in enumerate(top_stories, 1)
    )

    # Include full research for stats/quotes the model can draw on
    all_stats = research_data.get("key_stats", [])[:8]
    stats_text = "\n".join(f"- {s['stat']}" for s in all_stats) if all_stats else "No specific stats found."

    prompt = f"""Today is {today}. You are writing The Yapchik Post — a weekly newsletter for religious English-speaking Jews (Modern Orthodox, Haredi, Religious Zionist, Yeshivish), both in Israel and diaspora.

The newsletter is funny. Not try-hard funny. Not "look how Jewish I am" funny. Just honest, dry, and sharp — like the funniest person at your Shabbos table who also happens to actually know what's going on.

TONE EXAMPLES:
Good: "Iran launched another round of missiles at Israel last night. The kids ran to the miklat again. Someone's four-year-old brought a stuffed dinosaur, which is as valid a defense system as anything the UN has proposed."
Good (stam headline): "Iran's supreme leader issued a statement calling Israel's response 'disproportionate.' Iran had fired 300 missiles. The world is still workshopping what proportionate looks like."
Bad: "When bombs drop, who's making dinner?! Only in Israel! LOL"
Bad: "As the great Rashi once said... (now let's apply this to current events)"

Rules:
- No exclamation points except in direct quotes.
- No emoji.
- Do not signal the joke. Trust the reader to get it.
- Family-friendly. No vulgarity.
- No mussar. Not a shiur.
- Use Yiddish/Hebrew when it fits naturally. Do not explain the terms.

TODAY'S TOP STORIES:
{stories_text}

ADDITIONAL STATS/DATA:
{stats_text}

Return a JSON object with exactly these keys:
{{
  "issue_tagline": "8-12 word headline for this issue. Dry and specific.",
  "preview_text": "Email preview text, 80-100 chars. Should make the reader curious or smile.",
  "stam_headlines": [
    "Real event from the research, written as a dry one-liner (25-45 words). No setup/punchline structure — just state it deadpan.",
    "Same format.",
    "Same format."
  ],
  "intro_paragraph": "2-3 sentences. Opens the issue. First-person. Sets the scene without over-explaining.",
  "sections": [
    {{
      "headline": "Section headline — specific, can be wry, 5-10 words",
      "body": "5-6 sentences. Covers this story using real facts. Written in the voice above. Weave in lived experience (sirens, miklat, kids home, everyone tired) where it fits naturally — not forced.",
      "stat": "One real stat or dry observation that lands as a punchline",
      "source": "Publication name only"
    }}
  ],
  "big_number": "A number from the research that stops you cold",
  "big_number_context": "1-2 sentences. Dry. Real.",
  "takeaways": [
    "One sentence. Can be wry.",
    "One sentence.",
    "One sentence."
  ],
  "closing_signoff": "One line. Something a friend says at the end of a long story. Yiddish/Hebrew/English mix is fine.",
  "subject_lines": [
    "Under 55 chars. Dry or curious.",
    "Under 55 chars. Different angle.",
    "Under 55 chars. Bold or wry."
  ],
  "read_time": 5
}}

Write exactly 3 sections. Return ONLY the JSON, no markdown fences."""

    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    return json.loads(raw)


def print_draft(content: dict) -> None:
    """Print a readable preview of the newsletter content for review."""
    sep = "-" * 60
    print(f"\n{'=' * 60}")
    print("  YAPCHIK POST — DRAFT PREVIEW")
    print(f"{'=' * 60}\n")
    print(f"TAGLINE: {content.get('issue_tagline', '')}")
    print(f"PREVIEW: {content.get('preview_text', '')}\n")
    print("STAM SOME HEADLINES")
    print(sep)
    for h in content.get("stam_headlines", []):
        print(f"  > {h}\n")
    print("INTRO")
    print(sep)
    print(content.get("intro_paragraph", ""))
    print()
    for i, s in enumerate(content.get("sections", []), 1):
        print(f"SECTION {i}: {s.get('headline', '').upper()}")
        print(sep)
        print(s.get("body", ""))
        print(f"\n  [{s.get('stat', '')}]")
        print(f"  Source: {s.get('source', '')}\n")
    print("BY THE NUMBERS")
    print(sep)
    print(f"  {content.get('big_number', '')} — {content.get('big_number_context', '')}\n")
    print("KEY TAKEAWAYS")
    print(sep)
    for t in content.get("takeaways", []):
        print(f"  - {t}")
    print(f"\n{content.get('closing_signoff', '')}\n")
    print("SUBJECT LINE OPTIONS")
    print(sep)
    for i, s in enumerate(content.get("subject_lines", []), 1):
        print(f"  {i}. {s}")
    print(f"\n{'=' * 60}")


def fill_template(template_text: str, content: dict, svgs: list[str], issue_date: str, slug: str) -> str:
    """Replace all {{PLACEHOLDER}} tokens in the MJML template."""
    sections = content.get("sections", [{}] * 3)
    while len(sections) < 3:
        sections.append({"headline": "", "body": "", "stat": "", "source": ""})

    stam = content.get("stam_headlines", ["", "", ""])
    takeaways = content.get("takeaways", ["", "", ""])
    subjects = content.get("subject_lines", ["", "", ""])

    replacements = {
        "NEWSLETTER_TITLE": f"{NEWSLETTER_NAME} — {content.get('issue_tagline', '')}",
        "NEWSLETTER_NAME": NEWSLETTER_NAME,
        "PREVIEW_TEXT": content.get("preview_text", ""),
        "ISSUE_TAGLINE": content.get("issue_tagline", ""),
        "ISSUE_DATE": issue_date,
        "READ_TIME": str(content.get("read_time", 5)),
        "STAM_HEADLINE_1": stam[0] if len(stam) > 0 else "",
        "STAM_HEADLINE_2": stam[1] if len(stam) > 1 else "",
        "STAM_HEADLINE_3": stam[2] if len(stam) > 2 else "",
        "INTRO_PARAGRAPH": content.get("intro_paragraph", ""),
        "INFOGRAPHIC_1_SVG": svgs[0] if len(svgs) > 0 else "",
        "INFOGRAPHIC_2_SVG": svgs[1] if len(svgs) > 1 else "",
        "INFOGRAPHIC_3_SVG": svgs[2] if len(svgs) > 2 else "",
        "SECTION_1_HEADLINE": sections[0].get("headline", ""),
        "SECTION_1_BODY": sections[0].get("body", ""),
        "SECTION_1_STAT": sections[0].get("stat", ""),
        "SECTION_1_SOURCE": sections[0].get("source", ""),
        "SECTION_2_HEADLINE": sections[1].get("headline", ""),
        "SECTION_2_BODY": sections[1].get("body", ""),
        "SECTION_2_STAT": sections[1].get("stat", ""),
        "SECTION_2_SOURCE": sections[1].get("source", ""),
        "SECTION_3_HEADLINE": sections[2].get("headline", ""),
        "SECTION_3_BODY": sections[2].get("body", ""),
        "SECTION_3_STAT": sections[2].get("stat", ""),
        "SECTION_3_SOURCE": sections[2].get("source", ""),
        "BIG_NUMBER": content.get("big_number", ""),
        "BIG_NUMBER_CONTEXT": content.get("big_number_context", ""),
        "TAKEAWAY_1": takeaways[0] if len(takeaways) > 0 else "",
        "TAKEAWAY_2": takeaways[1] if len(takeaways) > 1 else "",
        "TAKEAWAY_3": takeaways[2] if len(takeaways) > 2 else "",
        "CLOSING_SIGNOFF": content.get("closing_signoff", ""),
        "SUBJECT_1": subjects[0] if len(subjects) > 0 else "",
        "SUBJECT_2": subjects[1] if len(subjects) > 1 else "",
        "SUBJECT_3": subjects[2] if len(subjects) > 2 else "",
        "WEB_VERSION_URL": f"{WEBSITE_URL}/newsletters/{slug}",
        "UNSUBSCRIBE_URL": f"{WEBSITE_URL}/unsubscribe",
        "WEBSITE_URL": WEBSITE_URL,
        "MAILING_ADDRESS": MAILING_ADDRESS,
    }

    result = template_text
    for key, value in replacements.items():
        result = result.replace("{{" + key + "}}", str(value))

    return result


def compile_mjml(mjml_text: str, output_html_path: Path) -> bool:
    """Compile MJML to HTML using the npx mjml command."""
    # Write MJML to a temp file
    tmp_mjml = output_html_path.parent / "_newsletter_compile.mjml"
    tmp_mjml.write_text(mjml_text, encoding="utf-8")

    try:
        result = subprocess.run(
            f'npx mjml "{tmp_mjml}" -o "{output_html_path}"',
            capture_output=True,
            text=True,
            timeout=60,
            shell=True,  # Required on Windows to resolve .cmd files
        )
        tmp_mjml.unlink(missing_ok=True)

        if result.returncode != 0:
            print(f"\nMJML compilation error:\n{result.stderr}", file=sys.stderr)
            return False

        return True

    except FileNotFoundError:
        tmp_mjml.unlink(missing_ok=True)
        print("\nERROR: 'npx' not found. Install Node.js from https://nodejs.org/", file=sys.stderr)
        print("Then run: npm install -g mjml", file=sys.stderr)
        return False
    except subprocess.TimeoutExpired:
        tmp_mjml.unlink(missing_ok=True)
        print("\nERROR: MJML compilation timed out.", file=sys.stderr)
        return False


def generate_plain_text(content: dict) -> str:
    """Generate a plain-text version of the newsletter."""
    lines = []
    lines.append(content.get("issue_tagline", "").upper())
    lines.append("=" * 60)
    lines.append("")

    stam = content.get("stam_headlines", [])
    if stam:
        lines.append("STAM SOME HEADLINES")
        lines.append("-" * 40)
        for h in stam:
            lines.append(f"• {h}")
        lines.append("")

    lines.append(content.get("intro_paragraph", ""))
    lines.append("")

    for i, section in enumerate(content.get("sections", []), 1):
        lines.append(f"{i}. {section.get('headline', '').upper()}")
        lines.append("-" * 40)
        lines.append(section.get("body", ""))
        if section.get("stat"):
            lines.append(f"\n-> {section['stat']}")
        if section.get("source"):
            lines.append(f"   Source: {section['source']}")
        lines.append("")

    lines.append("BY THE NUMBERS")
    lines.append("-" * 40)
    lines.append(f"{content.get('big_number', '')} — {content.get('big_number_context', '')}")
    lines.append("")

    lines.append("KEY TAKEAWAYS")
    lines.append("-" * 40)
    for takeaway in content.get("takeaways", []):
        lines.append(f"• {takeaway}")
    lines.append("")
    if content.get("closing_signoff"):
        lines.append(content["closing_signoff"])
        lines.append("")
    lines.append("-" * 60)
    lines.append(f"Unsubscribe: {WEBSITE_URL}/unsubscribe")
    lines.append(MAILING_ADDRESS)

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Build newsletter HTML from research and infographics")
    parser.add_argument("slug", help="Topic slug (from research_topic.py output)")
    parser.add_argument("--open", action="store_true", help="Open the HTML file in browser when done")
    parser.add_argument("--draft", action="store_true", help="Generate and print content only — no HTML build")
    parser.add_argument("--meme", help="Path to a meme image (PNG/JPG) to use as infographic 1")
    parser.add_argument("--meme-caption", default="", help="Caption for the meme image")
    args = parser.parse_args()

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("ERROR: OPENROUTER_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    base_dir = Path(__file__).parent.parent
    tmp_dir = base_dir / ".tmp"
    template_path = base_dir / "templates" / "newsletter.mjml"

    # Load research
    research_path = tmp_dir / f"research_{args.slug}.json"
    if not research_path.exists():
        print(f"ERROR: Research file not found: {research_path}", file=sys.stderr)
        sys.exit(1)
    research_data = json.loads(research_path.read_text(encoding="utf-8"))
    print(f"\nBuilding newsletter for: {research_data['topic']!r}")

    # Load or generate content
    content_path = tmp_dir / f"content_{args.slug}.json"
    if content_path.exists():
        print("  Loading existing content from .tmp/")
        content = json.loads(content_path.read_text(encoding="utf-8"))
    else:
        client = OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        content = generate_content_with_claude(research_data, client)
        content_path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  Content saved to {content_path.name}")

    if args.draft:
        print_draft(content)
        print("\nDraft review complete. Run without --draft to build the full HTML.")
        return

    # Load SVGs
    svg_dir = tmp_dir / f"infographics_{args.slug}"
    svgs = []
    if svg_dir.exists():
        for i in range(1, 4):
            svg_file = svg_dir / f"infographic_{i}.svg"
            if svg_file.exists():
                svgs.append(svg_file.read_text(encoding="utf-8"))
    while len(svgs) < 3:
        svgs.append(f'<svg width="600" height="80" xmlns="http://www.w3.org/2000/svg"><rect width="600" height="80" fill="#f0f4ff"/><text x="50%" y="50%" text-anchor="middle" dominant-baseline="middle" font-family="Arial" fill="#888">[Infographic placeholder]</text></svg>')

    # If a meme image was provided, replace infographic 1 with it
    if args.meme:
        meme_path = Path(args.meme)
        if not meme_path.exists():
            print(f"ERROR: Meme file not found: {meme_path}", file=sys.stderr)
            sys.exit(1)
        ext = meme_path.suffix.lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        b64 = base64.b64encode(meme_path.read_bytes()).decode("utf-8")
        caption_html = f'<p style="font-family:Georgia, serif;font-size:13px;color:#888888;margin:8px 0 0 0;text-align:center;">{args.meme_caption}</p>' if args.meme_caption else ""
        svgs[0] = f'<div style="text-align:center;"><img src="data:{mime};base64,{b64}" alt="Meme" style="max-width:500px;width:100%;display:block;margin:0 auto;border-radius:4px;" />{caption_html}</div>'
        print(f"  Using meme image: {meme_path.name}")

    print(f"  Loaded {len([s for s in svgs if 'placeholder' not in s])} infographics")

    # Load and fill template
    if not template_path.exists():
        print(f"ERROR: Template not found: {template_path}", file=sys.stderr)
        sys.exit(1)

    template_text = template_path.read_text(encoding="utf-8")
    issue_date = datetime.now().strftime("%B %-d, %Y") if os.name != "nt" else datetime.now().strftime("%B %d, %Y").replace(" 0", " ")
    filled_mjml = fill_template(template_text, content, svgs, issue_date, args.slug)

    # Set up output directory
    date_prefix = datetime.now().strftime("%Y-%m-%d")
    output_dir = base_dir / "newsletters" / f"{date_prefix}-{args.slug}"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Compile MJML -> HTML
    output_html = output_dir / "index.html"
    print("  Compiling MJML -> HTML...")
    success = compile_mjml(filled_mjml, output_html)

    if not success:
        # Fallback: save raw MJML so the user can compile manually
        fallback_mjml = output_dir / "newsletter.mjml"
        fallback_mjml.write_text(filled_mjml, encoding="utf-8")
        print(f"\n[!] MJML compilation failed. Raw MJML saved to:")
        print(f"  {fallback_mjml}")
        print(f"\nTo compile manually:")
        print(f"  npx mjml {fallback_mjml} -o {output_html}")
        sys.exit(1)

    # Save plain text
    plain_text = generate_plain_text(content)
    plain_path = output_dir / "plain.txt"
    plain_path.write_text(plain_text, encoding="utf-8")

    # Save content JSON for reference
    (output_dir / "content.json").write_text(
        json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"\n[OK] Newsletter built successfully!")
    print(f"  HTML:       {output_html}")
    print(f"  Plain text: {plain_path}")
    print(f"\n  Subject line options:")
    for i, subj in enumerate(content.get("subject_lines", []), 1):
        print(f"    {i}. {subj}")

    print(f"\nOpen to preview: {output_html}")

    if args.open:
        webbrowser.open(output_html.as_uri())


if __name__ == "__main__":
    main()
