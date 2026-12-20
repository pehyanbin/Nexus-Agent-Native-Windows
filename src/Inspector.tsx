import { useEffect, useState, lazy, Suspense } from "react";
import {
  X,
  ListChecks,
  History,
  Terminal,
  Boxes,
  FolderOpen,
  Globe,
  ChevronRight,
  ChevronDown,
  File,
  Folder,
  Download,
  Trash2,
  FilePlus,
  FolderPlus,
  Upload,
  ArrowRight,
  Check,
} from "lucide-react";
import {
  useApp,
  change,
  notice,
  api,
  fileOp,
  saveBlob,
  panel,
  act,
  submit,
  attach,
} from "./store";
import { Event } from "./main";
import hljs from "highlight.js/lib/common";
const Code = lazy(() => import("./Editor"));
const Console = lazy(() => import("./Console"));
const tabs = {
  Plan: ListChecks,
  Terminal,
  Files: FolderOpen,
  Research: Globe,
  Artifacts: Boxes,
  Logs: History,
};
function Tree({ path = ".", version }) {
  const [files, set] = useState<any[]>([]),
    [open, toggle] = useState({});
  useEffect(() => {
    fileOp("list_directory", { path }).then((r) => set(r.files));
  }, [path, version]);
  return (
    <div className="tree">
      {files.map((x) => (
        <div key={x.path}>
          <button
            onClick={() =>
              x.directory
                ? toggle({ ...open, [x.path]: !open[x.path] })
                : change({ file: x.path })
            }
          >
            {x.directory ? (
              <>
                {open[x.path] ? <ChevronDown /> : <ChevronRight />}
                <Folder />
              </>
            ) : (
              <File />
            )}
            <span className="truncate">{x.path.split("/").pop()}</span>
          </button>
          {x.directory && open[x.path] && (
            <Tree path={x.path} version={version} />
          )}
        </div>
      ))}
      {!files.length && <small>No files here yet</small>}
    </div>
  );
}
export function Files() {
  const { file, data } = useApp();
  const [text, set] = useState(""),
    [orig, original] = useState(""),
    [read, readonly] = useState(true),
    [diff, show] = useState(false),
    [matches, found] = useState<any[]>([]);
  const version = data.history[0]?.seq;
  const load = async () => {
    set("");
    original("");
    readonly(true);
    show(false);
    if (file) {
      const r = await fileOp("read_file", { path: file });
      set(r.content);
      original(r.content);
      readonly(r.readonly);
    }
  };
  useEffect(() => {
    load();
  }, [file]);
  async function op(name, path = file) {
    const destination = ["rename_file", "copy_file", "move_file"].includes(name)
      ? prompt("Destination path", path)
      : undefined;
    if (destination === null) return;
    if (
      !confirm(
        name.replaceAll("_", " ") +
          " “" +
          path +
          "”" +
          (destination ? " → " + destination : "") +
          "?",
      )
    )
      return;
    await fileOp(
      name,
      {
        path,
        destination,
        content: ["write_file", "create_file"].includes(name)
          ? textFor(name)
          : undefined,
      },
      true,
    );
    if (name === "write_file") {
      original(text);
      show(false);
    } else change({ file: name === "create_file" ? path : "" });
    notice("Saved changes");
  }
  function textFor(n) {
    return n === "create_file" ? "" : text;
  }
  async function search(q) {
    if (!q) {
      found([]);
      return;
    }
    found((await fileOp("search_file_content", { query: q })).matches);
  }
  return (
    <div>
      {file ? (
        <>
          <div className="row">
            <button
              className="link truncate"
              onClick={() => {
                if (orig === text || confirm("Discard unsaved edits?"))
                  change({ file: "" });
              }}
            >
              ← Files
            </button>
            <button
              className="icon ml-auto"
              title="Download"
              onClick={async () =>
                saveBlob(
                  await api("download", { path: file }),
                  file.split("/").pop(),
                )
              }
            >
              <Download />
            </button>
            <button
              title="Delete file"
              className="icon danger"
              onClick={() => op("delete_file")}
            >
              <Trash2 />
            </button>
          </div>
          <h3 className="break-all">{file}</h3>
          {read ? (
            <pre className="preview">{text}</pre>
          ) : (
            <>
              <Suspense fallback="Loading editor…">
                <Code
                  file={file}
                  original={orig}
                  content={text}
                  update={(s) => set(s || "")}
                  diff={diff}
                />
              </Suspense>
              <div className="row my-2">
                <button className="soft" onClick={() => show(!diff)}>
                  {diff ? "Edit" : "View diff"}
                </button>
                <button
                  disabled={text === orig}
                  className="primary"
                  onClick={() => op("write_file")}
                >
                  Save
                </button>
              </div>
            </>
          )}
          <div className="row">
            {["rename", "move", "copy"].map((n) => (
              <button
                className="soft capitalize"
                key={n}
                onClick={() => op(n + "_file")}
              >
                {n}
              </button>
            ))}
          </div>
        </>
      ) : (
        <>
          <div className="row">
            <button
              className="soft"
              onClick={() => {
                let p = prompt("New file path");
                if (p) op("create_file", p);
              }}
            >
              <FilePlus />
              File
            </button>
            <button
              className="soft"
              onClick={() => {
                let p = prompt("Folder path");
                if (p) op("create_directory", p);
              }}
            >
              <FolderPlus />
              Folder
            </button>
            <label className="cursor-pointer ml-auto" title="Upload and attach">
              <Upload />
              <input
                type="file"
                hidden
                multiple
                onChange={(e) => attach(e.target.files)}
              />
            </label>
          </div>
          <input
            className="field my-3"
            placeholder="Find in files · Enter"
            onKeyDown={(e) => {
              if (e.key === "Enter") search(e.currentTarget.value);
            }}
            onChange={(e) => {
              if (!e.target.value) found([]);
            }}
          />
          {matches.map((m, i) => (
            <button
              key={i}
              className="rowbutton"
              onClick={() => change({ file: m.path })}
            >
              {m.path}:{m.line} {m.preview}
            </button>
          ))}
          <Tree version={version} />
        </>
      )}
      <h3>File history</h3>
      {data.history
        .filter((h) => !file || h.path === file)
        .map((h) => (
          <div className="card" key={h.seq}>
            <b className="break-all">{h.path}</b>
            <p>
              {h.action.replaceAll("_", " ")} · #{h.seq}
            </p>
            <small>{new Date(h.at * 1000).toLocaleString()}</small>
            {!!h.restorable && (
              <button
                className="link mt-2"
                onClick={async () => {
                  if (confirm("Restore the contents before this operation?")) {
                    await fileOp(
                      "restore_file",
                      { path: h.path, seq: h.seq },
                      true,
                    );
                    load();
                  }
                }}
              >
                Restore previous version
              </button>
            )}
          </div>
        ))}
    </div>
  );
}
function Research({ events }) {
  const [q, set] = useState("");
  return (
    <>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          if (q.trim()) {
            submit(
              /^https?:/.test(q)
                ? { name: "read_webpage", args: { url: q } }
                : { name: "web_search", args: { query: q } },
            );
            set("");
          }
        }}
      >
        <input
          className="field"
          placeholder="Search or enter a URL"
          value={q}
          onChange={(e) => set(e.target.value)}
        />
        <button title="Search" className="primary">
          <ArrowRight />
        </button>
      </form>
      <h3>Browsing history</h3>
      {!events.length && (
        <p className="muted">
          Search results and page previews will appear here.
        </p>
      )}
      {events
        .slice()
        .reverse()
        .map((e) => (
          <div key={e.id} className="card">
            <b>{e.args.query || e.result?.title || e.args.url}</b>
            <small className="block">{e.error || e.status}</small>
            {e.result?.results?.map((r) => (
              <div className="my-4" key={r.url}>
                <button
                  className="link"
                  onClick={() =>
                    submit({ name: "read_webpage", args: { url: r.url } })
                  }
                >
                  {r.title}
                </button>
                <small className="block truncate">{r.url}</small>
                <p>{r.snippet}</p>
              </div>
            ))}
            {e.result?.content && (
              <>
                <a
                  href={e.result.url}
                  target="_blank"
                  rel="noreferrer"
                  className="link break-all"
                >
                  {e.result.url}
                </a>
                <div className="preview">{e.result.content}</div>
              </>
            )}
          </div>
        ))}
    </>
  );
}
export default function Inspector({ tasks }) {
  const { tab, data } = useApp();
  const [cwd, dir] = useState("."),
    [cmd, command] = useState("");
  const t = tasks.at(-1);
  const events = tasks.flatMap((t) => t.events);
  const artifacts = Array.from(
    new Set<string>(
      events
        .filter((e) => e.status === "done")
        .flatMap(
          (e) =>
            e.result?.changed ||
            (/^(write|edit|append|create_file|copy|move|rename|restore)/.test(
              e.name,
            ) && e.result?.path
              ? [e.result.path]
              : []),
        ),
    ),
  );
  return (
    <>
      <div className="tabs">
        {Object.entries(tabs).map(([name, I]) => (
          <button
            title={name}
            key={name}
            className={"icon " + (tab === name ? "active" : "")}
            onClick={() => panel(name)}
          >
            <I />
          </button>
        ))}
        <button
          title="Close inspector"
          className="icon ml-auto"
          onClick={() => panel("")}
        >
          <X />
        </button>
      </div>
      <section className="scroll">
        <h2>
          {tab === "Plan"
            ? "Task plan"
            : tab === "Logs"
              ? "Execution logs"
              : tab}
        </h2>
        {tab === "Files" && <Files />}
        {tab === "Terminal" && (
          <>
            <Suspense fallback="Opening terminal…">
              <Console
                events={events.filter((e) => e.name === "run_command")}
              />
            </Suspense>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (cmd) {
                  submit({ name: "run_command", args: { command: cmd, cwd } });
                  command("");
                }
              }}
            >
              <label>
                Working directory
                <input
                  className="field"
                  value={cwd}
                  onChange={(e) => dir(e.target.value)}
                />
              </label>
              <textarea
                className="field mono my-3"
                placeholder="Enter shell command"
                value={cmd}
                onChange={(e) => command(e.target.value)}
              />
              <pre
                className="command-preview"
                hidden={!cmd}
                dangerouslySetInnerHTML={{
                  __html: hljs.highlight(cmd, { language: "bash" }).value,
                }}
              />
              <button className="primary" disabled={!cmd}>
                Request approval
              </button>
            </form>
            <p className="muted my-3">
              {data.docker
                ? "Offline sandbox · 60 second timeout"
                : "Docker unavailable. Build the runner using the setup guide."}
            </p>
          </>
        )}
        {tab === "Research" && (
          <Research
            events={events.filter((e) =>
              ["web_search", "read_webpage"].includes(e.name),
            )}
          />
        )}
        {tab === "Plan" &&
          (!t ? (
            <p className="muted">Start a task to see its plan and progress.</p>
          ) : (
            <>
              <b>{t.prompt}</b>
              <p>{t.status}</p>
              {t.plan.map((p, i) => (
                <div className="card" key={i}>
                  {i + 1}. {p}
                </div>
              ))}
              {t.events.map((e) => (
                <Event key={e.id} t={t} ev={e} />
              ))}
            </>
          ))}
        {tab === "Artifacts" &&
          (artifacts.length ? (
            artifacts.map((f) => (
              <button
                className="rowbutton"
                key={f}
                onClick={() => change({ file: f, tab: "Files" })}
              >
                <File />
                {f}
              </button>
            ))
          ) : (
            <p className="muted">
              Files produced in this conversation will appear here.
            </p>
          ))}
        {tab === "Logs" &&
          (events.length ? (
            tasks.map((t) => (
              <div key={t.id}>
                <h3>{t.prompt}</h3>
                {t.events.map((e) => (
                  <div key={e.id}>
                    <small>{new Date(e.at * 1000).toLocaleString()}</small>
                    <Event ev={e} t={t} />
                  </div>
                ))}
              </div>
            ))
          ) : (
            <p className="muted">No tool calls in this conversation.</p>
          ))}
      </section>
    </>
  );
}
