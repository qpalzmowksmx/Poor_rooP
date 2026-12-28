#!/usr/bin/env python3
"""Verify a Strata source snapshot and exercise patch stacks on temporary copies."""

import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches"
ENGINE = Path("engine/src/nemochonk")
STACKS = {"v0.2.35": ("1", "12"), "v0.2.44": ("1", "13", "12", "123", "12345")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", choices=STACKS)
    parser.add_argument("source", type=Path, help="clean Strata source directory")
    args = parser.parse_args()
    originals = {}
    for line in (PATCH / (args.tag + ".sha256")).read_text().splitlines():
        checksum, name = line.split()
        source = args.source / name
        if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != checksum:
            parser.error(f"expected unmodified {args.tag} file with LF line endings: {source}")
        originals[name] = source

    for stack in STACKS[args.tag]:
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            (work / ENGINE).mkdir(parents=True)
            for name, src in originals.items():
                shutil.copyfile(src, work / name)
            patches = []
            for index in stack:
                patch, = PATCH.glob(f"0{index}-*.diff")
                patches.append(patch)
                subprocess.run(["git", "apply", "--whitespace=error", patch], cwd=work, check=True)
            for header in ("masks.hpp", "grouped.hpp"):
                if (work / ENGINE / header).read_bytes() != (ROOT / "src/l3" / header).read_bytes():
                    raise SystemExit(f"header mismatch: {header}")
            for patch in reversed(patches):
                subprocess.run(["git", "apply", "--reverse", patch], cwd=work, check=True)
            after = {str(p.relative_to(work)): p.read_bytes() for p in (work / ENGINE).rglob("*") if p.is_file()}
            if after != {n: src.read_bytes() for n, src in originals.items()}:
                raise SystemExit("reverse application did not restore the original sources")
        print("PASS", args.tag, "+".join("0" + index for index in stack))


if __name__ == "__main__":
    main()
