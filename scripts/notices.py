"""Collect installed npm package license and notice files for the web distribution."""

from pathlib import Path
import json

packages = json.loads(Path("package-lock.json").read_text())["packages"]
with Path("THIRD-PARTY-NOTICES.txt").open("w", encoding="utf-8") as out:
    for path, meta in sorted(packages.items()):
        d = Path(path)
        if not path or not d.is_dir() or meta.get("dev"):
            continue
        print(
            path.split("node_modules/")[-1],
            meta["version"],
            meta.get("license", ""),
            file=out,
        )
        print("-" * 70, file=out)
        for f in sorted(d.iterdir()):
            if f.is_file() and f.name.lower().startswith(
                ("license", "licence", "notice", "thirdpartynotice", "copyright")
            ):
                print(f.read_text(encoding="utf-8", errors="replace"), file=out)
        print(file=out)
