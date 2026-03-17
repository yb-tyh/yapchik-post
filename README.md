# The Yapchik Post

A fully automated newsletter pipeline for a weekly humor publication aimed at religious English-speaking Jews. Built as a demonstration of the WAT (Workflows, Agents, Tools) framework for agentic AI systems.

## What It Does

Given a topic, the system:

1. **Researches** current news using the Tavily API with a 7-day recency filter
2. **Ranks** stories by relevance using an LLM (Claude via OpenRouter)
3. **Writes** newsletter content in a specific editorial voice — dry, deadpan, family-friendly humor for a Jewish audience
4. **Generates** SVG infographics (stat callouts, timelines, comparison charts) inline
5. **Compiles** everything into production-ready email HTML via MJML
6. **Outputs** a preview draft for editorial review before the final build

Weekly meme pipeline:
- Runs every Sunday via Windows Task Scheduler
- Researches Jewish/Israeli news, generates 5 meme concepts with ready-to-paste Gemini image generation prompts
- Editor generates the meme image, provides it back, and the system embeds it into the next issue

## Prompt Engineering Highlights

- **Two-step editorial pipeline:** Claude first acts as an editor, ranking 20 research 
  findings down to the 3 most newsworthy stories. Only those 3 are passed to the 
  synthesis step — preventing context dilution and producing tighter output.
- **400-line voice-engineered system prompt:** Defines a specific publication style 
  (deadpan tone, natural Yiddish/Hebrew integration, no performative humour, no 
  exclamation points). Took multiple iterations to get consistently right.
- **Structured output enforcement:** JSON schema validation, markdown fence stripping, 
  and graceful fallbacks at every Claude call site — because production pipelines 
  need to handle failure, not just success.
- **SVG prompt constraints:** Infographic generation prompts include hard rendering 
  constraints (no style blocks, inline styles only) driven by email client compatibility.

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | Claude 3.5 Sonnet via OpenRouter |
| Web research | Tavily API (7-day recency filter) |
| Email templating | MJML → email-safe HTML |
| Infographics | LLM-generated inline SVG |
| Orchestration | WAT framework (Python CLI tools) |
| Scheduling | Windows Task Scheduler |

## Architecture

This project follows the **WAT framework** — a pattern for reliable agentic systems that separates probabilistic AI reasoning from deterministic code execution:

```
workflows/   # Markdown SOPs — what to do and why
tools/       # Python scripts — deterministic execution
.tmp/        # Intermediate state (research JSON, SVGs)
newsletters/ # Final output (date-stamped HTML + plain text)
templates/   # MJML email template
tasks/       # Scheduled task scripts
```

**Why WAT?** When AI handles every step directly, error rates compound. By offloading execution to deterministic scripts, the agent stays focused on orchestration and decision-making where it performs best.

## Setup

**Prerequisites:**
- Python 3.10+
- Node.js (for MJML compiler)
- API keys: [OpenRouter](https://openrouter.com) and [Tavily](https://tavily.com)

```bash
# Install Python dependencies
pip install openai tavily-python python-dotenv requests

# Install MJML
npm install -g mjml

# Configure environment
cp .env.example .env
# Fill in OPENROUTER_API_KEY and TAVILY_API_KEY
```

## Running the Pipeline

### Full newsletter (one topic)

```bash
# Step 1: Research
py tools/research_topic.py "israel iran war march 2026"

# Step 2: Review draft before building
py tools/build_newsletter.py israel-iran-war-march-2026 --draft

# Step 3: Build HTML
py tools/build_newsletter.py israel-iran-war-march-2026 --open

# Optional: use your own meme image instead of the auto-generated infographic
py tools/build_newsletter.py israel-iran-war-march-2026 --meme path/to/meme.png --meme-caption "The Israeli Cabinet, apparently."
```

### Weekly meme brainstorm

```bash
py tools/weekly_brainstorm.py
```

Researches current Jewish/Israeli news and outputs 5 meme ideas with detailed Gemini image generation prompts. Run this weekly, pick the ideas you like, generate the images at [gemini.google.com](https://gemini.google.com), and feed them back into the pipeline.

### Automate weekly (Windows Task Scheduler)

```
Program: cmd.exe
Arguments: /c tasks\weekly_brainstorm.bat
Start in: C:\path\to\this\repo
Trigger: Weekly, Sunday 8:00 AM
```

## Output

Each newsletter run produces:
- `newsletters/YYYY-MM-DD-<slug>/index.html` — email-ready HTML
- `newsletters/YYYY-MM-DD-<slug>/plain.txt` — plain text version
- `newsletters/YYYY-MM-DD-<slug>/content.json` — structured content for debugging

The build also suggests 3 subject lines ranked by tone.

## Editorial Voice

The Yapchik Post is written for Modern Orthodox, Haredi, Religious Zionist, and Yeshivish readers. The tone is dry, understated, and specific — modeled on the funniest person at a Shabbos table who also happens to actually know what's going on. No exclamation points. No emoji. No mussar.

## Project Status

- [x] Research pipeline (Tavily, recency-filtered)
- [x] LLM content generation (Claude via OpenRouter)
- [x] SVG infographic generation
- [x] MJML email compilation
- [x] Draft review flow
- [x] Weekly meme brainstorm tool
- [x] `--meme` flag for user-provided images
- [ ] Email delivery (SendGrid — Phase 2)
- [ ] Subscriber list management (Google Sheets — Phase 2)
- [ ] Image hosting (Cloudinary — Phase 2)
