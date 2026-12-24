# diagram.py — the flow diagram: how energy, signals and material move between
# the parts, drawn with Mermaid. Picking the part that doesn't work highlights
# everything upstream and lists what to check, sources first.
import json

from fasthtml.common import *

from app.library import TYPES, class_name

KINDS = ("energy", "signal", "material")
KIND_COLOURS = {"energy": "#C62828", "signal": "#1565C0", "material": "#2E7D32"}

FLOW_CSS = """
.flow-legend { display:flex; flex-wrap:wrap; gap:14px; align-items:center; font-size:.8rem; color:var(--c-text-2); margin-bottom:10px; }
.flow-legend label { display:inline-flex; align-items:center; gap:6px; cursor:pointer; }
.flow-swatch { display:inline-block; width:28px; height:0; border-top-style:solid; vertical-align:middle; }
.flow-swatch.energy { border-top:4px solid #C62828; }
.flow-swatch.signal { border-top:2px dashed #1565C0; }
.flow-swatch.material { border-top:3px solid #2E7D32; }
.flow-tools { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-bottom:12px; }
.flow-canvas { overflow:auto; border:1px solid var(--c-border); border-radius:var(--r-md); background:#fff; padding:12px; min-height:120px; }
.flow-canvas svg { max-width:none; height:auto; }
.flow-checks { margin-top:12px; font-size:.85rem; color:var(--c-text-2); }
.flow-checks ol { padding-left:20px; margin:6px 0 0; }
.flow-checks li { margin-bottom:4px; }
.flow-k { display:inline-block; font-size:.68rem; font-weight:600; padding:1px 7px; border-radius:9999px; margin-right:6px; color:#fff; }
"""


def js_json(value) -> str:
    """json.dumps that is safe inside <script>."""
    return (json.dumps(value, ensure_ascii=False)
            .replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e"))


def flow_diagram(_, type_slug: str, dom_id: str = "flow"):
    t = TYPES[type_slug]
    nodes = {p["part_class"]: {"label": class_name(p["part_class"]).split(" (")[0], "outside": False}
             for p in t["parts"]}
    for f in t.get("flows", []):
        for n in (f["from"], f["to"]):
            nodes.setdefault(n, {"label": n.replace("_", " ").capitalize(), "outside": True})
    used = {n for f in t.get("flows", []) for n in (f["from"], f["to"])}
    data = {"nodes": nodes, "flows": t.get("flows", []), "colours": KIND_COLOURS,
            "t": {k: _(f"kind_{k}") for k in KINDS} | {
                "checks": _("trace_checks"), "half_split": _("trace_half_split"),
                "nothing": _("trace_nothing"), "failed": _("diagram_failed")}}
    options = [Option(_("trace_none"), value="")] + [
        Option(v["label"], value=k)
        for k, v in sorted(nodes.items(), key=lambda kv: kv[1]["label"].lower()) if k in used]
    return Div(
        Div(*[Label(Input(type="checkbox", checked=True, data_kind=k, cls=f"{dom_id}-kind"),
                    Span(cls=f"flow-swatch {k}"), _(f"kind_{k}")) for k in KINDS],
            Label(Input(type="checkbox", id=f"{dom_id}-labels"), _("show_labels")), cls="flow-legend"),
        Div(Label(_("trace_label"), fr=f"{dom_id}-trace"), Select(*options, id=f"{dom_id}-trace"),
            cls="flow-tools"),
        Div(id=f"{dom_id}-canvas", cls="flow-canvas"),
        Div(id=f"{dom_id}-checks", cls="flow-checks"),
        Script(f"window.__fmmFlow = window.__fmmFlow || {{}}; window.__fmmFlow[{js_json(dom_id)}] = {js_json(data)};"),
        Script(FLOW_JS.replace("__DOM_ID__", json.dumps(dom_id)), type="module"),
    )


FLOW_JS = r"""
import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs';
mermaid.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'default',
                     flowchart: { curve: 'basis', htmlLabels: true } });
const domId = __DOM_ID__;
const D = window.__fmmFlow[domId];
const canvas = document.getElementById(domId + '-canvas');
const checks = document.getElementById(domId + '-checks');
const trace = document.getElementById(domId + '-trace');
const labelsBox = document.getElementById(domId + '-labels');
const kindBoxes = Array.from(document.querySelectorAll('.' + domId + '-kind'));
const nid = s => 'n_' + String(s).replace(/[^a-zA-Z0-9_]/g, '_');
const esc = s => String(s || '').replace(/"/g, '#quot;').replace(/[<>|]/g, ' ');
const nodeLabel = n => (D.nodes[n] && D.nodes[n].label) || n;
let seq = 0;

// Every node that can reach `focus` along the shown edges, with its distance.
function upstream(focus, edges) {
  const dist = new Map([[focus, 0]]);
  const queue = [focus];
  while (queue.length) {
    const cur = queue.shift();
    for (const e of edges) {
      if (e.to === cur && !dist.has(e.from)) { dist.set(e.from, dist.get(cur) + 1); queue.push(e.from); }
    }
  }
  return dist;
}

async function render() {
  const kinds = new Set(kindBoxes.filter(b => b.checked).map(b => b.dataset.kind));
  const edges = D.flows.filter(f => kinds.has(f.kind));
  const focus = trace.value;
  const dist = focus ? upstream(focus, edges) : null;
  const used = new Set();
  edges.forEach(f => { used.add(f.from); used.add(f.to); });
  if (focus) used.add(focus);
  // Top to bottom on a phone, left to right on a wide screen.
  const lines = [canvas.clientWidth < 700 ? 'flowchart TB' : 'flowchart LR'];
  used.forEach(n => {
    const nd = D.nodes[n] || { label: n, outside: true };
    lines.push(nd.outside ? `${nid(n)}(["${esc(nd.label)}"])` : `${nid(n)}["${esc(nd.label)}"]`);
  });
  edges.forEach(f => {
    const arrow = f.kind === 'energy' ? '==>' : (f.kind === 'signal' ? '-.->' : '-->');
    const lab = labelsBox.checked && f.label ? `|"${esc(f.label)}"|` : '';
    lines.push(`${nid(f.from)} ${arrow}${lab} ${nid(f.to)}`);
  });
  edges.forEach((f, i) => {
    const w = f.kind === 'energy' ? 3 : (f.kind === 'signal' ? 1.5 : 2.5);
    let colour = D.colours[f.kind];
    if (dist && !(dist.has(f.to) && dist.has(f.from))) colour = '#cbd5e1';
    lines.push(`linkStyle ${i} stroke:${colour},stroke-width:${w}px`);
  });
  lines.push('classDef outside fill:#f1f5f9,stroke:#64748b,color:#0f172a');
  lines.push('classDef part fill:#ffffff,stroke:#0f766e,color:#0f172a');
  lines.push('classDef focus fill:#fee2e2,stroke:#C62828,stroke-width:3px,color:#0f172a');
  lines.push('classDef suspect fill:#fef3c7,stroke:#b45309,stroke-width:2px,color:#0f172a');
  lines.push('classDef cleared fill:#f8fafc,stroke:#e2e8f0,color:#94a3b8');
  used.forEach(n => {
    const nd = D.nodes[n] || { outside: true };
    let cls = nd.outside ? 'outside' : 'part';
    if (dist) cls = n === focus ? 'focus' : (dist.has(n) ? 'suspect' : 'cleared');
    lines.push(`class ${nid(n)} ${cls}`);
  });
  if (!edges.length) { canvas.innerHTML = ''; checks.innerHTML = ''; return; }
  try {
    const { svg } = await mermaid.render(domId + '-svg-' + (++seq), lines.join('\n'));
    canvas.innerHTML = svg;
    // Mermaid shrinks the drawing to the card's width, which makes big
    // diagrams unreadable: draw it at its natural size and let the card scroll.
    const el = canvas.querySelector('svg');
    const vb = el && el.viewBox && el.viewBox.baseVal;
    if (vb && vb.width) {
      // Fit the card when the text stays readable (at least 60%), else scroll.
      const scale = Math.max(0.6, Math.min(1, (canvas.clientWidth - 24) / vb.width));
      el.style.maxWidth = 'none';
      el.style.width = (vb.width * scale) + 'px';
      el.style.height = (vb.height * scale) + 'px';
      // Bring the part that fails (or the middle of the drawing) into view.
      const hit = canvas.querySelector('.node.focus') || el;
      const a = hit.getBoundingClientRect(), b = canvas.getBoundingClientRect();
      canvas.scrollLeft += (a.left + a.width / 2) - (b.left + b.width / 2);
    }
  } catch (err) {
    canvas.textContent = D.t.failed;
    console.error(err);
  }
  renderChecks(focus, edges, dist);
}

function renderChecks(focus, edges, dist) {
  checks.innerHTML = '';
  if (!focus) return;
  const path = edges.filter(e => dist.has(e.to) && dist.has(e.from) && dist.get(e.from) === dist.get(e.to) + 1);
  if (!path.length) { checks.textContent = D.t.nothing; return; }
  // Farthest upstream first: the sources (mains, sample, user) are checked before the symptom.
  path.sort((a, b) => dist.get(b.from) - dist.get(a.from));
  const title = document.createElement('strong');
  title.textContent = D.t.checks;
  const ol = document.createElement('ol');
  path.forEach(e => {
    const li = document.createElement('li');
    const k = document.createElement('span');
    k.className = 'flow-k'; k.style.background = D.colours[e.kind]; k.textContent = D.t[e.kind];
    li.appendChild(k);
    li.appendChild(document.createTextNode(`${nodeLabel(e.from)} → ${nodeLabel(e.to)}` + (e.label ? `: ${e.label}` : '')));
    ol.appendChild(li);
  });
  const tip = document.createElement('p');
  tip.style.cssText = 'margin-top:8px;color:var(--c-text-3);font-size:.8rem;';
  tip.textContent = D.t.half_split;
  checks.append(title, ol, tip);
}

kindBoxes.forEach(b => b.addEventListener('change', render));
labelsBox.addEventListener('change', render);
trace.addEventListener('change', render);
render();
"""
