"""Smoke-test a frozen helper, assets and authenticated API. Pass the binary path."""

import os, sys, subprocess, tempfile, re, urllib.request, json

with tempfile.TemporaryDirectory() as data:
    p = subprocess.Popen(
        [sys.argv[1], "--desktop"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env={**os.environ, "NEXUS_HOME": data},
        text=True,
    )
    try:
        base, token = p.stdout.readline().strip().split("#")
        assert base.startswith("http://127.0.0.1:")
        html = urllib.request.urlopen(base, timeout=10).read().decode()
        paths = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
        assert paths
        for path in paths:
            assert (
                urllib.request.urlopen(base.rstrip("/") + path, timeout=10).status
                == 200
            )
        request = urllib.request.Request(
            base + "api/state",
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token,
            },
        )
        state = json.load(urllib.request.urlopen(request, timeout=10))
        assert len(state["tools"]) >= 22
        print("Frozen helper, frontend resources and authenticated state passed")
    finally:
        p.stdin.close()
        p.wait(timeout=15)
