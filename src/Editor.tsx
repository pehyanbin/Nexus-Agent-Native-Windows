import { useEffect, useRef } from "react";
import { Editor, loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/esm/vs/editor/editor.api";
import Worker from "monaco-editor/esm/vs/editor/editor.worker?worker";
import "monaco-editor/esm/vs/basic-languages/python/python.contribution";
import "monaco-editor/esm/vs/basic-languages/javascript/javascript.contribution";
import "monaco-editor/esm/vs/basic-languages/typescript/typescript.contribution";
import "monaco-editor/esm/vs/basic-languages/markdown/markdown.contribution";
import "monaco-editor/esm/vs/basic-languages/css/css.contribution";
import "monaco-editor/esm/vs/basic-languages/html/html.contribution";
import "monaco-editor/esm/vs/basic-languages/shell/shell.contribution";
(self as any).MonacoEnvironment = { getWorker: () => new Worker() };
loader.config({ monaco });
export default function Code({ file, content, original, update, diff }) {
  const language =
    {
      py: "python",
      ts: "typescript",
      tsx: "typescript",
      js: "javascript",
      jsx: "javascript",
      json: "json",
      md: "markdown",
      html: "html",
      css: "css",
      sh: "shell",
    }[file.split(".").pop()] || "plaintext";
  const props = {
    height: "48vh",
    theme: document.querySelector(".dark") ? "vs-dark" : "vs",
    language,
    options: {
      automaticLayout: true,
      minimap: { enabled: false },
      fontSize: 13,
      scrollBeyondLastLine: false,
      renderSideBySide: true,
      useInlineViewWhenSpaceIsLimited: false,
    },
  };
  return diff ? (
    <Comparison
      {...props}
      options={{ ...props.options, readOnly: true }}
      original={original}
      modified={content}
    />
  ) : (
    <Editor {...props} value={content} onChange={update} />
  );
}

function Comparison({ original, modified, options, theme, language }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const diff = monaco.editor.createDiffEditor(box.current!, {
      ...options,
      theme,
    });
    const a = monaco.editor.createModel(original, language);
    const b = monaco.editor.createModel(modified, language);
    diff.setModel({ original: a, modified: b });
    return () => {
      diff.setModel(null);
      diff.dispose();
      a.dispose();
      b.dispose();
    };
  }, [original, modified, theme, language]);
  return <div ref={box} style={{ height: "48vh", width: "100%" }} />;
}
