"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  MenuBar,
  Header,
  Icon,
  ToolButton,
  ToolGroup,
  RibbonTabs,
  PanelHeading,
  DocumentTab,
  EmptyState,
  ExportMenu,
  ErrorNotice,
} from "./workspace";

type Page = {
  bookmark: string;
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
  marks: { id: string; kind: string; url: string; count: number; x: number; y: number; width: number }[];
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
  marks: [],
  sources: 0,
  watermark: {
    enabled: false,
    kind: "text",
    text: "CONFIDENTIAL",
    size: 48,
    opacity: 0.25,
    color: "#888888",
    diagonal: true,
  },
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
  const [manualZoom, setZoom] = useState<number | null>(null);
  const [viewport, setViewport] = useState({ width: 0, height: 0 });
  const canvasRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setViewport({ width, height });
    });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);
  const [status, setStatus] = useState("Open a PDF, image, text, or CSV file.");
  const [error, setError] = useState("");
  const [text, setText] = useState("");
  const [pageRange, setPageRange] = useState("");
  const [query, setQuery] = useState("");
  const [compare, setCompare] = useState(false);
  const [tick, setTick] = useState(0);
  const openRef = useRef<HTMLInputElement>(null);
  const insertRef = useRef<HTMLInputElement>(null);
  const compareRef = useRef<HTMLInputElement>(null);
  const unlockRef = useRef<HTMLInputElement>(null);

  const current = state.pages.find((page) => page.id === state.current) || null;
  const availableWidth = compare ? (viewport.width - 18) / 2 : viewport.width;
  const fit =
    current && availableWidth > 0 && viewport.height > 0
      ? Math.min(availableWidth / current.width, viewport.height / current.height, 3)
      : 1;
  const zoom = manualZoom ?? fit;
  const currentWidth = (current?.width ?? 0) * zoom;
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
    setText("");
    if (payload.op === "clear") setCompare(false);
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
    setZoom(null);
    setText("");
    setPageRange("");
    setStatus("Document opened.");
  }, []);

  const download = useCallback(async (kind: string, selected = false, pages?: string) => {
    setError("");
    const params = new URLSearchParams({ kind, selected: selected ? "1" : "0" });
    if (pages !== undefined) params.set("pages", pages);
    const response = await fetch("/api/export?" + params);
    if (!response.ok) {
      setError(await readError(response));
      return;
    }
    const blob = await response.blob();
    const name =
      response.headers.get("Content-Disposition")?.split("filename=")[1]?.replaceAll('"', "") ||
      `raugen-pdf.${kind}`;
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
    return hits.length
      ? `${hits.length} match${hits.length === 1 ? "" : "es"}\n\n${hits.join("\n")}`
      : "No matches in the extracted text.";
  }, [query, text]);

  return (
    <div className="app pdf-app">
      <Header
        product="PDF"
        badge="Pd"
        documentName={state.pages.length ? `${state.file_name}.pdf` : "Untitled document"}
      >
        <ToolButton icon="open" onClick={() => openRef.current?.click()}>
          Open
        </ToolButton>
        <ExportMenu
          disabled={!state.pages.length}
          items={[
            { id: "pdf", label: "PDF document", detail: "Keep your page edits and annotations" },
            { id: "docx", label: "Word document", detail: "Editable document text" },
            { id: "png", label: "Page images", detail: "Export each page as a PNG" },
          ]}
          onExport={(kind) => download(kind)}
        />
      </Header>
      <MenuBar
        product="PDF"
        file={[
          {
            label: "Open document…",
            icon: "open",
            shortcut: "Ctrl/⌘ O",
            onSelect: () => openRef.current?.click(),
          },
          { label: "Insert file…", icon: "plus", onSelect: () => insertRef.current?.click() },
          {
            label: "Export PDF…",
            icon: "export",
            shortcut: "Ctrl/⌘ S",
            disabled: !current,
            onSelect: () => {
              void download("pdf");
            },
          },
          {
            label: "Close document",
            icon: "close",
            disabled: !current,
            onSelect: () => {
              void act({ op: "clear" });
            },
          },
        ]}
        edit={[
          {
            label: "Undo",
            icon: "undo",
            shortcut: "Ctrl/⌘ Z",
            disabled: !state.can_undo,
            onSelect: () => {
              void act({ op: "undo" });
            },
          },
          {
            label: "Redo",
            icon: "redo",
            shortcut: "Ctrl/⌘ ⇧ Z",
            disabled: !state.can_redo,
            onSelect: () => {
              void act({ op: "redo" });
            },
          },
          {
            label: "Select all pages",
            icon: "pages",
            disabled: !current,
            onSelect: () => {
              void act({ op: "select_all" });
            },
          },
          {
            label: "Duplicate pages",
            icon: "copy",
            disabled: !current,
            onSelect: () => {
              void act({ op: "duplicate" });
            },
          },
          {
            label: "Delete pages",
            icon: "trash",
            shortcut: "Delete",
            disabled: !current,
            onSelect: () => {
              void act({ op: "remove" });
            },
          },
        ]}
      />
      <RibbonTabs
        tabs={[
          { id: "page", label: "Organize" },
          { id: "add", label: "Insert" },
          { id: "document", label: "Document" },
          { id: "export", label: "Convert & export" },
          { id: "chat", label: "Find" },
        ]}
        value={tab}
        onChange={setTab}
      >
        <Icon name="shield" size={13} /> Files stay on this device
      </RibbonTabs>
      <div className="toolbar" aria-label="Document commands">
        <ToolGroup label="Document">
          <ToolButton icon="open" onClick={() => openRef.current?.click()}>
            Open
          </ToolButton>
          <ToolButton icon="plus" onClick={() => insertRef.current?.click()}>
            Insert file
          </ToolButton>
        </ToolGroup>
        <ToolGroup label="History">
          <ToolButton icon="undo" disabled={!state.can_undo} onClick={() => act({ op: "undo" })}>
            Undo
          </ToolButton>
          <ToolButton icon="redo" disabled={!state.can_redo} onClick={() => act({ op: "redo" })}>
            Redo
          </ToolButton>
        </ToolGroup>
        {tab === "page" ? (
          <>
            <ToolGroup label="Pages">
              <ToolButton icon="file" onClick={() => act({ op: "insert_blank" })}>
                Blank page
              </ToolButton>
              <ToolButton icon="copy" disabled={!current} onClick={() => act({ op: "duplicate" })}>
                Duplicate
              </ToolButton>
              <ToolButton icon="trash" disabled={!current} onClick={() => act({ op: "remove" })}>
                Delete
              </ToolButton>
            </ToolGroup>
            <ToolGroup label="Arrange">
              <ToolButton
                icon="rotate"
                disabled={!current}
                onClick={() => act({ op: "rotate", degrees: 270 })}
              >
                Rotate left
              </ToolButton>
              <ToolButton
                icon="rotate"
                className="rotate-right"
                disabled={!current}
                onClick={() => act({ op: "rotate", degrees: 90 })}
              >
                Rotate right
              </ToolButton>
              <ToolButton icon="layers" disabled={!current} onClick={() => act({ op: "reverse" })}>
                Reverse
              </ToolButton>
            </ToolGroup>
          </>
        ) : tab === "add" ? (
          <ToolGroup label="Insert & annotate">
            <ToolButton
              icon="text"
              onClick={() => act({ op: "watermark", enabled: !state.watermark.enabled })}
            >
              Watermark
            </ToolButton>
            <ToolButton icon="pages" onClick={() => act({ op: "numbers", enabled: !state.numbers.enabled })}>
              Page numbers
            </ToolButton>
            <ToolButton icon="edit" onClick={() => document.getElementById("signature")?.focus()}>
              Signature
            </ToolButton>
          </ToolGroup>
        ) : tab === "document" ? (
          <ToolGroup label="Document tools">
            <ToolButton
              icon="shield"
              disabled={!current}
              onClick={() => document.getElementById("protect")?.focus()}
            >
              Protect
            </ToolButton>
            <ToolButton
              icon="pages"
              disabled={!current}
              onClick={() => (compare ? setCompare(false) : compareRef.current?.click())}
            >
              {compare ? "Exit comparison" : "Compare"}
            </ToolButton>
            <ToolButton icon="settings" disabled={!current} onClick={() => act({ op: "repair" })}>
              Repair
            </ToolButton>
          </ToolGroup>
        ) : tab === "export" ? (
          <ToolGroup label="Convert document">
            {["pdf", "png", "docx", "xlsx", "pptx", "txt"].map((kind) => (
              <ToolButton key={kind} icon="export" disabled={!current} onClick={() => download(kind)}>
                {kind.toUpperCase()}
              </ToolButton>
            ))}
          </ToolGroup>
        ) : (
          <ToolGroup label="Find">
            <ToolButton
              icon="search"
              disabled={!current}
              onClick={async () => {
                const response = await fetch("/api/text");
                const data = await response.json();
                setText(data.text || "");
              }}
            >
              Load document text
            </ToolButton>
          </ToolGroup>
        )}
      </div>
      <div className="workspace">
        <nav className="tool-rail" aria-label="Quick tools">
          {(
            [
              { id: "page", icon: "pages", label: "Organize pages" },
              { id: "add", icon: "edit", label: "Insert and annotate" },
              { id: "document", icon: "shield", label: "Document settings" },
              { id: "export", icon: "export", label: "Convert and export" },
              { id: "chat", icon: "search", label: "Find text" },
            ] as const
          ).map((item) => (
            <button
              key={item.id}
              className={tab === item.id ? "active" : ""}
              aria-label={item.label}
              aria-pressed={tab === item.id}
              title={item.label}
              onClick={() => setTab(item.id)}
            >
              <Icon name={item.icon} />
            </button>
          ))}
        </nav>
        <aside className="side" aria-label="Page thumbnails">
          <PanelHeading count={state.pages.length}>Pages</PanelHeading>
          <div className="thumb-list">
            {state.pages.map((page, index) => (
              <button
                key={page.id}
                className={`thumb${state.selected.includes(page.id) ? " selected" : ""}`}
                aria-label={`Select page ${index + 1}`}
                aria-pressed={state.selected.includes(page.id)}
                onClick={(event) =>
                  act({
                    op: "select",
                    id: page.id,
                    mode: event.ctrlKey || event.metaKey ? "toggle" : event.shiftKey ? "range" : "single",
                  })
                }
              >
                <img alt={`Page ${index + 1}`} src={`/api/preview/${page.id}?scale=0.28&v=${tick}`} />
                <span>{index + 1}</span>
              </button>
            ))}
          </div>
          {!state.pages.length && (
            <div className="panel-empty">
              <Icon name="pages" size={28} />
              <p>
                Your document pages
                <br />
                will appear here.
              </p>
            </div>
          )}
        </aside>
        <main
          className="viewer"
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault();
            if (event.dataTransfer.files.length) upload(event.dataTransfer.files);
          }}
        >
          <DocumentTab
            name={state.pages.length ? `${state.file_name}.pdf` : "Untitled document"}
            detail="PDF workspace"
          />
          <div ref={canvasRef} className="canvas-scroll">
            {!state.pages.length ? (
              <EmptyState
                icon="file"
                title="Open a document"
                description="Drop one or more files here to combine them into a PDF."
                formats="PDF · Images · Text · CSV"
                onOpen={() => openRef.current?.click()}
              />
            ) : compare ? (
              <div className="compare" style={{ width: currentWidth * 2 + 18 }}>
                {current && (
                  <img alt="Current page" src={`/api/preview/${current.id}?scale=${zoom}&v=${tick}`} />
                )}
                <img
                  alt="Comparison page"
                  src={`/api/compare?index=${Math.max(0, currentIndex)}&scale=${zoom}&v=${tick}`}
                />
              </div>
            ) : (
              current && (
                <img
                  alt="Current page"
                  style={{ width: currentWidth }}
                  src={`/api/preview/${current.id}?scale=${zoom}&v=${tick}`}
                />
              )
            )}
          </div>
          <div className="canvas-footer">
            <div className="zoom-controls">
              <ToolButton
                icon="up"
                aria-label="Previous page"
                disabled={currentIndex <= 0}
                onClick={() => act({ op: "show_page", delta: -1 })}
              />
              <span>
                {currentIndex + 1} / {state.pages.length}
              </span>
              <ToolButton
                icon="down"
                aria-label="Next page"
                disabled={currentIndex < 0 || currentIndex >= state.pages.length - 1}
                onClick={() => act({ op: "show_page", delta: 1 })}
              />
            </div>
            <div className="zoom-controls">
              <ToolButton
                icon="minus"
                aria-label="Zoom out"
                onClick={() => setZoom(Math.max(Math.min(fit, 0.1), zoom / 1.25))}
              />
              <span className="zoom-value">{Math.round(zoom * 100)}%</span>
              <ToolButton
                icon="plus"
                aria-label="Zoom in"
                onClick={() => setZoom(Math.min(3, zoom * 1.25))}
              />
              <ToolButton icon="fit" aria-label="Fit page" title="Fit page" onClick={() => setZoom(null)} />
            </div>
          </div>
        </main>
        <aside className="inspector" aria-label="Document properties">
          <PanelHeading>
            {
              (
                {
                  page: "Page properties",
                  add: "Insert & annotate",
                  document: "Document settings",
                  export: "Export document",
                  chat: "Find in document",
                } as Record<string, string>
              )[tab]
            }
          </PanelHeading>
          <div className="panel-body">
            {tab === "page" && (
              <>
                <h2>Page</h2>
                <p>
                  {current
                    ? `${current.source} · ${Math.round(current.width)} × ${Math.round(current.height)} · ${current.rotation}°`
                    : "No page selected"}
                </p>
                <div className="row">
                  <button onClick={() => act({ op: "duplicate" })}>Copy</button>
                  <button onClick={() => act({ op: "move_by", delta: -1 })}>Move up</button>
                  <button onClick={() => act({ op: "move_by", delta: 1 })}>Move down</button>
                  <button onClick={() => act({ op: "reverse" })}>Reverse</button>
                </div>
                <h2>Bookmarks</h2>
                {current && (
                  <form
                    key={current.id + current.bookmark}
                    onSubmit={(e) => {
                      e.preventDefault();
                      void act({ op: "bookmark", title: new FormData(e.currentTarget).get("title") });
                    }}
                  >
                    <label className="field">
                      <span>Page bookmark</span>
                      <input
                        name="title"
                        maxLength={160}
                        defaultValue={current.bookmark}
                        placeholder="Section title"
                      />
                    </label>
                    <div className="row">
                      <button>Set bookmark</button>
                      {current.bookmark && (
                        <button type="button" onClick={() => act({ op: "bookmark", title: "" })}>
                          Clear
                        </button>
                      )}
                    </div>
                  </form>
                )}
                {state.pages.map(
                  (p, i) =>
                    p.bookmark && (
                      <button className="item" key={p.id} onClick={() => act({ op: "select", id: p.id })}>
                        <span>{p.bookmark}</span>
                        <small>{i + 1}</small>
                      </button>
                    ),
                )}
              </>
            )}
            {tab === "add" && (
              <>
                <h2>Web link</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void act({ op: "link", url: new FormData(e.currentTarget).get("url") });
                  }}
                >
                  <label className="field">
                    <span>Destination URL</span>
                    <input name="url" type="url" required placeholder="https://example.com" />
                  </label>
                  <div className="row">
                    <button disabled={!current}>Add link</button>
                  </div>
                </form>
                {!!state.marks.length && <h2>Page annotations</h2>}
                {state.marks.map((m) => (
                  <form
                    key={`${m.id}-${m.x}-${m.y}-${m.width}`}
                    onSubmit={(e) => {
                      e.preventDefault();
                      const data = new FormData(e.currentTarget);
                      void act({
                        op: "edit_mark",
                        id: m.id,
                        x: Number(data.get("x")) / 100,
                        y: Number(data.get("y")) / 100,
                        width: Number(data.get("width")) / 100,
                      });
                    }}
                  >
                    <p style={{ overflowWrap: "anywhere" }}>
                      {m.url || m.kind} · {m.count} {m.count === 1 ? "page" : "pages"}
                    </p>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(3,minmax(0,1fr))", gap: 5 }}>
                      {(["x", "y", "width"] as const).map((field, i) => (
                        <label className="field" key={field}>
                          <span>{["X", "Y", "Width"][i]} %</span>
                          <input
                            type="number"
                            name={field}
                            min={i === 2 ? 1 : 0}
                            max="100"
                            step="any"
                            required
                            defaultValue={Number((m[field] * 100).toFixed(3))}
                          />
                        </label>
                      ))}
                    </div>
                    <div className="row">
                      <button>Apply</button>
                      <button type="button" onClick={() => act({ op: "remove_mark", id: m.id })}>
                        Remove annotation
                      </button>
                    </div>
                  </form>
                ))}
                <h2>Watermark</h2>
                <label className="field">
                  <span>Text</span>
                  <input
                    value={state.watermark.text}
                    onChange={(event) => act({ op: "watermark", enabled: true, text: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span>Enabled</span>
                  <select
                    value={state.watermark.enabled ? "yes" : "no"}
                    onChange={(event) => act({ op: "watermark", enabled: event.target.value === "yes" })}
                  >
                    <option value="no">Off</option>
                    <option value="yes">On</option>
                  </select>
                </label>
                <h2>Page numbers</h2>
                <label className="field">
                  <span>Enabled</span>
                  <select
                    value={state.numbers.enabled ? "yes" : "no"}
                    onChange={(event) => act({ op: "numbers", enabled: event.target.value === "yes" })}
                  >
                    <option value="no">Off</option>
                    <option value="yes">On</option>
                  </select>
                </label>
                <label className="field">
                  <span>Signature</span>
                  <input defaultValue="Signed" id="signature" />
                </label>
                <button
                  onClick={() =>
                    act({
                      op: "signature",
                      text: (document.getElementById("signature") as HTMLInputElement).value,
                    })
                  }
                >
                  Add signature
                </button>
                <label className="field">
                  <span>QR text</span>
                  <input defaultValue="https://raugen.com" id="qr" />
                </label>
                <button
                  onClick={() =>
                    act({ op: "qr", text: (document.getElementById("qr") as HTMLInputElement).value })
                  }
                >
                  Add QR code
                </button>
                <label className="field">
                  <span>Barcode</span>
                  <input defaultValue="RAUGEN" id="barcode" />
                </label>
                <button
                  onClick={() =>
                    act({
                      op: "barcode",
                      text: (document.getElementById("barcode") as HTMLInputElement).value,
                    })
                  }
                >
                  Add barcode
                </button>
              </>
            )}
            {tab === "document" && (
              <>
                <h2>Document</h2>
                <label className="field">
                  <span>Page size</span>
                  <select
                    value={state.layout.size}
                    onChange={(event) => act({ op: "layout", size: event.target.value })}
                  >
                    {["original", "a4", "a3", "a5", "letter", "legal"].map((item) => (
                      <option key={item}>{item}</option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Crop margin</span>
                  <input type="number" defaultValue={18} id="crop" />
                </label>
                <button
                  onClick={() =>
                    act({
                      op: "crop",
                      margin: Number((document.getElementById("crop") as HTMLInputElement).value),
                    })
                  }
                >
                  Crop pages
                </button>
                <label className="field">
                  <span>Redact text</span>
                  <input id="redact" />
                </label>
                <button
                  onClick={() =>
                    act({
                      op: "redact",
                      query: (document.getElementById("redact") as HTMLInputElement).value,
                    })
                  }
                >
                  Redact
                </button>
                <div className="row">
                  <button onClick={() => act({ op: "repair" })}>Repair</button>
                  <button onClick={() => (compare ? setCompare(false) : compareRef.current?.click())}>
                    {compare ? "Exit comparison" : "Compare"}
                  </button>
                  <button onClick={() => act({ op: "clear" })}>Close</button>
                </div>
                <label className="field">
                  <span>Protect password</span>
                  <input id="protect" type="password" />
                </label>
                <button
                  onClick={async () => {
                    const password = (document.getElementById("protect") as HTMLInputElement).value;
                    const response = await fetch("/api/protect", {
                      method: "POST",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ password }),
                    });
                    if (!response.ok) {
                      setError(await readError(response));
                      return;
                    }
                    const blob = await response.blob();
                    const url = URL.createObjectURL(blob);
                    const link = document.createElement("a");
                    link.href = url;
                    link.download = `${state.file_name}-protected.pdf`;
                    link.click();
                    URL.revokeObjectURL(url);
                  }}
                >
                  Protect PDF
                </button>
                <button onClick={() => unlockRef.current?.click()}>Unlock PDF</button>
              </>
            )}
            {tab === "export" && (
              <>
                <h2>Custom PDF</h2>
                <form
                  onSubmit={(event) => {
                    event.preventDefault();
                    if (current && pageRange.trim()) void download("pdf", false, pageRange);
                  }}
                >
                  <label className="field">
                    <span>Page range · {state.pages.length} pages</span>
                    <input
                      value={pageRange}
                      onChange={(event) => setPageRange(event.target.value)}
                      maxLength={2048}
                      placeholder="1, 3-5, 2"
                    />
                  </label>
                  <div className="row">
                    <button disabled={!current || !pageRange.trim()}>Export page range</button>
                  </div>
                </form>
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
                <label className="field">
                  <span>Find</span>
                  <input value={query} onChange={(event) => setQuery(event.target.value)} />
                </label>
                <button
                  onClick={async () => {
                    const response = await fetch("/api/text");
                    const data = await response.json();
                    setText(data.text || "");
                  }}
                >
                  Load extracted text
                </button>
                <textarea readOnly value={matches} rows={16} style={{ width: "100%", marginTop: 8 }} />
              </>
            )}
          </div>
        </aside>
      </div>
      <footer className="status">
        <span>
          {state.pages.length
            ? `${state.pages.length} page${state.pages.length === 1 ? "" : "s"} · ${state.selected.length} selected · ${state.sources} source file${state.sources === 1 ? "" : "s"}`
            : status}
        </span>
        <span>
          PDF workspace · {status === "Document opened." || !state.pages.length ? "Local editing" : status}
        </span>
      </footer>
      <ErrorNotice message={error} onDismiss={() => setError("")} />
      <input
        ref={openRef}
        hidden
        type="file"
        multiple
        accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff,.txt,.csv"
        onChange={(event) => event.target.files && upload(event.target.files)}
      />
      <input
        ref={insertRef}
        hidden
        type="file"
        multiple
        accept=".pdf,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff,.txt,.csv"
        onChange={(event) => event.target.files && upload(event.target.files, true)}
      />
      <input
        ref={compareRef}
        hidden
        type="file"
        accept=".pdf"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          if (!file) return;
          const body = new FormData();
          body.append("file", file);
          const response = await fetch("/api/compare", { method: "POST", body });
          if (!response.ok) {
            setError(await readError(response));
            return;
          }
          setCompare(true);
        }}
      />
      <input
        ref={unlockRef}
        hidden
        type="file"
        accept=".pdf"
        onChange={async (event) => {
          const file = event.target.files?.[0];
          if (!file) return;
          const password = window.prompt("Password") || "";
          const body = new FormData();
          body.append("file", file);
          body.append("password", password);
          const response = await fetch("/api/unlock", { method: "POST", body });
          if (!response.ok) {
            setError(await readError(response));
            return;
          }
          const blob = await response.blob();
          const url = URL.createObjectURL(blob);
          const link = document.createElement("a");
          link.href = url;
          link.download = file.name.replace(/\.pdf$/i, "-unlocked.pdf");
          link.click();
          URL.revokeObjectURL(url);
        }}
      />
    </div>
  );
}
