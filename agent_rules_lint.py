#!/usr/bin/env python3
"""agent-rules-lint: find weak rules in CLAUDE.md / AGENTS.md / SKILL.md files.

Instruction files for coding agents rot quickly: vague wishes, rules that contradict
each other, duplicated lines, dead file references and files too long to be read with
care. This tool reports those problems. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

__version__ = "0.1.0"

DEFAULT_NAMES = ("CLAUDE.md", "AGENTS.md", "SKILL.md", "GEMINI.md", ".cursorrules")
VAGUE = ("try to", "if possible", "when appropriate", "as needed", "be careful", "use best practices",
         "best practice", "clean code", "high quality", "be smart", "where relevant", "as appropriate",
         "and so on", "etc.", "properly", "nicely", "good code")
ABSOLUTE = re.compile(r"\b(always|never|must not|must|do not|don't)\b", re.I)
NEGATION = re.compile(r"\b(never|must not|do not|don't|no)\b", re.I)
PATH_REF = re.compile(r"`([\w./\\-]+\.(?:md|py|js|ts|json|ya?ml|toml|sh|ps1|txt))`")
SECRET = re.compile(r"(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|"
                    r"(?:api[_-]?key|token|password|secret)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,})", re.I)
STOP = set("a an the to of in on for and or with by is are be it this that your you all any every "
           "always never must not do dont don't use using when before after".split())
MAX_RULE_CHARS = 240
MAX_FILE_LINES = 300


@dataclass
class Finding:
    file: str
    line: int
    code: str
    severity: str  # "error" | "warning"
    message: str


def _rules(text: str):
    """Yield (line_number, rule_text) for bullet and numbered list items outside code fences."""
    fenced = False
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if s.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = re.match(r"^(?:[-*+]|\d+[.)])\s+(.*)$", s)
        if m and m.group(1):
            yield i, m.group(1)


def _keywords(rule: str) -> frozenset:
    words = re.findall(r"[a-z][a-z0-9_-]{2,}", rule.lower().replace("’", "'"))
    return frozenset(w for w in words if w not in STOP)


def _normal(rule: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", rule.lower()).strip()


def lint_text(text: str, name: str = "<text>", root: Path | None = None) -> list[Finding]:
    out: list[Finding] = []
    lines = text.splitlines()
    add = lambda line, code, sev, msg: out.append(Finding(name, line, code, sev, msg))

    if len(lines) > MAX_FILE_LINES:
        add(1, "R006", "warning", f"file has {len(lines)} lines (over {MAX_FILE_LINES}); long files get skimmed, split it")
    for i, raw in enumerate(lines, 1):
        if SECRET.search(raw):
            add(i, "R007", "error", "looks like a secret or credential; instruction files are often committed and shared")

    rules = list(_rules(text))
    if not rules:
        add(1, "R008", "warning", "no list-style rules found; agents follow short bullet rules more reliably than prose")
    seen: dict[str, int] = {}
    absolutes: list[tuple[int, str, frozenset, bool]] = []
    for line, rule in rules:
        low = rule.lower()
        hit = next((v for v in VAGUE if v in low), None)
        if hit:
            add(line, "R001", "warning", f"vague wording '{hit}': say what to do and how to tell it was done")
        if len(rule) > MAX_RULE_CHARS:
            add(line, "R002", "warning", f"rule is {len(rule)} characters; split it into single-action rules")
        key = _normal(rule)
        if key and key in seen:
            add(line, "R003", "warning", f"duplicate of the rule on line {seen[key]}")
        seen.setdefault(key, line)
        if ABSOLUTE.search(rule):
            absolutes.append((line, rule, _keywords(rule), bool(NEGATION.search(rule))))
        if root is not None:
            for ref in PATH_REF.findall(rule):
                if not (root / ref).exists():
                    add(line, "R005", "warning", f"referenced file '{ref}' does not exist next to this file")

    for a in range(len(absolutes)):
        for b in range(a + 1, len(absolutes)):
            la, ra, ka, na = absolutes[a]
            lb, rb, kb, nb = absolutes[b]
            shared = ka & kb
            if na != nb and len(shared) >= 2 and len(shared) / max(1, min(len(ka), len(kb))) >= 0.6:
                add(lb, "R004", "error",
                    f"may contradict line {la} (one says do, the other says don't, about: {', '.join(sorted(shared)[:4])})")
    return sorted(out, key=lambda f: (f.line, f.code))


def lint_file(path: Path) -> list[Finding]:
    return lint_text(path.read_text(encoding="utf-8", errors="replace"), str(path), path.parent)


def discover(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    skip = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__"}
    found = []
    for p in sorted(target.rglob("*")):
        if p.is_file() and p.name in DEFAULT_NAMES and not (set(p.parts) & skip):
            found.append(p)
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="agent-rules-lint", description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", default=["."], help="files or folders (default: current folder)")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    ap.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)

    files: list[Path] = []
    for p in args.paths:
        path = Path(p)
        if not path.exists():
            print(f"agent-rules-lint: no such path: {p}", file=sys.stderr)
            return 2
        files += discover(path)
    if not files:
        print("agent-rules-lint: no instruction files found (" + ", ".join(DEFAULT_NAMES) + ")", file=sys.stderr)
        return 2

    findings = [f for path in files for f in lint_file(path)]
    if args.json:
        print(json.dumps({"files": [str(f) for f in files], "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        for f in findings:
            print(f"{f.file}:{f.line}: {f.severity} {f.code} {f.message}")
        errors = sum(f.severity == "error" for f in findings)
        print(f"{len(files)} file(s), {errors} error(s), {len(findings) - errors} warning(s)")
    if any(f.severity == "error" for f in findings):
        return 1
    return 1 if (args.strict and findings) else 0


if __name__ == "__main__":
    sys.exit(main())
