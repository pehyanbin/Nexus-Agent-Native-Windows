import { useState, useEffect } from "react";
import {
  X,
  Check,
  Plus,
  FolderOpen,
  Search,
  Settings,
  Trash2,
  Download,
  ChevronRight,
  MessageCircle,
  Box,
} from "lucide-react";
import {
  useApp,
  change,
  api,
  refresh,
  prefs,
  select,
  setting,
  panel,
  notice,
  saveBlob,
  act,
} from "./store";
const close = () => change({ modal: "" });
const sections = [
  "General",
  "Appearance",
  "AI providers",
  "Models",
  "Agent behaviour",
  "Tools",
  "Permissions",
  "Workspace",
  "Memory",
  "Privacy",
  "Advanced",
  "About",
];
const blank = {
  name: "",
  base: "https://api.openai.com/v1",
  model: "",
  temperature: 0.5,
  output: 2048,
  context: 32768,
  timeout: 90,
  stream: true,
  effort: "",
  tokens: "max_tokens",
  calling: "auto",
};
function Providers() {
  const { data } = useApp();
  const [p, set] = useState<any>(
    data.profiles.find((x) => x.id === data.prefs.provider) || blank,
  );
  const [headers, edit] = useState(""),
    [models, list] = useState<string[]>([]),
    [status, show] = useState("");
  function pick(p) {
    set(p);
    edit("");
    list([]);
    show("");
  }
  function field(k, name, type = "text") {
    return (
      <label>
        {name}
        <input
          className="field"
          type={type}
          step="any"
          value={p[k] ?? ""}
          autoComplete="off"
          placeholder={
            k === "key" && p.hasKey ? "Saved · leave blank to keep" : ""
          }
          onChange={(e) =>
            set({
              ...p,
              [k]: type === "number" ? Number(e.target.value) : e.target.value,
            })
          }
        />
      </label>
    );
  }
  function choice(k, name, values) {
    return (
      <label>
        {name}
        <select
          className="field"
          value={p[k]}
          onChange={(e) => set({ ...p, [k]: e.target.value })}
        >
          {values.map((v) => (
            <option key={v} value={v}>
              {v || "Provider default"}
            </option>
          ))}
        </select>
      </label>
    );
  }
  async function save(op = "") {
    let h;
    try {
      h = headers.trim() ? JSON.parse(headers) : null;
    } catch {
      return notice("Use a JSON object for custom headers");
    }
    try {
      show("Saving…");
      const profile = await api("profile", { ...p, headers: h });
      set(profile);
      edit("");
      show("Saved and selected.");
      if (op) {
        show("Connecting…");
        const r = await api(op, { id: profile.id });
        if (op === "discover") {
          list(r.models);
          show(r.models.length + " models found. Select a model and save.");
        } else show("Connected · chat completion received.");
      }
    } catch {
      show("Could not complete this request. Check your configuration.");
    }
  }
  return (
    <>
      <div className="row">
        <select
          className="field"
          value={p.id || ""}
          onChange={(e) =>
            pick(data.profiles.find((x) => x.id === e.target.value) || blank)
          }
        >
          <option value="">New profile</option>
          {data.profiles.map((x) => (
            <option key={x.id} value={x.id}>
              {x.name}
            </option>
          ))}
        </select>
        <button className="soft" onClick={() => pick(blank)}>
          <Plus />
          New
        </button>
      </div>
      {field("name", "Profile name")}
      {field("base", "API base URL")}
      <small>
        Include the API version path. Changing this URL clears saved
        credentials.
      </small>
      {field("key", "API key", "password")}
      {field("model", "Model ID")}
      {!!models.length && (
        <select
          className="field"
          value={p.model}
          onChange={(e) => set({ ...p, model: e.target.value })}
        >
          <option value="">Choose a discovered model</option>
          {models.map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
      )}
      <details className="my-3">
        <summary>Generation and compatibility</summary>
        <div className="grid grid-cols-2 gap-x-3">
          {field("temperature", "Temperature", "number")}
          <label>
            Maximum output tokens
            <select className="field" value={p.output === null ? "unlimited" : "custom"} onChange={(e) => set({ ...p, output: e.target.value === "unlimited" ? null : 2048 })}>
              <option value="unlimited">Unlimited (provider default)</option>
              <option value="custom">Custom limit</option>
            </select>
          </label>
          {p.output !== null && field("output", "Custom output tokens", "number")}
          {field("context", "Maximum context window (tokens)", "number")}
          {field("timeout", "Timeout (sec)", "number")}
          {choice("effort", "Reasoning effort", [
            "",
            "minimal",
            "low",
            "medium",
            "high",
            "xhigh",
          ])}
          {choice("calling", "Tool protocol", [
            "auto",
            "native",
            "json",
            "text",
          ])}
          {choice("tokens", "Token parameter", [
            "max_tokens",
            "max_completion_tokens",
          ])}
        </div>
        <label className="row">
          <input
            type="checkbox"
            checked={p.stream}
            onChange={(e) => set({ ...p, stream: e.target.checked })}
          />
          Stream responses
        </label>
        <label>
          Custom HTTP headers (JSON)
          <input
            type="password"
            className="field"
            autoComplete="off"
            placeholder={p.hasHeaders ? "Stored · use {} to clear" : "{}"}
            value={headers}
            onChange={(e) => edit(e.target.value)}
          />
        </label>
        {p.id && (
          <label className="row">
            <input
              type="checkbox"
              checked={!!p.clear}
              onChange={(e) => set({ ...p, clear: e.target.checked })}
            />
            Forget previous credentials on save
          </label>
        )}
      </details>
      <small>
        Testing and discovery save the profile and contact this endpoint.
      </small>
      <div className="row flex-wrap my-3">
        <button className="primary" onClick={() => save()}>
          Save
        </button>
        <button className="soft" onClick={() => save("test")}>
          Test connection
        </button>
        <button className="soft" onClick={() => save("discover")}>
          Discover models
        </button>
        {p.id && (
          <button
            title="Delete profile"
            className="icon"
            onClick={async () => {
              if (confirm("Remove this profile and credentials?")) {
                await api("removeProfile", { id: p.id });
                pick(blank);
              }
            }}
          >
            <Trash2 />
          </button>
        )}
      </div>
      <p className="muted" role="status">
        {status}
      </p>
    </>
  );
}
function Tools() {
  const tools = useApp((s) => s.data.tools);
  return tools.map((t) => (
    <details className="card" key={t.name}>
      <summary>
        {t.name} · {t.risk}
      </summary>
      <p>{t.description}</p>
      <small>
        {t.permission} · {t.timeout}s
      </small>
      <pre>{JSON.stringify(t.parameters, null, 2)}</pre>
    </details>
  ));
}
function SettingsPane() {
  const { data, settings: k } = useApp(),
    cfg = data.prefs;
  const toggle = (key, title, invert = false) => (
    <label className="line">
      {title}
      <input
        type="checkbox"
        checked={invert ? !cfg[key] : cfg[key]}
        onChange={() => prefs({ [key]: !cfg[key] })}
      />
    </label>
  );
  const num = (key, title) => (
    <label>
      {title}
      <input
        key={cfg[key]}
        type="number"
        className="field"
        defaultValue={cfg[key]}
        onBlur={(e) => prefs({ [key]: Number(e.target.value) })}
      />
    </label>
  );
  const memory = async (m?) => {
    const content = prompt("Project memory", m?.content || "");
    if (content) await api("memory", { id: m?.id, content });
  };
  return (
    <>
      <nav>
        <h3>Settings</h3>
        {sections.map((x) => (
          <button
            className={"nav " + (x === k ? "active" : "")}
            key={x}
            onClick={() => setting(x)}
          >
            {x}
          </button>
        ))}
      </nav>
      <div className="scroll" key={k}>
        <h2>{k}</h2>
        {k === "General" && (
          <>
            <h3>Default mode</h3>
            <div className="row">
              {["Chat", "Plan", "Agent"].map((v) => (
                <button
                  className={cfg.mode === v ? "primary" : "soft"}
                  key={v}
                  onClick={() => prefs({ mode: v })}
                >
                  {v}
                </button>
              ))}
            </div>
            <h3>Keyboard shortcuts</h3>
            {[
              "New conversation · ⌘ / Ctrl N",
              "Search · ⌘ / Ctrl K",
              "Toggle sidebar · ⌘ / Ctrl B",
              "Toggle inspector · ⌘ / Ctrl I",
              "Settings · ⌘ / Ctrl ,",
              "New line · Shift Enter",
            ].map((s) => (
              <p className="line" key={s}>
                {s}
              </p>
            ))}
          </>
        )}
        {k === "Appearance" && (
          <>
            <div className="row">
              {["light", "dark", "system"].map((x) => (
                <button
                  key={x}
                  className={"theme " + x + (cfg.theme === x ? " chosen" : "")}
                  onClick={() => prefs({ theme: x })}
                >
                  {x}
                </button>
              ))}
            </div>
            <label className="line">
              Accent colour
              <input
                type="color"
                value={cfg.accent}
                onChange={(e) => prefs({ accent: e.target.value })}
              />
            </label>
            {toggle("motion", "Reduce motion", true)}
            {toggle("glass", "Reduce transparency", true)}
          </>
        )}
        {k === "AI providers" && <Providers />}
        {k === "Models" && (
          <>
            <p className="muted">
              Choose a saved model or use local commands without a model.
            </p>
            {[{ name: "Local tools", id: "local" }, ...data.profiles].map(
              (p) => (
                <button
                  className="rowbutton"
                  key={p.id}
                  onClick={() => prefs({ provider: p.id })}
                >
                  <Box />
                  {p.name} {p.model}
                  {cfg.provider === p.id && <Check />}
                </button>
              ),
            )}
            <button
              className="link mt-3"
              onClick={() => setting("AI providers")}
            >
              Configure and discover models
            </button>
          </>
        )}
        {k === "Agent behaviour" && (
          <>
            {num("iterations", "Maximum model steps per run (1–80)")}
            <p className="muted mt-4">
              Chat uses no tools. Plan can inspect resources. Agent requests
              approval for changes and external research.
            </p>
          </>
        )}
        {k === "Tools" && <Tools />}
        {k === "Permissions" && (
          <>
            {toggle("writes", "Allow workspace changes")}
            {toggle("terminal", "Allow sandbox commands")}
            {toggle("research", "Allow external research")}
            {toggle("memory", "Allow agent memory")}
            <p className="muted my-3">
              Agent changes, commands and web requests always need approval.
            </p>
          </>
        )}
        {k === "Workspace" && <Projects />}
        {k === "Memory" && (
          <>
            <div className="row">
              <button className="primary" onClick={() => memory()}>
                Add memory
              </button>
              <button
                className="soft"
                onClick={() =>
                  saveBlob(
                    new Blob([JSON.stringify(data.memories, null, 2)]),
                    "memories.json",
                  )
                }
              >
                Export JSON
              </button>
            </div>
            {data.memories.map((m) => (
              <div className="card" key={m.id}>
                {m.content}
                <div className="row">
                  <button className="link" onClick={() => memory(m)}>
                    Edit
                  </button>
                  <button
                    className="danger"
                    onClick={() =>
                      confirm("Delete this memory?") &&
                      api("memory", { id: m.id, delete: true })
                    }
                  >
                    Delete
                  </button>
                </div>
              </div>
            ))}
          </>
        )}
        {k === "Privacy" && (
          <>
            {num(
              "retention",
              "Project memory retention in days (0 keeps forever)",
            )}
            <p className="my-3">
              Chats, file backups and execution history stay in local storage.
              Your selected model receives messages, attachment text, enabled
              memories and tool results. Review project data before using a
              hosted model.
            </p>
          </>
        )}
        {k === "Advanced" && (
          <>
            <p>
              Runner ·{" "}
              {data.docker ? "Docker CLI found" : "Docker not installed"}
            </p>
            <p className="muted my-3">
              Command containers have networking disabled, 512 MB memory and a
              120 second maximum timeout.
            </p>
            <button
              className="soft"
              onClick={() =>
                saveBlob(
                  new Blob([JSON.stringify(data.tasks, null, 2)]),
                  "task-history.json",
                )
              }
            >
              Export task history
            </button>
          </>
        )}
        {k === "About" && (
          <>
            <h3>{data.name} · 0.1.0</h3>
            <p>Local-first AI workspace</p>
            <p className="muted my-4">Local commands</p>
            {[
              "/calc 42 * 8",
              "/files",
              "/read notes.txt",
              "/search glaciers",
              "/open https://example.org",
              "/run python --version",
              "/remember Use metric units",
            ].map((x) => (
              <pre key={x}>{x}</pre>
            ))}
          </>
        )}
      </div>
    </>
  );
}
function Projects() {
  const { data } = useApp();
  return (
    <>
      {data.projects.map((p) => (
        <button
          className="rowbutton"
          key={p.id}
          onClick={async () => {
            await prefs({ project: p.id });
            close();
          }}
        >
          <FolderOpen />
          {p.name}
          {p.id === data.prefs.project && <Check />}
        </button>
      ))}
      <button
        className="primary mt-4"
        onClick={async () => {
          const name = prompt("Project name");
          if (name) {
            await api("project", { name });
            close();
          }
        }}
      >
        <Plus />
        New project
      </button>
    </>
  );
}
export default function Dialogs() {
  const { modal: m, data, chat } = useApp();
  const [q, set] = useState("");
  const config = m === "Settings";
  const c = data.chats.find((c) => c.id === chat);
  return (
    <div
      className="shade"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={m}
        className={"dialog glass " + (config ? "settings" : "")}
      >
        <button className="icon close" title="Close" onClick={close}>
          <X />
        </button>
        {config ? (
          <SettingsPane />
        ) : (
          <div className="scroll">
            <h2>{m}</h2>
            {m === "Projects" && <Projects />}
            {m === "Conversation" && c && (
              <>
                <button
                  className="rowbutton"
                  onClick={async () => {
                    let name = prompt("Rename conversation", c.name);
                    if (name) {
                      await api("rename", { id: chat, name });
                      close();
                    }
                  }}
                >
                  Rename
                </button>
                <button
                  className="danger"
                  onClick={async () => {
                    if (confirm("Delete this conversation and task records?")) {
                      await api("deleteChat", { id: chat });
                      select();
                    }
                  }}
                >
                  Delete conversation
                </button>
              </>
            )}
            {m === "Agent tools" && <Tools />}
            {m === "Task history" &&
              (!data.tasks.length ? (
                <p className="muted">No tasks in this project yet.</p>
              ) : (
                data.tasks.map((t) => (
                  <div className="card" key={t.id}>
                    <button
                      className="rowbutton"
                      onClick={() => select(t.chat)}
                    >
                      {t.prompt}
                    </button>
                    <small>
                      {new Date(t.created * 1000).toLocaleString()} · {t.status}{" "}
                      · {t.events.length} actions
                    </small>
                  </div>
                ))
              ))}
            {m === "Search" && (
              <>
                <input
                  className="field mb-3"
                  placeholder="Search messages and conversations"
                  autoFocus
                  value={q}
                  onChange={(e) => set(e.target.value)}
                />
                {data.chats
                  .filter((c) =>
                    [
                      c.name,
                      ...data.tasks
                        .filter((t) => t.chat === c.id)
                        .flatMap((t) => [t.prompt, t.answer]),
                    ]
                      .join(" ")
                      .toLowerCase()
                      .includes(q.toLowerCase()),
                  )
                  .map((c) => (
                    <button
                      className="rowbutton"
                      key={c.id}
                      onClick={() => select(c.id)}
                    >
                      <MessageCircle />
                      {c.name}
                    </button>
                  ))}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
