import React, { useState, useEffect, useRef, lazy, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { Virtuoso } from "react-virtuoso";
import { motion, MotionConfig } from "framer-motion";
import Markdown from "react-markdown";
import gfm from "remark-gfm";
import hljs from "highlight.js/lib/common";
import "highlight.js/styles/github-dark.css";
import {
  ArrowUp,
  ArrowUpRight,
  Box,
  Boxes,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Clock3,
  Compass,
  Copy,
  Ellipsis,
  File,
  FileText,
  FolderClosed,
  FolderOpen,
  Globe,
  History,
  Layers3,
  ListChecks,
  LoaderCircle,
  MessageCircle,
  MessageSquare,
  PanelLeft,
  PanelRight,
  Paperclip,
  Pause,
  Play,
  Plus,
  Search,
  Settings2,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Square,
  SquarePen,
  Terminal,
  Trash2,
  Wrench,
  X,
  Zap,
} from "lucide-react";
import {
  useApp,
  change,
  api,
  listen,
  notice,
  act,
  prefs,
  groups,
  select,
  setting,
  panel,
  submit,
  attach,
  state,
  Row,
} from "./store";
import { Logo, Orb, Wallpaper } from "./Art";
import "./style.css";
const Inspector = lazy(() => import("./Inspector"));
const Dialogs = lazy(() => import("./Dialogs"));
const tabs = {
  Files: FolderOpen,
  Terminal,
  Research: Globe,
  Plan: ListChecks,
  Logs: History,
  Artifacts: Boxes,
};
const modes = { Agent: Sparkles, Plan: ListChecks, Chat: MessageCircle };
function Sidebar() {
  const { data, chat } = useApp();
  const pr = data.profiles.find((x) => x.id === data.prefs.provider);
  return (
    <aside className="sidebar glass">
      <div className="brand">
        <Logo />
        {data.name}
        <button className="icon mobile" onClick={() => change({ left: false })}>
          <X />
        </button>
      </div>
      <button className="nav new" onClick={() => select()}>
        <SquarePen />
        New conversation<kbd>⌘ N</kbd>
      </button>
      <button className="nav" onClick={() => change({ modal: "Search" })}>
        <Search />
        Search<kbd>⌘ K</kbd>
      </button>
      <h4>Workspace</h4>
      {[
        [FolderClosed, "Projects"],
        [FileText, "Workspace files"],
        [Boxes, "Agent tools"],
        [Clock3, "Task history"],
      ].map(([I, label]: any) => (
        <button
          className="nav"
          key={label}
          onClick={() =>
            label === "Workspace files"
              ? panel("Files")
              : change({ modal: label })
          }
        >
          <I />
          {label}
        </button>
      ))}
      <h4>Recent</h4>
      <section className="recent">
        {data.chats.length ? (
          data.chats.map((c) => (
            <button
              className={"nav " + (c.id === chat ? "active" : "")}
              key={c.id}
              onClick={() => select(c.id)}
            >
              <MessageSquare />
              <span className="truncate">{c.name}</span>
              {data.tasks.some(
                (t) =>
                  t.chat === c.id && ["running", "waiting"].includes(t.status),
              ) && <span className="dot" />}
            </button>
          ))
        ) : (
          <p className="muted pl-3 text-[13px]">No conversations yet</p>
        )}
      </section>
      <div className="bottom">
        <button className="nav" onClick={() => setting()}>
          <Settings />
          Settings
        </button>
        <button
          className="nav provider"
          onClick={() => setting("AI providers")}
        >
          <span className="cube">
            <Box />
          </span>
          <div className="min-w-0">
            <b className="truncate block">{pr?.name || "Local tools"}</b>
            <small className="truncate block">
              {pr?.model || "On this device"}
            </small>
          </div>
          <ChevronRight className="ml-auto" />
        </button>
      </div>
    </aside>
  );
}
function Welcome() {
  const { data } = useApp();
  const local = data.prefs.provider === "local";
  const cards = [
    [
      Globe,
      "Research the web",
      "Find and compare sources",
      local ? "/search " : "Research the web and cite reliable sources for ",
    ],
    [
      Terminal,
      "Run a command",
      "Use a secure terminal",
      local ? "/run " : "Run a sandboxed command to ",
    ],
    [
      FolderOpen,
      "Explore files",
      "Inspect your workspace",
      local ? "/files" : "Explore my workspace and summarize its structure.",
    ],
  ];
  return (
    <motion.div
      className="welcome"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <Orb />
      <h1>How can I help you?</h1>
      <p>Ask a question, explore your files, or let me take on a task.</p>
      <div className="ideas">
        {cards.map(([I, name, desc, example]: any, i) => (
          <button
            key={name}
            onClick={() => {
              change({ prompt: example });
              document.getElementById("prompt")?.focus();
            }}
          >
            <span className={"glyph g" + i}>
              <I />
            </span>
            <ArrowUpRight className="corner" />
            <b>{name}</b>
            <small>{desc}</small>
          </button>
        ))}
      </div>
    </motion.div>
  );
}
function CopyBtn({ s }) {
  const [done, set] = useState(false);
  return (
    <button
      title="Copy"
      className="icon"
      onClick={async () => {
        await navigator.clipboard.writeText(s);
        set(true);
        setTimeout(() => set(false), 1200);
      }}
    >
      {done ? <Check /> : <Copy />}
    </button>
  );
}
function Answer({ s }) {
  return (
    <div className="md">
      <Markdown
        remarkPlugins={[gfm]}
        components={{
          img: ({ alt }) => <i>{alt}</i>,
          a: ({ href, children }) =>
            /^https?:\/\//i.test(href || "") ? (
              <a target="_blank" rel="noreferrer" href={href}>
                {children}
              </a>
            ) : (
              <span>{children}</span>
            ),
          pre: ({ children }) => {
            const el = React.Children.toArray(children)[0] as any;
            const code = String(el?.props?.children || "");
            const lang = el?.props?.className?.split("-")[1] || "text";
            return (
              <pre>
                <div className="row">
                  {lang}
                  <CopyBtn s={code} />
                </div>
                <code
                  dangerouslySetInnerHTML={{
                    __html: hljs.highlight(code, {
                      language: hljs.getLanguage(lang) ? lang : "plaintext",
                    }).value,
                  }}
                />
              </pre>
            );
          },
        }}
      >
        {s}
      </Markdown>
    </div>
  );
}
export function Event({ ev, t }) {
  const { data } = useApp();
  const group = data.tools.find((x) => x.name === ev.name)?.group;
  const wait = ev.status === "waiting";
  const I = tabs[group] || Wrench;
  const preview = String(Object.values(ev.args)[0] ?? "");
  return (
    <div className="event">
      <details open={wait || undefined}>
        <summary>
          <I />
          <b>{ev.name.replaceAll("_", " ")}</b>
          <span className="muted truncate flex-1">{preview}</span>
          <small>{ev.duration != null && ev.duration + "s"}</small>
          {ev.status === "running" ? (
            <LoaderCircle className="spin" />
          ) : (
            <small className={ev.status}>{ev.status}</small>
          )}
          <ChevronDown />
        </summary>
        <pre>{JSON.stringify(ev.args, null, 2)}</pre>
        {ev.error && <p className="error">{ev.error}</p>}
        {ev.result && <pre>{JSON.stringify(ev.result, null, 2)}</pre>}
        {tabs[group] && (
          <button className="link" onClick={() => panel(group)}>
            Open {group}
          </button>
        )}
      </details>
      {wait && (
        <div className="approval">
          <b>Approval required</b>
          <p>
            {
              {
                read: "Inspect these project files and share the result with the selected model?",
                terminal:
                  "Run this command in the offline container and apply its changes on success?",
                research: "Send this request to an external site?",
                writes: "Allow this change to project files?",
                memory: "Store this in project memory?",
              }[String(data.tools.find((x) => x.name === ev.name)?.permission)]
            }{" "}
            Results may be sent to the selected model.
          </p>
          <div className="flex gap-2">
            <button className="primary" onClick={() => act(t, "approve")}>
              Allow once
            </button>
            <button className="soft" onClick={() => act(t, "deny")}>
              Decline
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
function Turn({ t }) {
  const name = useApp((s) => s.data.name);
  return (
    <article>
      <div className="user">
        {t.prompt}
        {t.attachments.map((f) => (
          <small key={f} className="block">
            {f}
          </small>
        ))}
      </div>
      <div className="by">
        <Logo />
        {name}
        <small>{t.mode}</small>
      </div>
      {t.plan.length > 0 && (
        <details className="event">
          <summary>
            <ListChecks />
            Task plan · {t.plan.length} steps
          </summary>
          {t.plan.map((x, i) => (
            <p key={i}>
              {i + 1}. {x}
            </p>
          ))}
        </details>
      )}
      {t.events.map((ev) => (
        <Event key={ev.id} ev={ev} t={t} />
      ))}
      {t.status === "running" && !t.partial && (
        <p className="muted flex gap-2 items-center">
          <LoaderCircle className="spin" />
          Working…
        </p>
      )}
      {t.answer || t.partial ? <Answer s={t.answer || t.partial} /> : null}
      {t.status === "error" && <p className="error">{t.error}</p>}
      <div className="flex gap-2 items-center mt-2">
        {t.answer && <CopyBtn s={t.answer} />}
        {["error", "paused", "stopped"].includes(t.status) && (
          <button className="soft" onClick={() => act(t, "resume")}>
            <Play />
            {t.status === "error" ? "Retry" : "Resume"}
          </button>
        )}
        <small>
          {t.tokens > 0 ? t.tokens + " tokens · " : ""}
          {t.status}
        </small>
      </div>
    </article>
  );
}
function Composer({ active }) {
  const { data, prompt, attached, groups: enabled } = useApp();
  const [menu, set] = useState("");
  const box = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const cfg = data.prefs;
  const profile = data.profiles.find((p) => p.id === cfg.provider);
  const Mode = modes[cfg.mode];
  useEffect(() => {
    const a = area.current!;
    a.style.height = "auto";
    a.style.height = Math.min(150, a.scrollHeight) + "px";
  }, [prompt]);
  useEffect(() => {
    function close(e) {
      if (!box.current?.contains(e.target)) set("");
    }
    window.addEventListener("pointerdown", close);
    return () => window.removeEventListener("pointerdown", close);
  }, []);
  const toggle = (k) => set(menu === k ? "" : k);
  return (
    <div className="composewrap">
      <div
        ref={box}
        className="composer glass"
        onKeyDown={(e) => {
          if (e.key === "Escape") set("");
        }}
      >
        {menu && (
          <div className={"pop glass " + menu}>
            {menu === "mode" ? (
              Object.entries(modes).map(([k, I]) => (
                <button
                  key={k}
                  onClick={() => {
                    prefs({ mode: k });
                    set("");
                  }}
                >
                  <I />
                  {k}
                  {cfg.mode === k && <Check />}
                </button>
              ))
            ) : menu === "tools" ? (
              groups.map((k) => (
                <button
                  key={k}
                  onClick={() =>
                    change({
                      groups: enabled.includes(k)
                        ? enabled.filter((x) => x !== k)
                        : [...enabled, k],
                    })
                  }
                >
                  {k}
                  {enabled.includes(k) && <Check />}
                </button>
              ))
            ) : (
              <>
                {[{ name: "Local tools", id: "local" }, ...data.profiles].map(
                  (p) => (
                    <button
                      key={p.id}
                      onClick={() => {
                        prefs({ provider: p.id });
                        set("");
                      }}
                    >
                      <Box />
                      {p.model || p.name}
                      {cfg.provider === p.id && <Check />}
                    </button>
                  ),
                )}
                <button
                  onClick={() => {
                    setting("AI providers");
                    set("");
                  }}
                >
                  <Plus />
                  Configure provider
                </button>
              </>
            )}
          </div>
        )}
        <div className="flex gap-1 flex-wrap">
          {attached.map((f) => (
            <button
              className="soft"
              key={f}
              onClick={() =>
                change({ attached: attached.filter((x) => x !== f) })
              }
            >
              <File />
              {f}
              <X />
            </button>
          ))}
        </div>
        <textarea
          id="prompt"
          ref={area}
          rows={1}
          placeholder={
            cfg.mode === "Plan"
              ? "What would you like to plan?"
              : "Ask " + data.name.split(" ")[0] + " anything…"
          }
          value={prompt}
          onChange={(e) => change({ prompt: e.target.value })}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              if (!active) submit();
            }
          }}
        />
        <div className="toolbar">
          <input
            type="file"
            hidden
            ref={input}
            multiple
            onChange={(e) => {
              attach(e.target.files);
              e.target.value = "";
            }}
          />
          <button
            className="icon"
            title="Attach files"
            onClick={() => input.current!.click()}
          >
            <Paperclip />
          </button>
          <i />
          <button className="pick modepick" onClick={() => toggle("mode")}>
            <Mode />
            {cfg.mode}
            <ChevronDown />
          </button>
          <button className="pick modelpick" onClick={() => toggle("model")}>
            <span className="truncate">
              {profile?.model || profile?.name || "Local tools"}
            </span>
            <ChevronDown />
          </button>
          <button
            title="Select tools"
            className="icon ml-auto"
            onClick={() => toggle("tools")}
          >
            <SlidersHorizontal />
          </button>
          {active ? (
            <>
              <button
                className="icon"
                title={active.status === "paused" ? "Resume" : "Pause"}
                onClick={() =>
                  act(active, active.status === "paused" ? "resume" : "pause")
                }
              >
                {active.status === "paused" ? <Play /> : <Pause />}
              </button>
              <button
                title="Stop"
                className="send"
                onClick={() => act(active, "stop")}
              >
                <Square fill="currentColor" />
              </button>
            </>
          ) : (
            <button
              title="Send"
              className="send"
              disabled={!prompt.trim()}
              onClick={() => submit()}
            >
              <ArrowUp />
            </button>
          )}
        </div>
      </div>
      <div className="foot">
        Review important actions and verify AI responses.
      </div>
    </div>
  );
}
function Resize({ right = false }) {
  return (
    <div
      className={"resize " + (right ? "r" : "")}
      onPointerDown={(e) => e.currentTarget.setPointerCapture(e.pointerId)}
      onPointerMove={(e) => {
        if (e.currentTarget.hasPointerCapture(e.pointerId))
          document.documentElement.style.setProperty(
            right ? "--ins" : "--side",
            Math.min(
              innerWidth * 0.49,
              Math.max(
                right ? 310 : 216,
                right ? innerWidth - e.clientX : e.clientX,
              ),
            ) + "px",
          );
      }}
    />
  );
}
function App() {
  const { data, left, tab, chat, modal, toast, disconnected } = useApp();
  const [drag, setDrag] = useState(false);
  useEffect(() => {
    listen();
    function key(e) {
      if (e.key === "Escape") {
        change(state().modal ? { modal: "" } : { tab: "" });
        return;
      }
      if (!(e.ctrlKey || e.metaKey)) return;
      if (["n", "k", ",", "b", "i"].includes(e.key)) {
        e.preventDefault();
        ({
          n: () => select(),
          k: () => change({ modal: "Search" }),
          ",": () => setting(),
          b: () => change({ left: !state().left }),
          i: () => panel(state().tab ? "" : "Plan"),
        })[e.key]();
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);
  if (!data)
    return (
      <div className="loading">
        <Logo />
        {toast ||
          (disconnected
            ? "Open the private session URL printed by the launcher."
            : "Opening workspace…")}
      </div>
    );
  const cfg = data.prefs;
  const tasks = data.tasks
    .filter((t) => t.chat === chat)
    .sort((a, b) => a.created - b.created);
  const active = tasks.find((t) =>
    ["running", "paused", "waiting"].includes(t.status),
  );
  const project = data.projects.find((x) => x.id === cfg.project);
  const dark =
    cfg.theme === "dark" ||
    (cfg.theme === "system" &&
      matchMedia("(prefers-color-scheme:dark)").matches);
  return (
    <MotionConfig reducedMotion={cfg.motion ? "user" : "always"}>
      <div
        className={
          "app " +
          (dark ? "dark " : "") +
          (!cfg.glass ? "solid " : "") +
          (!cfg.motion ? "still " : "") +
          (tasks.length ? "reading " : "") +
          (tab ? "inspecting " : "")
        }
        style={{ "--accent": cfg.accent } as React.CSSProperties}
        onDragOver={(e) => {
          e.preventDefault();
          setDrag(true);
        }}
        onDragLeave={(e) => {
          if (!e.relatedTarget) setDrag(false);
        }}
        onDrop={(e) => {
          e.preventDefault();
          setDrag(false);
          attach(e.dataTransfer.files);
        }}
      >
        <Wallpaper />
        {left && (
          <>
            <div
              className="scrim mobile"
              onClick={() => change({ left: false })}
            />
            <div className="left">
              <Sidebar />
              <Resize />
            </div>
          </>
        )}
        <main>
          <header>
            <button
              title="Toggle sidebar"
              className="icon"
              onClick={() => change({ left: !left })}
            >
              <PanelLeft />
            </button>
            <i />
            <button
              className="title"
              onClick={() =>
                change({ modal: chat ? "Conversation" : "Projects" })
              }
            >
              <span className="truncate">
                {data.chats.find((c) => c.id === chat)?.name ||
                  project.name + " workspace"}
              </span>
              <ChevronDown />
            </button>
            <button
              title="Task history"
              className="icon ml-auto"
              onClick={() => change({ modal: "Task history" })}
            >
              <History />
            </button>
            <button
              title="Toggle inspector"
              className={"icon " + (tab ? "active" : "")}
              onClick={() => panel(tab ? "" : "Plan")}
            >
              <PanelRight />
            </button>
          </header>
          {tasks.length ? (
            <Virtuoso
              key={chat}
              data={tasks}
              initialTopMostItemIndex={tasks.length - 1}
              followOutput="auto"
              itemContent={(_, t) => <Turn t={t} />}
            />
          ) : (
            <div className="center">
              <Welcome />
            </div>
          )}
          <Composer active={active} />
        </main>
        <Suspense fallback={<span className="toast">Opening…</span>}>
          {tab && (
            <div className="right glass">
              <Resize right />
              <Inspector tasks={tasks} />
            </div>
          )}
          {modal && <Dialogs />}
        </Suspense>
        {drag && <div className="drop">Drop to attach to this project</div>}
        {(disconnected || toast) && (
          <div className="toast" role="status">
            {toast || "Reconnecting…"}
          </div>
        )}
      </div>
    </MotionConfig>
  );
}
createRoot(document.querySelector("#root")!).render(<App />);
