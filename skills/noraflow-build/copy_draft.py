"""Copy one explicitly approved OpenSpec change into a sibling Git worktree."""

import argparse
import re
import shutil
import subprocess
from pathlib import Path


def common_dir(root):
    value = subprocess.check_output(
        ["git", "-C", root, "rev-parse", "--path-format=absolute", "--git-common-dir"],
        text=True,
    )
    return Path(value.strip()).resolve(strict=True)


def copy_draft(source, target, change):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", change):
        raise ValueError("invalid change ID")
    source, target = source.resolve(strict=True), target.resolve(strict=True)
    if source == target or common_dir(source) != common_dir(target):
        raise ValueError("expected a different worktree of this repository")
    for root in (source, target):
        if not (root / ".git").exists():
            raise ValueError("use the worktree root")
        for directory in (root / "openspec", root / "openspec/changes"):
            if directory.is_symlink() or not directory.is_dir():
                raise ValueError(f"expected initialized OpenSpec directory: {directory}")
    src, dst = (root / "openspec/changes" / change for root in (source, target))
    if src.is_symlink() or not src.is_dir():
        raise ValueError("expected a local draft directory")
    if dst.is_symlink() or dst.exists():
        raise FileExistsError(f"destination already exists: {dst}")
    for path in src.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f"unsupported draft entry: {path}")
    # No merge, move or cleanup. Both copies stay available for review on failure.
    shutil.copytree(src, dst, symlinks=True)
    subprocess.run(["diff", "-qr", "--no-dereference", src, dst], check=True)
    return dst


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("change")
    args = parser.parse_args()
    try:
        print(copy_draft(Path.cwd(), args.target, args.change))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
