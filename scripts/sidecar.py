"""Run from the app root during a native Tauri build."""

import subprocess, sys, re, os
from pathlib import Path

triple = (
    os.getenv("NEXUS_TARGET_TRIPLE")
    or re.search(
        r"^host: (\S+)", subprocess.check_output(["rustc", "-vV"], text=True), re.M
    )[1]
)
target = Path("src-tauri/binaries")
target.mkdir(exist_ok=True)
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onefile",
        "--name",
        "nexus-server-" + triple,
        "--distpath",
        str(target),
        "--add-data",
        "dist" + os.pathsep + "dist",
        "--collect-submodules",
        "uvicorn",
        "--collect-data",
        "docx",
        "--collect-all",
        "bs4",
        "--exclude-module",
        "torch",
        "--exclude-module",
        "matplotlib",
        "launch.py",
    ],
    check=True,
)
