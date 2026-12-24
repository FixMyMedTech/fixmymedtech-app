# Device parts and flow diagrams

Break every device down into its parts and show how energy, signals and material
flow between them, to diagnose faults and to find parts another device can donate.

This is a **separate service**, `parts-service/` (see its README for running, API and
image models). The platform only calls it: `frontend/features/parts/`, with
`PARTS_SERVICE_URL` and `PARTS_SERVICE_KEY`.

## Why the list is built in layers

| Level | What it is | How it gets there |
| --- | --- | --- |
| Part class | Generic part: stepper motor, SMPS, pump head… (163), grouped in 15 families by function | Reference data |
| Device type | Generic BOM + flow diagram per kind of device (37) | Synthesis of WHO specifications and general knowledge, partly checked against manuals |
| Model | What is confirmed in this brand and model | Engineers' teardowns, manuals, image models (suggestions only) |

Nobody has parts lists for most models, so the generic list is a checklist to confirm or
reject, not a fact. Reference data: `parts-service/data/generic_bom.json`.

## How relevant is the generic list?

Checked against 8 service manuals covering 7 device types (`validation.md`): the lists
found **46%** of the parts the manuals name (71 of 154), and **58%** of what they listed
was in the manual (71 of 123). One rater, one model per type, figures from before the
gaps found were patched. The patient monitor and about 30 other types are unchecked.
In the service, every line says where it comes from, and "found in a of b opened models"
replaces the guess as teardowns come in.

## Vocabulary

The diagram is a **functional block diagram** (Pahl & Beitz function structure) with
three flow kinds from the NIST Functional Basis: **energy** (red), **signal** (blue,
dashed) and **material** (green). Diagnosis follows the flows upstream from the symptom
(signal tracing), checking sources first, then half-splitting the chain. See
`flow-diagrams-research.md`.

## Research

- `flow-diagrams-research.md`: terminology, EWH/Malkin troubleshooting, data model, rendering
- `generic-bom-by-device-type.md`: iFixit medical categories, generic BOMs, part library, safety
- `validation.md`: the generic lists against real service manuals
- `manual-gaps.md`: what the 8 manuals themselves leave out (component makers, full specs, board parts)
- `specific-bom-research.md`: building specific BOMs, standards (ORDS, EMDN/GMDN, schema.org), parts sharing, regulation

The generic BOMs still need checking against manuals, one type at a time.
