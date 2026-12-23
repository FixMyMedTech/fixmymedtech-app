# components.py — the flow diagram (functional block diagram) and shared bits
# for the parts pages.
#
# The diagram shows how energy, signals and material move between a device's
# parts. It is drawn in the browser with Mermaid (from the CDN, no build step)
# from JSON the server embeds; the same script lets the engineer switch the
# three layers on and off and "trace" a symptom: pick the part that doesn't
# work and every part upstream of it is highlighted, with an ordered list of
# the flows to check (sources first, as in the EWH troubleshooting order:
# power, then inputs, then outputs).

import json

from fasthtml.common import *

KINDS = ("energy", "signal", "material")
KIND_COLOURS = {"energy": "#C62828", "signal": "#1565C0", "material": "#2E7D32"}
OUTSIDE_NODES = ("mains", "patient", "room_air", "specimen", "waste", "oxygen_supply", "user",
                 "iv_bag", "syringe", "test_strip", "surgical_field", "compressed_air", "load",
                 "handpiece", "image_processor", "specimen_slide")
SALVAGE_BADGE = {"high": "badge-green", "medium": "badge-amber", "low": "badge-gray"}

PARTS_CSS = """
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
.bom-sub { font-size:.7rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase; color:var(--c-text-3); margin:14px 0 6px; font-family:var(--font-mono); }
.bom-item { border:1px solid var(--c-border); border-radius:var(--r-md); padding:10px 12px; margin-bottom:8px; background:var(--c-surface); }
.bom-item summary { cursor:pointer; list-style:none; display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
.bom-item summary::-webkit-details-marker { display:none; }
.bom-name { font-weight:600; color:var(--c-text); font-size:.9rem; }
.bom-meta { font-size:.78rem; color:var(--c-text-3); font-family:var(--font-mono); }
.bom-form { margin-top:12px; display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; }
.bom-form .wide { grid-column:1 / -1; }
@media (max-width: 640px) { .bom-form { grid-template-columns:1fr; } }
.type-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(230px, 1fr)); gap:12px; }
.type-card { display:block; text-decoration:none; color:inherit; }
.type-card:hover { border-color:var(--c-primary); }
.type-name { font-weight:600; color:var(--c-text); margin-bottom:4px; }
.type-meta { font-size:.78rem; color:var(--c-text-3); }
.safety-note { background:var(--c-amber-lt); border-radius:var(--r-md); padding:12px 14px; font-size:.84rem; color:var(--c-text); }
.safety-note ul { margin:6px 0 0; padding-left:18px; }
"""


def js_json(value) -> str:
    """json.dumps that is safe inside <script> (same as faults/fault_list._js_json)."""
    return (json.dumps(value, ensure_ascii=False)
            .replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e"))


def short_name(name: str) -> str:
    """'Mains inlet (IEC connector, fuse drawer)' -> 'Mains inlet'."""
    return (name or "").split(" (")[0].strip() or name


def node_label(_, slug: str) -> str:
    key = f"parts.node_{slug}"
    label = _(key)
    return label if label != key else slug.replace("_", " ").capitalize()


def flow_diagram(_, device_type: dict, dom_id: str = "flow"):
    """Interactive flow diagram for a device type's template."""
    nodes = {}
    for p in device_type.get("parts", []):
        pc = p["part_class"]
        nodes[pc["slug"]] = {"label": short_name(pc["name"]), "outside": False,
                             "sub": p.get("subsystem")}
    for f in device_type.get("flows", []):
        for n in (f["from"], f["to"]):
            if n not in nodes:
                nodes[n] = {"label": node_label(_, n), "outside": True, "sub": None}
    data = {
        "nodes": nodes,
        "flows": device_type.get("flows", []),
        "colours": KIND_COLOURS,
        "t": {k: _(f"parts.kind_{k}") for k in KINDS} | {
            "checks": _("parts.trace_checks"),
            "half_split": _("parts.trace_half_split"),
            "nothing": _("parts.trace_nothing"),
            "failed": _("parts.diagram_failed"),
        },
    }
    options = [Option(_("parts.trace_none"), value="")] + [
        Option(v["label"], value=k)
        for k, v in sorted(nodes.items(), key=lambda kv: kv[1]["label"].lower())
    ]
    return Div(
        Div(
            *[Label(Input(type="checkbox", checked=True, data_kind=k, cls=f"{dom_id}-kind"),
                    Span(cls=f"flow-swatch {k}"), _(f"parts.kind_{k}")) for k in KINDS],
            Label(Input(type="checkbox", checked=True, id=f"{dom_id}-labels"), _("parts.show_labels")),
            cls="flow-legend",
        ),
        Div(
            Label(_("parts.trace_label"), fr=f"{dom_id}-trace", cls="label", style="margin:0;"),
            Select(*options, id=f"{dom_id}-trace", cls="input", style="max-width:280px;"),
            cls="flow-tools",
        ),
        Div(P(_("parts.diagram_loading"), style="color:var(--c-text-3);font-size:.85rem;"),
            id=f"{dom_id}-canvas", cls="flow-canvas"),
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
  const lines = ['flowchart LR'];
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
      el.style.maxWidth = 'none';
      el.style.width = vb.width + 'px';
      el.style.height = vb.height + 'px';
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


def generic_bom_table(_, device_type: dict):
    """The generic bill of materials, grouped by subsystem."""
    groups = {}
    for p in device_type.get("parts", []):
        groups.setdefault(p.get("subsystem") or "other", []).append(p)
    rows = []
    for sub, parts in groups.items():
        rows.append(Tr(Td(subsystem_label(_, sub), colspan="5", cls="bom-sub",
                          style="background:var(--c-bg-2);")))
        for p in parts:
            pc = p["part_class"]
            rows.append(Tr(
                Td(Div(pc["name"], style="font-weight:500;color:var(--c-text);"),
                   Div(", ".join(pc.get("specs") or []), cls="bom-meta") if pc.get("specs") else ""),
                Td(p.get("role") or ""),
                Td(p.get("qty_hint") or ""),
                Td(Span(_(f"parts.salvage_{pc.get('salvage_value', 'medium')}"),
                        cls=f"badge {SALVAGE_BADGE.get(pc.get('salvage_value'), 'badge-gray')}")),
                Td(pc.get("safety") or "", style="font-size:.78rem;"),
            ))
    return Div(Table(
        Thead(Tr(Th(_("parts.col_part")), Th(_("parts.col_role")), Th(_("parts.col_qty")),
                 Th(_("parts.col_salvage")), Th(_("parts.col_safety")))),
        Tbody(*rows),
    ), cls="table-wrap")


def subsystem_label(_, sub: str) -> str:
    key = f"parts.sub_{sub}"
    label = _(key)
    return label if label != key else sub.replace("_", " ").capitalize()


def safety_note(_):
    return Div(
        Strong(_("parts.safety_title")),
        Ul(*[Li(_(f"parts.safety_{i}")) for i in range(1, 6)]),
        cls="safety-note",
    )
