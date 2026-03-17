"""
generate_infographics.py
------------------------
Uses the Anthropic API to generate SVG infographics for a newsletter.
Reads research data from .tmp/research_<slug>.json and infographic specs
from a JSON argument or stdin.

Usage:
    python tools/generate_infographics.py "<slug>" '<specs_json>'

    Where specs_json is like:
    [
      {"type": "stat_callout", "title": "Market Size", "data": "Global AI market hit $207B in 2024"},
      {"type": "timeline",     "title": "AI Milestones", "data": "2020: GPT-3, 2022: ChatGPT, 2024: GPT-4o"},
      {"type": "comparison",   "title": "Old vs New",    "data": "Traditional diagnosis: 3 days | AI diagnosis: 4 hours"}
    ]

If specs_json is omitted, the script auto-generates specs from research data.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

SVG_WIDTH = 600

COLOR_PRIMARY = "#1a1a2e"
COLOR_ACCENT = "#e94560"
COLOR_LIGHT_BG = "#f0f4ff"
COLOR_TEXT = "#2d2d2d"
COLOR_MUTED = "#888888"

INFOGRAPHIC_SYSTEM_PROMPT = """You are an expert SVG designer specializing in newsletter infographics.
You create clean, modern, visually striking SVG graphics that look professional in email newsletters.

Design rules:
- Width MUST be exactly {width}px. Height can vary (200–400px typical).
- Use only web-safe fonts: Arial, Helvetica, sans-serif
- No external resources (no href images, no external fonts)
- All styles must be inline (no <style> blocks — some email clients strip them)
- Color palette: primary={primary}, accent={accent}, light_bg={light_bg}, text={text}, muted={muted}
- Make it visually bold and easy to read at a glance
- Return ONLY the raw SVG code starting with <svg and ending with </svg>. No markdown, no explanation.
""".format(
    width=SVG_WIDTH,
    primary=COLOR_PRIMARY,
    accent=COLOR_ACCENT,
    light_bg=COLOR_LIGHT_BG,
    text=COLOR_TEXT,
    muted=COLOR_MUTED,
)

TYPE_PROMPTS = {
    "stat_callout": """Create a stat callout card SVG. It should display a key statistic prominently with:
- A bold large number or percentage as the focal point
- A short supporting sentence below
- An optional small icon or visual indicator (arrow, chart bar, etc.) drawn in SVG
- Dark background ({primary}) with accent color ({accent}) highlights
- Clean, minimal design""",

    "timeline": """Create a horizontal or vertical timeline SVG showing a sequence of events or milestones.
- Each milestone should have a year/label and short description
- Use accent color ({accent}) for the timeline line and dots
- Clean labels, no clutter
- Light background ({light_bg})""",

    "comparison": """Create a side-by-side comparison card SVG showing two states (old vs new, A vs B, before vs after).
- Clear visual separation between the two sides
- Left side: darker/muted colors. Right side: accent color ({accent}) to indicate the better/new state.
- Bold labels for each side
- Key difference highlighted""",

    "process": """Create a process flow diagram SVG showing steps in a sequence.
- Numbered steps connected by arrows
- Each step has a short label
- Accent color ({accent}) for arrows and active elements
- Clean, minimal style""",

    "bar_chart": """Create a simple horizontal bar chart SVG.
- Clean bars with labels on the left
- Values displayed at the end of each bar
- Accent color ({accent}) for bars
- Light background, minimal gridlines""",
}


def auto_generate_specs(research_data: dict) -> list[dict]:
    """Auto-generate 3 infographic specs from research findings."""
    stats = research_data.get("key_stats", [])
    findings = research_data.get("findings", [])

    specs = []

    # Spec 1: Best stat callout
    if stats:
        specs.append({
            "type": "stat_callout",
            "title": f"{research_data['topic']} — Key Stat",
            "data": stats[0]["stat"] if stats else "Key statistic from research",
        })
    else:
        specs.append({
            "type": "stat_callout",
            "title": f"{research_data['topic']} — Key Insight",
            "data": findings[0]["content"][:200] if findings else "Key insight from research",
        })

    # Spec 2: Timeline or comparison (use summary finding)
    specs.append({
        "type": "timeline",
        "title": f"{research_data['topic']} — Key Developments",
        "data": " | ".join([
            f["content"][:120] for f in findings[:3] if f.get("type") == "summary"
        ]) or "Recent developments in the topic",
    })

    # Spec 3: Stats comparison
    if len(stats) >= 3:
        specs.append({
            "type": "bar_chart",
            "title": f"{research_data['topic']} — By the Numbers",
            "data": " | ".join([s["stat"] for s in stats[1:4]]),
        })
    else:
        specs.append({
            "type": "comparison",
            "title": "Then vs Now",
            "data": findings[1]["content"][:200] if len(findings) > 1 else "Comparison of approaches",
        })

    return specs


def generate_svg(client: OpenAI, spec: dict) -> str:
    """Call Claude to generate an SVG for the given spec."""
    infographic_type = spec.get("type", "stat_callout")
    type_prompt = TYPE_PROMPTS.get(infographic_type, TYPE_PROMPTS["stat_callout"])
    type_prompt = type_prompt.format(primary=COLOR_PRIMARY, accent=COLOR_ACCENT, light_bg=COLOR_LIGHT_BG)

    user_message = f"""Create an SVG infographic with these specs:

Title: {spec['title']}
Type: {infographic_type}
Content/Data: {spec['data']}

{type_prompt}

Remember: width must be exactly {SVG_WIDTH}px. Return ONLY the SVG code."""

    model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-opus-4")
    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": INFOGRAPHIC_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    )

    svg_text = response.choices[0].message.content.strip()

    # Strip any accidental markdown fences
    if svg_text.startswith("```"):
        lines = svg_text.split("\n")
        svg_text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

    if not svg_text.startswith("<svg"):
        raise ValueError(f"Response does not appear to be valid SVG:\n{svg_text[:200]}")

    return svg_text


def main():
    parser = argparse.ArgumentParser(description="Generate SVG infographics for a newsletter")
    parser.add_argument("slug", help="Topic slug (from research_topic.py output)")
    parser.add_argument("specs", nargs="?", help="JSON array of infographic specs (optional)")
    args = parser.parse_args()

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("ERROR: OPENROUTER_API_KEY not set in .env", file=sys.stderr)
        sys.exit(1)

    base_dir = Path(__file__).parent.parent
    tmp_dir = base_dir / ".tmp"
    research_path = tmp_dir / f"research_{args.slug}.json"

    if not research_path.exists():
        print(f"ERROR: Research file not found: {research_path}", file=sys.stderr)
        print("Run tools/research_topic.py first.", file=sys.stderr)
        sys.exit(1)

    research_data = json.loads(research_path.read_text(encoding="utf-8"))

    # Parse or auto-generate specs
    if args.specs:
        try:
            specs = json.loads(args.specs)
        except json.JSONDecodeError as e:
            print(f"ERROR: Invalid specs JSON — {e}", file=sys.stderr)
            sys.exit(1)
    else:
        print("No specs provided — auto-generating from research data...")
        specs = auto_generate_specs(research_data)

    print(f"\nGenerating {len(specs)} infographics for: {research_data['topic']!r}\n")

    client = OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
    )

    output_dir = tmp_dir / f"infographics_{args.slug}"
    output_dir.mkdir(parents=True, exist_ok=True)

    generated_paths = []
    for i, spec in enumerate(specs, 1):
        print(f"  [{i}/{len(specs)}] {spec['type']}: {spec['title']}")
        try:
            svg = generate_svg(client, spec)
            out_path = output_dir / f"infographic_{i}.svg"
            out_path.write_text(svg, encoding="utf-8")
            generated_paths.append(str(out_path))
            print(f"    [OK] Saved to {out_path.name} ({len(svg)} chars)")
        except Exception as e:
            print(f"    ERROR: {e}", file=sys.stderr)
            # Write a placeholder SVG so the pipeline doesn't break
            placeholder = f'<svg width="{SVG_WIDTH}" height="100" xmlns="http://www.w3.org/2000/svg"><rect width="{SVG_WIDTH}" height="100" fill="{COLOR_LIGHT_BG}"/><text x="50%" y="50%" text-anchor="middle" dominant-baseline="middle" font-family="Arial" fill="{COLOR_MUTED}">[Infographic {i} generation failed]</text></svg>'
            out_path = output_dir / f"infographic_{i}.svg"
            out_path.write_text(placeholder, encoding="utf-8")
            generated_paths.append(str(out_path))

    # Save specs alongside SVGs for reference
    (output_dir / "specs.json").write_text(json.dumps(specs, indent=2), encoding="utf-8")

    print(f"\n[OK] Infographics complete")
    print(f"  Output directory: {output_dir}")
    print(f"\nNext step: run tools/build_newsletter.py \"{args.slug}\"")


if __name__ == "__main__":
    main()
