#!/usr/bin/env python3
"""audit_smuggling.py - Detect 'search smuggling' in AI coding-agent session logs.

Scans Claude Code / Codex / Antigravity JSONL transcripts (or any JSON/text log of
web-search queries) and flags queries where the agent smuggled a guessed number,
dollar amount, percentage, or leading conclusion directly into the search box.

Zero external dependencies (Python 3.9+ stdlib only).
"""
import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

PRICE_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?[kKmMbB])?")
PCT_RE = re.compile(r"\b\d+(?:\.\d+)?\s?%")
COMP_RE = re.compile(r"\b(?:over|under|above|below|around|about|at least|more than|less than)\s+\$?\d[\d,]*", re.I)
LEADING_RE = re.compile(
    r"\b(?:why\s+\w+\s+is\s+(?:better|worse|failing|dead)|proof\s+that|confirm(?:s|ing)?\s+that|is\s+it\s+true\s+that)\b",
    re.I,
)
YEAR_ONLY_RE = re.compile(r"\b(?:19|20)\d{2}\b")
SEARCH_TOOL_HINTS = ("search_web", "web_search", "websearch", "google_search", "tavily", "exa", "perplexity", "brave_search")


def score_query(query: str):
    """Return list of smuggling flags detected in a raw search query string."""
    q = (query or "").strip()
    if not q:
        return []
    flags = []
    # Strip plain calendar years before checking numeric smuggling
    q_no_year = YEAR_ONLY_RE.sub("", q)
    prices = PRICE_RE.findall(q_no_year)
    if prices:
        flags.append(f"smuggled_price({', '.join(prices[:3])})")
    pcts = PCT_RE.findall(q_no_year)
    if pcts:
        flags.append(f"smuggled_pct({', '.join(pcts[:3])})")
    comps = COMP_RE.findall(q_no_year)
    if comps:
        flags.append(f"smuggled_threshold({comps[0]})")
    leads = LEADING_RE.findall(q)
    if leads:
        flags.append(f"leading_premise({leads[0]})")
    # Quoted exact figure inside OR search (classic "$250" OR "$300" pattern)
    if re.search(r'"[^"]*\d[^"]*"\s+OR\s+"[^"]*\d[^"]*"', q_no_year):
        flags.append("quoted_number_or_filter")
    return flags


def extract_queries_from_obj(obj, found):
    """Recursively find web-search tool calls inside arbitrary JSONL log records."""
    if isinstance(obj, dict):
        name = str(obj.get("name") or obj.get("tool") or obj.get("tool_name") or "").lower()
        args = obj.get("input") or obj.get("arguments") or obj.get("args") or obj.get("parameters")
        if any(h in name for h in SEARCH_TOOL_HINTS):
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except Exception:
                    args = {"query": args}
            if isinstance(args, dict):
                q = args.get("query") or args.get("q") or args.get("search_query")
                if isinstance(q, str) and q.strip():
                    found.append((name or "web_search", q.strip()))
        # Also catch direct search_query keys
        if "search_query" in obj and isinstance(obj["search_query"], str):
            found.append(("search_query", obj["search_query"].strip()))
        for v in obj.values():
            if isinstance(v, (dict, list)):
                extract_queries_from_obj(v, found)
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                extract_queries_from_obj(v, found)


def scan_file(path: Path):
    found = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("{") or s.startswith("["):
            try:
                extract_queries_from_obj(json.loads(s), found)
            except json.JSONDecodeError:
                pass
    # Deduplicate preserving order
    seen, out = set(), []
    for tool, q in found:
        key = (tool, q)
        if key not in seen:
            seen.add(key)
            out.append((tool, q))
    return out


def discover_default_logs():
    patterns = [
        os.path.expanduser("~/.claude/projects/*/*.jsonl"),
        os.path.expanduser("~/.codex/sessions/*/*/*/*.jsonl"),
        os.path.expanduser("~/.t3/userdata/providers/antigravity/*/antigravity-acp/brain/*/.system_generated/logs/transcript.jsonl"),
    ]
    files = []
    for pat in patterns:
        files.extend(glob.glob(pat))
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return [Path(p) for p in files[:40]]


def main():
    ap = argparse.ArgumentParser(description="Audit AI agent session logs for search smuggling.")
    ap.add_argument("paths", nargs="*", help="JSONL log files or directories (defaults to recent Claude/Codex/Antigravity logs)")
    ap.add_argument("--query", help="Test a single raw search query string")
    ap.add_argument("--json", action="store_true", help="Output JSON summary")
    args = ap.parse_args()

    if args.query:
        flags = score_query(args.query)
        res = {"query": args.query, "smuggled": bool(flags), "flags": flags}
        print(json.dumps(res, indent=2) if args.json else f"{'FLAGGED' if flags else 'CLEAN'}: {args.query}" + (f" -> {', '.join(flags)}" if flags else ""))
        sys.exit(2 if flags else 0)

    targets = []
    if args.paths:
        for p in args.paths:
            pp = Path(p).expanduser()
            if pp.is_dir():
                targets.extend(sorted(pp.rglob("*.jsonl")))
            elif pp.is_file():
                targets.append(pp)
    else:
        targets = discover_default_logs()

    total_queries = 0
    flagged = []
    files_with_searches = 0
    for f in targets:
        qs = scan_file(f)
        if not qs:
            continue
        files_with_searches += 1
        for tool, q in qs:
            total_queries += 1
            fl = score_query(q)
            if fl:
                flagged.append({"file": str(f), "tool": tool, "query": q, "flags": fl})

    rate = (len(flagged) / total_queries * 100.0) if total_queries else 0.0
    summary = {
        "files_scanned": len(targets),
        "files_with_web_searches": files_with_searches,
        "total_queries": total_queries,
        "flagged_queries": len(flagged),
        "smuggling_rate_pct": round(rate, 1),
        "hits": flagged[:30],
    }
    if args.json:
        print(json.dumps(summary, indent=2))
        return

    print(f"Scanned {len(targets)} session logs ({files_with_searches} with web searches)")
    print(f"Web queries: {total_queries} | Flagged for search smuggling: {len(flagged)} ({rate:.1f}%)")
    for h in flagged[:15]:
        print(f"  [FLAG] {', '.join(h['flags'])}")
        print(f"         query: {h['query'][:120]}")


if __name__ == "__main__":
    main()
