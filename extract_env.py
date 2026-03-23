from __future__ import annotations

import argparse
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

ENV_FILENAMES = (".env", ".env.local")
DEFAULT_IGNORED_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        ".next",
        "dist",
        "build",
        "venv",
        ".venv",
        "__pycache__",
    }
)


@dataclass(frozen=True)
class ExportRecord:
    source: Path
    destination: Path


@dataclass(frozen=True)
class ExportSummary:
    source_root: Path
    destination_root: Path
    project_count: int
    file_count: int
    exports: tuple[ExportRecord, ...]


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Recursively find .env/.env.local files under a root folder and export "
            "renamed copies into a mirrored snapshot directory."
        )
    )
    parser.add_argument("root_path", help="Root folder to scan for projects")
    parser.add_argument(
        "--output-base",
        default=None,
        help="Base directory where the export root folder will be created",
    )
    return parser.parse_args(argv)


def resolve_source_root(root_path: str | Path) -> Path:
    source_root = Path(root_path).expanduser().resolve()
    if not source_root.exists():
        raise ValueError(f"Root path does not exist: {source_root}")
    if not source_root.is_dir():
        raise ValueError(f"Root path is not a directory: {source_root}")
    return source_root


def export_env_files(
    root_path: str | Path,
    output_base: str | Path | None = None,
    ignored_dirs: Iterable[str] = DEFAULT_IGNORED_DIRS,
) -> ExportSummary:
    source_root = resolve_source_root(root_path)
    destination_base = resolve_destination_base(source_root, output_base)
    destination_base.mkdir(parents=True, exist_ok=True)

    destination_root = destination_base / source_root.name
    if output_base is not None and _paths_overlap(source_root, destination_root):
        raise ValueError(
            "Destination root overlaps the source root. Choose a different "
            f"output base path: {destination_root}"
        )
    if destination_root.exists():
        shutil.rmtree(destination_root)
    destination_root.mkdir(parents=True, exist_ok=True)

    ignored = set(ignored_dirs)
    exports: list[ExportRecord] = []
    project_count = 0

    for current_root, dir_names, file_names in _walk_project_dirs(source_root, ignored):
        available_envs = [name for name in ENV_FILENAMES if name in file_names]
        if not available_envs:
            continue

        project_count += 1
        project_dir = Path(current_root)
        relative_parent = project_dir.parent.relative_to(source_root)
        target_dir = destination_root / relative_parent
        target_dir.mkdir(parents=True, exist_ok=True)

        for env_name in available_envs:
            source_file = project_dir / env_name
            suffix = env_name.removeprefix(".")
            destination_file = target_dir / f"{project_dir.name}.{suffix}"
            try:
                shutil.copy2(source_file, destination_file)
            except OSError as exc:
                raise RuntimeError(
                    f"Failed to copy '{source_file}' to '{destination_file}': {exc}"
                ) from exc
            exports.append(ExportRecord(source=source_file, destination=destination_file))

    return ExportSummary(
        source_root=source_root,
        destination_root=destination_root,
        project_count=project_count,
        file_count=len(exports),
        exports=tuple(exports),
    )


def _walk_project_dirs(source_root: Path, ignored_dirs: set[str]):
    for current_root, dir_names, file_names in source_root.walk(top_down=True):
        dir_names[:] = sorted(name for name in dir_names if name not in ignored_dirs)
        yield current_root, dir_names, file_names


def resolve_destination_base(
    source_root: Path, output_base: str | Path | None
) -> Path:
    if output_base is not None:
        return Path(output_base).expanduser().resolve()

    for candidate_base in _default_output_base_candidates(Path.cwd().resolve()):
        candidate_root = candidate_base / source_root.name
        if not _paths_overlap(source_root, candidate_root):
            return candidate_base

    raise ValueError(
        "Could not find a safe default output location. "
        "Use --output-base to choose one explicitly."
    )


def _default_output_base_candidates(cwd: Path):
    yield cwd
    for ancestor in cwd.parents:
        yield ancestor / "extract_env_exports"
        yield ancestor


def _paths_overlap(source_root: Path, destination_root: Path) -> bool:
    return source_root == destination_root or source_root.is_relative_to(
        destination_root
    ) or destination_root.is_relative_to(source_root)


def format_summary(summary: ExportSummary) -> str:
    return "\n".join(
        [
            f"Source root: {summary.source_root}",
            f"Destination root: {summary.destination_root}",
            f"Project folders matched: {summary.project_count}",
            f"Env files copied: {summary.file_count}",
        ]
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        summary = export_env_files(args.root_path, args.output_base)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(format_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
