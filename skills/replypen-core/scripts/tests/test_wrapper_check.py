import importlib.util
import os
import stat
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location('wrapper_check', Path(__file__).parents[1] / 'wrapper_check.py')
wc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(wc)

FAKE_RP = '''#!/bin/sh
case "$*" in
  "--help") printf 'Usage:\\n  rp [command]\\n\\nStart:\\n  run         Runs\\n  project     Projects\\n\\nGlobal Flags:\\n      --project string   scope\\n' ;;
  "run --help") printf 'Usage:\\n  rp run [flags]\\n  rp run [command]\\n\\nAvailable Commands:\\n  inspect     Inspect a link\\n' ;;
  "run inspect --help") printf 'Usage:\\n  rp run inspect <link> [flags]\\n' ;;
  "run get --help") printf 'Usage:\\n  rp run inspect <link> [flags]\\n' ;;
  "project --help") printf 'Usage:\\n  rp project [command]\\n\\nAvailable Commands:\\n  action-settings Long name\\n' ;;
  "--version") echo "rp version 9.9.9" ;;
  *) printf 'Usage:\\n  rp x [flags]\\n' ;;
esac
'''


@pytest.fixture
def layout(tmp_path):
    core = tmp_path / 'replypen-core'
    (core / 'references').mkdir(parents=True)
    (core / 'SKILL.md').write_text('# core\n')
    (core / 'references' / 'x.md').write_text('A shared paragraph that every project could use unchanged and therefore '
                                              'lives in the core only, never in a wrapper copy of it.\n')
    wrapper = tmp_path / 'replypen'
    wrapper.mkdir()
    (wrapper / 'leaf.md').write_text('# Leaf\n\n## Run a check\n')
    rp = tmp_path / 'rp'
    rp.write_text(FAKE_RP)
    rp.chmod(rp.stat().st_mode | stat.S_IEXEC)
    return core, wrapper, wc.Rp(str(rp))


def run(layout, entry):
    core, wrapper, rp = layout
    (wrapper / 'SKILL.md').write_text(entry)
    return wc.check([wrapper], rp, core)


def test_clean_wrapper_passes(layout):
    errors, warns = run(layout, '# replypen\n\nSee [leaf](leaf.md#run-a-check), `rp run inspect \'<link>\'`, '
                                '`rp --project p project action-settings`, `rp run get x`, [kit](https://github.com/x/y).\n')
    assert errors == [] and warns == []


@pytest.mark.parametrize('text, needle', [
    ('[x](missing.md)', 'broken link missing.md'),
    ('[x](leaf.md#nope)', 'missing anchor leaf.md#nope'),
    ('[x](#nope)', 'missing anchor #nope'),
    ('[x][r]\n\n[r]: removed.md', 'broken link removed.md'),
    ('open https://app.replypen.com/runs/1?t=abcdefghijklmnopqrstuvwx', 'share token'),
    ('`rp run nosuch`', 'unknown command `rp run nosuch`'),
    ('```sh\nrp --project p bogus | jq\n```', 'unknown command `rp bogus`'),
])
def test_errors(layout, text, needle):
    errors, _ = run(layout, f'# replypen\n\n{text}\n')
    assert any(needle in e for e in errors), errors


def test_links_inside_code_are_examples(layout):
    errors, _ = run(layout, '# replypen\n\n`[x](missing.md)`\n')
    assert errors == []


@pytest.mark.parametrize('text, needle', [
    ('line\n' * (wc.ENTRY_MAX + 1), 'lines > 80'),
    ('A rule (AB, 2025-01-02): reason.', 'who/when stamp'),
    ('`rp run inspect a`\n`rp run inspect a`\n`rp run inspect a`', 'appears 3x'),
    ('A shared paragraph that every project could use unchanged and therefore lives in the core only, never in a '
     'wrapper copy of it.', 'copied from the core'),
])
def test_warnings(layout, text, needle):
    errors, warns = run(layout, f'# replypen\n\n{text}\n')
    assert errors == [] and any(needle in w for w in warns), warns


def test_without_rp_warns_and_passes(layout, capsys, monkeypatch):
    core, wrapper, _ = layout
    (wrapper / 'SKILL.md').write_text('# replypen\n\n`rp run nosuch`\n')
    monkeypatch.setenv('PATH', os.devnull)
    assert wc.main([str(wrapper)]) == 0
    assert 'commands unchecked' in capsys.readouterr().out


def test_default_targets_skip_core(layout):
    core, wrapper, _ = layout
    (wrapper / 'SKILL.md').write_text('# replypen\n')
    assert wc.default_targets(core) == [wrapper]


def test_missing_explicit_dir_fails(tmp_path):
    assert wc.main([str(tmp_path / 'typo'), '--no-rp']) == 1


def test_slug_keeps_underscores_like_github():
    assert wc.slug('Stop a running restore (`restore_cleanup`)') == 'stop-a-running-restore-restore_cleanup'
    assert wc.slug('**Bold** [link](x) heading') == 'bold-linkx-heading'
