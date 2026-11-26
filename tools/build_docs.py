#!/usr/bin/env python3
"""Builds the diagram index page and README sections from docs/architecture/manifest.json.

Run from the repo root:  python3 tools/build_docs.py

- docs/architecture-flow.html   tabbed viewer (like SyncTank's), one tab per diagram
- docs/architecture/MANIFEST.md human-readable list of every diagram and its Archify type
- README.md                     the block between the DIAGRAMS markers is regenerated

A diagram's README preview uses docs/architecture/previews/<file>.svg when it exists
(exported from the Archify HTML) and falls back to the Mermaid SVG until then.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
MANIFEST = json.loads((DOCS / "architecture" / "manifest.json").read_text())
BASE = MANIFEST["pagesBase"].rstrip("/")

NUM = {1: "1️⃣", 2: "2️⃣", 3: "3️⃣", 4: "4️⃣", 5: "5️⃣", 6: "6️⃣", 7: "7️⃣", 8: "8️⃣", 9: "9️⃣"}


def mermaid_svg(diagram, index_in_file):
    src = diagram["source"].split("#")[0]
    return f"docs/mermaid/svg/{Path(src).stem}-{index_in_file}.svg"


def has_archify(diagram):
    return (DOCS / "architecture" / f"{diagram['file']}.html").exists()


def all_diagrams():
    seen = {}
    for g in MANIFEST["groups"]:
        for d in g["diagrams"]:
            src = d["source"].split("#")[0]
            seen[src] = seen.get(src, 0) + 1
            yield g, d, seen[src]


def build_index():
    groups_js = {}
    for g, d, k in all_diagrams():
        group = groups_js.setdefault(g["id"], {"id": g["id"], "title": g["title"], "diagrams": []})
        group["diagrams"].append({
            "file": d["file"], "n": d["n"], "title": d["title"], "note": d["note"],
            # Until its Archify HTML exists, a tab shows the Mermaid SVG instead of a 404.
            "src": f"architecture/{d['file']}.html" if has_archify(d) else mermaid_svg(d, k).removeprefix("docs/"),
            "ready": has_archify(d),
        })
    groups_js = list(groups_js.values())
    data = json.dumps(groups_js, ensure_ascii=False)
    page = TEMPLATE.replace("__DATA__", data)
    (DOCS / "architecture-flow.html").write_text(page)


def build_manifest_md():
    lines = ["# Diagram manifest", "",
             "One Archify diagram per row. `source` points at the Mermaid section it is based on.", "",
             "| # | Group | Output file | Archify type | Title | Mermaid source |",
             "| --- | --- | --- | --- | --- | --- |"]
    for g, d, _ in all_diagrams():
        src_path, anchor = d["source"].split("#")
        lines.append(f"| {d['n']:02d} | {g['title']} | `docs/architecture/{d['file']}.html` | `{d['type']}` | {d['title']} | "
                     f"[{Path(src_path).name}](../mermaid/{src_path}#{anchor}) |")
    (DOCS / "architecture" / "MANIFEST.md").write_text("\n".join(lines) + "\n")


def build_readme_block():
    out = []
    out.append(f"> 🔗 **Live, interactive version:** **[{BASE.replace('https://', '')}/architecture-flow.html]({BASE}/architecture-flow.html)**")
    out.append("> Every preview below links to its own interactive diagram. GitHub strips `<iframe>`/`<script>` from")
    out.append("> Markdown, so the interactive diagrams only work on GitHub Pages; the previews here are static images.")
    out.append("")
    for gi, g in enumerate(MANIFEST["groups"], start=1):
        out.append(f"### {NUM.get(gi, str(gi))} {g['title']}")
        out.append("")
        for d in g["diagrams"]:
            pass
        for _, d, k in [x for x in all_diagrams() if x[0] is g]:
            archify_preview = DOCS / "architecture" / "previews" / f"{d['file']}.svg"
            src_path, anchor = d["source"].split("#")
            mermaid = f"docs/mermaid/{src_path}#{anchor}"
            out.append(f"#### {d['n']:02d} · {d['title']}")
            out.append(f"{d['note']}")
            out.append("")
            if has_archify(d) and archify_preview.exists():
                live = f"{BASE}/architecture/{d['file']}.html"
                out.append(f"[![{d['title']}](docs/architecture/previews/{d['file']}.svg)]({live})")
                out.append("")
                out.append(f"[Open interactive diagram]({live}) · [Mermaid source]({mermaid})")
            else:
                # No Pages link until the Archify HTML exists, so the README never points at a 404.
                out.append(f"[![{d['title']}]({mermaid_svg(d, k)})]({mermaid})")
                out.append("")
                out.append(f"[Mermaid source]({mermaid}) · _Mermaid preview; the interactive Archify version is not generated yet_")
            out.append("")
    return "\n".join(out)


def build_readme():
    readme = ROOT / "README.md"
    text = readme.read_text()
    start, end = "<!-- DIAGRAMS:START -->", "<!-- DIAGRAMS:END -->"
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    readme.write_text(head + start + "\n" + build_readme_block() + "\n" + end + tail)


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>ClaimPulse — Architecture &amp; Flow Diagrams</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>
  // Archify diagrams open in "Still" unless the shared 'archify-motion' preference says 'live'.
  // Start first-time visitors in Live once; a later choice of Still in any diagram is kept.
  try {
    if (!localStorage.getItem('claimpulse-motion-default')) {
      localStorage.setItem('archify-motion', 'live');
      localStorage.setItem('claimpulse-motion-default', '1');
    }
  } catch (_) {}
</script>
<style>
  :root { --bg:#0b0f1a; --panel-bg:#11182a; --border:#243049; --text:#e8edf7; --muted:#93a0bf; --accent:#5b8def; --accent-ink:#0b0f1a; }
  @media (prefers-color-scheme: light) {
    :root { --bg:#f4f6fb; --panel-bg:#ffffff; --border:#d7deed; --text:#141a2b; --muted:#566283; --accent:#2f5fd8; --accent-ink:#ffffff; }
  }
  * { box-sizing: border-box; }
  html, body { margin:0; padding:0; height:100%; background:var(--bg); color:var(--text);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
  body { display:flex; flex-direction:column; }
  header { padding:18px 24px 14px; border-bottom:1px solid var(--border); }
  header h1 { margin:0 0 4px; font-size:1.25rem; font-weight:650; letter-spacing:-0.01em; }
  header p { margin:0; color:var(--muted); font-size:0.88rem; max-width:920px; line-height:1.45; }
  nav { display:flex; flex-wrap:wrap; gap:6px; padding:10px 24px; border-bottom:1px solid var(--border); background:var(--panel-bg); }
  nav.groups { padding-top:12px; }
  nav button { appearance:none; border:1px solid var(--border); background:transparent; color:var(--text);
    padding:7px 13px; border-radius:999px; font-size:0.8rem; font-weight:560; cursor:pointer; white-space:nowrap;
    transition:background .15s ease, color .15s ease, border-color .15s ease; }
  nav button:hover { border-color:var(--accent); }
  nav button.active { background:var(--accent); border-color:var(--accent); color:var(--accent-ink); }
  nav.diagrams button { font-weight:500; font-size:0.78rem; }
  nav.diagrams button.pending { opacity:.6; border-style:dashed; }
  .panel-note { padding:10px 24px; font-size:0.8rem; color:var(--muted); border-bottom:1px solid var(--border); display:flex; gap:16px; align-items:center; }
  .panel-note a { color:var(--accent); white-space:nowrap; }
  main { flex:1 1 auto; position:relative; min-height:0; }
  iframe { position:absolute; inset:0; width:100%; height:100%; border:0; background:var(--panel-bg); }
  footer { padding:8px 24px; font-size:0.72rem; color:var(--muted); border-top:1px solid var(--border); }
  footer code { font-size:0.7rem; }
</style>
</head>
<body>
  <header>
    <h1>ClaimPulse — Architecture &amp; Flow Diagrams</h1>
    <p>Five Spring Boot microservices, an Angular 22 + NgXs frontend, PostgreSQL, Redis and Kafka, shipped through GitHub Actions and JFrog to Kubernetes in test, pre-prod and prod. Pick a group, then a diagram.</p>
  </header>
  <nav class="groups" id="groups"></nav>
  <nav class="diagrams" id="diagrams"></nav>
  <div class="panel-note"><span id="note"></span><a id="open" target="_blank" rel="noopener">Open in new tab ↗</a></div>
  <main><iframe id="frame" title="Diagram"></iframe></main>
  <footer>
    Each diagram is a standalone file in <code>docs/architecture/</code>. If a panel is blank when opened via <code>file://</code>,
    open the diagram file directly. Deep link to any diagram with <code>#&lt;file-name&gt;</code>, e.g. <code>#auth-login-lockout</code>.
  </footer>
<script>
  var GROUPS = __DATA__;
  var groupsNav = document.getElementById('groups');
  var diagramsNav = document.getElementById('diagrams');
  var frame = document.getElementById('frame');
  var note = document.getElementById('note');
  var openLink = document.getElementById('open');
  function findByFile(file) {
    for (var i = 0; i < GROUPS.length; i++)
      for (var j = 0; j < GROUPS[i].diagrams.length; j++)
        if (GROUPS[i].diagrams[j].file === file) return { g: GROUPS[i], d: GROUPS[i].diagrams[j] };
    return null;
  }
  function showDiagram(g, d, push) {
    Array.prototype.forEach.call(groupsNav.children, function (b) { b.classList.toggle('active', b.dataset.id === g.id); });
    diagramsNav.innerHTML = '';
    g.diagrams.forEach(function (x) {
      var b = document.createElement('button');
      b.textContent = String(x.n).padStart(2, '0') + ' · ' + x.title;
      b.dataset.file = x.file;
      b.classList.toggle('active', x.file === d.file);
      b.classList.toggle('pending', !x.ready);
      if (!x.ready) b.title = 'Mermaid preview; interactive version not generated yet';
      b.addEventListener('click', function () { showDiagram(g, x, true); });
      diagramsNav.appendChild(b);
    });
    frame.src = d.src;
    openLink.href = d.src;
    note.textContent = d.ready ? d.note : d.note + ' (Mermaid preview; interactive version not generated yet.)';
    if (push) history.replaceState(null, '', '#' + d.file);
  }
  GROUPS.forEach(function (g) {
    var b = document.createElement('button');
    b.textContent = g.title;
    b.dataset.id = g.id;
    b.addEventListener('click', function () { showDiagram(g, g.diagrams[0], true); });
    groupsNav.appendChild(b);
  });
  var start = findByFile(location.hash.slice(1));
  if (start) showDiagram(start.g, start.d, false); else showDiagram(GROUPS[0], GROUPS[0].diagrams[0], false);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build_index()
    build_manifest_md()
    build_readme()
    print("Built docs/architecture-flow.html, docs/architecture/MANIFEST.md and README.md")
