# Quora Manager — Design Spec

Date: 2026-07-02
Status: Approved

## Overview

A single Claude Code skill, `quora-manager`, that handles three Quora-related jobs from one entry point:

1. **Question Finder** — from keywords, uncover recent, relevant Quora questions.
2. **Answer Writer** — from a Quora question URL, draft a genuine, well-researched answer.
3. **Question Generator** — from a topic/keyword, generate authentic-sounding Quora questions.

Packaging decision: **one skill, three modes** (shared Apify/DataForSEO plumbing, one place to maintain).

## Invocation & Mode Detection

Invoked via `/quora-manager`. First step detects mode from input:

- Input contains a `quora.com` URL → **Mode 2** (answer writer).
- Input is keywords, optionally with a count (e.g. `find: junk removal, 15`) → **Mode 1** (question finder).
- Input is a topic/keyword for question creation (e.g. `generate: santa clarita moving`) → **Mode 3** (question generator).
- Ambiguous → ask the user once which mode.

Explicit prefixes (`find:`, `answer:`, `generate:`) always override detection.

## Shared Infrastructure

- **Apify MCP**: Google Search Scraper (`apify--google-search-scraper`) for `site:quora.com` discovery; a dedicated Quora scraper actor (discover via `search-actors`) for thread + answer extraction.
- **DataForSEO MCP**: `dataforseo_labs_google_keyword_suggestions`, `dataforseo_labs_google_related_keywords`, PAA / `dataforseo_labs_search_intent` for seed keyword expansion and validation.
- **Fact research**: WebSearch + Firecrawl (`firecrawl_search`, `firecrawl_scrape`) for real prices, options, local detail.
- **Output**: every mode prints results to chat AND writes a timestamped markdown file to the project (e.g. `output/quora-manager/YYYY-MM-DD-HHMM-<mode>.md`).
- Reuses discovery/dedupe patterns from the existing `quora-research` skill (`build_quora_query`, `dedup_by_url`, etc.) where applicable.

## Mode 1 — Question Finder

**Input**: `keywords[]` (1+), optional `count` (default 20).

**Pipeline**:

1. **Seed expansion** — feed keywords to DataForSEO (`keyword_suggestions`, `related_keywords`, PAA). Build a candidate query-term list. Expand iteratively until enough terms to reach `count` questions.
2. **Discovery** — for each short query term, run Apify Google Search Scraper with query `site:quora.com "<term>"` and Google past-6-months date filter (`tbs=qdr:m6`, or actor equivalent).
3. **Dedupe** by URL. Extract any date signals available from snippet text or actor metadata.
4. **Rank** — relevance to original keywords first, then newest-first. **Best-effort recency**: threads with unknown dates are kept but ranked lower. No hard date drop.
5. **Loop** — continue expanding seed terms and firing queries until `count` reached or terms exhausted.
6. **Output** — markdown table: `# | Question (title) | URL | Approx date / recency | Relevance note`.

**Honesty**: if `count` not reached, deliver what exists and state the shortfall.

## Mode 2 — Answer Writer

**Input**: one Quora question URL.

**Pipeline**:

1. **Fetch** thread question + all existing answers via Apify Quora scraper actor. Fallback: WebFetch, then Firecrawl.
2. **Analyze** — the actual question intent, gaps in existing answers, angle to add value.
3. **Research facts** — topic and, if a location is named, that location (real prices, real service providers/options, real local specifics) via WebSearch + Firecrawl.
4. **Draft** — answer as a knowledgeable local friend would give it.
   - **Facts real, stories illustrative**: all facts, prices, options, and named entities must be real/researched. First-person anecdotes are plausible illustrative composites written in a local voice; never claimed as specific verified events.
5. **Format** — short paragraphs only (no walls of text), bullet lists, numbered lists, emojis used sparingly.
6. **Style gate** — run the anti-AI-tell checklist (below) before output.
7. **Output** — clean, paste-ready answer. **Draft only. No posting.**

## Mode 3 — Question Generator

**Input**: topic/keyword, optional `count` (default 5).

**Pipeline**:

1. **Research** the topic. If a city/location is present, research it — landmarks, neighborhoods, local slang, seasonal/weather quirks, local pain points.
2. **Generate** `count` questions in an authentic first-person local voice, each carrying subtle place-specific detail so it reads like a genuine resident asking.
3. **Style gate** — anti-AI-tell checklist.
4. **Output** — numbered list of `count` questions for the user to pick from.

## Anti-AI-Tell Style Gate (Modes 2 & 3)

**Hard bans**:
- Em-dashes (—). Use commas, periods, or parentheses.
- AI-tell phrases: "delve", "in today's world", "it's worth noting", "navigate" (figurative), "tapestry", "elevate", "game-changer", "when it comes to", "dive in", "at the end of the day", "that being said", "a testament to".
- Robotic tricolons and uniform sentence length.
- Generic filler with no concrete specifics.

**Enforce**:
- Varied sentence length and rhythm.
- Contractions.
- Concrete specifics (real names, numbers, places) over vague generalities.
- Natural, conversational voice.

Self-check pass required before any answer/question is output.

## Error Handling

- **Apify fails** → retry once, broaden/loosen terms, then report shortfall honestly.
- **DataForSEO empty/errors** → keep reasoned keywords, mark volume/difficulty `n/a`. Non-blocking.
- **Quora fetch fails** (Mode 2) → WebFetch fallback, then Firecrawl. If all fail, tell the user; do not fabricate thread content.
- **Never pad counts** — always report real per-run numbers and name any degraded step.

## Out of Scope

- Posting/commenting to Quora (draft only).
- Reddit (excluded).
- Account login automation.

## File Layout

```
quora-manager/
  SKILL.md
  scripts/
    quora_utils.py      # query builders, dedupe, date parsing, output filename
  output/               # generated .md results (gitignored)
```
