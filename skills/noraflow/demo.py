"""Generate the bundled D1 comparison outside the target project, or fall back to D0."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
from gate import route


def temporary_root():
    # gettempdir() can probe the working tree by writing a file before validation.
    root = Path(os.environ.get("TMPDIR") or "/tmp").resolve(strict=True)
    for directory in (root, *root.parents):
        if directory in (Path.cwd(), Path(__file__).resolve().parent) or os.path.lexists(
            directory / ".git"
        ):
            raise ValueError("temporary directory overlaps a project")
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("example", choices=["jump"])
    parser.parse_args()
    try:
        data = json.load(sys.stdin)
        if not isinstance(data, dict) or route(data)["next"] != "demo":
            raise ValueError("demo permission missing")
        demo = data["demo"]
        if demo["level"] != "D1" or demo.get("real_resources", False) is not False:
            raise ValueError("only an offline D1 is supported")
        content = Path(__file__).with_name("jump.html").read_bytes()
        folder = Path(tempfile.mkdtemp(prefix="noraflow-", dir=temporary_root()))
        page = folder / "jump.html"
        try:
            with page.open("xb") as output:
                output.write(content)
        except OSError:
            page.unlink(missing_ok=True)
            folder.rmdir()
            raise
        print(page)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError) as error:
        print(f"D0 only ({error})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
