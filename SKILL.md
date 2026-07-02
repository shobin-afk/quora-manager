---
name: quora-manager
description: Three-mode Quora toolkit. Mode 1 finds recent relevant Quora questions from keywords (Apify + DataForSEO). Mode 2 drafts a genuine, research-backed answer for a Quora question URL. Mode 3 generates authentic local-voice Quora questions from a topic. Draft only, never posts. Triggers - "quora manager", "find quora questions", "answer quora", "generate quora question", "/quora-manager".
---

# Quora Manager

One skill, three modes. Draft only — never posts to Quora. Reddit excluded.

## Mode detection
Read the user input and pick the mode:
- Input has a `quora.com` URL -> **Mode 2** (answer writer).
- Input is keywords, optionally a count -> **Mode 1** (question finder).
- Input asks to create questions on a topic -> **Mode 3** (question generator).
- Explicit prefix `find:` / `answer:` / `generate:` overrides detection.
- Ambiguous -> ask the user which mode, once.

## Shared setup
- Helpers: `scripts/quora_utils.py` (stdlib only). Run with system `python`.
- Discovery: Apify Google Search Scraper actor.
- Thread scrape: an Apify Quora scraper actor (find via `search-actors`).
- Keyword expansion: DataForSEO MCP.
- Fact research: WebSearch + Firecrawl.
- Output: print to chat AND write the file returned by
  `output_filename(mode, now)` into `output/quora-manager/`.
- Honesty: never pad counts; report real numbers and name any degraded step.

## Mode 1 — Question Finder

Input: `keywords[]` (1+), optional `count` (default 20).

1. **Seed expansion** — feed keywords to DataForSEO
   (`dataforseo_labs_google_keyword_suggestions`,
   `dataforseo_labs_google_related_keywords`, and PAA/search-intent). Build a
   candidate short-query-term list. If DataForSEO errors, keep the reasoned
   keywords and mark volume `n/a` (non-blocking).
2. **Discovery** — for each short term, run Apify Google Search Scraper with
   `build_quora_query(term)` and Google past-6-months filter (`tbs=qdr:m6` or
   the actor's date-range input). Collect url + title + snippet.
3. **Dedupe** — `dedup_by_url` across all results; keep only `is_quora` URLs.
4. **Date + score** — `parse_relative_date(snippet, today)` for each; score
   relevance to the original keywords (0-10) into `relevance_score`. Keep
   unknown-date items (best-effort recency).
5. **Loop** — expand more seed terms and fire more queries until at least
   `count` qualifying threads exist, or terms exhausted.
6. **Two orderings** — build `count` rows for each:
   - **By Relevance** — `rank_questions(items, keywords, today)` (relevance
     first, newest as tiebreaker).
   - **By Freshness** — `rank_by_recency(items, today)` (newest first,
     unknown dates last, relevance as tiebreaker).
7. **Output** — write ONE markdown file with two clearly marked sections,
   each rendered by `render_questions_table(rows)`:
   ```
   ## Top <count> by Relevance
   <table>

   ## Top <count> by Freshness
   <table>
   ```
   Each row has `title`, `url`, `recency` (human string, e.g. "~2 months" or
   "unknown"), `relevance` (High/Med/Low). Print both sections to chat too.
   If `count` not reached, state the shortfall.

**Seed-term note:** DataForSEO often returns commercial/navigational variants
(e.g. "junk removal santa clarita ca"). Before firing at Quora, reshape seeds
into short problem/question phrasings people actually ask ("junk removal cost",
"how to get rid of old furniture", "garage cleanout") — these surface real
question threads; raw local-business terms rarely do.

## Mode 2 — Answer Writer

Input: one Quora question URL. Draft only. Never posts.

1. **Fetch** the question + all existing answers. Quora is Cloudflare-gated,
   so use this chain:
   - **Primary:** Firecrawl `firecrawl_scrape` with `proxy: "stealth"` and
     `waitFor: 6000`, `onlyMainContent: true`. Reliably returns answer bodies
     without login. (Basic proxy often hits the Cloudflare challenge; stealth
     clears it.)
   - **Fallback:** plain WebFetch.
   - **Optional power-user path (max reliability):** Apify actor
     `automation-lab/quora-scraper` with `scrapeAnswers: true` — but it
     REQUIRES the user's Quora session cookies (Cloudflare blocks proxy IPs
     without them). Only use if the user supplies cookies; otherwise skip.
   - Note: `fatihtahta/quora-scraper` is good for keyword *discovery* but does
     not return answer bodies from a direct question URL, so it is not used here.
   If every path fails, tell the user; do not fabricate thread content.
2. **Analyze** — the real question intent and gaps in existing answers; find
   the angle that adds value.
3. **Research facts** — the topic and, if a location is named, that location.
   Use WebSearch + Firecrawl for real prices, real providers/options, real
   local specifics.
4. **Draft** — answer as a knowledgeable local friend.
   **Facts real, stories illustrative**: all facts, prices, options, and named
   entities must be real/researched. First-person anecdotes are plausible
   illustrative composites in a local voice; never claimed as specific
   verified events.
5. **Format** — short paragraphs only; bullet/numbered lists; sparing emojis.
6. **Style gate** — apply every rule in `references/style-gate.md`. No
   em-dashes, no banned phrases.
7. **Output** — clean paste-ready answer. Print to chat and write output file.

## Mode 3 — Question Generator

Input: topic/keyword, optional `count` (default 5).

1. **Research** the topic. If a city/location is present, research it —
   landmarks, neighborhoods, local slang, seasonal/weather quirks, local pain
   points — via WebSearch + Firecrawl.
2. **Generate** `count` questions in an authentic first-person local voice,
   each carrying subtle place-specific detail so it reads like a genuine
   resident asking.
3. **Style gate** — apply every rule in `references/style-gate.md`.
4. **Output** — numbered list of `count` questions for the user to pick from.
   Print to chat and write the output file.
