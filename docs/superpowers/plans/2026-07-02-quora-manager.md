# Quora Manager Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a single Claude Code skill, `quora-manager`, with three modes — find recent Quora questions from keywords, draft a genuine answer for a Quora URL, and generate authentic-sounding Quora questions from a topic.

**Architecture:** One `SKILL.md` orchestrates three modes and detects mode from input. A pure-Python helper module (`quora_utils.py`) handles deterministic, testable logic (query building, dedupe, date parsing/ranking, output filename, markdown table rendering). All live-data work (Apify, DataForSEO, WebSearch, Firecrawl) is driven from SKILL.md via MCP tools; the style/voice work is prose instruction in SKILL.md plus a shared style reference.

**Tech Stack:** Markdown skill (`SKILL.md`), Python 3 standard library only for helpers, `pytest` for tests. MCP tools at runtime: Apify (Google Search Scraper + a Quora scraper actor), DataForSEO, WebSearch, Firecrawl. No third-party Python deps.

## Global Constraints

- Package as **one skill, three modes**. Skill name: `quora-manager`. Trigger: `/quora-manager`.
- Helpers are **Python 3 standard library only** — no third-party imports in `quora_utils.py`.
- Mode 2 and Mode 3 output MUST pass the anti-AI-tell gate: **no em-dashes (—)**; banned phrases list enforced verbatim (see spec); short paragraphs only; emojis sparing.
- Mode 2 is **draft only** — never post to Quora. Reddit is excluded everywhere.
- Recency in Mode 1 is **best-effort**: unknown-date threads are kept and ranked lower, never hard-dropped.
- Every mode prints to chat AND writes a timestamped markdown file under `output/quora-manager/`.
- Default counts: Mode 1 = 20, Mode 3 = 5; both overridable by the user.
- Never pad counts; report real per-run numbers and name any degraded step.
- Spec of record: `docs/superpowers/specs/2026-07-02-quora-manager-design.md`.

---

## File Structure

```
quora-manager/
  SKILL.md                     # orchestrator: mode detection + 3 pipelines
  references/
    style-gate.md              # anti-AI-tell rules (bans + enforce list)
  scripts/
    quora_utils.py             # pure helpers (stdlib only)
  tests/
    test_quora_utils.py        # pytest suite for helpers
  output/                      # generated .md results (gitignored)
  requirements-dev.txt         # pytest (dev only)
  .gitignore
```

---

### Task 0: Project scaffold

**Files:**
- Create: `.gitignore`
- Create: `requirements-dev.txt`
- Create: `output/quora-manager/.gitkeep`

- [ ] **Step 1: Init git (skip if already a repo)**

Run:
```bash
cd "d:/Claude Code/Claude Skills/Quora Manager"
git init 2>/dev/null; git status
```
Expected: a git repo exists.

- [ ] **Step 2: Write `.gitignore`**

```gitignore
__pycache__/
*.pyc
.pytest_cache/
output/quora-manager/*.md
.venv/
```

- [ ] **Step 3: Write `requirements-dev.txt`**

```text
pytest>=8.0
```

- [ ] **Step 4: Create output dir keeper**

Create `output/quora-manager/.gitkeep` (empty file).

- [ ] **Step 5: Commit**

```bash
git add .gitignore requirements-dev.txt output/quora-manager/.gitkeep
git commit -m "chore: scaffold quora-manager project"
```

---

### Task 1: Query builders + dedupe helpers

**Files:**
- Create: `scripts/quora_utils.py`
- Test: `tests/test_quora_utils.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `build_quora_query(term: str) -> str` → returns `site:quora.com "<term>"`.
  - `domain_of(url: str) -> str` → lowercased netloc without leading `www.`.
  - `is_quora(url: str) -> bool` → True if domain endswith `quora.com`.
  - `dedup_by_url(items: list[dict]) -> list[dict]` → keep first per normalized URL (strip trailing slash, drop query/fragment), preserve order.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_quora_utils.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import quora_utils as q


def test_build_quora_query():
    assert q.build_quora_query("junk removal cost") == 'site:quora.com "junk removal cost"'


def test_domain_of_strips_www():
    assert q.domain_of("https://www.Quora.com/What-is-X") == "quora.com"


def test_is_quora():
    assert q.is_quora("https://quora.com/abc") is True
    assert q.is_quora("https://example.com/abc") is False


def test_dedup_by_url_normalizes_and_preserves_order():
    items = [
        {"url": "https://quora.com/A/", "title": "first"},
        {"url": "https://quora.com/A?ref=x", "title": "dup"},
        {"url": "https://quora.com/B", "title": "second"},
    ]
    out = q.dedup_by_url(items)
    assert [i["title"] for i in out] == ["first", "second"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_quora_utils.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'quora_utils'`.

- [ ] **Step 3: Write minimal implementation**

```python
# scripts/quora_utils.py
"""Pure stdlib helpers for the quora-manager skill."""
from urllib.parse import urlsplit


def build_quora_query(term):
    return 'site:quora.com "%s"' % term.strip()


def domain_of(url):
    netloc = urlsplit(url).netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def is_quora(url):
    d = domain_of(url)
    return d == "quora.com" or d.endswith(".quora.com")


def _normalize_url(url):
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    return "%s://%s%s" % (parts.scheme.lower(), domain_of(url), path.lower())


def dedup_by_url(items):
    seen = set()
    out = []
    for item in items:
        key = _normalize_url(item["url"])
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_quora_utils.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/quora_utils.py tests/test_quora_utils.py
git commit -m "feat: query builders and url dedupe helpers"
```

---

### Task 2: Date parsing + recency ranking

**Files:**
- Modify: `scripts/quora_utils.py`
- Test: `tests/test_quora_utils.py`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces:
  - `parse_relative_date(text: str, today: date) -> date | None` → parse snippet date signals: absolute `Mar 3, 2026`, and relative `N days/weeks/months/years ago`. Returns None if no signal.
  - `rank_questions(items: list[dict], keywords: list[str], today: date) -> list[dict]` → stable sort by `(relevance_score desc, date desc, known-date-before-unknown)`. Each item may carry `relevance_score: int` and `date: date | None`; missing values sort last. Non-destructive (returns new list).

- [ ] **Step 1: Write the failing test**

```python
from datetime import date


def test_parse_relative_date_months_ago():
    today = date(2026, 7, 2)
    assert q.parse_relative_date("2 months ago", today) == date(2026, 5, 2)


def test_parse_absolute_date():
    today = date(2026, 7, 2)
    assert q.parse_relative_date("Mar 3, 2026", today) == date(2026, 3, 3)


def test_parse_relative_date_none():
    assert q.parse_relative_date("no date here", date(2026, 7, 2)) is None


def test_rank_known_date_beats_unknown_at_equal_relevance():
    today = date(2026, 7, 2)
    items = [
        {"title": "unknown", "relevance_score": 5, "date": None},
        {"title": "recent", "relevance_score": 5, "date": date(2026, 6, 1)},
        {"title": "top", "relevance_score": 9, "date": None},
    ]
    out = q.rank_questions(items, ["x"], today)
    assert [i["title"] for i in out] == ["top", "recent", "unknown"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_quora_utils.py -v`
Expected: FAIL — `AttributeError: module 'quora_utils' has no attribute 'parse_relative_date'`.

- [ ] **Step 3: Write minimal implementation**

Append to `scripts/quora_utils.py`:

```python
import re
from datetime import date, timedelta

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

_REL_RE = re.compile(r"(\d+)\s+(day|week|month|year)s?\s+ago", re.I)
_ABS_RE = re.compile(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})")


def parse_relative_date(text, today):
    m = _ABS_RE.search(text)
    if m:
        mon = _MONTHS.get(m.group(1)[:3].lower())
        if mon:
            return date(int(m.group(3)), mon, int(m.group(2)))
    m = _REL_RE.search(text)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        days = {"day": 1, "week": 7, "month": 30, "year": 365}[unit] * n
        return today - timedelta(days=days)
    return None


def rank_questions(items, keywords, today):
    def key(item):
        score = item.get("relevance_score", 0)
        d = item.get("date")
        has_date = 0 if d is not None else 1
        ordinal = d.toordinal() if d is not None else 0
        return (-score, has_date, -ordinal)
    return sorted(items, key=key)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_quora_utils.py -v`
Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/quora_utils.py tests/test_quora_utils.py
git commit -m "feat: date parsing and recency-aware ranking"
```

---

### Task 3: Output filename + markdown table renderer

**Files:**
- Modify: `scripts/quora_utils.py`
- Test: `tests/test_quora_utils.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `output_filename(mode: str, now: datetime) -> str` → `"YYYY-MM-DD-HHMM-<mode>.md"`, mode slugified (lowercase, non-alnum → `-`).
  - `render_questions_table(rows: list[dict]) -> str` → GitHub markdown table with columns `#`, `Question`, `URL`, `Recency`, `Relevance`. `rows` items use keys `title`, `url`, `recency`, `relevance`. Escapes pipe chars in cell text.

- [ ] **Step 1: Write the failing test**

```python
from datetime import datetime


def test_output_filename():
    ts = datetime(2026, 7, 2, 9, 5)
    assert q.output_filename("find questions", ts) == "2026-07-02-0905-find-questions.md"


def test_render_questions_table_headers_and_escaping():
    rows = [{"title": "a|b", "url": "http://x", "recency": "2 mo", "relevance": "high"}]
    out = q.render_questions_table(rows)
    assert "| # | Question | URL | Recency | Relevance |" in out
    assert "a\\|b" in out
    assert "| 1 |" in out
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_quora_utils.py -v`
Expected: FAIL — no attribute `output_filename`.

- [ ] **Step 3: Write minimal implementation**

Append to `scripts/quora_utils.py`:

```python
def output_filename(mode, now):
    slug = re.sub(r"[^a-z0-9]+", "-", mode.lower()).strip("-")
    return "%s-%s.md" % (now.strftime("%Y-%m-%d-%H%M"), slug)


def _cell(text):
    return str(text).replace("|", "\\|")


def render_questions_table(rows):
    header = "| # | Question | URL | Recency | Relevance |"
    sep = "| --- | --- | --- | --- | --- |"
    lines = [header, sep]
    for i, r in enumerate(rows, start=1):
        lines.append("| %d | %s | %s | %s | %s |" % (
            i, _cell(r.get("title", "")), _cell(r.get("url", "")),
            _cell(r.get("recency", "")), _cell(r.get("relevance", ""))))
    return "\n".join(lines)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_quora_utils.py -v`
Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
git add scripts/quora_utils.py tests/test_quora_utils.py
git commit -m "feat: output filename and markdown table renderer"
```

---

### Task 4: Anti-AI-tell style reference

**Files:**
- Create: `references/style-gate.md`

**Interfaces:**
- Consumes: nothing.
- Produces: `references/style-gate.md` — referenced by SKILL.md modes 2 and 3.

- [ ] **Step 1: Write the reference file**

```markdown
# Anti-AI-Tell Style Gate

Run this self-check before outputting any Mode 2 answer or Mode 3 question.

## Hard bans (must not appear)
- Em-dashes (—). Use commas, periods, or parentheses.
- Phrases: "delve", "in today's world", "it's worth noting", "navigate"
  (figurative), "tapestry", "elevate", "game-changer", "when it comes to",
  "dive in", "at the end of the day", "that being said", "a testament to",
  "in the ever-evolving", "unlock", "seamless", "robust".
- Robotic tricolons (three parallel items for rhythm alone).
- Uniform sentence length across a paragraph.

## Enforce (must be present)
- Varied sentence length and rhythm.
- Contractions (it's, you'll, don't).
- Concrete specifics: real names, real numbers, real places over vague filler.
- Natural conversational voice, like a knowledgeable local friend.

## Formatting
- Short paragraphs only. No wall-of-text blocks.
- Bullet lists and numbered lists welcome.
- Emojis allowed but sparing (0-2 per answer).
```

- [ ] **Step 2: Commit**

```bash
git add references/style-gate.md
git commit -m "docs: anti-AI-tell style gate reference"
```

---

### Task 5: SKILL.md — frontmatter, mode detection, shared infra

**Files:**
- Create: `SKILL.md`

**Interfaces:**
- Consumes: `scripts/quora_utils.py`, `references/style-gate.md`.
- Produces: the skill entry point. Later tasks append mode sections into the same file.

- [ ] **Step 1: Write SKILL.md head (frontmatter + shared sections)**

```markdown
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
```

- [ ] **Step 2: Verify frontmatter parses**

Run:
```bash
python - <<'PY'
import re
txt = open("SKILL.md", encoding="utf-8").read()
assert txt.startswith("---"), "missing frontmatter"
assert "name: quora-manager" in txt
print("ok")
PY
```
Expected: `ok`.

- [ ] **Step 3: Commit**

```bash
git add SKILL.md
git commit -m "feat: quora-manager skill entry with mode detection"
```

---

### Task 6: SKILL.md — Mode 1 (Question Finder)

**Files:**
- Modify: `SKILL.md`

**Interfaces:**
- Consumes: `build_quora_query`, `dedup_by_url`, `parse_relative_date`, `rank_questions`, `render_questions_table`, `output_filename`.
- Produces: Mode 1 pipeline section.

- [ ] **Step 1: Append Mode 1 section to SKILL.md**

```markdown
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
4. **Date + rank** — `parse_relative_date(snippet, today)` for each; score
   relevance to the original keywords (0-10). `rank_questions(...)` orders by
   relevance then newest-first; unknown dates kept, ranked lower.
5. **Loop** — expand more seed terms and fire more queries until `count`
   reached or terms exhausted.
6. **Output** — `render_questions_table(rows)` where each row has
   `title`, `url`, `recency` (human string, e.g. "~2 months" or "unknown"),
   `relevance` (High/Med/Low). Print to chat and write the output file.
   If `count` not reached, state the shortfall.
```

- [ ] **Step 2: Commit**

```bash
git add SKILL.md
git commit -m "feat: mode 1 question finder pipeline"
```

---

### Task 7: SKILL.md — Mode 2 (Answer Writer)

**Files:**
- Modify: `SKILL.md`

**Interfaces:**
- Consumes: Apify Quora actor, WebSearch, Firecrawl, `references/style-gate.md`, `output_filename`.
- Produces: Mode 2 pipeline section.

- [ ] **Step 1: Append Mode 2 section to SKILL.md**

```markdown
## Mode 2 — Answer Writer

Input: one Quora question URL. Draft only. Never posts.

1. **Fetch** the question + all existing answers via the Apify Quora scraper
   actor. Fallback: WebFetch, then Firecrawl `firecrawl_scrape`. If all fail,
   tell the user; do not fabricate thread content.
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
```

- [ ] **Step 2: Commit**

```bash
git add SKILL.md
git commit -m "feat: mode 2 answer writer pipeline"
```

---

### Task 8: SKILL.md — Mode 3 (Question Generator)

**Files:**
- Modify: `SKILL.md`

**Interfaces:**
- Consumes: WebSearch, Firecrawl, `references/style-gate.md`, `output_filename`.
- Produces: Mode 3 pipeline section.

- [ ] **Step 1: Append Mode 3 section to SKILL.md**

```markdown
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
```

- [ ] **Step 2: Commit**

```bash
git add SKILL.md
git commit -m "feat: mode 3 question generator pipeline"
```

---

### Task 9: Full-suite verification

**Files:**
- None (verification only).

- [ ] **Step 1: Run the full test suite**

Run: `python -m pytest tests/ -v`
Expected: all tests PASS.

- [ ] **Step 2: Lint the helper imports (stdlib-only check)**

Run:
```bash
python - <<'PY'
import ast
src = open("scripts/quora_utils.py", encoding="utf-8").read()
mods = set()
for n in ast.walk(ast.parse(src)):
    if isinstance(n, ast.Import):
        mods.update(a.name.split(".")[0] for a in n.names)
    elif isinstance(n, ast.ImportFrom) and n.module:
        mods.add(n.module.split(".")[0])
allowed = {"urllib", "re", "datetime"}
extra = mods - allowed
assert not extra, "non-stdlib import: %s" % extra
print("stdlib-only ok")
PY
```
Expected: `stdlib-only ok`.

- [ ] **Step 3: Confirm skill file structure**

Run:
```bash
ls SKILL.md references/style-gate.md scripts/quora_utils.py tests/test_quora_utils.py
```
Expected: all four paths listed.

- [ ] **Step 4: Commit any final fixes**

```bash
git add -A
git commit -m "test: full-suite verification for quora-manager" || echo "nothing to commit"
```
```

## Notes for the implementer

- The skill will be used by copying/symlinking `quora-manager/` into `~/.claude/skills/`. Keep paths inside SKILL.md relative to the skill root.
- Live MCP behavior (Apify actor names, DataForSEO responses) cannot be unit-tested; those steps are prose in SKILL.md and are validated by running the skill manually after this plan completes.
- If the exact Apify Quora scraper actor is unavailable at runtime, the Mode 2 fallback chain (WebFetch -> Firecrawl) still produces an answer.
