# anti-search-smuggling

Tiny zero-dependency CLI + Claude Code / Codex skill to detect and prevent **search smuggling** — when an AI agent guesses an answer first, then types that guessed number or conclusion into the search box so search engines return confirming pages.

Inspired by Dan Shapiro's Dec 2026 study across 11 frontier models and 13,248 web searches, where turning up thinking effort drove smuggling rates from 32% (Low) to 79% (XHigh).

## Run the auditor on your own agent logs

Automatically scans your latest Claude Code (`~/.claude/projects/`), Codex (`~/.codex/sessions/`), and Antigravity session JSONL logs:

```bash
python3 audit_smuggling.py
```

Or check a single query / custom log folder:

```bash
python3 audit_smuggling.py --query 'seattle therapist hourly rate "$250" OR "$300"'
python3 audit_smuggling.py /path/to/logs --json
```

## Example real run

```text
Scanned 40 session logs (11 with web searches)
Web queries: 68 | Flagged for search smuggling: 1 (1.5%)
  [FLAG] smuggled_pct(1%), smuggled_threshold(less than 1)
         query: Barber Lee Liu Odean day traders predictably profitable less than 1% persistence skill
```

## Install the skill (Claude Code / Codex)

```bash
mkdir -p ~/.claude/skills/anti-search-smuggling
cp SKILL.md ~/.claude/skills/anti-search-smuggling/SKILL.md
```

Zero external dependencies (Python 3.9+ stdlib only). MIT License.
