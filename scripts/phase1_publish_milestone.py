#!/usr/bin/env python3
"""Publish reviewed milestone files without switching the Mac worktree or merging."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://github.com/awiskar3/oran-llm-ran-control.git'
REF = 'refs/heads/phase1-gpu-handoff'


def git(*args, env=None, binary=False):
    return subprocess.check_output(['git', *args], cwd=ROOT,
        env=env or {**os.environ, 'GIT_TERMINAL_PROMPT': '0'}, text=not binary)


def check_paths(names):
    normalized = []
    for name in names:
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError('Publication path must be an existing file inside this worktree')
        relative = str(path.relative_to(ROOT))
        if relative != 'TODO_PHASE1_GPU.md' and not relative.startswith(('handoff/', 'reports/phase1/')):
            raise ValueError('Publication scope is restricted to new handoff/review artifacts')
        normalized.append(relative)
    return sorted(set(normalized))


def publish(names, message):
    if git('branch', '--show-current').strip() != 'phase1-benchmark':
        raise RuntimeError('Only the active phase1-benchmark worktree may publish')
    names = check_paths(names)
    if not names:
        raise ValueError('No milestone files selected')
    known = git('rev-parse', REF).strip()
    main_before = git('ls-remote', URL, 'refs/heads/main').split()[0]
    git('fetch', '--no-tags', URL, REF)
    parent = git('rev-parse', 'FETCH_HEAD').strip()
    if parent != known:
        raise RuntimeError('Remote handoff advanced independently; review it before updating any files')
    for name in names:
        existing = subprocess.run(['git', 'cat-file', '-e', f'{parent}:{name}'], cwd=ROOT,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if existing.returncode == 0 and name.startswith('handoff/') and git('show', f'{parent}:{name}', binary=True) != (ROOT / name).read_bytes():
            raise ValueError('Refusing to overwrite an immutable published release: ' + name)
        # Historical files predate the dedicated handoff and are never overwritten.
        historical = subprocess.run(['git', 'cat-file', '-e', f'2001bcb:{name}'], cwd=ROOT,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if historical.returncode == 0:
            raise ValueError('Refusing to replace a historical artifact: ' + name)
    runtime = ROOT / 'reports/phase1/runtime'
    runtime.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='milestone-index-', dir=runtime) as directory:
        env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_INDEX_FILE': str(Path(directory) / 'index')}
        git('read-tree', parent, env=env)
        for name in names:
            blob = git('hash-object', '-w', name).strip()
            git('update-index', '--add', '--cacheinfo', f'100644,{blob},{name}', env=env)
        tree = git('write-tree', env=env).strip()
        if tree == git('rev-parse', f'{parent}^{{tree}}').strip():
            return dict(commit=parent, changed=False, files=names)
        commit = subprocess.check_output(['git', 'commit-tree', tree, '-p', parent],
                                         cwd=ROOT, input=message + '\n', text=True).strip()
        git('push', URL, f'{commit}:{REF}')
        # Verify actual remote bytes/commit rather than merely a successful command.
        git('fetch', '--no-tags', URL, REF)
        if git('rev-parse', 'FETCH_HEAD').strip() != commit:
            raise RuntimeError('Remote handoff changed during publication; inspect before any retry')
        for name in names:
            if git('show', f'{commit}:{name}', binary=True) != (ROOT / name).read_bytes():
                raise RuntimeError('Published file checksum mismatch: ' + name)
        if git('ls-remote', URL, 'refs/heads/main').split()[0] != main_before:
            raise RuntimeError('Remote main advanced during publication; review independently')
        git('update-ref', REF, commit, known)
        return dict(commit=commit, parent=parent, changed=True, main_unchanged=main_before, files=names)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--message', required=True)
    parser.add_argument('files', nargs='+')
    args = parser.parse_args()
    print(json.dumps(publish(args.files, args.message), indent=2))


if __name__ == '__main__':
    main()
