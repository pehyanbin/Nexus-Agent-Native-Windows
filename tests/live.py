"""Explicit opt-in check against a real OpenAI-compatible server with a disposable data store."""

import asyncio, os, tempfile
from getpass import getpass
from pathlib import Path


async def main():
    from backend.providers import configure
    from backend.runtime import start, running
    from backend.storage import get, prefs

    base = input("Trusted API base URL including version path: ").strip()
    model = input("Model ID: ").strip()
    key = getpass("API key (blank for local inference): ")
    profile = configure(dict(name="Live smoke test", base=base, model=model, key=key))
    obj = "Use the calculate tool exactly once to multiply 173 and 47. Report the exact decimal result as digits without thousands separators."
    t = await start(
        prefs()["project"], None, obj, "Agent", ["Calculator"], profile["id"], []
    )
    await running[t["id"]]
    task = get("task", t["id"])
    assert any(e.get("result", {}).get("result") == 8131 for e in task["events"]), (
        task.get("error") or "Model did not complete the calculator call"
    )
    assert "8131" in task["answer"], "Model did not include the verified result"
    print("Real provider round trip passed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        os.environ["NEXUS_HOME"] = temp
        asyncio.run(main())
