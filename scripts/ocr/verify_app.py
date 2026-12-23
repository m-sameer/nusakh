#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_app.py — Minimal two-pane OCR verification editor for the Dagh corpus.

Purpose-built replacement for a full OCR platform when a single person is
correcting Kraken draft OCR:

  left pane  : page image with line-box overlay (hover a text row to see where
               the line is; click a box to jump to its row)
  right pane : every line of the page as an editable RTL field, color-coded
               by Kraken confidence

No accounts, no workspaces, no indices. One command:

    python3 scripts/ocr/verify_app.py                # → http://127.0.0.1:8377

It reads page images from ocr-workspace/page-images/ and Kraken drafts
from ocr-workspace/draft-ocr/, and writes CORRECTED copies to
ocr-workspace/verify-out/ (the drafts themselves are never modified).
Per-page "verified" flags live in ocr-workspace/verify-state.json.

Checking is done against the ORIGINAL page image, because watermark removal can
erase faint strokes. When a page is fully checked, tick "verified"; editing it
again clears the tick. Then export the verified pages with your name:

    python3 scripts/ocr/verify_app.py --export --by "Your Name"
        # copies verified pages to corpora/dagh/verified_xml/ and records them
        # in corpora/dagh/verification.json (needs lxml)

XML semantics: only the line-level <TextEquiv> (direct child of <TextLine>,
the element nusakh/pagexml.py reads) is updated. Coords, Baseline,
Word structure, and conf attributes are preserved untouched.

The editor itself needs only the standard library. Binds to 127.0.0.1.
"""

import argparse
import json
import re
import shutil
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
PAGE_NS = "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
ET.register_namespace("", PAGE_NS)
ET.register_namespace("xsi", XSI_NS)

DEFAULTS = dict(
    images=ROOT / "ocr-workspace/page-images",
    xml=ROOT / "ocr-workspace/draft-ocr",
    out=ROOT / "ocr-workspace/verify-out",
    state=ROOT / "ocr-workspace/verify-state.json",
)
PAGE_RE = re.compile(r"^dagh-vol\d+_p\d+$")
CONF_LOW = 0.60
CONF_MID = 0.85


def P(tag):
    return f"{{{PAGE_NS}}}{tag}"


# ---------------------------------------------------------------- state

class State:
    """verify-state.json: {page: {"verified": bool, "edited": [int, ...]}}"""

    def __init__(self, path: Path):
        self.path = path
        self.data = {}
        self.lock = threading.Lock()
        if path.exists():
            try:
                self.data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                print(f"WARNING: could not read {path}; starting fresh")

    def get(self, page):
        return self.data.setdefault(page, {"verified": False, "edited": []})

    def save(self):
        with self.lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)


# ---------------------------------------------------------------- pages

def list_pages(images_dir: Path, xml_dir: Path) -> list:
    pages = set()
    for p in images_dir.glob("dagh-vol*_p*.png"):
        if PAGE_RE.match(p.stem):
            pages.add(p.stem)
    for p in xml_dir.glob("dagh-vol*_p*.xml"):
        if PAGE_RE.match(p.stem):
            pages.add(p.stem)
    return sorted(pages)


def working_xml(name: str, xml_dir: Path, out_dir: Path) -> Path:
    """Corrected copy in out_dir if it exists, else the draft in xml_dir."""
    out = out_dir / f"{name}.xml"
    return out if out.exists() else xml_dir / f"{name}.xml"


def read_lines(name: str, xml_dir: Path, out_dir: Path):
    """Return (lines, ok). lines: [{i, conf, text, box:[x0,y0,x1,y1] | None}]"""
    path = working_xml(name, xml_dir, out_dir)
    if not path.exists():
        return None, False
    root = ET.parse(path).getroot()
    lines = []
    for i, tl in enumerate(root.findall(f".//{P('TextLine')}")):
        text, conf = "", None
        te = tl.find(P("TextEquiv"))  # line-level (direct child)
        if te is not None:
            conf = te.get("conf")
            uni = te.find(P("Unicode"))
            text = (uni.text or "") if uni is not None else ""
        box = None
        coords = tl.find(P("Coords"))
        if coords is not None:
            # Kraken writes "x,y x,y ..."; PAGE also allows space-only "x y ..."
            pts = []
            for tok in (coords.get("points") or "").split():
                if "," in tok:
                    xs_, ys_ = tok.split(",", 1)
                    pts.append(float(xs_)); pts.append(float(ys_))
                else:
                    pts.append(float(tok))
            if len(pts) >= 8:
                xs = pts[0::2]
                ys = pts[1::2]
                box = [min(xs), min(ys), max(xs), max(ys)]
        lines.append({"i": i, "conf": conf, "text": text, "box": box})
    return lines, True


def apply_edits(name: str, edits: dict, xml_dir: Path, out_dir: Path):
    """Update line-level TextEquiv for the given {index: text} map.

    Creates the corrected copy in out_dir on first edit (drafts stay pristine).
    """
    src = working_xml(name, xml_dir, out_dir)
    if not src.exists():
        raise FileNotFoundError(name)
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{name}.xml"
    if src != dst:
        shutil.copy2(src, dst)

    tree = ET.parse(dst)
    root = tree.getroot()
    lines = root.findall(f".//{P('TextLine')}")
    for key, new_text in edits.items():
        tl = lines[int(key)]
        te = tl.find(P("TextEquiv"))
        if te is None:
            te = ET.SubElement(tl, P("TextEquiv"))
        uni = te.find(P("Unicode"))
        if uni is None:
            uni = ET.SubElement(te, P("Unicode"))
        uni.text = new_text

    ET.indent(tree, space="    ")
    tree.write(dst, encoding="UTF-8", xml_declaration=True)


# ---------------------------------------------------------------- export

def export_verified(state: State, xml_dir: Path, out_dir: Path, by: str):
    sys.path.insert(0, str(ROOT))
    from nusakh import verification

    verified = sorted(n for n, v in state.data.items() if v.get("verified"))
    if not verified:
        print("No pages are marked verified yet.")
        return 1
    for name in verified:
        # A page that needed no correction has no copy in out_dir: export the draft.
        verification.add(working_xml(name, xml_dir, out_dir), by, "verify_app",
                         state.data[name].get("verified_on"))
    print(f"Exported {len(verified)} verified page(s), checked by {by}")
    return 0


# ---------------------------------------------------------------- http

HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dagh — OCR verification</title>
<style>
  :root {
    --bg: #14161a; --panel: #1c1f26; --panel2: #22262f; --line: #2e333e;
    --text: #e8eaed; --dim: #9aa0aa; --accent: #4c8dff; --ok: #3fb950;
    --warn: #d29922; --bad: #f85149;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--text);
         font: 14px/1.45 -apple-system, "Segoe UI", Roboto, sans-serif;
         height: 100vh; display: flex; flex-direction: column; overflow: hidden; }
  header { display: flex; align-items: center; gap: 10px; padding: 8px 12px;
           background: var(--panel); border-bottom: 1px solid var(--line); }
  header button { background: var(--panel2); color: var(--text); border: 1px solid var(--line);
                  border-radius: 6px; padding: 5px 14px; font-size: 15px; cursor: pointer; }
  header button:hover { border-color: var(--accent); }
  #pagename { font-family: ui-monospace, monospace; font-size: 13px; color: var(--dim); }
  #jump { width: 92px; background: var(--panel2); color: var(--text);
          border: 1px solid var(--line); border-radius: 6px; padding: 5px 8px;
          font-family: ui-monospace, monospace; font-size: 12px; }
  .spacer { flex: 1; }
  #verified { display: flex; align-items: center; gap: 6px; cursor: pointer;
              padding: 5px 10px; border: 1px solid var(--line); border-radius: 6px;
              background: var(--panel2); user-select: none; font-size: 13px; }
  #verified.on { border-color: var(--ok); color: var(--ok); }
  #progress { color: var(--dim); font-size: 12px; font-family: ui-monospace, monospace; }
  #savestatus { font-size: 12px; color: var(--dim); min-width: 74px; text-align: right; }
  main { flex: 1; display: flex; min-height: 0; }
  #canvas-pane { flex: 1.15; display: flex; align-items: center; justify-content: center;
                 overflow: auto; padding: 14px; min-width: 0; }
  #imgwrap { position: relative; max-width: 100%; }
  #img { max-width: 100%; max-height: calc(100vh - 110px); display: block; }
  .box { position: absolute; border: 1.5px solid transparent; cursor: pointer; }
  .box.hl { border-color: var(--accent); background: rgba(76,141,255,.14); }
  #divider { width: 6px; background: var(--line); cursor: col-resize; flex: none; }
  #text-pane { flex: 1; display: flex; flex-direction: column; min-width: 300px;
               background: var(--panel); }
  #controls { display: flex; gap: 12px; align-items: center; padding: 8px 12px;
              border-bottom: 1px solid var(--line); font-size: 13px; color: var(--dim); }
  #controls label { display: flex; gap: 6px; align-items: center; cursor: pointer; }
  #search { flex: 1; background: var(--panel2); border: 1px solid var(--line); color: var(--text);
            border-radius: 6px; padding: 5px 9px; }
  #lines { flex: 1; overflow-y: auto; }
  .row { display: flex; gap: 8px; align-items: flex-start; padding: 7px 12px;
         border-bottom: 1px solid var(--line); }
  .row:hover { background: var(--panel2); }
  .row .idx { width: 30px; flex: none; text-align: right; color: var(--dim);
              font: 11px ui-monospace, monospace; padding-top: 6px; }
  .conf { flex: none; width: 44px; text-align: center; border-radius: 4px;
          font: 11px ui-monospace, monospace; padding: 4px 0; }
  .conf.c-ok   { background: rgba(63,185,80,.15);  color: var(--ok); }
  .conf.c-mid  { background: rgba(210,153,34,.15); color: var(--warn); }
  .conf.c-low  { background: rgba(248,81,73,.15);  color: var(--bad); }
  .row input { flex: 1; background: transparent; border: none; outline: none; color: var(--text);
               font: 17px/1.9 "Noto Naskh Arabic", "Geeza Pro", "Al Bayan", serif; }
  .row.edited { border-left: 3px solid var(--warn); }
  .row input:focus { background: rgba(76,141,255,.08); }
  .note { color: var(--dim); padding: 40px; text-align: center; }
</style>
</head>
<body>
<header>
  <button id="prev" title="previous page (Alt+←)">←</button>
  <button id="next" title="next page (Alt+→)">→</button>
  <span id="pagename"></span>
  <input id="jump" placeholder="p0123 ⏎">
  <div class="spacer"></div>
  <label id="verified" title="mark this page fully verified">✓ verified</label>
  <span id="progress"></span>
  <span id="savestatus"></span>
</header>
<main>
  <section id="canvas-pane">
    <div id="imgwrap">
      <img id="img" alt="page image">
    </div>
  </section>
  <div id="divider"></div>
  <section id="text-pane">
    <div id="controls">
      <label><input type="checkbox" id="onlylow"> only conf &lt; 0.85</label>
      <input id="search" placeholder="filter lines…">
      <span id="linecount"></span>
    </div>
    <div id="lines"></div>
  </section>
</main>
<script>
let pages = [], pos = 0, cur = null;   // cur = {name, ok, image, lines}
let dirty = {};                        // index -> new text
let saveTimer = null;
const CONF_MID = 0.85, CONF_LOW = 0.60;
const $ = (s) => document.querySelector(s);

async function init() {
  const d = await (await fetch('/api/pages')).json();
  pages = d.pages;
  pos = Math.max(0, d.pages.findIndex(p => !p.verified));
  await loadPage(pos);
}

async function loadPage(idx) {
  if (idx < 0 || idx >= pages.length) return;
  if (Object.keys(dirty).length) await saveNow();   // flush before switching
  if (Object.keys(dirty).length) return;            // save failed: stay on this page
  pos = idx;
  cur = await (await fetch('/api/page/' + pages[idx])).json();
  render();
}

function render() {
  const p = pages[pos];
  $('#pagename').textContent = `${p.name}  (${pos+1}/${pages.length})`;
  $('#verified').classList.toggle('on', p.verified);
  $('#progress').textContent =
    `${pages.filter(x => x.verified).length}/${pages.length} verified`;
  if (cur.image) { $('#imgwrap').style.display = ''; $('#img').src = '/img/' + p.name + '.png'; }
  else $('#imgwrap').style.display = 'none';
  renderLines();
  $('#lines').scrollTop = 0;
}

function confClass(c) {
  if (c == null) return 'c-mid';
  return c < CONF_LOW ? 'c-low' : (c < CONF_MID ? 'c-mid' : 'c-ok');
}

function renderLines() {
  const box = $('#lines');
  box.innerHTML = '';
  if (!cur || !cur.ok) {
    box.innerHTML = '<div class="note">no draft XML for this page yet</div>';
    return;
  }
  const onlyLow = $('#onlylow').checked;
  const q = $('#search').value.trim();
  const img = $('#img');
  const scale = (img.naturalWidth && cur.image) ? img.clientWidth / img.naturalWidth : 0;
  const wrap = $('#imgwrap');
  wrap.querySelectorAll('.box').forEach(b => b.remove());
  let shown = 0;
  for (const ln of cur.lines) {
    if (onlyLow && ln.conf != null && ln.conf >= CONF_MID) continue;
    if (q && !ln.text.includes(q)) continue;
    shown++;
    const row = document.createElement('div');
    row.className = 'row' + (dirty[ln.i] !== undefined ? ' edited' : '');
    row.dataset.i = ln.i;
    const idx = document.createElement('span');
    idx.className = 'idx'; idx.textContent = ln.i + 1;
    const conf = document.createElement('span');
    conf.className = 'conf ' + confClass(ln.conf);
    conf.textContent = ln.conf == null ? '—' : Number(ln.conf).toFixed(2);
    const inp = document.createElement('input');
    inp.dir = 'rtl'; inp.lang = 'ur'; inp.value = ln.text;
    inp.spellcheck = false;
    inp.addEventListener('input', () => {
      if (inp.value === ln.text) { delete dirty[ln.i]; row.classList.remove('edited'); }
      else { dirty[ln.i] = inp.value; row.classList.add('edited'); scheduleSave(); }
    });
    row.append(idx, conf, inp);

    let b = null;
    if (ln.box && scale > 0) {
      b = document.createElement('div');
      b.className = 'box';
      b.style.left = (ln.box[0] * scale) + 'px';
      b.style.top = (ln.box[1] * scale) + 'px';
      b.style.width = ((ln.box[2] - ln.box[0]) * scale) + 'px';
      b.style.height = ((ln.box[3] - ln.box[1]) * scale) + 'px';
      b.addEventListener('click', () => {
        row.scrollIntoView({block: 'center'});
        inp.focus();
      });
      wrap.appendChild(b);
    }
    row.addEventListener('mouseenter', () => b && b.classList.add('hl'));
    row.addEventListener('mouseleave', () => b && b.classList.remove('hl'));

    box.appendChild(row);
  }
  $('#linecount').textContent = shown + ' / ' + cur.lines.length + ' lines';
}

function scheduleSave() {
  $('#savestatus').textContent = 'unsaved…';
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveNow, 900);
}

async function saveNow() {
  if (!cur || !Object.keys(dirty).length) return;
  const edits = dirty; dirty = {};
  $('#savestatus').textContent = 'saving…';
  try {
    const res = await fetch('/api/page/' + cur.name, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({lines: edits})
    });
    if (!res.ok) throw new Error('save failed');
    pages[pos].verified = false;
    $('#verified').classList.remove('on');
    for (const [k, v] of Object.entries(edits)) {
      const ln = cur.lines.find(x => x.i === +k);
      if (ln) ln.text = v;
      const row = document.querySelector(`.row[data-i="${k}"]`);
      if (row) row.classList.add('edited');
    }
    $('#savestatus').textContent = 'saved';
    setTimeout(() => { if ($('#savestatus').textContent === 'saved')
                       $('#savestatus').textContent = ''; }, 1500);
  } catch (e) { $('#savestatus').textContent = 'SAVE FAILED'; dirty = {...edits, ...dirty}; }
}

async function toggleVerified() {
  const p = pages[pos];
  await saveNow();
  if (Object.keys(dirty).length) return;
  const want = !p.verified;
  const res = await fetch('/api/page/' + p.name + '/verified', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({verified: want})
  });
  if (!res.ok) { $('#savestatus').textContent = 'NOT MARKED'; return; }
  p.verified = want;
  render();
}

// wiring
$('#prev').onclick = () => loadPage(pos - 1);
$('#next').onclick = () => loadPage(pos + 1);
$('#verified').onclick = toggleVerified;
$('#onlylow').onchange = renderLines;
$('#search').oninput = renderLines;
$('#jump').onkeydown = (e) => {
  if (e.key !== 'Enter') return;
  const m = /p?(\d+)/.exec(e.target.value.trim());
  if (!m) return;
  const want = 'p' + m[1].padStart(4, '0');
  const i = pages.findIndex(p => p.name.includes(want));
  if (i >= 0) { loadPage(i); e.target.value = ''; }
};
document.addEventListener('keydown', (e) => {
  if (e.altKey && e.key === 'ArrowLeft')  { e.preventDefault(); loadPage(pos - 1); }
  if (e.altKey && e.key === 'ArrowRight') { e.preventDefault(); loadPage(pos + 1); }
  if ((e.metaKey || e.ctrlKey) && e.key === 's') { e.preventDefault(); saveNow(); }
});
$('#img').onload = renderLines;
window.addEventListener('resize', () => { if (cur) renderLines(); });

// draggable divider
(() => {
  const div = $('#divider'), text = $('#text-pane');
  let dragging = false;
  div.addEventListener('mousedown', () => dragging = true);
  document.addEventListener('mouseup', () => dragging = false);
  document.addEventListener('mousemove', (e) => {
    if (!dragging) return;
    const w = window.innerWidth - e.clientX - 20;
    if (w > 260) text.style.width = w + 'px';
  });
})();

init();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    ctx = None  # set in main: dict(images, xml, out, state, pages)

    def log_message(self, fmt, *args):
        pass  # quiet

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        ctx = self.ctx
        path = unquote(self.path)
        if path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/pages":
            out = []
            for name in ctx["pages"]:
                st = ctx["state"].get(name)
                out.append({
                    "name": name,
                    "has_image": (ctx["images"] / f"{name}.png").exists(),
                    "has_xml": working_xml(name, ctx["xml"], ctx["out"]).exists(),
                    "verified": st.get("verified", False),
                })
            self._json({"pages": out})
            return
        m = re.match(r"^/api/page/([^/]+)$", path)
        if m:
            name = m.group(1)
            if not PAGE_RE.match(name):
                return self._json({"error": "bad page name"}, 400)
            lines, ok = read_lines(name, ctx["xml"], ctx["out"])
            st = ctx["state"].get(name)
            self._json({"name": name, "ok": ok,
                        "image": (ctx["images"] / f"{name}.png").exists(),
                        "edited": st.get("edited", []),
                        "lines": lines or []})
            return
        m = re.match(r"^/img/([^/]+)\.png$", path)
        if m:
            name = m.group(1)
            if not PAGE_RE.match(name):
                return self._json({"error": "bad name"}, 400)
            p = ctx["images"] / f"{name}.png"
            if not p.exists():
                self.send_error(404)
                return
            data = p.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.send_error(404)

    def do_POST(self):
        ctx = self.ctx
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return self._json({"error": "bad json"}, 400)
        m = re.match(r"^/api/page/([^/]+)/verified$", unquote(self.path))
        if m:
            name = m.group(1)
            if not PAGE_RE.match(name):
                return self._json({"error": "bad page name"}, 400)
            st = ctx["state"].get(name)
            if payload.get("verified") and not working_xml(name, ctx["xml"], ctx["out"]).exists():
                return self._json({"error": "no transcription for this page"}, 409)
            st["verified"] = bool(payload.get("verified"))
            st["verified_on"] = date.today().isoformat() if st["verified"] else None
            ctx["state"].save()
            return self._json({"ok": True})
        m = re.match(r"^/api/page/([^/]+)$", unquote(self.path))
        if m:
            name = m.group(1)
            if not PAGE_RE.match(name):
                return self._json({"error": "bad page name"}, 400)
            edits = {str(k): str(v) for k, v in (payload.get("lines") or {}).items()}
            try:
                apply_edits(name, edits, ctx["xml"], ctx["out"])
            except Exception as e:
                return self._json({"error": str(e)}, 500)
            st = ctx["state"].get(name)
            for k in edits:
                if k not in st["edited"]:
                    st["edited"].append(k)
            if edits:
                st["verified"] = False
            ctx["state"].save()
            return self._json({"ok": True})
        self.send_error(404)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export", action="store_true",
                    help="copy verified pages to the pipeline and exit")
    ap.add_argument("--by", help="with --export: name of the person who checked the pages")
    ap.add_argument("--port", type=int, default=8377)
    ap.add_argument("--images", default=str(DEFAULTS["images"]))
    ap.add_argument("--xml", default=str(DEFAULTS["xml"]))
    ap.add_argument("--out", default=str(DEFAULTS["out"]))
    ap.add_argument("--state", default=str(DEFAULTS["state"]))
    args = ap.parse_args()

    images, xml = Path(args.images), Path(args.xml)
    out, state_path = Path(args.out), Path(args.state)
    state = State(state_path)

    if args.export:
        if not args.by:
            ap.error("--export needs --by \"Your Name\"")
        sys.exit(export_verified(state, xml, out, args.by))

    if not images.exists() or not xml.exists():
        print(f"ERROR: missing input dirs ({images}, {xml})")
        sys.exit(1)
    pages = list_pages(images, xml)
    Handler.ctx = {"images": images, "xml": xml, "out": out,
                   "state": state, "pages": pages}
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Dagh OCR verification: http://127.0.0.1:{args.port}  ({len(pages)} pages)")
    print(f"  images:  {images}")
    print(f"  drafts:  {xml}")
    print(f"  output:  {out}   (corrected copies)")
    print(f"  state:   {state_path}")
    print("Stop with Ctrl+C.  Export verified pages: --export")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
