import { create } from "zustand";
export type Row = Record<string, any>;
const token = location.hash.slice(1) || sessionStorage.nexus;
if (location.hash) {
  sessionStorage.nexus = token;
  history.replaceState(null, "", location.pathname);
}
const auth = { Authorization: "Bearer " + token };
export const groups = [
  "Files",
  "Research",
  "Terminal",
  "Calculator",
  "Memory",
  "Tasks",
];
export const useApp = create<any>((set) => ({
  data: null,
  chat: "",
  tab: "",
  modal: "",
  settings: "General",
  left: innerWidth > 820,
  groups,
  prompt: "",
  attached: [],
  file: "",
  toast: "",
  set,
}));
export const state = useApp.getState;
export const change = (v: Row) => state().set(v);
let timer: number;
export function notice(toast: string) {
  change({ toast });
  clearTimeout(timer);
  timer = window.setTimeout(() => change({ toast: "" }), 4200);
}
export async function api(op: string, d: any = {}) {
  const body = d instanceof FormData ? d : JSON.stringify(d);
  const r = await fetch("/api/" + op, {
    method: "POST",
    headers:
      d instanceof FormData
        ? auth
        : { ...auth, "Content-Type": "application/json" },
    body,
  });
  if (!r.ok) {
    let msg =
      r.status == 401
        ? "Open the private URL printed by the launcher."
        : (await r.json().catch(() => ({}))).error || "Request failed";
    notice(msg);
    throw Error(msg);
  }
  return op === "download" ? r.blob() : r.json();
}
export function saveBlob(b: Blob, name: string) {
  let a = document.createElement("a");
  a.href = URL.createObjectURL(b);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
let n = 0;
export async function refresh() {
  let id = ++n;
  const data = await api("state");
  if (id !== n) return;
  if (state().data?.prefs.project !== data.prefs.project)
    change({ chat: "", file: "", attached: [], prompt: "", tab: "" });
  change({ data, disconnected: false });
  document.title = data.name;
}
export async function listen() {
  while (true) {
    try {
      await refresh();
      let r = await fetch("/api/events", { headers: auth });
      if (!r.ok) throw Error();
      const reader = r.body!.getReader();
      while (!(await reader.read()).done) await refresh();
    } catch {
      change({ disconnected: true });
    }
    await new Promise((r) => setTimeout(r, 2200));
  }
}
export const prefs = async (d: Row) => {
  await api("prefs", d);
  await refresh();
};
export const setting = (settings = "General") =>
  change({ settings, modal: "Settings" });
export const panel = (tab: string) =>
  change({ tab, modal: "", ...(innerWidth < 900 ? { left: false } : {}) });
export function select(chat = "") {
  change({
    chat,
    modal: "",
    prompt: "",
    attached: [],
    ...(innerWidth < 900 ? { left: false, tab: "" } : {}),
  });
  setTimeout(
    () => document.querySelector<HTMLTextAreaElement>("#prompt")?.focus(),
    50,
  );
}
export const fileOp = (name: string, args: Row, confirmed = false) =>
  api("file", { name, args, confirmed });
export const act = (t: Row, action: string) =>
  api("control", { id: t.id, action, event: t.events.at(-1)?.id });
export async function submit(direct?: Row) {
  const { prompt, attached, groups, chat, data } = state();
  if (!direct && !prompt.trim()) return;
  const msg = direct ? Object.values(direct.args)[0] : prompt;
  const res = await api("start", {
    chat,
    prompt: msg,
    groups,
    attachments: direct ? [] : attached,
    ...(direct ? { direct, mode: "Agent", provider: "local" } : {}),
  });
  change({ chat: res.chat, ...(direct ? {} : { attached: [], prompt: "" }) });
  await refresh();
}
export async function attach(files: FileList | null) {
  if (!files) return;
  for (let file of Array.from(files)) {
    if (state().attached.length >= 5) {
      notice("Attach up to five files per message");
      break;
    }
    const d = new FormData();
    d.append("file", file);
    const { path } = await api("upload/" + state().data.prefs.project, d);
    change({ attached: [...state().attached, path] });
  }
}
