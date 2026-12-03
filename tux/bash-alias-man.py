#!/usr/bin/env python3
"""
Bash Alias Manager - CLI tool to manage shell aliases in ~/.bash_aliases.

Features:
- Set/unset aliases (upsert + remove)
- List aliases with optional grep filter
- Sync from bash_aliases.txt (ensures minimum aliases exist)
- Auto-backup on every change
"""

import sys
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Tuple


# Color codes for output
class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    RESET = '\033[0m'

    @staticmethod
    def colorize(text: str, color: str) -> str:
        return f"{color}{text}{Colors.RESET}"


def print_banner():
    print("=" * 70)
    print(Colors.colorize(" 🐚  BASH ALIAS MANAGER", Colors.BOLD + Colors.CYAN))
    print("=" * 70)


def print_usage():
    print_banner()
    print("\nAVAILABLE COMMANDS:")
    print(f"  {Colors.colorize('set', Colors.GREEN)}     Set an alias (add or update)")
    print(f"  {Colors.colorize('unset', Colors.RED)}    Remove an alias")
    print(f"  {Colors.colorize('list', Colors.GREEN)}    List all aliases")
    print(f"  {Colors.colorize('sync', Colors.CYAN)}     Sync from bash_aliases.txt (add missing)")
    print(f"  {Colors.colorize('source', Colors.BLUE)}   Print reload command")

    print("\nUSAGE EXAMPLES:")
    print(f"  {Colors.colorize('# Set alias', Colors.WHITE)}")
    print(f"  python bash-alias-man.py set ll 'ls -la'")
    print(f"  python bash-alias-man.py set gs 'git status'")
    print(f"")
    print(f"  {Colors.colorize('# List aliases', Colors.WHITE)}")
    print(f"  python bash-alias-man.py list")
    print(f"  python bash-alias-man.py list --grep git")
    print(f"")
    print(f"  {Colors.colorize('# Sync from bash_aliases.txt', Colors.WHITE)}")
    print(f"  python bash-alias-man.py sync")
    print(f"")
    print(f"  {Colors.colorize('# Reload aliases', Colors.WHITE)}")
    print(f"  python bash-alias-man.py source")
    print("=" * 70)


class ShellConfig:
    """Manages shell configuration file operations for ~/.bash_aliases only."""

    CONFIG_FILE = '.bash_aliases'

    def __init__(self):
        self.config_path = Path.home() / self.CONFIG_FILE
        self.backup_dir = Path.home() / '.bash-alias-man' / 'backups'
        self.backup_dir.mkdir(parents=True, exist_ok=True)

        # Create file if it doesn't exist
        if not self.config_path.exists():
            self.config_path.touch(mode=0o644)

    def read_content(self) -> str:
        """Read the config file content."""
        return self.config_path.read_text()

    def write_content(self, content: str):
        """Write content to config file."""
        self.config_path.write_text(content)

    def create_backup(self) -> Path:
        """Create a timestamped backup of the config file."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_name = f"{self.config_path.name}.{timestamp}.bak"
        backup_path = self.backup_dir / backup_name
        shutil.copy2(self.config_path, backup_path)
        return backup_path

    def parse_aliases(self, content: str) -> List[Tuple[str, str]]:
        """Parse all aliases from file content. Returns list of (name, value)."""
        aliases = []
        lines = content.split('\n')

        for line in lines:
            line = line.strip()
            if line.startswith('alias '):
                # Allow dots, dashes in alias name
                match = re.match(r"alias\s+([\w.-]+)=['\"](.*)['\"]", line)
                if match:
                    aliases.append((match.group(1), match.group(2)))

        return aliases

    def build_aliases_section(self, aliases: List[Tuple[str, str]]) -> str:
        """Build aliases section from list."""
        lines = []
        for name, value in sorted(aliases):
            # Escape single quotes in value
            escaped_value = value.replace("'", "'\\''")
            lines.append(f"alias {name}='{escaped_value}'")
        return '\n'.join(lines)




class AliasManager:
    """Main alias management logic."""

    def __init__(self):
        self.shell_config = ShellConfig()
        # Find bash_aliases.txt relative to script location
        script_dir = Path(__file__).parent
        self.aliases_file = script_dir / 'bash_aliases.txt'

    def _parse_aliases_file(self) -> List[Tuple[str, str]]:
        """Parse aliases from bash_aliases.txt file."""
        if not self.aliases_file.exists():
            return []

        aliases = []
        content = self.aliases_file.read_text()
        for line in content.split('\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            # Match: alias name='value' or alias name="value" (allow dots, dashes in alias name)
            match = re.match(r"alias\s+([\w.-]+)=['\"](.*)['\"]", line)
            if match:
                aliases.append((match.group(1), match.group(2)))
        return aliases

    def sync(self) -> bool:
        """Sync aliases from bash_aliases.txt - add missing ones."""
        file_aliases = self._parse_aliases_file()

        if not file_aliases:
            print(Colors.colorize(f"❌ No aliases found in {self.aliases_file}", Colors.RED))
            return False

        content = self.shell_config.read_content()
        current_aliases = self.shell_config.parse_aliases(content)

        current_names = {name for name, _ in current_aliases}
        new_aliases = [(name, value) for name, value in file_aliases if name not in current_names]

        if not new_aliases:
            print(Colors.colorize("✅ All aliases from bash_aliases.txt are already synced.", Colors.GREEN))
            return True

        # Create backup
        backup_path = self.shell_config.create_backup()
        print(Colors.colorize(f"📦 Backup created: {backup_path.name}", Colors.BLUE))

        # Add new aliases
        all_aliases = current_aliases + new_aliases
        new_content = self.shell_config.build_aliases_section(all_aliases)
        self.shell_config.write_content(new_content)

        print(Colors.colorize(f"✅ Synced {len(new_aliases)} new alias(es):", Colors.GREEN))
        for name, value in new_aliases:
            print(f"  {Colors.colorize(name, Colors.BOLD + Colors.GREEN)} = '{Colors.colorize(value, Colors.WHITE)}'")

        print(Colors.colorize(f"🔄 Run this to activate: {Colors.BOLD}source {self.shell_config.config_path}{Colors.RESET}", Colors.CYAN))
        return True

    def set(self, name: str, value: str) -> bool:
        """Set an alias (add or update)."""
        if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_.-]*$', name):
            print(Colors.colorize(f"❌ Invalid alias name: '{name}'. Use letters, numbers, underscore, dot, dash.", Colors.RED))
            return False

        content = self.shell_config.read_content()
        aliases = self.shell_config.parse_aliases(content)

        # Check if alias already exists
        alias_index = -1
        for i, (existing_name, _) in enumerate(aliases):
            if existing_name == name:
                alias_index = i
                break

        # Create backup before modification
        backup_path = self.shell_config.create_backup()
        print(Colors.colorize(f"📦 Backup created: {backup_path.name}", Colors.BLUE))

        if alias_index >= 0:
            # Update existing
            old_value = aliases[alias_index][1]
            aliases[alias_index] = (name, value)
            action = "Updated"
            detail = f" (was: '{old_value}')"
        else:
            # Add new
            aliases.append((name, value))
            action = "Added"
            detail = ""

        new_content = self.shell_config.build_aliases_section(aliases)
        self.shell_config.write_content(new_content)

        print(Colors.colorize(f"✅ {action} alias: {Colors.BOLD}{name}{Colors.RESET}{Colors.GREEN}='{value}'{detail}", Colors.GREEN))
        print(Colors.colorize(f"🔄 Run this to activate: {Colors.BOLD}source {self.shell_config.config_path}{Colors.RESET}", Colors.CYAN))
        return True

    def list(self, grep_pattern: Optional[str] = None) -> List[Tuple[str, str]]:
        """List all aliases."""
        content = self.shell_config.read_content()
        aliases = self.shell_config.parse_aliases(content)

        if grep_pattern:
            pattern = re.compile(grep_pattern, re.IGNORECASE)
            aliases = [(n, v) for n, v in aliases if pattern.search(n) or pattern.search(v)]

        if not aliases:
            print(Colors.colorize("📭 No aliases found.", Colors.YELLOW))
            return []

        print_banner()
        print(f"{Colors.colorize('Config:', Colors.BLUE)} {self.shell_config.config_path}")
        print(f"{Colors.colorize('Aliases:', Colors.BLUE)} {len(aliases)}")
        print("-" * 70)

        for name, value in aliases:
            print(f"  {Colors.colorize(name, Colors.BOLD + Colors.GREEN)} = '{Colors.colorize(value, Colors.WHITE)}'")

        print("-" * 70)
        return aliases

    def unset(self, name: str) -> bool:
        """Remove an alias by name."""
        content = self.shell_config.read_content()
        aliases = self.shell_config.parse_aliases(content)

        # Find and remove
        new_aliases = [(n, v) for n, v in aliases if n != name]

        if len(new_aliases) == len(aliases):
            print(Colors.colorize(f"❌ Alias '{name}' not found.", Colors.RED))
            return False

        # Create backup
        backup_path = self.shell_config.create_backup()
        print(Colors.colorize(f"📦 Backup created: {backup_path.name}", Colors.BLUE))

        # Write updated config
        new_content = self.shell_config.build_aliases_section(new_aliases)
        self.shell_config.write_content(new_content)

        print(Colors.colorize(f"🗑️  Removed alias: {Colors.BOLD}{name}{Colors.RESET}", Colors.GREEN))
        print(Colors.colorize(f"🔄 Run this to activate: {Colors.BOLD}source {self.shell_config.config_path}{Colors.RESET}", Colors.CYAN))
        return True

    def source(self) -> bool:
        """Print the source command for the user to run."""
        config_path = self.shell_config.config_path
        print(Colors.colorize(f"🔄 To reload aliases, run:", Colors.BLUE))
        print(Colors.colorize(f"   {Colors.BOLD}source {config_path}{Colors.RESET}", Colors.GREEN))
        print()
        print(Colors.colorize("💡 Or add this to your shell config for auto-reload:", Colors.YELLOW))
        print(Colors.colorize(f"   {Colors.BOLD}alias reload='source {config_path}'{Colors.RESET}", Colors.CYAN))
        return True


def main():
    if len(sys.argv) < 2:
        print_usage()
        sys.exit(1)

    manager = AliasManager()
    command = sys.argv[1].lower()

    try:
        if command == 'set':
            if len(sys.argv) < 4:
                print(Colors.colorize("❌ Usage: python bash-alias-man.py set <name> <value>", Colors.RED))
                sys.exit(1)
            name = sys.argv[2]
            value = ' '.join(sys.argv[3:])
            success = manager.set(name, value)
            sys.exit(0 if success else 1)

        elif command == 'unset':
            if len(sys.argv) < 3:
                print(Colors.colorize("❌ Usage: python bash-alias-man.py unset <name>", Colors.RED))
                sys.exit(1)
            name = sys.argv[2]
            success = manager.unset(name)
            sys.exit(0 if success else 1)

        elif command == 'list':
            grep_pattern = None
            if '--grep' in sys.argv:
                idx = sys.argv.index('--grep')
                if idx + 1 < len(sys.argv):
                    grep_pattern = sys.argv[idx + 1]
            manager.list(grep_pattern)

        elif command == 'source':
            manager.source()

        elif command == 'sync':
            success = manager.sync()
            sys.exit(0 if success else 1)

        else:
            print(Colors.colorize(f"❌ Unknown command: {command}", Colors.RED))
            print_usage()
            sys.exit(1)

    except KeyboardInterrupt:
        print(Colors.colorize("\n⚠️  Interrupted by user.", Colors.YELLOW))
        sys.exit(130)
    except Exception as e:
        print(Colors.colorize(f"❌ Error: {e}", Colors.RED))
        sys.exit(1)


if __name__ == '__main__':
    main()