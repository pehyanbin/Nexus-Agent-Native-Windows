import os, json, asyncio, secrets, shutil
from pathlib import Path
from fastapi import FastAPI, Request, UploadFile, File
from fastapi.responses import JSONResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from .storage import get, save, items, uid, remove, db, prefs, memories, history, redact
from . import runtime as rt
from .files import raw, safe, write, MAX
from .registry import registry
from .providers import configure, discover, complete
from pydantic import ValidationError
import httpx

TOKEN = secrets.token_urlsafe(32)
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
rt.restore()


@app.middleware("http")
async def security(req: Request, call_next):
    if req.url.hostname not in ("127.0.0.1", "localhost", "testserver"):
        return Response(status_code=403)
    if req.url.path.startswith("/api"):
        if not secrets.compare_digest(
            req.headers.get("authorization", ""), "Bearer " + TOKEN
        ):
            return Response(status_code=401)
        if int(req.headers.get("content-length", "0")) > MAX + 32768:
            return Response(status_code=413)
    r = await call_next(req)
    r.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; img-src 'self' data:",
        }
    )
    return r


@app.exception_handler(RequestValidationError)
async def invalid(req, e):
    return JSONResponse({"error": "Invalid request"}, 400)


@app.get("/api/events")
async def events():
    async def feed():
        last = -1
        while True:
            if last != rt.revision:
                last = rt.revision
                yield "data: " + str(last) + "\n\n"
            await asyncio.sleep(0.10)

    return StreamingResponse(feed(), media_type="text/event-stream")


@app.post("/api/upload/{pid}")
async def upload(pid: str, file: UploadFile = File(...)):
    try:
        if not prefs()["writes"]:
            raise ValueError("Workspace changes disabled")
        data = await file.read(MAX + 1)
        if not file.filename or "/" in file.filename:
            raise ValueError("Invalid upload")
        async with rt.locks[pid]:
            result = write(pid, file.filename, data, "upload", True)
        rt.notify()
        return result
    except Exception as e:
        return JSONResponse({"error": rt.failure(e)}, 400)


@app.post("/api/{op}")
async def rpc(op: str, d: dict):
    try:
        cfg = prefs()
        pid = d.get("project") or cfg["project"]
        get("project", pid)
        if op == "state":
            tasks = [rt.public(rt.live.get(x["id"], x)) for x in items("task", pid)]
            return dict(
                name=os.getenv("NEXUS_NAME", "Nexus Agent"),
                prefs=cfg,
                projects=items("project"),
                profiles=items("profile"),
                chats=items("chat", pid),
                tasks=tasks,
                history=history(pid),
                memories=memories(pid),
                tools=[v.public() for v in registry.values()],
                docker=bool(shutil.which("docker")),
            )
        if op == "download":
            return Response(
                raw(safe(pid, d["path"])),
                media_type="application/octet-stream",
                headers={"Content-Disposition": "attachment"},
            )
        result = {}
        if op == "start":
            return await rt.start(
                pid,
                d.get("chat"),
                d["prompt"],
                d.get("mode", cfg["mode"]),
                d.get("groups", []),
                d.get("provider", cfg["provider"]),
                d.get("attachments", []),
                d.get("direct"),
            )
        elif op == "control":
            await rt.control(d["id"], d["action"], d.get("event"))
        elif op == "file":
            tool = registry[d["name"]]
            if tool.group != "Files":
                raise ValueError("File tool required")
            if tool.permission != "read" and (
                not cfg["writes"] or d.get("confirmed") is not True
            ):
                raise ValueError("Requires write access and confirmation")
            async with rt.locks[pid]:
                result = await tool.run({"project": pid}, d["args"], None)
            if tool.permission == "read":
                return result
        elif op == "project":
            name = d["name"].strip()[:60]
            if not name:
                raise ValueError("Provide a project name")
            result = save("project", dict(id=uid(), name=name))
            save("prefs", dict(cfg, project=result["id"]))
        elif op == "rename":
            chat = get("chat", d["id"])
            result = save("chat", dict(chat, name=d["name"][:100]))
        elif op == "deleteChat":
            chat = get("chat", d["id"])
            tasks = [
                x for x in items("task", chat["project"]) if x["chat"] == chat["id"]
            ]
            if any(x["id"] in rt.running for x in tasks):
                raise ValueError("Stop running tasks first")
            for x in tasks:
                remove("task", x["id"])
                rt.live.pop(x["id"], None)
            remove("chat", chat["id"])
        elif op == "memory":
            key = d.get("id")
            if key and get("memory", key)["project"] != pid:
                raise ValueError("Wrong project")
            if d.get("delete"):
                remove("memory", key)
            else:
                save(
                    "memory",
                    dict(
                        project=pid,
                        id=key or uid(),
                        content=redact(d["content"][:4096]),
                    ),
                )
        elif op == "prefs":
            for k, v in d.items():
                if k not in cfg or k in ("updated", "id") or type(v) != type(cfg[k]):
                    raise ValueError("Invalid preference")
                if k == "provider" and v != "local":
                    get("profile", v)
                if k == "iterations" and not 1 <= v <= 80:
                    raise ValueError("Choose 1 to 80 steps")
                if k == "retention" and not 0 <= v <= 3650:
                    raise ValueError("Choose 0 to 3650 days")
                cfg[k] = v
            save("prefs", cfg)
        elif op == "profile":
            result = configure(d)
            save("prefs", dict(cfg, provider=result["id"]))
        elif op == "removeProfile":
            get("profile", d["id"])
            remove("profile", d["id"])
            db.execute("DELETE FROM secrets WHERE id=?", (d["id"],))
            if cfg["provider"] == d["id"]:
                save("prefs", dict(cfg, provider="local"))
        elif op == "discover":
            return {"models": await discover(get("profile", d["id"]))}
        elif op == "test":
            p = get("profile", d["id"])
            async with asyncio.timeout(p["timeout"]):
                _, usage = await complete(
                    p,
                    [
                        dict(role="system", content="Connection test"),
                        dict(role="user", content="Reply OK"),
                    ],
                    [],
                    "native",
                    lambda _: None,
                )
            return dict(connected=True, tokens=usage)
        else:
            raise ValueError("Unknown request")
        rt.notify()
        return result
    except ValidationError as e:
        return JSONResponse({"error": e.errors(include_input=False)[0]["msg"]}, 400)
    except httpx.HTTPError:
        return JSONResponse({"error": "Could not reach provider"}, 400)
    except Exception as e:
        return JSONResponse({"error": rt.failure(e)}, 400)


dist = Path(__file__).resolve().parent.parent / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
