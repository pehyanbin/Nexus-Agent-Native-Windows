"""Optional browser integration suite. Run from the repository root after npm run build."""

import os, sys, tempfile, subprocess, shutil
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    proc = subprocess.Popen(
        [sys.executable, "launch.py"],
        env={
            **os.environ,
            "NEXUS_HOME": tmp,
            "NEXUS_PORT": "0",
            "NEXUS_OPEN_BROWSER": "0",
        },
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        url = proc.stdout.readline().split()[-1]
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"))
        page = browser.new_page(viewport={"width": 1360, "height": 850})
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "dialog",
            lambda d: d.accept("demo.py") if d.type == "prompt" else d.accept(),
        )
        page.goto(url)

        def click(name):
            page.get_by_role("button", name=name, exact=True).first.click()

        def send(prompt):
            page.locator("#prompt").fill(prompt)
            page.locator("#prompt").press("Enter")

        send("/calc 17*13")
        expect(page.locator(".md strong")).to_have_text("221")
        send("/remember Prefer metric units")
        click("Allow once")
        expect(page.locator("article").last.locator(".done")).to_be_visible()
        click("Settings")
        click("Memory")
        expect(page.get_by_role("dialog")).to_contain_text("Prefer metric units")
        click("Appearance")
        click("dark")
        expect(page.locator(".app")).to_have_class(__import__("re").compile("dark"))
        click("Close")
        click("Workspace files")
        click("File")
        page.locator(".monaco-editor").first.wait_for()
        page.locator(".monaco-editor textarea").first.focus()
        page.keyboard.type("print(42)")
        click("View diff")
        page.locator(".monaco-diff-editor").first.wait_for()
        click("Save")
        expect(page.get_by_text("Saved changes")).to_be_visible()
        click("Close inspector")
        send("/read demo.py")
        expect(page.locator(".md").last).to_contain_text("print(42)")
        page.reload()
        expect(page.locator(".recent")).to_contain_text("/calc")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator(".brand .mobile").click()
        page.get_by_text("How can I help you?").wait_for()
        assert page.locator("body").evaluate("el=>el.scrollWidth") <= 390
        assert not errors, errors
        print("Browser workflow passed")
        browser.close()
    finally:
        if "browser" in locals() and browser.is_connected():
            browser.close()
        proc.terminate()
        proc.wait(timeout=10)
