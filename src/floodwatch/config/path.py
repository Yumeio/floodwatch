"""Filesystem layout and cross-repo path resolution.

Allows ``cctv-floodwatch`` to stay self-contained (with canonical ``configs/``)
while optionally pointing ``FLOODWATCH_MODELS``, ``FLOODWATCH_DATA``,
``FLOODWATCH_RUNS``, or ``FLOODWATCH_CONFIGS`` to an external store (e.g. ``D:\\flood``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

_DEFAULT_ROOT = Path(__file__).resolve().parents[3]
_EXTERNAL_DATA_CANDIDATES = (
    Path("D:/cctv-floodwatch-data"),
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
SEED = 20261028


@dataclass(frozen=True)
class Paths:
    """Resolved workspace and external-store directories for FloodWatch."""

    root: Path
    data: Path
    raw: Path
    processed: Path
    manifests: Path
    models: Path
    runs: Path
    reports: Path
    configs: Path

    @classmethod
    def from_env(cls, root: str | Path | None = None) -> Paths:
        """Resolve directory layout from ``root`` and ``FLOODWATCH_*`` environment variables."""
        r = Path(root or os.environ.get("FLOODWATCH_ROOT") or _DEFAULT_ROOT).resolve()
        env_data = os.environ.get("FLOODWATCH_DATA")
        if env_data:
            data = Path(env_data).resolve()
        elif root is not None or os.environ.get("FLOODWATCH_ROOT") or (r / "data").exists():
            data = (r / "data").resolve()
        else:
            ext = next((c for c in _EXTERNAL_DATA_CANDIDATES if c.exists()), None)
            data = ext.resolve() if ext is not None else (r / "data").resolve()
        models = Path(os.environ.get("FLOODWATCH_MODELS") or (r / "models")).resolve()
        runs = Path(os.environ.get("FLOODWATCH_RUNS") or (r / "runs")).resolve()
        configs = Path(os.environ.get("FLOODWATCH_CONFIGS") or (r / "configs")).resolve()
        reports = Path(os.environ.get("FLOODWATCH_REPORTS") or (r / "reports")).resolve()
        return cls(
            root=r,
            data=data,
            raw=data / "raw",
            processed=data / "processed",
            manifests=data / "manifests",
            models=models,
            runs=runs,
            reports=reports,
            configs=configs,
        )

    def ensure_dirs(self) -> None:
        """Create writable data, runs, and reports directories if they do not exist."""
        for path in (self.data, self.raw, self.processed, self.manifests, self.runs, self.reports):
            path.mkdir(parents=True, exist_ok=True)


def get_paths(root: str | Path | None = None) -> Paths:
    """Return a freshly resolved :class:`Paths` instance from environment variables."""
    return Paths.from_env(root=root)


def resolve_asset(rel_or_abs: str | Path, paths: Paths | None = None) -> Path:
    """Resolve a path across ``ROOT``, ``MODELS``, ``CONFIGS``, and ``DATA``.

    For example, ``"models/water_presence.onnx"`` resolves to ``paths.root / "models/water_presence.onnx"``
    when present locally, or falls back to ``paths.models / "water_presence.onnx"`` when
    ``FLOODWATCH_MODELS`` points to an external directory.
    """
    p = paths or get_paths()
    candidate = Path(rel_or_abs)
    if candidate.is_absolute():
        return candidate

    local = p.root / candidate
    if local.exists():
        return local

    norm = candidate.as_posix()
    prefix_map = (
        ("models/", p.models),
        ("configs/", p.configs),
        ("data/", p.data),
        ("runs/", p.runs),
        ("reports/", p.reports),
    )
    for prefix, base in prefix_map:
        if norm.startswith(prefix):
            mapped = base / norm[len(prefix) :]
            if mapped.exists():
                return mapped
            return mapped
    return local


_DEFAULT = Paths.from_env()
ROOT = _DEFAULT.root
DATA = _DEFAULT.data
RAW = _DEFAULT.raw
PROCESSED = _DEFAULT.processed
MANIFESTS = _DEFAULT.manifests
MODELS = _DEFAULT.models
RUNS = _DEFAULT.runs
REPORTS = _DEFAULT.reports
CONFIGS = _DEFAULT.configs


def ensure_dirs() -> None:
    """Create default writable data, runs, and reports directories."""
    get_paths().ensure_dirs()


def relpath(path: Path, root: Path | None = None) -> str:
    """Path relative to ROOT (or ``data/...`` relative to DATA) with forward slashes."""
    p = Path(path).resolve()
    paths = get_paths()
    base = (root or paths.root).resolve()
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        try:
            return "data/" + p.relative_to(paths.data.resolve()).as_posix()
        except ValueError:
            return p.as_posix()


def resolve(rel: str | Path) -> Path:
    """Inverse of :func:`relpath` with cross-repo ``DATA`` fallback."""
    return resolve_asset(rel)


def stem_key(path: Path) -> str:
    """Return the lowercase filename stem used as a normalized lookup key."""
    return Path(path).stem.lower()


def fmt_bytes(n: float) -> str:
    """Format a byte count using binary (1024-based) human-readable units."""
    val = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            return f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} TB"
