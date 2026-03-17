# Workflow: Create Newsletter — The Yapchik Post

## Publication Identity
**Name:** The Yapchik Post
**Tagline:** News for the heimishe reader
**Audience:** Religious English-speaking Jews — Modern Orthodox, Haredi, Religious Zionist, Yeshivish — both in Israel and diaspora. Pro-Israel. Educated. Funny.
**Model:** Jabroni Capital format — irreverent humor newsletter, not a straight news digest.
**Frequency:** Weekly (publish Thursday, read before Shabbat)

## Voice & Tone (ALWAYS apply this)
- Irreverent, opinionated, first-person. Never neutral, never corporate.
- Family-friendly: no profanity, no sexual content, no vulgarity.
- NOT preachy. No mussar. No moralizing.
- Sprinkle Yiddish/Hebrew naturally ("nu," "mamash," "baruch Hashem," "l'havdil," "oy"). Never explain the terms.
- Humor: deadpan, understatement, absurdism, irony. Treat ridiculous things with complete seriousness.
- For Israel/war content: weave in lived daily experience — miklat runs, sirens, school chaos, everyone being a general.
- Punch at politicians, institutions, foreign diplomats. NEVER at soldiers, victims, or hostage families.

## Newsletter Structure (fixed — do not change)
1. **Stam Some Headlines** — 3 wry one-liners on real news items
2. **Intro paragraph** — funny hook, first-person
3. **3 story sections** — each with headline, body (4-6 sentences), stat callout, source
4. **By the Numbers** — one big striking stat with funny framing
5. **Key Takeaways** — 3 bullet points, can have wry edge
6. **Closing sign-off** — short, funny, Yiddish/Hebrew/English mix

## Objective
Given a topic string from the user, research it, write in the Yapchik Post voice, generate SVG infographics, compile everything into a beautiful HTML file, and open it for preview.

## Required Inputs
- `topic` — A plain-language description of the newsletter topic

## Prerequisites
Ensure `.env` contains:
- `OPENROUTER_API_KEY` — for content generation and SVG creation
- `OPENROUTER_MODEL` — model to use (default: openai/gpt-4o-mini)
- `TAVILY_API_KEY` — for web research

Ensure `npm` and `mjml` are installed:
```bash
node --version   # should be v14+
npx mjml --version
```

If mjml is not installed:
```bash
npm install -g mjml
```

---

## Step 1: Research the Topic

Run:
```bash
python tools/research_topic.py "<topic>"
```

**What it does:**
- Sends 5–8 targeted search queries to Tavily
- Collects: key facts, statistics, notable quotes, source URLs, publication dates
- Saves results to `.tmp/research_<slug>.json`

**Expected output:** `.tmp/research_<slug>.json` with keys:
```json
{
  "topic": "...",
  "queries_run": [...],
  "findings": [
    {
      "title": "...",
      "summary": "...",
      "stats": [...],
      "source_url": "...",
      "date": "..."
    }
  ],
  "key_stats": [...],
  "notable_quotes": [...]
}
```

**If it fails:**
- Check `TAVILY_API_KEY` is set in `.env`
- Check internet connectivity
- Reduce query count if hitting rate limits (edit `MAX_QUERIES` in the script)

---

## Step 2: Synthesize Content (Claude does this directly)

Read the research file from `.tmp/research_<slug>.json` and synthesize the newsletter content. Do NOT call an external tool — this is your job as the agent.

**Newsletter structure to produce:**

```
1. Subject lines (generate 3 options for the user to choose from)
2. Preview text (1 sentence, ~90 chars)
3. Header: Newsletter name + issue tagline
4. Intro paragraph (2–3 sentences, hook the reader)
5. Story sections (4 sections):
   - Section headline (punchy, specific)
   - Body copy (3–5 sentences)
   - Key stat or quote callout (1 line)
   - Source credit
6. "Big Number" highlight (1 striking statistic, large display)
7. Key Takeaways (3 bullet points)
8. Footer: "View in browser" placeholder, unsubscribe placeholder, mailing address placeholder
```

**Infographic specs to plan (3 infographics):**
For each, decide:
- Type: `stat_callout` | `timeline` | `comparison` | `process` | `bar_chart`
- Title
- Data/content to visualize
- Color scheme suggestion

Store this plan in memory — you'll pass it to `generate_infographics.py` in Step 3.

**Tone guidelines:**
- `professional`: Clear, authoritative, no jargon. Like a trusted analyst.
- `casual`: Conversational, first-person plural ("we"), light energy.
- `technical`: Precise, metric-forward, assumes domain knowledge.

---

## Step 3: Generate Infographics

Run:
```bash
python tools/generate_infographics.py "<topic_slug>" "<infographic_specs_json>"
```

Or pass the specs interactively — the script accepts JSON via stdin.

**What it does:**
- Calls Anthropic API with a detailed SVG generation prompt for each infographic spec
- Returns clean, self-contained SVG code
- Saves each to `.tmp/infographics_<slug>/infographic_1.svg`, `infographic_2.svg`, `infographic_3.svg`

**SVG design guidelines passed to Claude:**
- Width: 600px (fits newsletter column)
- Use a clean, modern color palette (primary `#1a1a2e`, accent `#e94560`, light `#f8f9fa`)
- Include clear labels — no data without context
- Font: system-safe (Arial, Helvetica)
- No external dependencies (fonts, images)

**If SVG output looks broken:**
- Re-run with a simpler infographic type (`stat_callout` is most reliable)
- Check that SVG opens correctly in browser before proceeding

---

## Step 4: Build the Newsletter HTML

Run:
```bash
python tools/build_newsletter.py "<topic_slug>"
```

**What it does:**
- Reads the synthesized content (you provide this as structured JSON or the script prompts for it)
- Reads SVG files from `.tmp/infographics_<slug>/`
- Injects content + inline SVGs into `templates/newsletter.mjml`
- Compiles MJML → email-safe HTML via `npx mjml`
- Saves final output to `newsletters/YYYY-MM-DD-<slug>/index.html`
- Also saves a plain-text version to `newsletters/YYYY-MM-DD-<slug>/plain.txt`

**Expected output structure:**
```
newsletters/
  2025-03-11-ai-in-healthcare/
    index.html     ← open this in browser to preview
    plain.txt      ← plain text version
    content.json   ← structured content (for reference/re-runs)
```

**If MJML compilation fails:**
- Ensure `npx mjml` works in terminal
- Check for unclosed tags in the generated MJML
- Run `npx mjml templates/newsletter_compiled.mjml -o newsletters/.../index.html` manually to see MJML error output

---

## Step 5: Preview

Open `newsletters/YYYY-MM-DD-<slug>/index.html` in a browser.

Check:
- [ ] All sections render correctly
- [ ] Infographics display (they are inline SVG — no external URLs needed)
- [ ] Subject lines printed at the top for review
- [ ] Footer contains unsubscribe and address placeholders
- [ ] Looks good on a narrow window (~600px, simulating email client width)

Share the path with the user so they can open and review it.

---

## Edge Cases

| Situation | Action |
|---|---|
| Tavily returns thin results | Run a second pass with broader queries; add "overview", "statistics", "report 2025" to the topic |
| Topic is very niche (few sources) | Note this to user; supplement with Claude's knowledge where sourcing is sparse |
| SVG renders incorrectly in browser | Simplify to `stat_callout` type only; note limitation |
| MJML not installed | Guide user through `npm install -g mjml` before proceeding |
| User wants to re-run with different tone | Re-run from Step 2 only; research output can be reused |

---

## Phase 2 Extensions (not yet built)
- `tools/send_newsletter.py` — send via SendGrid to subscriber list in Google Sheets
- `tools/upload_images.py` — upload SVGs to Cloudinary for email-hosted URLs
- Subscriber management in Google Sheets
