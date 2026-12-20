import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import "@xterm/xterm/css/xterm.css";
import { useRef, useEffect } from "react";
export default function Console({ events }) {
  const box = useRef<HTMLDivElement>(null),
    ref = useRef<Terminal>(null);
  useEffect(() => {
    const x = new Terminal({
      disableStdin: true,
      convertEol: true,
      fontSize: 12,
      theme: { background: "#171b27" },
      fontFamily: "SF Mono,monospace",
    });
    const fit = new FitAddon();
    x.loadAddon(fit);
    x.open(box.current!);
    ref.current = x;
    const observer = new ResizeObserver(() => fit.fit());
    observer.observe(box.current!);
    return () => {
      observer.disconnect();
      x.dispose();
    };
  }, []);
  useEffect(() => {
    const x = ref.current!;
    x.reset();
    for (const e of events) {
      x.writeln(
        "\x1b[90m" +
          new Date(e.at * 1000).toLocaleTimeString() +
          "\x1b[0m \x1b[96m$ " +
          e.args.command +
          "\x1b[0m",
      );
      if (e.stdout) x.writeln(e.stdout);
      if (e.stderr || e.error)
        x.writeln("\x1b[91m" + (e.stderr || e.error) + "\x1b[0m");
      x.writeln(
        "\x1b[90m" +
          e.status +
          (e.result ? " · exit " + e.result.exit_code : "") +
          "\x1b[0m",
      );
    }
  }, [events]);
  return (
    <div
      style={{
        height: "40vh",
        background: "#171b27",
        padding: "10px",
        borderRadius: "12px",
      }}
      ref={box}
    />
  );
}
