#!/usr/bin/env python3
"""Deterministic hygiene check for a project's `replypen` wrapper skills (references/wrapper.md).

Usage: wrapper_check.py [SKILL_DIR ...] [--no-rp]
Default targets: sibling skill dirs named `replypen*` next to this core, except the core itself.
ERROR (exit 1): a relative link or #anchor that does not resolve, a share token, an `rp`/`rc` command path
in code that the installed `rp` does not know. WARN: budgets, who/when stamps, a command line repeated,
a paragraph copied from the core. Stdlib only, no network beyond `rp ... --help`.
"""
from __future__ import annotations

import argparse
import re
import shlex
import shutil
import subprocess
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

ENTRY_MAX = 80  # SKILL.md lines
LEAF_MAX = 150  # any other .md
REPEAT_MAX = 2  # the same rp command line may appear this often per wrapper
COPY_MIN_CHARS = 120  # a paragraph this long found verbatim in the core counts as copied

CORE = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\]\(([^)\s]+)(?:\s+"[^"]*")?\)|^\s{0,3}\[[^\]]+\]:\s*<?([^\s>]+)')
TOKEN = re.compile(r'(?:[?&]t=|/s/)[A-Za-z0-9_-]{16,}')
STAMP = re.compile(r'(?:\b[A-Z]{2,3}|\([A-Z][a-z]+),?\s+20\d\d-\d\d-\d\d\b')  # "(AB, 2025-01-02" / "AB 2025-01-02"
FENCE = re.compile(r'^\s*(```|~~~)')
CODE_SPAN = re.compile(r'`([^`\n]+)`')
RP_START = re.compile(r'(?:^|(?<=[\s;|&(]))(?:rp|rc)\s+\S')
SHELL_STOP = {'|', '||', '&&', ';', '>', '>>', '<', '2>&1', ')', '\\'}
NON_COMMAND_SECTIONS = {'Usage', 'Flags', 'Global Flags', 'Examples', 'Aliases'}


def slug(heading: str) -> str:
    """GitHub heading anchor."""
    text = re.sub(r'[`*_\[\]()]', '', heading.strip().lower())
    text = re.sub(r'[^\w\- ]', '', text)
    return text.replace(' ', '-')


def strip_code(lines: list[str]) -> list[str]:
    """Lines with fenced blocks blanked and inline code removed (links inside code are examples)."""
    out, fenced = [], False
    for line in lines:
        if FENCE.match(line):
            fenced = not fenced
            out.append('')
            continue
        out.append('' if fenced else CODE_SPAN.sub('', line))
    return out


def code_snippets(lines: list[str]):
    """(line_no, text) for every fenced line and inline code span."""
    fenced = False
    for i, line in enumerate(lines, 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            yield i, line
        else:
            for m in CODE_SPAN.finditer(line):
                yield i, m.group(1)


def anchors(path: Path) -> set[str]:
    seen: Counter = Counter()
    out = set()
    fenced = False
    for line in path.read_text().splitlines() if path.suffix == '.md' else []:
        if FENCE.match(line):
            fenced = not fenced
        m = None if fenced else re.match(r'^#{1,6}\s+(.*)$', line)
        if m:
            s = slug(m.group(1))
            out.add(s if not seen[s] else f'{s}-{seen[s]}')
            seen[s] += 1
    return out


# --- rp command tree -------------------------------------------------------------------------------------

class Rp:
    def __init__(self, exe: str):
        self.exe = exe
        self.value_flags = {'--project', '--tenant', '--profile', '--output', '-o', '--out-dir', '--scope'}

    @lru_cache(maxsize=None)
    def node(self, path: tuple[str, ...]) -> tuple[frozenset[str], bool]:
        """(children, accepts_args) for an rp command path."""
        res = subprocess.run([self.exe, *path, '--help'], capture_output=True, text=True, timeout=20)
        children, section, takes_args = set(), None, False
        for line in res.stdout.splitlines():
            if re.match(r'^[A-Z][\w ]*:$', line):
                section = line[:-1]
                continue
            if section == 'Usage' and line.startswith('  '):
                rest = line.split('[flags]', 1)[1] if '[flags]' in line else ''
                takes_args |= bool(re.search(r'[<\[]', rest)) or ('[flags]' not in line and '[command]' not in line)
            elif section and section not in NON_COMMAND_SECTIONS:
                m = re.match(r'^  ([a-z][\w-]*)\s+\S', line)
                if m:
                    children.add(m.group(1))
            if section in ('Flags', 'Global Flags'):
                m = re.match(r'^\s+(?:(-\w), )?(--[\w-]+) (?:string|int|duration|stringArray|strings|float)', line)
                if m:
                    self.value_flags.update(f for f in m.groups() if f)
        return frozenset(children), takes_args

    @lru_cache(maxsize=None)
    def alias(self, path: tuple[str, ...], tok: str) -> str | None:
        """The child `tok` aliases: its own help shows `rp <path> <child>` where an unknown word shows the parent's."""
        res = subprocess.run([self.exe, *path, tok, '--help'], capture_output=True, text=True, timeout=20)
        m = re.search(r'^Usage:\n  ' + re.escape(' '.join(['rp', *path])) + r' ([a-z][\w-]*)', res.stdout, re.M)
        return m.group(1) if m and m.group(1) in self.node(path)[0] else None

    def unknown(self, tokens: list[str]) -> str | None:
        """The first unknown subcommand word in `rp <tokens>`, else None."""
        path: list[str] = []
        skip = False
        for tok in tokens:
            if skip:
                skip = False
                continue
            if tok in SHELL_STOP:
                return None
            if tok.startswith('-'):
                skip = '=' not in tok and tok in self.value_flags
                continue
            children, takes_args = self.node(tuple(path))
            if tok in children:
                path.append(tok)
                continue
            if children and not takes_args and re.fullmatch(r'[a-z][a-z0-9-]*', tok):
                real = self.alias(tuple(path), tok)
                if real:
                    path.append(real)
                    continue
                return ' '.join(['rp', *path, tok])
            return None
        return None


def rp_commands(text: str):
    """Token lists after each `rp`/`rc` in a code snippet."""
    for m in RP_START.finditer(text):
        rest = text[m.end() - 1:]
        try:
            toks = shlex.split(rest, comments=False)
        except ValueError:
            toks = rest.split()
        out = []
        for t in toks:
            if t in SHELL_STOP or t.startswith(('|', ';', '&&', ')', '`')):
                break
            out.append(t)
        yield out


# --- checks ----------------------------------------------------------------------------------------------

def check(targets: list[Path], rp: Rp | None, core: Path = CORE):
    errors, warns = [], []
    core_text = ' '.join(' '.join(p.read_text().split()) for p in sorted(core.rglob('*.md')))

    for skill in targets:
        repeats: Counter = Counter()
        first_seen: dict[str, str] = {}
        for md in sorted(skill.rglob('*.md')):
            rel = md.relative_to(skill.parent)
            lines = md.read_text().splitlines()
            budget = ENTRY_MAX if md.name == 'SKILL.md' and md.parent == skill else LEAF_MAX
            if len(lines) > budget:
                warns.append(f'{rel}: {len(lines)} lines > {budget}')
            prose = strip_code(lines)
            for i, line in enumerate(prose, 1):
                for target in filter(None, (a or b for a, b in LINK.findall(line))):
                    if '://' in target or target.startswith('mailto:'):
                        continue
                    file_part, _, anchor = target.partition('#')
                    dest = (md.parent / file_part).resolve() if file_part else md
                    if not dest.exists():
                        errors.append(f'{rel}:{i}: broken link {target}')
                    elif anchor and dest.is_file() and anchor.lower() not in anchors(dest):
                        errors.append(f'{rel}:{i}: missing anchor {target}')
            joined = '\n'.join(prose)
            for m in STAMP.finditer(joined):
                warns.append(f"{rel}:{joined.count(chr(10), 0, m.start()) + 1}: who/when stamp {' '.join(m.group(0).split())}")
            for i, line in enumerate(lines, 1):
                if TOKEN.search(line):
                    errors.append(f'{rel}:{i}: share token in a doc')
            for i, snippet in code_snippets(lines):
                for toks in rp_commands(snippet):
                    norm = ' '.join(toks)
                    if len(toks) > 1:
                        repeats[norm] += 1
                        first_seen.setdefault(norm, f'{rel}:{i}')
                    bad = rp.unknown(toks) if rp else None
                    if bad:
                        errors.append(f'{rel}:{i}: unknown command `{bad}` (rp {rp_version(rp)})')
            if skill.resolve() != core.resolve():
                for para in re.split(r'\n\s*\n', '\n'.join(prose)):
                    flat = ' '.join(para.split())
                    if len(flat) >= COPY_MIN_CHARS and flat in core_text:
                        warns.append(f'{rel}: paragraph copied from the core ("{flat[:50]}…"): link it')
        for norm, n in repeats.items():
            if n > REPEAT_MAX:
                warns.append(f'{first_seen[norm]}: `rp {norm}` appears {n}x in {skill.name}: state it once')
    return errors, warns


@lru_cache(maxsize=None)
def rp_version(rp: Rp) -> str:
    out = subprocess.run([rp.exe, '--version'], capture_output=True, text=True).stdout.split()
    return out[-1] if out else '?'


def default_targets(core: Path = CORE) -> list[Path]:
    return sorted(p for p in core.parent.iterdir()
                  if p.is_dir() and p.name.startswith('replypen') and p.resolve() != core.resolve()
                  and (p / 'SKILL.md').is_file())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('dirs', nargs='*', type=Path, help='wrapper skill dirs (default: sibling replypen* skills)')
    ap.add_argument('--no-rp', action='store_true', help='skip the command check')
    args = ap.parse_args(argv)
    targets = [d.resolve() for d in args.dirs] or default_targets()
    missing = [str(t) for t in targets if not (t / 'SKILL.md').is_file()]
    if missing:
        print(f'not a skill dir (no SKILL.md): {", ".join(missing)}', file=sys.stderr)
        return 1
    if not targets:
        print('no replypen* wrapper skill found next to the core', file=sys.stderr)
        return 1
    exe = None if args.no_rp else shutil.which('rp')
    errors, warns = check(targets, Rp(exe) if exe else None)
    if not exe:
        warns.insert(0, 'rp not found: commands unchecked')
    for w in warns:
        print(f'WARN  {w}')
    for e in errors:
        print(f'ERROR {e}')
    print(f'{len(errors)} error(s), {len(warns)} warning(s) in {", ".join(t.name for t in targets)}')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
