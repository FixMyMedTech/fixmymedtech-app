# Device parts and flow diagrams

Break every device down into its parts and show how energy, signals and material
flow between them, to diagnose faults and to find parts another device can donate.

## Three levels

| Level | What it is | Where |
| --- | --- | --- |
| Part class | Generic part: stepper motor, SMPS, peristaltic pump head… (150) | `part_classes` |
| Device type | Generic BOM + flow diagram per kind of device (37, mapped to iFixit's Medical Device tree) | `device_types`, `device_type_parts`, `device_type_flows` |
| Device | Specific BOM: real parts (maker, MPN, OEM PN, specs, condition, reusable) | `device_parts` |

Part classes and device types are reference data in `backend/data/generic_bom.json`,
synced on every backend start (`backend/utils/bom_library.py`). Improve a template by
editing the JSON; no migration needed.

## Vocabulary

The diagram is a **functional block diagram** (Pahl & Beitz function structure) with
three flow kinds from the NIST Functional Basis: **energy** (red), **signal** (blue,
dashed) and **material** (green). Diagnosis follows the flows upstream from the symptom
(signal tracing), checking sources first, then half-splitting the chain. See
`flow-diagrams-research.md`.

## Pages

- `/parts` library, `/parts/types/{slug}` template, `/parts/classes`, `/parts/find`
- `/device/{id}/parts`: choose the type, trace a symptom on the diagram, fill in the real parts

## Research

- `flow-diagrams-research.md`: terminology, EWH/Malkin troubleshooting, data model, rendering
- `generic-bom-by-device-type.md`: iFixit medical categories, generic BOMs, part library, safety
- `specific-bom-research.md`: building specific BOMs, standards (ORDS, EMDN/GMDN, schema.org), parts sharing, regulation

The generic BOMs are a synthesis to be checked against real service manuals, one type at a time.
