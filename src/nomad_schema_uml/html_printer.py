"""Interactive HTML printer extending pyreverse's MermaidJSPrinter."""

from __future__ import annotations

import html
import json
from typing import Any

from pylint.pyreverse.mermaidjs_printer import MermaidJSPrinter
from pylint.pyreverse.printer import Layout


def _safe_json_for_script(data: Any) -> str:
    """Serialize data to JSON safe for embedding inside an HTML <script> tag."""
    return json.dumps(data, ensure_ascii=False).replace('</', '<\\/')


class InteractiveHTMLPrinter(MermaidJSPrinter):
    """Self-contained interactive HTML viewer wrapping a Mermaid class diagram."""

    def __init__(  # noqa: PLR0913
        self,
        title: str,
        layout: Layout | None = None,
        use_automatic_namespace: bool | None = None,
        show_signatures: bool = True,
        metadata: dict[str, dict[str, Any]] | None = None,
        module_colors: dict[str, str] | None = None,
    ) -> None:
        self.metadata = metadata or {}
        self.module_colors = module_colors or {}
        self._mermaid_start_index = 0
        super().__init__(
            title=title,
            layout=layout,
            use_automatic_namespace=use_automatic_namespace,
            show_signatures=show_signatures,
        )

    def _open_graph(self) -> None:
        safe_title = html.escape(self.title)
        self.emit(f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
  <style>
    :root {{
      --bg: #f8fafc;
      --surface: #ffffff;
      --border: #cbd5e1;
      --text: #0f172a;
      --muted: #475569;
      --accent: #2563eb;
      --accent-soft: #dbeafe;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: var(--text);
      background: var(--bg);
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }}
    header {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
      padding: 10px 16px;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      z-index: 10;
    }}
    header h1 {{
      margin: 0;
      font-size: 16px;
      font-weight: 600;
      margin-right: 12px;
    }}
    .search-box {{
      position: relative;
      flex: 1 1 240px;
      max-width: 360px;
    }}
    .search-box input {{
      width: 100%;
      padding: 6px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 13px;
    }}
    .search-results {{
      position: absolute;
      top: 100%;
      left: 0;
      right: 0;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      max-height: 240px;
      overflow-y: auto;
      box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
      display: none;
      z-index: 30;
    }}
    .search-results button {{
      display: block;
      width: 100%;
      text-align: left;
      padding: 6px 10px;
      border: 0;
      background: transparent;
      cursor: pointer;
      font-size: 12px;
    }}
    .search-results button:hover {{
      background: var(--accent-soft);
    }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}
    .btn {{
      padding: 6px 10px;
      font-size: 12px;
      border: 1px solid var(--border);
      background: var(--surface);
      border-radius: 6px;
      cursor: pointer;
      color: var(--text);
    }}
    .btn:hover {{ background: #f1f5f9; }}
    .main {{
      flex: 1;
      display: flex;
      min-height: 0;
      position: relative;
    }}
    #viewport {{
      flex: 1;
      position: relative;
      overflow: hidden;
      cursor: grab;
      background:
        radial-gradient(#cbd5e1 1px, transparent 1px) 0 0 / 20px 20px,
        var(--bg);
    }}
    #viewport.dragging {{ cursor: grabbing; }}
    #canvas {{
      transform-origin: 0 0;
      position: absolute;
      top: 0;
      left: 0;
      padding: 32px;
    }}
    .legend-bar {{
      position: absolute;
      bottom: 12px;
      left: 12px;
      background: rgba(255, 255, 255, 0.94);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 12px;
      font-size: 11px;
      max-width: 420px;
      box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);
      pointer-events: auto;
    }}
    .legend-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 4px;
    }}
    .legend-chip {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }}
    .swatch {{
      width: 11px;
      height: 11px;
      border-radius: 3px;
      border: 1px solid #64748b;
      display: inline-block;
    }}
    aside#inspector {{
      width: 340px;
      max-width: 42vw;
      background: var(--surface);
      border-left: 1px solid var(--border);
      padding: 14px 16px;
      overflow-y: auto;
      display: none;
    }}
    aside#inspector.open {{ display: block; }}
    .inspector-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
      margin-bottom: 10px;
    }}
    .inspector-header h2 {{
      margin: 0;
      font-size: 15px;
      word-break: break-word;
    }}
    .meta-path {{
      font-size: 11px;
      color: var(--muted);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      word-break: break-all;
      margin-bottom: 10px;
    }}
    .meta-desc {{
      font-size: 12px;
      color: var(--text);
      white-space: pre-wrap;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 8px;
      margin-bottom: 12px;
    }}
    .section-block {{ margin-bottom: 12px; }}
    .section-block h3 {{
      margin: 0 0 6px;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }}
    .item-list {{
      list-style: none;
      margin: 0;
      padding: 0;
      font-size: 12px;
    }}
    .item-list li {{
      padding: 4px 0;
      border-bottom: 1px solid #f1f5f9;
    }}
    .badge {{
      display: inline-block;
      font-size: 10px;
      padding: 1px 5px;
      border-radius: 4px;
      background: #e2e8f0;
      color: #334155;
      margin-left: 4px;
    }}
    .node-highlight rect, .node-highlight polygon, .node-highlight path {{
      stroke: #2563eb !important;
      stroke-width: 3px !important;
    }}
  </style>
</head>
<body>
  <header>
    <h1>{safe_title}</h1>
    <div class="search-box">
      <input
        id="search-input"
        type="search"
        placeholder="Search classes or modules..."
      />
      <div id="search-results" class="search-results"></div>
    </div>
    <div class="toolbar">
      <button class="btn" id="zoom-in" title="Zoom in">Zoom +</button>
      <button class="btn" id="zoom-out" title="Zoom out">Zoom -</button>
      <button class="btn" id="zoom-100" title="Actual size (100%)">100%</button>
      <button class="btn" id="zoom-reset" title="Reset view">Fit / Reset</button>
      <span
        id="zoom-level"
        style="font-size:12px;color:var(--muted);min-width:44px;text-align:center;"
      >100%</span>
      <button class="btn" id="copy-mmd" title="Copy Mermaid source">
        Copy Mermaid
      </button>
      <button class="btn" id="download-svg" title="Download rendered SVG">
        Download SVG
      </button>
    </div>
  </header>
  <div class="main">
    <div id="viewport">
      <div id="canvas">
        <pre class="mermaid" id="mermaid-diagram">""")
        self._mermaid_start_index = len(self.lines)
        super()._open_graph()

    def _close_graph(self) -> None:
        super()._close_graph()
        mermaid_raw = ''.join(self.lines[self._mermaid_start_index :])
        # Escape HTML special characters inside <pre> so Mermaid reads clean textContent
        escaped_mermaid = html.escape(mermaid_raw)
        self.lines[self._mermaid_start_index :] = [escaped_mermaid]

        metadata_json = _safe_json_for_script(self.metadata)
        colors_json = _safe_json_for_script(self.module_colors)

        self.emit(f"""        </pre>
      </div>
      <div class="legend-bar" id="legend-bar">
        <div>
          <strong>Relationships:</strong>
          &#x25B7; Inheritance (<code>--|></code>) &middot;
          &#x25C6; SubSection (<code>--*</code>) &middot;
          &#x2192; Reference (<code>--&gt;</code>)
        </div>
        <div class="legend-row" id="module-legend"></div>
      </div>
    </div>
    <aside id="inspector">
      <div class="inspector-header">
        <h2 id="ins-name">Select a class</h2>
        <button class="btn" id="ins-close">Close</button>
      </div>
      <div class="meta-path" id="ins-qname"></div>
      <div class="meta-desc" id="ins-desc" style="display:none;"></div>
      <div class="section-block" id="ins-bases-block">
        <h3>Base Sections</h3>
        <ul class="item-list" id="ins-bases"></ul>
      </div>
      <div class="section-block" id="ins-subs-block">
        <h3>SubSections</h3>
        <ul class="item-list" id="ins-subs"></ul>
      </div>
      <div class="section-block" id="ins-quants-block">
        <h3>Quantities</h3>
        <ul class="item-list" id="ins-quants"></ul>
      </div>
    </aside>
  </div>
  <script id="schema-metadata" type="application/json">{metadata_json}</script>
  <script id="module-colors" type="application/json">{colors_json}</script>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
  <script>
    (function () {{
      const metaEl = document.getElementById('schema-metadata');
      const colorsEl = document.getElementById('module-colors');
      const metadata = JSON.parse(metaEl.textContent);
      const moduleColors = JSON.parse(colorsEl.textContent);
      const diagramEl = document.getElementById('mermaid-diagram');
      const rawMermaidSource = diagramEl.textContent;

      const legendEl = document.getElementById('module-legend');
      Object.entries(moduleColors).forEach(([mod, color]) => {{
        const chip = document.createElement('span');
        chip.className = 'legend-chip';
        const sw = document.createElement('span');
        sw.className = 'swatch';
        sw.style.background = color;
        const lbl = document.createElement('span');
        lbl.textContent = mod;
        chip.appendChild(sw);
        chip.appendChild(lbl);
        legendEl.appendChild(chip);
      }});

      const MIN_SCALE = 0.02;
      const MAX_SCALE = 25;
      let scale = 1;
      let tx = 0;
      let ty = 0;
      let nativeW = 800;
      let nativeH = 600;
      const viewport = document.getElementById('viewport');
      const canvas = document.getElementById('canvas');
      const zoomLevelEl = document.getElementById('zoom-level');

      function applyTransform() {{
        canvas.style.transform = `translate(${{tx}}px, ${{ty}}px) scale(${{scale}})`;
        if (zoomLevelEl) {{
          zoomLevelEl.textContent = `${{Math.round(scale * 100)}}%`;
        }}
      }}

      function zoomAt(mx, my, nextScale) {{
        const clamped = Math.min(MAX_SCALE, Math.max(MIN_SCALE, nextScale));
        tx = mx - (mx - tx) * (clamped / scale);
        ty = my - (my - ty) * (clamped / scale);
        scale = clamped;
        applyTransform();
      }}

      function getSvgNativeSize(svg) {{
        const vb = svg.viewBox && svg.viewBox.baseVal;
        if (vb && vb.width > 0 && vb.height > 0) {{
          return {{ w: vb.width, h: vb.height }};
        }}
        const attrW = parseFloat(svg.getAttribute('width'));
        const attrH = parseFloat(svg.getAttribute('height'));
        if (attrW > 0 && attrH > 0) {{
          return {{ w: attrW, h: attrH }};
        }}
        const bbox = svg.getBBox();
        return {{ w: bbox.width || 800, h: bbox.height || 600 }};
      }}

      function fitView() {{
        const svg = canvas.querySelector('svg');
        if (!svg) {{ scale = 1; tx = 0; ty = 0; applyTransform(); return; }}
        const vw = viewport.clientWidth;
        const vh = viewport.clientHeight;
        const size = getSvgNativeSize(svg);
        nativeW = size.w;
        nativeH = size.h;
        const ratio = Math.min((vw - 64) / nativeW, (vh - 64) / nativeH);
        scale = Math.min(1.2, Math.max(MIN_SCALE, ratio));
        tx = Math.max(16, (vw - nativeW * scale) / 2);
        ty = Math.max(16, (vh - nativeH * scale) / 2);
        applyTransform();
      }}

      viewport.addEventListener('wheel', (e) => {{
        e.preventDefault();
        const rect = viewport.getBoundingClientRect();
        const mx = e.clientX - rect.left;
        const my = e.clientY - rect.top;
        const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
        zoomAt(mx, my, scale * factor);
      }}, {{ passive: false }});

      let dragging = false;
      let startX = 0;
      let startY = 0;
      viewport.addEventListener('mousedown', (e) => {{
        if (e.target.closest('.legend-bar')) return;
        dragging = true;
        startX = e.clientX - tx;
        startY = e.clientY - ty;
        viewport.classList.add('dragging');
      }});
      window.addEventListener('mousemove', (e) => {{
        if (!dragging) return;
        tx = e.clientX - startX;
        ty = e.clientY - startY;
        applyTransform();
      }});
      window.addEventListener('mouseup', () => {{
        dragging = false;
        viewport.classList.remove('dragging');
      }});

      document.getElementById('zoom-in').addEventListener('click', () => {{
        zoomAt(viewport.clientWidth / 2, viewport.clientHeight / 2, scale * 1.3);
      }});
      document.getElementById('zoom-out').addEventListener('click', () => {{
        zoomAt(viewport.clientWidth / 2, viewport.clientHeight / 2, scale / 1.3);
      }});
      document.getElementById('zoom-100').addEventListener('click', () => {{
        zoomAt(viewport.clientWidth / 2, viewport.clientHeight / 2, 1);
      }});
      document.getElementById('zoom-reset').addEventListener('click', fitView);

      document.getElementById('copy-mmd').addEventListener('click', async () => {{
        try {{
          await navigator.clipboard.writeText(rawMermaidSource);
        }} catch (_err) {{
          alert('Clipboard copy failed in this browser context.');
        }}
      }});

      document.getElementById('download-svg').addEventListener('click', () => {{
        const svg = canvas.querySelector('svg');
        if (!svg) return;
        const blob = new Blob(
          [svg.outerHTML],
          {{ type: 'image/svg+xml;charset=utf-8' }}
        );
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'nomad_schema_uml.svg';
        a.click();
        URL.revokeObjectURL(url);
      }});

      const inspector = document.getElementById('inspector');
      document.getElementById('ins-close').addEventListener('click', () => {{
        inspector.classList.remove('open');
      }});

      function showInspector(nodeId) {{
        const info = metadata[nodeId];
        if (!info) return;
        document.getElementById('ins-name').textContent = info.name;
        document.getElementById('ins-qname').textContent = info.qualified_name;
        const descEl = document.getElementById('ins-desc');
        if (info.description) {{
          descEl.textContent = info.description;
          descEl.style.display = 'block';
        }} else {{
          descEl.style.display = 'none';
        }}

        const fillList = (elId, items, formatter) => {{
          const ul = document.getElementById(elId);
          ul.innerHTML = '';
          items.forEach((item) => {{
            const li = document.createElement('li');
            li.innerHTML = formatter(item);
            ul.appendChild(li);
          }});
          ul.parentElement.style.display = items.length ? 'block' : 'none';
        }};

        const escMap = {{ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }};
        const esc = (s) => String(s).replace(/[&<>"]/g, (c) => escMap[c]);
        fillList(
          'ins-bases',
          info.base_sections || [],
          (b) => `<code>${{esc(b)}}</code>`
        );
        fillList('ins-subs', info.sub_sections || [], (s) => {{
          const targetCode = `<code>${{esc(s.target_name)}}</code>`;
          const rep = s.repeats ? '<span class="badge">[0..*]</span>' : '';
          const inh = s.inherited ? '<span class="badge">inherited</span>' : '';
          const nm = `<strong>${{esc(s.name)}}</strong>`;
          return `${{nm}} &rarr; ${{targetCode}}${{rep}}${{inh}}`;
        }});
        fillList('ins-quants', info.quantities || [], (q) => {{
          const shape = q.shape && q.shape.length ? `[${{q.shape.join(', ')}}]` : '';
          const unit = q.unit ? ` <span class="badge">${{esc(q.unit)}}</span>` : '';
          const inh = q.inherited ? '<span class="badge">inherited</span>' : '';
          const typeStr = `<code>${{esc(q.type_name)}}${{esc(shape)}}</code>`;
          return `<strong>${{esc(q.name)}}</strong>: ${{typeStr}}${{unit}}${{inh}}`;
        }});

        inspector.classList.add('open');
        highlightNode(nodeId);
      }}

      function findSvgNodeElement(nodeId) {{
        const svg = canvas.querySelector('svg');
        if (!svg) return null;
        return Array.from(svg.querySelectorAll('g.node')).find((g) => {{
          const id = g.id || '';
          return (
            id === nodeId ||
            id.includes(`-${{nodeId}}-`) ||
            g.textContent.includes(nodeId)
          );
        }});
      }}

      function highlightNode(nodeId) {{
        const svg = canvas.querySelector('svg');
        if (!svg) return;
        svg.querySelectorAll('.node-highlight').forEach((el) => {{
          el.classList.remove('node-highlight');
        }});
        const target = findSvgNodeElement(nodeId);
        if (target) target.classList.add('node-highlight');
      }}

      function focusNode(nodeId) {{
        const target = findSvgNodeElement(nodeId);
        if (!target) return;
        const rect = target.getBoundingClientRect();
        const vpRect = viewport.getBoundingClientRect();
        const nodeCenterX = (rect.left + rect.width / 2 - vpRect.left - tx) / scale;
        const nodeCenterY = (rect.top + rect.height / 2 - vpRect.top - ty) / scale;
        scale = Math.max(scale, 1);
        tx = vpRect.width / 2 - nodeCenterX * scale;
        ty = vpRect.height / 2 - nodeCenterY * scale;
        applyTransform();
      }}

      const searchInput = document.getElementById('search-input');
      const searchResults = document.getElementById('search-results');
      searchInput.addEventListener('input', () => {{
        const q = searchInput.value.trim().toLowerCase();
        searchResults.innerHTML = '';
        if (!q) {{ searchResults.style.display = 'none'; return; }}
        const matches = Object.entries(metadata)
          .filter(
            ([_id, info]) =>
              info.name.toLowerCase().includes(q) ||
              info.qualified_name.toLowerCase().includes(q)
          )
          .slice(0, 25);
        matches.forEach(([nodeId, info]) => {{
          const btn = document.createElement('button');
          btn.textContent = `${{info.name}} (${{info.module}})`;
          btn.addEventListener('click', () => {{
            searchResults.style.display = 'none';
            showInspector(nodeId);
            focusNode(nodeId);
          }});
          searchResults.appendChild(btn);
        }});
        searchResults.style.display = matches.length ? 'block' : 'none';
      }});

      mermaid.initialize({{
        startOnLoad: false,
        securityLevel: 'loose',
        theme: 'default',
      }});
      mermaid.run({{ nodes: [diagramEl] }}).then(() => {{
        const svg = canvas.querySelector('svg');
        if (svg) {{
          const size = getSvgNativeSize(svg);
          svg.style.maxWidth = 'none';
          svg.setAttribute('width', String(size.w));
          svg.setAttribute('height', String(size.h));
          svg.querySelectorAll('g.node').forEach((g) => {{
            g.style.cursor = 'pointer';
            g.addEventListener('click', () => {{
              const matched = Object.keys(metadata).find((nid) =>
                (g.id && (g.id === nid || g.id.includes(`-${{nid}}-`))) ||
                g.textContent.trim().startsWith(nid)
              );
              if (matched) showInspector(matched);
            }});
          }});
        }}
        fitView();
      }});
    }})();
  </script>
</body>
</html>
""")
