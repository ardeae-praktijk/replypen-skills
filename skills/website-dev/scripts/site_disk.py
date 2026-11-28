#!/usr/bin/env python3
"""Disk use of website checkouts: apparent (du) vs private APFS bytes, and idle cleanup.

  site_disk.py report DIR...          per-category allocated vs private MiB
  site_disk.py clean [--yes] [--idle-days N] DIR...
      remove regenerable, git-ignored outputs (_site, node_modules, ...); dry run without --yes;
      skips dirty checkouts and ones built/installed in the last N days (default 14)

Private bytes (APFS ATTR_CMNEXT_PRIVATESIZE) = what deleting that file frees now; clones of the
pnpm store or of each other are shared, so `du` overstates them. macOS only.
"""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Regenerable on `pnpm install && bash build.sh`; removed only when git-ignored.
REGENERABLE = ["_site", "dist", ".astro", "node_modules", ".wrangler/tmp"]
# Never touched: .wrangler/state holds local D1/KV/R2 data.

_libc = ctypes.CDLL("libc.dylib", use_errno=True)
FSOPT_NOFOLLOW, FSOPT_ATTR_CMN_EXTENDED = 0x1, 0x20
ATTR_CMN_RETURNED_ATTRS, ATTR_CMNEXT_PRIVATESIZE = 0x80000000, 0x8


class _AttrList(ctypes.Structure):
    _fields_ = [("bitmapcount", ctypes.c_ushort), ("reserved", ctypes.c_ushort),
                ("commonattr", ctypes.c_uint), ("volattr", ctypes.c_uint), ("dirattr", ctypes.c_uint),
                ("fileattr", ctypes.c_uint), ("forkattr", ctypes.c_uint)]


class _Buf(ctypes.Structure):
    _pack_ = 4
    _fields_ = [("length", ctypes.c_uint), ("returned", ctypes.c_uint * 5), ("private", ctypes.c_longlong)]


def private_bytes(path: str) -> int | None:
    al = _AttrList(5, 0, ATTR_CMN_RETURNED_ATTRS, 0, 0, 0, ATTR_CMNEXT_PRIVATESIZE)
    buf = _Buf()
    if _libc.getattrlist(path.encode(), ctypes.byref(al), ctypes.byref(buf), ctypes.sizeof(buf),
                         FSOPT_NOFOLLOW | FSOPT_ATTR_CMN_EXTENDED) != 0:
        return None
    return buf.private if buf.returned[4] & ATTR_CMNEXT_PRIVATESIZE else None


def measure(root: Path) -> tuple[int, int]:
    """(allocated, private) bytes of regular files under root; hardlinks counted once."""
    alloc = priv = 0
    seen: set[tuple[int, int]] = set()
    for dirpath, _, files in os.walk(root):
        for f in files:
            p = os.path.join(dirpath, f)
            st = os.lstat(p)
            if not os.path.isfile(p) or os.path.islink(p) or (st.st_dev, st.st_ino) in seen:
                continue
            seen.add((st.st_dev, st.st_ino))
            alloc += st.st_blocks * 512
            pb = private_bytes(p)
            priv += st.st_blocks * 512 if pb is None else pb
    return alloc, priv


def report(dirs: list[Path]) -> None:
    mib = lambda b: f"{b / 1048576:8.1f}"
    print(f"{'dir':38} {'part':14} {'du MiB':>8} {'private':>8}")
    tot = [0, 0]
    for d in dirs:
        parts = [d / ".git", *(d / r for r in REGENERABLE), d / ".wrangler"]
        acc = [0, 0]
        for p in parts:
            if p.exists():
                a, pv = measure(p)
                if p.name == ".wrangler":  # report state separately from tmp
                    t = measure(d / ".wrangler/tmp") if (d / ".wrangler/tmp").exists() else (0, 0)
                    a, pv = a - t[0], pv - t[1]
                    label = ".wrangler"
                else:
                    label = str(p.relative_to(d))
                acc[0] += a; acc[1] += pv
                print(f"{d.name:38} {label:14} {mib(a)} {mib(pv)}")
        a, pv = measure(d)
        print(f"{d.name:38} {'other (tree)':14} {mib(a - acc[0])} {mib(pv - acc[1])}")
        print(f"{d.name:38} {'TOTAL':14} {mib(a)} {mib(pv)}")
        tot[0] += a; tot[1] += pv
    print(f"{'ALL':38} {'TOTAL':14} {mib(tot[0])} {mib(tot[1])}")


def ignored(repo: Path, rel: str) -> bool:
    r = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", rel])
    tracked = subprocess.run(["git", "-C", str(repo), "ls-files", "--error-unmatch", rel],
                             capture_output=True).returncode == 0
    return r.returncode == 0 and not tracked


def last_used(d: Path) -> float:
    """Last build or install. Not git index/HEAD: unattended skill-refresh pulls touch those daily."""
    marks = [d / "_site", d / "dist", d / "node_modules/.modules.yaml"]
    return max((m.stat().st_mtime for m in marks if m.exists()), default=0)


def clean(dirs: list[Path], yes: bool, idle_days: float) -> None:
    import time
    freed = 0
    for d in dirs:
        if not (d / ".git").is_dir():
            print(f"skip {d}: not a git checkout"); continue
        age = (time.time() - last_used(d)) / 86400
        if age < idle_days:
            print(f"skip {d}: built/installed {age:.0f} days ago (< {idle_days:g})"); continue
        if subprocess.run(["git", "-C", str(d), "status", "--porcelain"], capture_output=True, text=True).stdout:
            print(f"skip {d}: uncommitted changes (work in progress)"); continue
        for rel in REGENERABLE:
            p = d / rel
            if not p.exists():
                continue
            if not ignored(d, rel):
                print(f"keep {p}: not git-ignored (may be tracked or unique)"); continue
            if rel == "node_modules" and not (d / "pnpm-lock.yaml").exists():
                print(f"keep {p}: no pnpm-lock.yaml to reinstall from"); continue
            _, pv = measure(p)
            freed += pv
            print(f"{'remove' if yes else 'would remove'} {p}  ({pv / 1048576:.1f} MiB private)")
            if yes:
                shutil.rmtree(p)
    print(f"{'freed' if yes else 'would free'} ~{freed / 1048576:.1f} MiB (private; shared clones free more only with their last copy)")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in {"report", "clean"}:
        sys.exit(__doc__)
    args = sys.argv[2:]
    yes = "--yes" in args
    idle = 14.0
    if "--idle-days" in args:
        i = args.index("--idle-days"); idle = float(args[i + 1]); del args[i:i + 2]
    dirs = [Path(a).expanduser().resolve() for a in args if a != "--yes"]
    report(dirs) if sys.argv[1] == "report" else clean(dirs, yes, idle)
