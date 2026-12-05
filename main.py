"""Copy shipped entry.png to /output/entry.png using Python stdlib only."""

import os
from pathlib import Path
import shutil
import tempfile


def copy_entry() -> Path:
    src = Path(__file__).resolve().parent / "entry.png"
    data = src.read_bytes()

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="entry_", suffix=".png", delete=False) as tmp:
            tmp.write(data)
            tmp.flush()
            tmp_path = Path(tmp.name)

        targets = [
            Path("/output/entry.png"),
            Path.cwd() / "output" / "entry.png",
        ]
        last_err = None
        for dest in targets:
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(tmp_path, dest)
                return dest
            except OSError as exc:
                last_err = exc
        raise last_err
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def main() -> None:
    dest = copy_entry()
    print(f"Wrote {dest}")


if __name__ == "__main__":
    main()
