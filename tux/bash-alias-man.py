#!/usr/bin/env python3
"""
Bash Alias Manager - CLI tool to manage shell aliases in ~/.bash_aliases.

Features:
- Set/unset aliases (upsert + remove)
- List aliases with optional grep filter
- Sync from bash_aliases.txt (ensures minimum aliases exist)
- Auto-backup on every change, atomic writes
"""

import argparse
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

# Pre-compiled patterns
ALIAS_RE = re.compile(r"alias\s+([\w.-]+)=['\"](.*)['\"]")
NAME_RE = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_.-]*$')

# ANSI colors
C = type('C', (), {
    'R': '\033[91m', 'G': '\033[92m', 'Y': '\033[93m',
    'B': '\033[94m', 'C': '\033[96m', 'W': '\033[97m',
    'D': '\033[1m', 'X': '\033[0m'
})()


def c(text: str, color: str) -> str:
    return f"{color}{text}{C.X}"


class Alias(NamedTuple):
    name: str
    value: str


class ShellConfig:
    CONFIG_FILE = '.bash_aliases'

    def __init__(self):
        self.path = Path.home() / self.CONFIG_FILE
        self.backup_dir = Path.home() / '.bash-alias-man' / 'backups'
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.path.touch(mode=0o644, exist_ok=True)

    def read(self) -> list[Alias]:
        return [Alias(*m.groups()) for line in self.path.read_text().splitlines()
                if (m := ALIAS_RE.match(line.strip()))]

    def write(self, aliases: list[Alias]) -> None:
        content = '\n'.join(f"alias {a.name}='{a.value.replace("'", "'\\''")}'"
                           for a in sorted(aliases))
        # Atomic write via tempfile
        with tempfile.NamedTemporaryFile('w', dir=self.path.parent, delete=False) as f:
            f.write(content + '\n')
            tmp = Path(f.name)
        tmp.replace(self.path)

    def backup(self) -> Path:
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        bak = self.backup_dir / f"{self.path.name}.{ts}.bak"
        shutil.copy2(self.path, bak)
        return bak


class AliasManager:
    def __init__(self):
        self.cfg = ShellConfig()
        self.src = Path(__file__).parent / 'bash_aliases.txt'

    def _parse_src(self) -> list[Alias]:
        if not self.src.exists():
            return []
        return [Alias(*m.groups()) for line in self.src.read_text().splitlines()
                if line.strip() and not line.startswith('#')
                and (m := ALIAS_RE.match(line.strip()))]

    def _read_aliases(self) -> list[Alias]:
        return self.cfg.read()

    def set(self, name: str, value: str) -> bool:
        if not NAME_RE.match(name):
            print(c(f"❌ Invalid name: {name}", C.R))
            return False
        self.cfg.backup()
        aliases = [a for a in self._read_aliases() if a.name != name] + [Alias(name, value)]
        self.cfg.write(aliases)
        print(c(f"✅ Set {name}='{value}'", C.G))
        return True

    def unset(self, name: str) -> bool:
        self.cfg.backup()
        current = self._read_aliases()
        aliases = [a for a in current if a.name != name]
        if len(aliases) == len(current):
            print(c(f"❌ Not found: {name}", C.R))
            return False
        self.cfg.write(aliases)
        print(c(f"🗑️ Removed {name}", C.G))
        return True

    def list(self, grep: str = None) -> None:
        aliases = self._read_aliases()
        if grep:
            pat = re.compile(grep, re.I)
            aliases = [a for a in aliases if pat.search(a.name) or pat.search(a.value)]
        if not aliases:
            print(c("📭 No aliases found.", C.Y))
            return
        print(c(f"Config: {self.cfg.path}", C.B))
        print(c(f"Aliases: {len(aliases)}", C.B))
        print(c("-" * 50, C.C))
        for a in aliases:
            print(f"  {c(a.name, C.D + C.G)} = '{c(a.value, C.W)}'")
        print(c("-" * 50, C.C))

    def sync(self) -> bool:
        self.cfg.backup()
        current = {a.name: a for a in self._read_aliases()}
        added = []
        for a in self._parse_src():
            if a.name not in current:
                current[a.name] = a
                added.append(a)
        self.cfg.write(list(current.values()))
        if added:
            for a in added:
                print(c(f"  + {a.name} = '{a.value}'", C.G))
            print(c(f"✅ Synced {len(added)} new alias(es)", C.G))
        else:
            print(c("✅ Already synced", C.G))
        return True

    def source(self) -> None:
        print(c(f"Run: source {self.cfg.path}", C.B))


def main():
    p = argparse.ArgumentParser(prog='bash-alias-man', description='Manage ~/.bash_aliases')
    sub = p.add_subparsers(dest='cmd', required=True)

    sub.add_parser('source', help='Print reload command')
    sub.add_parser('sync', help='Sync from bash_aliases.txt (add missing)')

    s = sub.add_parser('set', help='Set alias (add or update)')
    s.add_argument('name')
    s.add_argument('value')

    u = sub.add_parser('unset', help='Remove alias')
    u.add_argument('name')

    l = sub.add_parser('list', help='List aliases')
    l.add_argument('--grep', help='Filter pattern')

    args = p.parse_args()
    m = AliasManager()

    match args.cmd:
        case 'set': m.set(args.name, args.value)
        case 'unset': m.unset(args.name)
        case 'list': m.list(args.grep)
        case 'sync': m.sync()
        case 'source': m.source()


if __name__ == '__main__':
    main()