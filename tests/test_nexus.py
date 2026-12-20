import os, json, asyncio, unittest, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
import httpx
from bs4 import BeautifulSoup

home = tempfile.TemporaryDirectory()
os.environ["NEXUS_HOME"] = home.name
from backend.api import app, TOKEN
from backend import runtime as rt
from backend.storage import items, uid, get, root, save, history, db, memories, prefs
from backend.files import files, safe
from backend.registry import registry, calculate
from backend.research import results, normalize, public
from backend.terminal import terminal, manifest, sync


class Provider(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def reply(self, data, status=200, mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.end_headers()
        self.wfile.write(data.encode())

    def do_GET(self):
        if self.path == "/v1/models":
            self.reply('{"data":[{"id":"test-stream"}]}')
        else:
            self.reply("{}", 404)

    def do_POST(self):
        if (
            self.path != "/v1/chat/completions"
            or self.headers.get("Authorization") != "Bearer test-key-12345"
        ):
            return self.reply("{}", 401)
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        Provider.seen.append(body)
        last = body["messages"][-1]
        if body["model"] == "fallback":
            if "tools" in body:
                return self.reply('{"error":"tools unsupported"}', 400)
            content = (
                {"tool": "calculate", "arguments": {"expression": "5+8"}}
                if "OBSERVATION" not in last["content"]
                else {"answer": "Thirteen"}
            )
            return self.reply(
                json.dumps(
                    dict(choices=[dict(message=dict(content=json.dumps(content)))])
                )
            )
        if last["role"] == "tool":
            r = json.loads(last["content"])
            parts = [
                dict(content="Saved "),
                dict(content=str(r["data"]["bytes"]) + " bytes."),
            ]
        else:
            parts = [
                dict(
                    tool_calls=[
                        dict(
                            index=0,
                            id="tool-1",
                            function=dict(
                                name="create_file", arguments='{"path":"hello.txt",'
                            ),
                        )
                    ]
                ),
                dict(
                    tool_calls=[
                        dict(index=0, function=dict(arguments='"content":"Hello"}'))
                    ]
                ),
            ]
        lines = [dict(choices=[dict(delta=d)]) for d in parts] + [
            dict(choices=[], usage={"total_tokens": 22})
        ]
        self.reply(
            "".join("data: " + json.dumps(d) + "\n\n" for d in lines)
            + "data: [DONE]\n\n",
            mime="text/event-stream",
        )


class Nexus(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Provider)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    async def asyncSetUp(self):
        self.pid = save("project", dict(id=uid(), name="Testing"))["id"]
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver/api/",
            headers={"Authorization": "Bearer " + TOKEN},
        )

    async def asyncTearDown(self):
        await self.client.aclose()

    async def req(self, url, **kw):
        r = await self.client.post(url, json=kw)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    async def profile(self, model):
        return await self.req(
            "profile",
            name="Provider",
            base=f"http://127.0.0.1:{self.server.server_port}",
            model=model,
            key="test-key-12345",
            stream=model != "fallback",
        )

    async def wait(self, key):
        for _ in range(200):
            if key not in rt.running:
                return get("task", key)
            await asyncio.sleep(0.015)
        self.fail("Task did not settle")

    async def test_native_stream_approval_and_resumption(self):
        p = await self.profile("test-stream")
        self.assertEqual(
            (await self.req("discover", id=p["id"]))["models"], ["test-stream"]
        )
        r = await self.req(
            "start",
            project=self.pid,
            prompt="Create hello.txt",
            provider=p["id"],
            groups=["Files"],
        )
        t = await self.wait(r["id"])
        self.assertEqual(t["status"], "waiting", t.get("error"))
        self.assertFalse((root(self.pid) / "hello.txt").exists())
        rt.live.pop(t["id"])
        await self.req(
            "control", id=t["id"], event=t["events"][0]["id"], action="approve"
        )
        t = await self.wait(t["id"])
        self.assertEqual(t["answer"], "Saved 5 bytes.")
        self.assertEqual(t["tokens"], 44)
        self.assertEqual((root(self.pid) / "hello.txt").read_text(), "Hello")
        self.assertEqual(Provider.seen[-1]["messages"][-1]["role"], "tool")
        for data in (await self.req("state", project=self.pid), Provider.seen, t):
            self.assertNotIn("test-key-12345", json.dumps(data))

    async def test_structured_fallback(self):
        p = await self.profile("fallback")
        task = await self.req(
            "start",
            project=self.pid,
            provider=p["id"],
            prompt="Add",
            groups=["Calculator"],
        )
        t = await self.wait(task["id"])
        self.assertEqual(t["answer"], "Thirteen", t.get("error"))
        self.assertEqual(t["events"][0]["result"]["result"], 13)

    async def test_modes_and_denial(self):
        for mode in ("Plan", "Chat", "Agent"):
            key = (
                await self.req(
                    "start",
                    project=self.pid,
                    provider="local",
                    prompt="/remember green",
                    groups=["Memory"],
                    mode=mode,
                )
            )["id"]
            t = await self.wait(key)
            if mode == "Agent":
                self.assertEqual(t["status"], "waiting")
                await rt.control(key, "pause")
                await rt.control(key, "resume")
                t = await self.wait(key)
                await rt.control(key, "deny", t["events"][-1]["id"])
                await self.wait(key)
            self.assertFalse(memories(self.pid))

    async def test_cancel(self):
        t = (await rt.start(self.pid, None, "/files", "Agent", ["Files"], "local", []))[
            "id"
        ]
        await rt.control(t, "stop")
        self.assertEqual(get("task", t)["status"], "stopped")

    async def test_auth_and_overwrite(self):
        self.assertEqual(
            (
                await self.client.post("state", headers={"Authorization": ""}, json={})
            ).status_code,
            401,
        )
        r = await self.client.post(
            "file", json=dict(name="write_file", args=dict(path="bad", content="t"))
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(
            (
                await self.client.post(
                    "profile",
                    json=dict(name="invalid", model="x", base="http://example.org"),
                )
            ).status_code,
            400,
        )

    def test_files_and_backups(self):
        p = self.pid
        files(p, "create_directory", "sub")
        files(p, "create_file", "sub/a", "alpha")
        files(p, "append_file", "sub/a", "-beta")
        files(p, "edit_file", "sub/a", "new", old="beta")
        files(p, "copy_file", "sub/a", destination="b")
        files(p, "move_file", "b", destination="c")
        files(p, "rename_file", "c", destination="d")
        files(p, "delete_file", "d")
        seq = history(p)[0]["seq"]
        files(p, "restore_file", "d", seq=seq)
        self.assertEqual(files(p, "read_file", "d")["content"], "alpha-new")
        self.assertTrue(files(p, "generate_diff", "d", "next")["diff"])
        self.assertEqual(
            len(files(p, "search_file_content", query="alpha")["matches"]), 2
        )
        self.assertEqual(len(files(p, "search_files", query="d")["matches"]), 1)
        self.assertEqual(files(p, "get_file_info", "d")["size"], 9)
        with self.assertRaises(ValueError):
            files(p, "create_file", "d", "collision")

    def test_unsafe_paths(self):
        for path in (
            "../vault.key",
            "/etc/passwd",
            "foo/../bar",
            "C:\\bad",
            "../foo",
            "NUL",
        ):
            with self.assertRaises(ValueError):
                safe(self.pid, path)
        if os.name != "nt":
            (root(self.pid) / "link").symlink_to(root(self.pid).parent)
            with self.assertRaises(ValueError):
                safe(self.pid, "link/secret")

    def test_search(self):
        row = '<a class="result-link" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fa%23b">A</a><td class="result-snippet">Text</td>'
        self.assertEqual(
            results(BeautifulSoup(row * 2, "html.parser")),
            [dict(title="A", url="https://example.org/a", snippet="Text")],
        )
        for ip in (
            "127.0.0.1",
            "10.0.0.1",
            "::1",
            "::ffff:192.168.0.1",
            "169.254.169.254",
            "224.0.0.1",
        ):
            self.assertFalse(public(ip))
        with self.assertRaises(ValueError):
            normalize("file:///tmp/x")

    def test_schema_and_calc(self):
        with self.assertRaises(ValueError):
            registry["read_file"].check({"path": "test", "extra": 1})
        for expr in ('open("x")', "2**100000"):
            with self.assertRaises(ValueError):
                calculate(None, None, expr)

    async def test_runner_fails_closed(self):
        with patch("backend.terminal.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "Docker"):
                await terminal(self.pid, "id", print)

    def test_sync(self):
        p = self.pid
        files(p, "create_file", "f", "old")
        sync(p, manifest(p, root(p)), {"f": (b"new", 0)})
        self.assertEqual(files(p, "read_file", "f")["content"], "new")
        self.assertTrue(history(p)[0]["restorable"])

    @unittest.skipUnless(
        os.getenv("NEXUS_TEST_DOCKER") == "1", "requires prebuilt runner"
    )
    async def test_real_container(self):
        r = await terminal(
            self.pid,
            "test $(id -u) != 0 && python -V && node -v && git init && echo done > out",
            lambda *a: None,
        )
        self.assertEqual(r["exit_code"], 0, r["stderr"])
        self.assertEqual(files(self.pid, "read_file", "out")["content"], "done\n")

    async def test_permissions_rechecked(self):
        key = (
            await self.req(
                "start",
                project=self.pid,
                provider="local",
                prompt="/remember green",
                groups=["Memory"],
                mode="Agent",
            )
        )["id"]
        t = await self.wait(key)
        self.assertEqual(t["status"], "waiting")
        await self.req("prefs", memory=False)
        try:
            await rt.control(key, "approve", t["events"][-1]["id"])
            t = await self.wait(key)
            self.assertEqual(t["events"][-1]["status"], "error")
            self.assertFalse(memories(self.pid))
        finally:
            await self.req("prefs", memory=True)

    def test_project_isolation(self):
        remote = save("project", dict(id=uid(), name="Other"))["id"]
        save("memory", dict(id=uid(), project=self.pid, content="private"))
        files(self.pid, "create_file", "a", "private")
        self.assertEqual(memories(remote), [])
        self.assertEqual(files(remote, "list_directory")["files"], [])

    async def test_credential_rebinding(self):
        p = await self.profile("original")
        p = await self.req(
            "profile",
            id=p["id"],
            base="https://example.org/v1",
            name="Moved",
            model="original",
        )
        self.assertFalse(p["hasKey"])
