"""Prodex Configuration - Single Source of Truth for app settings."""

from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class AppConfig:
    """Application configuration."""
    # App identity
    name: str = "Prodex"
    version: str = "0.1.0"
    organization: str = "topkit"
    
    # Paths
    @property
    def data_dir(self) -> Path:
        """Data directory following XDG spec."""
        base = os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
        return Path(base) / self.organization / self.name.lower()
    
    @property
    def config_dir(self) -> Path:
        """Config directory following XDG spec."""
        base = os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
        return Path(base) / self.organization / self.name.lower()
    
    @property
    def cache_dir(self) -> Path:
        """Cache directory following XDG spec."""
        base = os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")
        return Path(base) / self.organization / self.name.lower()
    
    @property
    def db_path(self) -> Path:
        """Database file path."""
        return self.data_dir / "prodex.db"
    
    @property
    def log_path(self) -> Path:
        """Log file path."""
        return self.cache_dir / "prodex.log"
    
    # Window defaults
    window_width: int = 1024
    window_height: int = 768
    window_min_width: int = 800
    window_min_height: int = 600
    
    # UI
    theme: str = "system"  # system, light, dark
    font_family: str = "system"  # system, custom
    font_size: int = 13
    sidebar_width: int = 240
    sidebar_min_width: int = 180
    sidebar_max_width: int = 320
    
    # Editor integration
    sublime_text_path: Optional[str] = None
    sublime_merge_path: Optional[str] = None
    vscode_path: Optional[str] = None
    cursor_path: Optional[str] = None
    
    # Behavior
    auto_save: bool = True
    confirm_delete: bool = True
    show_hidden_files: bool = False
    recent_projects_limit: int = 20
    
    # Search
    search_debounce_ms: int = 150
    search_min_chars: int = 1
    
    # Colors (semantic - actual values in theme.py)
    accent_color: str = "#007AFF"  # iOS blue / Fluent accent
    
    def ensure_dirs(self) -> None:
        """Create all necessary directories."""
        for path in [self.data_dir, self.config_dir, self.cache_dir]:
            path.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class DatabaseConfig:
    """Database configuration."""
    path: Path
    timeout: float = 5.0
    check_same_thread: bool = True
    isolation_level: str = "IMMEDIATE"  # Better concurrency
    pragmas: dict[str, str] = field(default_factory=lambda: {
        "journal_mode": "WAL",
        "synchronous": "NORMAL",
        "cache_size": "-32768",  # 32MB
        "temp_store": "MEMORY",
        "mmap_size": "268435456",  # 256MB
        "page_size": "4096",
        "foreign_keys": "ON",
        "recursive_triggers": "ON",
    })


# Global config instance
CONFIG = AppConfig()


def get_db_config() -> DatabaseConfig:
    """Get database configuration with ensured directories."""
    CONFIG.ensure_dirs()
    return DatabaseConfig(path=CONFIG.db_path)