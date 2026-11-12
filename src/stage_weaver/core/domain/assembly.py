"""Pure data classes for assembly intent and references (zero dependencies)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class AssetRef:
    """A single asset reference with its pinned version and status.

    Maps 1:1 from the Asset Manager catalog (asset + latest version snapshot).
    """

    id: int
    name: str
    department: str
    file_path: str
    version_num: int
    status: str = "published"
    shot_id: int = 0
    created_by: str = ""

    @property
    def exists_on_disk(self) -> bool:
        """Whether the referenced file path resolves to an existing file."""
        return Path(self.file_path).exists()


@dataclass(frozen=True)
class VariantChoice:
    """A variant selection to apply to an assembled prim."""

    asset_ref: AssetRef
    variant_set: str
    variant_name: str


@dataclass(frozen=True)
class AssemblySpec:
    """Assembly intent: what to assemble, and under which rule."""

    show: str
    seq: str
    shot: str
    rule: str = "latest"  # latest | pinned


@dataclass
class AssemblyResult:
    """Outcome of an assembly run: per-ref status + output path."""

    spec: AssemblySpec
    output_path: Path | None = None
    refs: list[AssetRef] = field(default_factory=list)
    missing: list[AssetRef] = field(default_factory=list)
    outdated: list[AssetRef] = field(default_factory=list)
    success: bool = False
    message: str = ""

    def summary(self) -> str:
        """One-line summary for CLI / status bar."""
        n = len(self.refs)
        if self.success:
            return (
                f"OK {n} refs: {len(self.missing)} missing, "
                f"{len(self.outdated)} outdated → {self.output_path}"
            )
        return f"FAILED: {self.message}"
