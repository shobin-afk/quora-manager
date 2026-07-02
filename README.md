# Quora Manager

A Claude Code skill with three modes for working with quora.com. Draft only. It never posts.

1. **Question Finder** — from keywords, find recent, relevant Quora questions (ranked by relevance and by freshness).
2. **Answer Writer** — from a Quora question URL, draft a genuine, research-backed answer in a local, human voice.
3. **Question Generator** — from a topic (optionally a location), generate authentic-sounding Quora questions.

## Install

Clone, then copy (or symlink) the skill into your Claude Code skills directory:

```bash
git clone <this-repo-url> quora-manager
cp -r quora-manager ~/.claude/skills/quora-manager
```

On Windows (PowerShell):

```powershell
Copy-Item -Recurse quora-manager "$env:USERPROFILE\.claude\skills\quora-manager"
```

Restart Claude Code (or reload skills). Trigger with `/quora-manager`.

## Prerequisites

- **Python 3** on PATH (helpers use standard library only, no pip installs needed to run).
- **MCP servers** connected in Claude Code:
  - **Apify** — Google Search Scraper (`apify/google-search-scraper`) for Quora discovery. Mode 1.
  - **DataForSEO** — keyword expansion. Mode 1.
  - **Firecrawl** — thread scraping (stealth proxy) and fact research. Mode 2 and 3.
  - **WebSearch** — fact and location research. Mode 2 and 3.
- Dev only (to run tests): `pip install -r requirements-dev.txt`.

If a provider is missing, that mode degrades or is unavailable. Modes are independent.

## Usage

Invoke `/quora-manager` and pass input. Mode is auto-detected:

| Input | Mode | Example |
|---|---|---|
| Keywords (optional count) | 1 Finder | `junk removal santa clarita, 20` |
| A `quora.com` URL | 2 Answer | `https://www.quora.com/How-...` |
| A topic to create questions on | 3 Generator | `generate: plumbing santa clarita` |

Explicit prefixes override detection: `find:`, `answer:`, `generate:`.

Defaults: Mode 1 outputs 20, Mode 3 outputs 5. Both overridable.

Every run prints to chat and writes a timestamped markdown file under `output/quora-manager/` (git-ignored).

## Voice rules (Modes 2 and 3)

Enforced by `references/style-gate.md`: no em-dashes, no common AI-tell phrases, short paragraphs, sparing emojis. Facts are real and researched; first-person anecdotes are illustrative composites, never claimed as verified events.

## Layout

```
SKILL.md                  # the skill: mode detection + 3 pipelines
references/style-gate.md  # anti-AI-tell rules
scripts/quora_utils.py    # pure stdlib helpers (query build, dedupe, date rank, table)
tests/test_quora_utils.py # pytest suite (run: python -m pytest tests/)
docs/superpowers/         # design spec + implementation plan
output/quora-manager/     # generated results (git-ignored)
```

## Tests

```bash
python -m pytest tests/ -v
```

## Notes

- Reddit is excluded from all discovery.
- Recency is best-effort: threads with unknown dates are kept and ranked lower, never dropped.
- For maximum Mode 2 reliability behind Quora's Cloudflare, an optional Apify actor path (`automation-lab/quora-scraper`) can be used if you supply your own Quora session cookies. Otherwise Firecrawl stealth proxy is the default and needs no login.
