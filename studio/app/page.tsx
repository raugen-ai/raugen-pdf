"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ThemeToggle } from "./theme";

type Page = {
  id: string;
  index: number;
  width: number;
  height: number;
  rotation: number;
  source: string;
};

type State = {
  file_name: string;
  can_undo: boolean;
  can_redo: boolean;
  current: string | null;
  selected: string[];
  pages: Page[];
  sources: number;
  watermark: {
    enabled: boolean;
    kind: string;
    text: string;
    size: number;
    opacity: number;
    color: string;
    diagonal: boolean;
  };
  numbers: {
    enabled: boolean;
    position: string;
    format: string;
    start: number;
    size: number;
  };
  layout: { size: string; orientation: string; fit: string; margin: number };
  compression: string;
  image_scale: number;
  message?: string;
};

const empty: State = {
  file_name: "document",
  can_undo: false,
  can_redo: false,
  current: null,
  selected: [],
  pages: [],
  sources: 0,
  watermark: { enabled: false, kind: "text", text: "CONFIDENTIAL", size: 48, opacity: 0.25, color: "#888888", diagonal: true },
  numbers: { enabled: false, position: "bottom-center", format: "n", start: 1, size: 12 },
  layout: { size: "original", orientation: "auto", fit: "fit", margin: 0 },
  compression: "ebook",
  image_scale: 2,
};

async function readError(response: Response) {
  try {
    const data = await response.json();
    return data.error === "password" ? "password" : data.error || response.statusText;
  } catch {
    return response.statusText;
  }
}

export default function Page() {
  const [state, setState] = useState<State>(empty);
  const [tab, setTab] = useState("page");
  const [zoom, setZoom] = useState(1.4);
  const [status, setStatus] = useState("Open a PDF, image, text, or CSV file.");
  const [error, setError] = useState("");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [compare, setCompare] = useState(false);
  const [tick, setTick] = useState(0);
  const openRef = useRef<HTMLInputElement>(null);
  const insertRef = useRef<HTMLInputElement>(null);
  const compareRef = useRef<HTMLInputElement>(null);
  const unlockRef = useRef<HTMLInputElement>(null);

  const current = state.pages.find((page) => page.id === state.current) || null;
  const currentIndex = current ? state.pages.findIndex((page) => page.id === current.id) : -1;

  const refresh = useCallback(async () => {
    const response = await fetch("/api/state");
    if (!response.ok) throw new Error(await readError(response));
    setState(await response.json());
    setTick((value) => value + 1);
  }, []);

  useEffect(() => {
    refresh().catch((err) => setError(String(err.message || err)));
  }, [refresh]);

  const act = useCallback(async (payload: Record<string, unknown>) => {
    setError("");
    const response = await fetch("/api/action", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    const next = await response.json();
    setState(next);
    setTick((value) => value + 1);
    if (next.message) setStatus(next.message);
  }, []);

  const upload = useCallback(async (files: FileList | File[], insert = false, password = "") => {
    const body = new FormData();
    Array.from(files).forEach((file) => body.append("file", file));
    if (insert) body.append("insert", "1");
    if (password) body.append("password", password);
    const response = await fetch("/api/open", { method: "POST", body });
    if (response.status === 401) {
      const next = window.prompt("This PDF needs a password");
      if (next) return upload(files, insert, next);
      setError("The PDF password was not entered.");
      return;
    }
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    setState(await response.json());
    setTick((value) => value + 1);
    setCompare(false);
    setStatus("Document opened.");
  }, []);

  const download = useCallback(async (kind: string, selected = false) => {
    setError("");
    const response = await fetch(`/api/export?kind=${kind}&selected=${selected ? "1" : "0"}`);
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    const blob = await response.blob();
    const name = response.headers.get("Content-Disposition")?.split("filename=")[1]?.replaceAll('"', "") || `raugen-pdf.${kind}`;
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = name;
    link.click();
    URL.revokeObjectURL(url);
    setStatus(`Saved ${name}`);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return;
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "o") {
        event.preventDefault();
        openRef.current?.click();
      } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        act({ op: event.shiftKey ? "redo" : "undo" });
      } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
        event.preventDefault();
        download("pdf");
      } else if (event.key === "Delete") {
        act({ op: "remove" });
      } else if (event.key === "PageDown") {
        act({ op: "show_page", delta: 1 });
      } else if (event.key === "PageUp") {
        act({ op: "show_page", delta: -1 });
      } else if (event.key.toLowerCase() === "r") {
        act({ op: "rotate", degrees: event.shiftKey ? 270 : 90 });
      } else if (event.key.toLowerCase() === "b") {
        act({ op: "insert_blank" });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [act, download]);

  const matches = useMemo(() => {
    if (!query.trim()) return text;
    const hits = text.split("\n").filter((line) => line.toLowerCase().includes(query.trim().toLowerCase()));
    return hits.length ? `${hits.length} match${hits.length === 1 ? "" : "es"}\n\n${hits.join("\n")}` : "No matches in the extracted text.";
  }, [query, text]);

  return (
    <div className="app">
      <header className="header">
        <div className="brand"><span className="mark">PDF</span> raugen-pdf</div>
        <div className="header-end">
          <ThemeToggle />
          <div className="local">Local · this device</div>
        </div>
      </header>
      <div className="toolbar">
        <button className="primary" onClick={() => openRef.current?.click()}>Open</button>
        <button onClick={() => insertRef.current?.click()}>Insert</button>
        <button onClick={() => act({ op: "insert_blank" })}>Blank</button>
        <button disabled={!state.can_undo} onClick={() => act({ op: "undo" })}>Undo</button>
        <button disabled={!state.can_redo} onClick={() => act({ op: "redo" })}>Redo</button>
        <button disabled={!state.pages.length} onClick={() => act({ op: "rotate", degrees: 270 })}>Rotate L</button>
        <button disabled={!state.pages.length} onClick={() => act({ op: "rotate", degrees: 90 })}>Rotate R</button>
        <button disabled={!state.pages.length} onClick={() => act({ op: "remove" })}>Delete</button>
        <button disabled={!state.pages.length} onClick={() => act({ op: "show_page", delta: -1 })}>Prev</button>
        <button disabled={!state.pages.length} onClick={() => act({ op: "show_page", delta: 1 })}>Next</button>
        <button onClick={() => setZoom((value) => Math.max(0.4, value / 1.25))}>-</button>
        <span>{Math.round(zoom * 100)}%</span>
        <button onClick={() => setZoom((value) => Math.min(3, value * 1.25))}>+</button>
        <button className="primary" disabled={!state.pages.length} onClick={() => download("pdf")}>Export PDF</button>
      </div>
      <div className="workspace">
        <aside className="side">
          <h2>Pages · {state.pages.length}</h2>
          {state.pages.map((page, index) => (
            <button
              key={page.id}
              className={`thumb${state.selected.includes(page.id) ? " selected" : ""}`}
              onClick={(event) => act({ op: "select", id: page.id, mode: event.ctrlKey || event.metaKey ? "toggle" : event.shiftKey ? "range" : "single" })}
            >
              <img alt={`Page ${index + 1}`} src={`/api/preview/${page.id}?scale=0.28&v=${tick}`} />
              <span>{index + 1} · {page.source}</span>
            </button>
          ))}
        </aside>
        <main
          className="viewer"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            if (event.dataTransfer.files.length) upload(event.dataTransfer.files);
          }}
        >
          {!state.pages.length ? (
            <div className="drop">
              <h1>Open a document</h1>
              <p>Drop PDFs, images, text, or CSV files here. Files stay on this device.</p>
              <button className="primary" onClick={() => openRef.current?.click()}>Choose files</button>
            </div>
          ) : compare ? (
            <div className="compare">
              {current ? <img alt="Current page" src={`/api/preview/${current.id}?scale=${zoom}&v=${tick}`} /> : null}
              <img alt="Comparison page" src={`/api/compare?index=${Math.max(0, currentIndex)}&scale=${zoom}&v=${tick}`} />
            </div>
          ) : current ? (
            <img alt="Current page" src={`/api/preview/${current.id}?scale=${zoom}&v=${tick}`} />
          ) : null}
        </main>
        <aside className="inspector">
          <div className="tabs">
            {["page", "add", "document", "export", "chat"].map((item) => (
              <button key={item} className={tab === item ? "active" : ""} onClick={() => setTab(item)}>
                {item[0].toUpperCase() + item.slice(1)}
              </button>
            ))}
          </div>
          {tab === "page" && (
            <>
              <h2>Page</h2>
              <p>{current ? `${current.source} · ${Math.round(current.width)} × ${Math.round(current.height)} · ${current.rotation}°` : "No page selected"}</p>
              <div className="row">
                <button onClick={() => act({ op: "duplicate" })}>Copy</button>
                <button onClick={() => act({ op: "move_by", delta: -1 })}>Move up</button>
                <button onClick={() => act({ op: "move_by", delta: 1 })}>Move down</button>
                <button onClick={() => act({ op: "reverse" })}>Reverse</button>
              </div>
            </>
          )}
          {tab === "add" && (
            <>
              <h2>Watermark</h2>
              <label className="field"><span>Text</span>
                <input value={state.watermark.text} onChange={(event) => act({ op: "watermark", enabled: true, text: event.target.value })} />
              </label>
              <label className="field"><span>Enabled</span>
                <select value={state.watermark.enabled ? "yes" : "no"} onChange={(event) => act({ op: "watermark", enabled: event.target.value === "yes" })}>
                  <option value="no">Off</option>
                  <option value="yes">On</option>
                </select>
              </label>
              <h2>Page numbers</h2>
              <label className="field"><span>Enabled</span>
                <select value={state.numbers.enabled ? "yes" : "no"} onChange={(event) => act({ op: "numbers", enabled: event.target.value === "yes" })}>
                  <option value="no">Off</option>
                  <option value="yes">On</option>
                </select>
              </label>
              <label className="field"><span>Signature</span>
                <input defaultValue="Signed" id="signature" />
              </label>
              <button onClick={() => act({ op: "signature", text: (document.getElementById("signature") as HTMLInputElement).value })}>Add signature</button>
              <label className="field"><span>QR text</span>
                <input defaultValue="https://raugen.com" id="qr" />
              </label>
              <button onClick={() => act({ op: "qr", text: (document.getElementById("qr") as HTMLInputElement).value })}>Add QR code</button>
              <label className="field"><span>Barcode</span>
                <input defaultValue="RAUGEN" id="barcode" />
              </label>
              <button onClick={() => act({ op: "barcode", text: (document.getElementById("barcode") as HTMLInputElement).value })}>Add barcode</button>
            </>
          )}
          {tab === "document" && (
            <>
              <h2>Document</h2>
              <label className="field"><span>Page size</span>
                <select value={state.layout.size} onChange={(event) => act({ op: "layout", size: event.target.value })}>
                  {["original", "a4", "a3", "a5", "letter", "legal"].map((item) => <option key={item}>{item}</option>)}
                </select>
              </label>
              <label className="field"><span>Crop margin</span>
                <input type="number" defaultValue={18} id="crop" />
              </label>
              <button onClick={() => act({ op: "crop", margin: Number((document.getElementById("crop") as HTMLInputElement).value) })}>Crop pages</button>
              <label className="field"><span>Redact text</span>
                <input id="redact" />
              </label>
              <button onClick={() => act({ op: "redact", query: (document.getElementById("redact") as HTMLInputElement).value })}>Redact</button>
              <div className="row">
                <button onClick={() => act({ op: "repair" })}>Repair</button>
                <button onClick={() => compareRef.current?.click()}>Compare PDF</button>
                <button onClick={() => act({ op: "clear" })}>Close</button>
              </div>
              <label className="field"><span>Protect password</span>
                <input id="protect" type="password" />
              </label>
              <button onClick={async () => {
                const password = (document.getElementById("protect") as HTMLInputElement).value;
                const response = await fetch("/api/protect", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password }) });
                if (!response.ok) { setError(await readError(response)); return; }
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = `${state.file_name}-protected.pdf`;
                link.click();
                URL.revokeObjectURL(url);
              }}>Protect PDF</button>
              <button onClick={() => unlockRef.current?.click()}>Unlock PDF</button>
            </>
          )}
          {tab === "export" && (
            <>
              <h2>Export</h2>
              <div className="row">
                <button onClick={() => download("pdf")}>PDF</button>
                <button onClick={() => download("pdf", true)}>Selected PDF</button>
                <button onClick={() => download("png")}>PNG</button>
                <button onClick={() => download("jpg")}>JPG</button>
                <button onClick={() => download("gif")}>GIF</button>
                <button onClick={() => download("txt")}>Text</button>
                <button onClick={() => download("docx")}>Word</button>
                <button onClick={() => download("xlsx")}>Excel</button>
                <button onClick={() => download("pptx")}>PowerPoint</button>
                <button onClick={() => download("zip")}>Split pages</button>
                <button onClick={() => download("compressed")}>Compress</button>
              </div>
            </>
          )}
          {tab === "chat" && (
            <>
              <h2>Search text</h2>
              <label className="field"><span>Find</span>
                <input value={query} onChange={(event) => setQuery(event.target.value)} />
              </label>
              <button onClick={async () => {
                const response = await fetch("/api/text");
                const data = await response.json();
                setText(data.text || "");
              }}>Load extracted text</button>
              <textarea readOnly value={matches} rows={16} style={{ width: "100%", marginTop: 8 }} />
            </>
          )}
        </aside>
      </div>
      <footer className="status">
        <span>{state.pages.length ? `Page ${currentIndex + 1} of ${state.pages.length} · ${state.selected.length} selected · ${state.sources} file${state.sources === 1 ? "" : "s"}` : status}</span>
        <span className={error ? "error" : ""}>{error}</span>
      </footer>
      <input ref={openRef} hidden type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff,.txt,.csv" onChange={(event) => event.target.files && upload(event.target.files)} />
      <input ref={insertRef} hidden type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff,.txt,.csv" onChange={(event) => event.target.files && upload(event.target.files, true)} />
      <input ref={compareRef} hidden type="file" accept=".pdf" onChange={async (event) => {
        const file = event.target.files?.[0];
        if (!file) return;
        const body = new FormData();
        body.append("file", file);
        const response = await fetch("/api/compare", { method: "POST", body });
        if (!response.ok) { setError(await readError(response)); return; }
        setCompare(true);
      }} />
      <input ref={unlockRef} hidden type="file" accept=".pdf" onChange={async (event) => {
        const file = event.target.files?.[0];
        if (!file) return;
        const password = window.prompt("Password") || "";
        const body = new FormData();
        body.append("file", file);
        body.append("password", password);
        const response = await fetch("/api/unlock", { method: "POST", body });
        if (!response.ok) { setError(await readError(response)); return; }
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = file.name.replace(/\.pdf$/i, "-unlocked.pdf");
        link.click();
        URL.revokeObjectURL(url);
      }} />
    </div>
  );
}
