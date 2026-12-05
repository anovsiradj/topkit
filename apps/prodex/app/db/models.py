"""Prodex Data Models - Dataclasses for type-safe database entities."""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class TagCategory(str, Enum):
    """Tag category: tag or flag."""
    TAG = "tag"
    FLAG = "flag"


@dataclass(frozen=True, slots=True)
class Group:
    """Group/Context model - hierarchical organization."""
    id: int
    name: str
    description: str = ""
    color: str = "#007AFF"
    icon: str = "folder"
    parent_id: Optional[int] = None
    sort_order: int = 0
    is_system: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # Computed fields (not in DB)
    children: list[Group] = field(default_factory=list, repr=False)
    project_count: int = 0
    child_count: int = 0
    
    @property
    def is_root(self) -> bool:
        return self.parent_id is None
    
    @property
    def display_name(self) -> str:
        return self.name


@dataclass(frozen=True, slots=True)
class Tag:
    """Tag/Flag model - flexible labeling."""
    id: int
    name: str
    color: str = "#8E8E93"
    category: TagCategory = TagCategory.TAG
    description: str = ""
    sort_order: int = 0
    is_system: bool = False
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # Computed
    project_count: int = 0
    
    @property
    def is_flag(self) -> bool:
        return self.category == TagCategory.FLAG
    
    @property
    def is_tag(self) -> bool:
        return self.category == TagCategory.TAG


@dataclass(frozen=True, slots=True)
class Project:
    """Project model - core entity."""
    id: int
    name: str
    path: str
    description: str = ""
    group_id: Optional[int] = None
    is_pinned: bool = False
    is_archived: bool = False
    last_opened_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # Computed fields (populated by joins)
    group_name: Optional[str] = None
    group_color: Optional[str] = None
    group_icon: Optional[str] = None
    tag_names: list[str] = field(default_factory=list)
    tag_colors: list[str] = field(default_factory=list)
    tag_categories: list[TagCategory] = field(default_factory=list)
    
    @property
    def tags(self) -> list[Tag]:
        """Convert computed tag fields to Tag objects."""
        return [
            Tag(id=0, name=n, color=c, category=cat)
            for n, c, cat in zip(self.tag_names, self.tag_colors, self.tag_categories)
            if n
        ]
    
    @property
    def flags(self) -> list[Tag]:
        return [t for t in self.tags if t.is_flag]
    
    @property
    def regular_tags(self) -> list[Tag]:
        return [t for t in self.tags if t.is_tag]
    
    @property
    def display_path(self) -> str:
        """Shortened path for display."""
        home = str(Path.home())
        if self.path.startswith(home):
            return "~" + self.path[len(home):]
        return self.path


@dataclass(frozen=True, slots=True)
class ProjectMetadata:
    """Extensible project metadata."""
    project_id: int
    key: str
    value: Optional[str] = None
    updated_at: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True, slots=True)
class RecentProject:
    """Recent project tracking."""
    project_id: int
    opened_at: datetime = field(default_factory=datetime.now)


# Type aliases for repository returns
ProjectWithDetails = Project
GroupWithCounts = Group
TagWithCounts = Tag


# Import Path for display_path property
from pathlib import Path