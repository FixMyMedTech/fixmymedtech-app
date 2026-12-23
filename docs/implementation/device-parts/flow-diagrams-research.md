# Flow diagrams for diagnosing medical devices: terminology, practice, data model, rendering

Research for FixMyMedTech, December 2026. The goal: every device profile breaks down into parts, with a diagram of how **energy**, **signals (information)** and **material** (fluids, samples, gas, light) move between the parts. An engineer facing a symptom such as "no display" can then walk the right path (mains → fuse → PSU → board → backlight → screen) and check each node.

---

## 1. Terminology: what is this diagram called?

| Term | Origin | What it is | Fit for FixMyMedTech |
|---|---|---|---|
| **Function structure** / functional model | Pahl & Beitz, *Engineering Design* (German systematic design school) | The device's overall function is shown first as a "black box" with inputs and outputs of **energy, material and signal**. It is then decomposed into sub-functions (verb + noun, e.g. "heat liquid") connected by those three flow types. | **Core concept.** Gives the three flow types and the verb-noun naming. |
| **Functional Basis** (reconciled) | Stone & Wood (2000); Hirtz, Stone, McAdams, Szykman & Wood, NIST TN 1447 / *Research in Engineering Design* (2002) | A **controlled vocabulary** for function structures: 8 primary function classes (with secondary/tertiary verbs) and 3 primary flow classes (Material, Signal, Energy) with secondary/tertiary nouns. | **Best vocabulary** for node functions and edge flow types (lists in §3). |
| **EMS model** (energy-material-signal) | Common name for a Pahl & Beitz / Functional Basis function structure | Same as above. The name stresses the three flows. | Good informal name. |
| **Functional block diagram (FBD)** | Electronics / service manuals | Boxes are subsystems (PSU, CPU board, display), arrows are signals or power. Service manuals almost always include one. | **What engineers already know and read.** Use it as the user-facing label. |
| **Signal flow graph** | Mason (control theory) | Nodes are variables, edges are transfer gains. Mathematical. | Too abstract. Borrow only the "signal path" idea. |
| **SysML Internal Block Diagram (IBD) + item flows** | OMG SysML | Parts (blocks) connected through ports. *Item flows* label what moves on a connector (e.g. "DC power", "blood"). *Flow properties* define the direction. | **Closest formal analogue of the data model.** Parts are BOM items, connectors carry typed item flows. Too heavy to adopt as tooling, but it is the right mental model. |
| **Bond graph** | Paynter | An energy-only graph with power variables (effort × flow) across domains. | Too technical. Borrow the effort/flow pairs as "expected values" (voltage/current, pressure/flow rate, temperature/heat flow). |
| **IDEF0** | US Air Force / NIST FIPS 183 | Activity boxes with ICOM arrows (Input, Control, Output, Mechanism). | A process-modelling tool. Weaker fit for hardware. |
| **Power-flow / power distribution diagram** | Electrical engineering | Shows only the energy path: mains → transformer/SMPS → rails → loads. | The **energy layer** of the diagram. A Sankey diagram is an optional variant. |
| **Half-split (half-step) method** | Classic troubleshooting | Measure at the midpoint of the suspect path, then keep halving it. | **The diagnostic algorithm** that runs on the diagram's paths. |
| **Fault tree analysis (FTA)** | IEC 61025 | Top-down Boolean tree from an undesired event (e.g. "no display") to basic causes. | Can be **generated from** the flow graph by walking upstream from the symptom node. |
| **FMEA / FMECA** | IEC 60812, ISO 14971 (risk) | Bottom-up table: component → failure mode → effect → severity/detection. | A per-component failure-mode table that attaches to BOM nodes. |
| **Dependency model / D-matrix** (fault-symptom matrix), **multi-signal flow graph** | Qualtech Systems TEAMS; IEEE 1232 "Diagnostic Inference Model" | Rows are failure modes, columns are tests or symptoms, and a 1 means the test detects that fault. The matrix is derived from a flow graph of failure-effect propagation. | **The formal engine behind the idea.** It is derived automatically from the flow graph. |
| **Functional Fault Model (FFM)** | NASA KSC/Ames (Ferrell et al., SpaceOps 2010) | Failure modes propagate along typed paths (Failure Effect Propagation Paths) to **test points**, and a reasoner uses the derived D-matrix. | **Direct precedent**: a flow graph plus test points gives diagnosis. |
| **Diagnostic / troubleshooting flowchart** (troubleshooting tree) | Service manuals, EWH handbook | A yes/no decision tree from a symptom to a fix. | The **output** shown to the technician. It can be authored by hand or generated from paths. |

### Recommendation on naming

The precise academic name for the founder's idea is a **functional model (function structure) with energy, material and signal flows**, built with the **Functional Basis** vocabulary. Its diagnostic use is a **functional fault model / dependency model**. For users, call the diagram a **"Functional block diagram"** or **"Flow map"**, with three layers: **Power (energy) · Signal (information) · Material (fluid/gas/sample)**. Call the derived checklist a **"Troubleshooting path"**.

Rationale:

- Biomedical engineers already read block diagrams in service manuals.
- The Functional Basis gives a standard, finite vocabulary, so diagrams are comparable across devices and the platform can match "the same function" across brands. That enables spare-part reuse ("this NEMA 17 stepper does *Convert electrical→rotational mechanical energy* in both devices").
- FFM/D-matrix theory shows how to turn the graph into ranked suspects later.

Sources:
- Hirtz et al., *A functional basis for engineering design: reconciling and evolving previous efforts*, NIST TN 1447 (2002). https://www.nist.gov/publications/functional-basis-engineering-design-reconciling-and-evolving-previous-efforts · PDF: https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=821676
- Stone & Wood, *Development of a Functional Basis for Design* (J. Mech. Des. 2000). https://wiki.opensourceecology.org/images/7/7a/Stone_Wood_Development_of_a_Functional_Basis_for_Design.pdf
- Functional decomposition with material/energy/information flows (Portland State ME491 notes). https://web.cecs.pdx.edu/~gerry/class/ME491/notes/functional_decomposition.html
- Functional Basis thesis with the vocabulary tables (53 functions, 45 flows). https://core.ac.uk/download/268633593.pdf
- SysML IBD / item flows / proxy ports (PTC Modeler help). https://support.ptc.com/help/modeler/r10.2/en/Modeler/sysml/SysML_Internal_block_diagram.html
- Sheppard & Simpson, dependency models / D-matrix / diagnostic inference models. https://www.cs.montana.edu/sheppard/pubs/auto-2006a.pdf
- Ferrell et al., *Functional Fault Modeling Conventions and Practices for Real-Time Fault Isolation* (NASA, SpaceOps 2010). https://ntrs.nasa.gov/api/citations/20110004336/downloads/20110004336.pdf
- PHM Society, an integrated model-based approach to FMECA (FMECA ↔ D-matrix). https://papers.phmsociety.org/index.php/phmconf/article/download/899/phmc_19_899

---

## 2. How flows are used for troubleshooting in practice

### 2.1 General engineering practice

- **Signal tracing / power tracing.** Follow the path from source to sink and measure at **test points** (TP) against expected values. Service manuals give TP voltages and waveforms. Component-level work combines the block diagram, schematic and TP measurements (KSU MASH 209 course).
- **Hierarchical decomposition.** System → unit → module → circuit board → discrete component, working top-down (KSU MASH 209). This maps directly onto a BOM tree: generic subsystem → specific part.
- **Half-split.** On a serial path of *n* nodes, measuring at the middle isolates the fault in about log₂(n) measurements. Ontario BTEC315 teaches "dividing into sections" and the half-step method, along with component swapping, removing parallel components, and trapping intermittent signals with a logger.
- **Built-in injection points.** On an ECG or EEG, if the internal calibration pulse displays correctly, everything downstream of the injection point is working, so the fault lies upstream (electrodes, leads, front-end). This is half-split built into the device. The data model should mark such nodes as **self-test points**.
- **Model-based diagnosis.** The flow graph gives a **failure-effect propagation path**. Each failure mode reaches observable test points, and the D-matrix (fault × test) is the reachability matrix. A reasoner keeps a *suspect set* and a *cleared set*: a failed test indicts the faults upstream of it, and a passed test clears them. The next test is chosen for maximum information gain (Sheppard). NASA FFMs in TEAMS work exactly this way and also model switches (valves, relays) as nodes that interrupt or redirect a flow.

### 2.2 Biomedical / clinical engineering practice (low-resource settings)

- **Engineering World Health (EWH) / Malkin troubleshooting order.** The EWH/Duke course material *Troubleshooting medical equipment* (from *Medical Instrumentation in the Developing World*, Malkin) teaches a fixed sequence:
  1. Safety.
  2. External inspection: drops, spills, smoke, cords, switch positions, error log.
  3. User interview.
  4. **User error.** Nearly half of reported failures are operator error.
  5. **Power supply.** Indicator, outlet, both ends of the cord, a second power switch, fuses, breaker, battery. Then open the case and measure each supply (logic rails, motor supply, HV supply) against the expected voltage. Inspect boards for seating, dust, spills, heat damage and cold joints.
  6. **Inputs.** Cables, electrodes, probes, sensors, samples. "Works on the bench, not on the patient" means suspect the input.
  7. **Outputs.** Display or actuator. Look for workarounds such as a borrowed display, or reading a proportional voltage with a multimeter.

  This is the EWH decomposition: **every device = Power → Inputs (sensors/samples/user controls) → Processing/control → Outputs (display/actuators)**, plus the user. It maps one-to-one onto energy flows (power) and signal flows (inputs → outputs). https://slidetodoc.com/troubleshooting-medical-equipment-from-medical-instrumentation-in-the/
- **EWH / Malkin knowledge domains from repair data.** Across 2,849 repair requests in 60 hospitals in 11 countries, six domains covered 99% of repairs: installation/user training 25%, **plumbing** 19%, **electrical** 18%, **mechanical** 18%, **power supply** 14%, **motors** 5%. 72% of equipment was returned to service without imported parts. The Biomedical Technician Assistant (BTA) curriculum is built on five domains (Plumbing, Mechanical, Electrical, Power Supply, Motors), 25 units and 115 skills. This is strong evidence for the generic subsystem layer: **plumbing = material flow (liquid/gas), power supply + electrical = energy/signal, motors + mechanical = mechanical energy.**
  https://dhtlab.pratt.duke.edu/node/94 · https://dhtlab.pratt.duke.edu/files/2024/An_Evidence-Based_Curriculum_for_Biomedical_Technicians_Assistants_in_Resource-Poor_Settings.pdf
- **EWH Medical Equipment Troubleshooting Flowchart Handbook v6 (2013).** Per-device yes/no flowcharts (autoclave, bililight, power supply, scales, ultrasound…) plus PM tips. These are hand-authored diagnostic flowcharts and are useful seed content. https://bmet.ewh.org/handle/20.500.12091/79 · EWH BMET library: https://bmet.ewh.org/
- **Ontario BTEC315 Biomedical Instrument Troubleshooting (open textbook).** Troubleshooting trees, the half-step method, and ranked likely causes. For proven systems the order is operator error first; for devices the order is clinical/use error > mechanical > electromechanical > electronic (electronic is the rarest). It also covers open-circuit and short-circuit faults. https://ecampusontario.pressbooks.pub/btec315biomedicalinstrumenttroubleshooting/chapter/chapter-3-troubleshooting/
- **WHO Medical Device Technical Series.** *Medical equipment maintenance programme overview* (2011) covers corrective maintenance in the CMMS context, and the *Maintenance manual for laboratory equipment* (2008) gives per-device operating principles, maintenance and troubleshooting tables (problem → probable cause → solution). Those tables are a ready-made symptom → cause source. https://www.who.int/publications/i/item/9789241501538 · https://www.who.int/publications/i/item/9789241596350 · CMMS: https://www.who.int/publications/i/item/9789241501415
- **Frank's Hospital Workshop** (Tanzania) hosts service manuals, which contain the block diagrams and test-point tables. It is a source for specific BOM and expected values, not a methodology.
- **Context.** Unreliable mains (spikes, brownouts), dust, humidity and missing parts dominate failures in low-resource settings (Malkin, *Annu. Rev. Biomed. Eng.* 2007, https://scholars.duke.edu/publication/718548; Lustick & Zaman, https://www.bu.edu/leed/files/2011/12/06064477.pdf). The energy path (mains → stabiliser/UPS → PSU) therefore deserves its own nodes, *outside* the device.

**Synthesis: standard subsystems** (my consolidation of EWH order + BTA domains + Functional Basis). I found no single EWH page that lists these exact names.

1. External supply: mains / stabiliser / UPS / battery charger
2. Power supply unit: transformer/SMPS, rectifier, regulators, fuses, battery
3. Control & processing: MCU/CPU board, firmware, memory
4. User interface input: buttons, keypad, touchscreen, knobs
5. Display & alarms output: LCD/backlight, LEDs, buzzer, printer
6. Sensors / transducers / patient interface: probes, electrodes, cuffs, photodetectors
7. Actuators & motors: steppers, DC motors, solenoids, valves, compressors, peristaltic pumps
8. Fluidics / pneumatics ("plumbing"): tubing, reservoirs, valves, filters, seals
9. Thermal: heaters, thermostats, fans, Peltier, refrigeration
10. Optics / radiation: lamps, LEDs, lenses, filters, X-ray tube
11. Mechanical structure: chassis, hinges, wheels, bearings, drives
12. Communication / data I/O: USB, RS-232, network, storage

---

## 3. Data model

### 3.1 Concepts

- **DeviceModel** (e.g. "Sysmex XP-300") belongs to a **DeviceCategory** (e.g. "Hematology analyzer", aligned with iFixit / GMDN / UMDNS).
- **Generic template** (per category): nodes are *generic subsystems/components* with a Functional Basis function. A device model **instantiates** the template and binds each node to **specific parts** (manufacturer part no., e.g. "NEMA 17 stepper 42BYGH", "M3×8 ISO 7380").
- **Node** = a component or subsystem plus a function verb.
- **Flow (edge)** = from-node → to-node, typed by the flow vocabulary, carrying the **expected value** and a **test point**.
- **Symptom** = an observable at a sink node (or test point) plus a failure direction (absent / low / high / erratic).
- **FailureMode** (optional, FMEA): attached to a node, e.g. "fuse open", "tube kinked".

### 3.2 Tables (Postgres-friendly; fits `infrastructure/migrations/NNN_*.sql`)

```sql
-- controlled vocabularies (seeded, read-only)
flow_type(code PK, parent_code, layer)      -- layer: energy|signal|material
function_verb(code PK, parent_code)         -- Functional Basis tiers
subsystem_type(code PK, label)              -- the 12 standard subsystems above

-- graph, either generic (category template) or specific (device model)
flow_graph(id, device_category_id NULL, device_model_id NULL,
           derived_from_graph_id NULL, version, status)  -- draft|reviewed
flow_node(id, graph_id, key, label, subsystem_type, function_verb,
          is_boundary BOOL,        -- external source/sink: mains, patient, user, sample
          is_self_test BOOL,       -- has built-in test/injection (ECG cal pulse, POST)
          part_id NULL,            -- link to specific BOM part
          parent_node_id NULL,     -- hierarchy: subsystem > component
          x NULL, y NULL)          -- optional manual layout
flow_edge(id, graph_id, from_node_id, to_node_id, flow_type,
          label,                   -- "12 V DC", "SPI", "blood sample", "rotation"
          expected_value,          -- "12.0 V ±5 %", "250 mA", "1.5 bar", "37 °C"
          unit, tolerance,
          test_point,              -- "TP3 on PSU board / J4 pin 2"
          how_to_measure,          -- "DMM DC V, black to TP1 GND"
          tool,                    -- multimeter|oscilloscope|pressure gauge|thermometer|eye|ear
          safety_note,             -- "mains / HV — isolate first"
          is_essential BOOL)       -- AND vs. redundant (OR) supply
-- parts / BOM
part(id, generic_type, manufacturer, mpn, spec_json)   -- spec: {"voltage":"12V","frame":"NEMA17"}
bom_item(id, device_model_id, part_id, qty, node_id NULL, notes)
-- diagnostics
symptom(id, graph_id, label, observed_at_node_id, flow_type NULL, mode) -- absent|low|high|erratic|noisy
failure_mode(id, node_id, label, likelihood_class 1..5, fmea_ref)        -- NASA-style probability classes
check_result(id, fault_report_id, edge_id, measured_value, ok BOOL, at)  -- logs what the tech measured
```

### 3.3 From symptom to the path to check (algorithm)

1. A symptom names an **observed node** and **layer** (e.g. "Screen dark", node `display`, all layers).
2. **Backward traversal.** Collect every upstream path from that node to the boundary sources, following only edges whose flow type can cause it. "No display" follows energy and signal edges. "No aspiration" follows material + mechanical energy + control signal edges.
3. This upstream set *is* the suspect set (the D-matrix row = reachability). Rank it:
   - Boundary and user nodes first (EWH: user error, then mains and cord).
   - Then by `likelihood_class`, cheap-to-check first (visual before DMM before opening the case).
   - Then **half-split** on the longest serial chain: propose the test point nearest the middle.
4. Each `check_result` with `ok=true` **clears** everything upstream of that edge on that path. With `ok=false` the fault is upstream of that edge and downstream of the last good one. This is exactly the set-partitioning inference of a dependency model.
5. Self-test nodes act as free mid-path tests.
6. Output: an ordered checklist ("1. Is mains present at the socket (230 V AC)? 2. Fuse F1 continuity. 3. TP3 = 12 V DC? …") and, optionally, a generated fault tree / troubleshooting flowchart.

### 3.4 Recommended controlled vocabulary (reconciled Functional Basis, Hirtz et al. 2002, simplified)

**Flows (primary → secondary [→ tertiary])**

- **Material**: Human (hand, body/patient) · Gas · Liquid · Solid [Object, Particulate, Composite] · Plasma · Mixture [gas-gas, liquid-liquid, solid-solid, solid-liquid, liquid-gas, solid-gas, colloidal]
- **Signal**: Status [Auditory, Olfactory, Tactile, Taste, Visual] · Control [Analog, Discrete]
- **Energy**: Human · Acoustic · Biological · Chemical · Electrical · Electromagnetic [Optical, Solar] · Hydraulic · Magnetic · Mechanical [Rotational, Translational] · Pneumatic · Radioactive/Nuclear · Thermal
- Power-conjugate pairs for expected values (bond-graph style, NIST TN 1447 Table 4): Electrical = voltage/current; Mechanical-translational = force/velocity; rotational = torque/angular velocity; Hydraulic/Pneumatic = pressure/volumetric flow; Thermal = temperature/heat flow; Acoustic = pressure/particle velocity; Chemical = affinity/reaction rate; Magnetic = MMF/flux rate; Electromagnetic/optical = intensity/velocity.

**Functions (primary → secondary [→ tertiary])**

- **Branch**: Separate [Divide, Extract, Remove] · Distribute
- **Channel**: Import · Export · Transfer [Transport, Transmit] · Guide [Translate, Rotate, Allow DOF]
- **Connect**: Couple [Join, Link] · Mix
- **Control Magnitude**: Actuate · Regulate [Increase, Decrease] · Change [Increment, Decrement, Shape, Condition] · Stop [Prevent, Inhibit]
- **Convert**: Convert (X energy → Y energy)
- **Provision**: Store [Contain, Collect] · Supply
- **Signal**: Sense [Detect, Measure] · Indicate [Track, Display] · Process
- **Support**: Stabilize · Secure · Position

**Pragmatic app-level flow types** (map each to a Functional Basis code, keep the list short for technicians):

| App code | Layer | FB mapping | Example label/value |
|---|---|---|---|
| `power_ac` | energy | Electrical | 230 V AC 50 Hz |
| `power_dc` | energy | Electrical | 12 V / 5 V / 3.3 V DC |
| `power_hv` | energy | Electrical | 2 kV (X-ray, defib) — safety |
| `battery` | energy | Chemical→Electrical | 12 V SLA |
| `mechanical_rot` | energy | Mechanical-rotational | 3000 rpm |
| `mechanical_lin` | energy | Mechanical-translational | stroke 10 mm |
| `thermal` | energy | Thermal | 37 °C, 121 °C |
| `light` | energy | Electromagnetic-optical | 450 nm LED |
| `radiation` | energy | Radioactive / EM (X-ray) | 80 kV |
| `pneumatic` | energy | Pneumatic | 1.5 bar |
| `hydraulic` | energy | Hydraulic | |
| `acoustic` | energy | Acoustic | ultrasound 3.5 MHz |
| `sig_analog` | signal | Control-analog | 0–5 V sensor |
| `sig_digital` | signal | Control-discrete | I²C/SPI/UART/PWM |
| `sig_user_in` | signal | Status-tactile → Control | button, knob, touch |
| `sig_display` | signal | Status-visual | screen, LED |
| `sig_audio` | signal | Status-auditory | alarm buzzer |
| `data_ext` | signal | Control-discrete | USB / RS-232 / LIS |
| `mat_liquid` | material | Liquid | saline, water |
| `mat_gas` | material | Gas | O₂, air, anaesthetic |
| `mat_sample` | material | Liquid/Mixture (biological) | blood, urine |
| `mat_reagent` | material | Liquid | diluent, lyse |
| `mat_waste` | material | Liquid/Mixture | waste line |
| `mat_patient` | material | Human | patient / limb in cuff |

---

## 4. Rendering in a FastHTML (no JS build) app

| Option | How | Pros | Cons |
|---|---|---|---|
| **Mermaid flowchart** (CDN `<script type="module">`) | Server emits Mermaid text in a `<pre class="mermaid">` | Zero build, text is diff-able and storable, `classDef` + `linkStyle` per edge index, subgraphs = subsystems, `click` callbacks, optional **ELK layout** (`@mermaid-js/layout-elk`) for cleaner orthogonal routing | Limited interactivity; edge styling by index (generate it server-side); large graphs get messy |
| **Cytoscape.js** (CDN) | Server emits JSON elements | Real interactivity: highlight upstream path on click, compound nodes (subsystem boxes), filter layers, `dagre`/`elk` layouts, per-edge `line-style: dashed`, `width`, `line-color` | More inline JS; manual layout persistence |
| **Graphviz server-side** (`graphviz` Python → SVG) | Render SVG on the backend | No client JS, excellent layered layout (`dot`, `rankdir=LR`), clusters, prints well/PDF | Needs `graphviz` binary in the Docker image; interactivity only via SVG links |
| **D3 Sankey** | CDN | Shows energy quantities (W) splitting to loads | Only for quantitative energy budgets; not a diagnostic map |
| **ELK.js** | Layout engine only | Best orthogonal port-based layout | Used *through* Mermaid or Cytoscape |

**Recommendation.**

- **Mermaid (with ELK layout) for v1.** It matches the "Python strings, no build" architecture. Graphs are generated from `flow_node`/`flow_edge` rows, and the Mermaid text can be cached. Clicking a node can link to the part / BOM page.
- **Move to Cytoscape.js** when interactive "highlight the path upstream of this symptom" and layer toggles are needed. Same data, different serializer.
- **Graphviz server-side** is the fallback for PDF / printable service sheets, which suit offline use in Cameroon.

**Visual conventions** (colourblind-safe; distinguish by line *style* as well as colour):

| Layer | Line | Colour | Arrow |
|---|---|---|---|
| Energy – electrical | thick solid (3 px) | red `#C62828`; HV/mains: add ⚡ label | filled |
| Energy – mechanical / thermal / light / pneumatic | thick solid | orange `#EF6C00` (thermal), amber (light), brown (mechanical), grey (pneumatic) | filled |
| Signal (control/data) | thin dashed (1.5 px, `5 5`) | blue `#1565C0` | open |
| User I/O signals | thin dotted | purple `#6A1B9A` | open |
| Material (liquid/gas/sample) | medium double-weight solid (2.5 px) | green `#2E7D32`; waste: dark-grey dashed | filled |
| Node shapes | rect = component, rounded = subsystem group, stadium = boundary (mains, patient, user, sample), hexagon = test point / self-test | | |
| Diagnostic state | node fill: green = checked OK, red = failed check, yellow = current suspect, grey = cleared | | |

Mermaid example (server-generated):

```
flowchart LR
  MAINS([Mains 230 V AC]):::boundary -->|230 V AC| PSU[PSU / SMPS]
  PSU -->|12 V DC| MB[Main board MCU]
  PSU -->|24 V DC| MOT[Stepper NEMA 17]
  MB -.->|STEP/DIR| MOT
  MB -.->|LVDS| LCD[LCD + backlight]
  KEY([User keypad]):::boundary -.->|keys| MB
  SAMPLE([Blood sample]):::boundary ==>|aspirate| PUMP[Peristaltic pump]
  MOT -->|rotation| PUMP
  classDef boundary fill:#eee,stroke:#555
  linkStyle 0,1,2 stroke:#C62828,stroke-width:3px
  linkStyle 3,4,5 stroke:#1565C0,stroke-dasharray:5 5
  linkStyle 6 stroke:#2E7D32,stroke-width:3px
```

Sources: Mermaid ELK layout (draw.io blog) https://www.drawio.com/blog/mermaid-elk-layout · cdnjs mermaid-layout-elk https://cdnjs.com/libraries/mermaid-layout-elk · Cytoscape.js dagre https://github.com/cytoscape/cytoscape.js-dagre · Cytoscape styling (Dash docs) https://dash.plotly.com/cytoscape/styling

---

## 5. Suggested next steps

1. Seed the vocabularies (`flow_type`, `function_verb`, `subsystem_type`) from §3.4.
2. Author 3–5 **generic templates** for high-volume categories: patient monitor, infusion/syringe pump, oxygen concentrator, autoclave, hematology analyzer. Use the EWH handbook flowcharts and WHO lab-manual troubleshooting tables to seed symptoms.
3. Let technicians **instantiate a template on a device model** and bind specific parts (BOM). That gives the cross-device spare-part matching (same `generic_type` + compatible `spec_json`).
4. Attach `check_result`s to the existing fault-report workflow (the "diagnosed" step) so every repair enriches the expected values and likelihood classes. Over time this builds a learned D-matrix.
