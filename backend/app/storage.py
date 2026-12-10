"""Private runtime roots, without changing permissions of existing directories."""

from pathlib import Path


def private_directory(path: Path) -> Path:
    # mkdir(parents=True) applies mode only to the leaf. Explicitly create each
    # missing parent so a CLI-first nested runtime path is private too.
    if not path.exists():
        private_directory(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)
    if not path.is_dir():
        raise NotADirectoryError(path)
    return path
