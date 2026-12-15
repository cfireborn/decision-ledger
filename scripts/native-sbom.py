"""Produce a CycloneDX inventory from the locked native target's Cargo tree."""

import json
from pathlib import Path
import re
import sys
from urllib.parse import quote


def main(source: Path, tree: Path, output: Path) -> None:
    packages = set()
    for entry in tree.read_text(encoding="utf-8").splitlines():
        entry = entry.removesuffix(" (*)").replace(" (proc-macro)", "")
        package = re.fullmatch(r"([A-Za-z0-9_-]+) v([^ ]+)(?: \((.+)\))?", entry)
        if package is None:
            raise ValueError(f"Unrecognized Cargo tree entry: {entry!r}")
        name, version, checkout = package.groups()
        if checkout:
            if not Path(checkout).is_relative_to(source):
                raise ValueError(f"Unaudited dependency source: {checkout}")
            continue
        packages.add((name, version))

    if not packages:
        raise ValueError("The native dependency graph is empty.")

    components = [
        {
            "type": "library",
            "name": name,
            "version": version,
            "purl": f"pkg:cargo/{quote(name, safe='-_.')}@{quote(version, safe='-_.')}",
        }
        for name, version in sorted(packages)
    ]
    output.write_text(json.dumps({
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "components": components,
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*(Path(argument).resolve() for argument in sys.argv[1:]))
