# agent-rules-lint

Find weak rules in `CLAUDE.md`, `AGENTS.md`, `SKILL.md`, `GEMINI.md` and `.cursorrules` before your coding agent trips over them.

Instruction files for AI coding agents rot quickly. They collect vague wishes, rules that contradict each other, copy-pasted duplicates and references to files that no longer exist. An agent cannot follow "try to write clean code", and it cannot follow two rules that disagree. This tool reports those problems.

One Python file. Standard library only. No network calls, no AI model.

## Install

```bash
git clone https://github.com/gitwithkamran/agent-rules-lint
cd agent-rules-lint
python agent_rules_lint.py path/to/your/project
```

Needs Python 3.10 or newer.

## Use

```bash
python agent_rules_lint.py                 # scan the current folder
python agent_rules_lint.py AGENTS.md       # one file
python agent_rules_lint.py . --json        # machine-readable output
python agent_rules_lint.py . --strict      # fail on warnings too (for CI)
```

Run on the flawed example in `examples/`:

```text
examples/AGENTS.md:4: warning R001 vague wording 'try to': say what to do and how to tell it was done
examples/AGENTS.md:5: error R004 may contradict line 3 (one says do, the other says don't, about: commit, run, suite, test)
examples/AGENTS.md:6: warning R005 referenced file 'docs/STYLE.md' does not exist next to this file
examples/AGENTS.md:7: warning R003 duplicate of the rule on line 3
examples/AGENTS.md:7: error R004 may contradict line 5 (one says do, the other says don't, about: commit, run, suite, test)
1 file(s), 2 error(s), 3 warning(s)
```

Exit code: `0` clean, `1` errors found (or warnings with `--strict`), `2` bad path or no files.

## Checks

| Code | Severity | What it finds |
|---|---|---|
| R001 | warning | Vague wording ("try to", "if possible", "best practices") |
| R002 | warning | A rule longer than 240 characters |
| R003 | warning | A duplicate of an earlier rule |
| R004 | error | Two absolute rules that may contradict each other (one "always", one "never", same subject) |
| R005 | warning | A file named in backticks that does not exist |
| R006 | warning | A file longer than 300 lines |
| R007 | error | Something that looks like a secret or credential |
| R008 | warning | No list-style rules at all (prose only) |

## Limits

- The contradiction check (R004) compares keywords, not meaning. It can miss contradictions phrased with different words, and it can flag two rules that only look alike. Treat it as a prompt to read both lines.
- Only bullet and numbered list items count as rules. Text inside code fences is ignored.
- English wording only.

## Tests

```bash
python -m unittest discover -s tests
```

## Licence

MIT. See `LICENSE`.
