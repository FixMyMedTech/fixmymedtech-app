# What 8 service manuals are missing for building a BOM and repairing (2026-12-24)

## Summary

Y = yes, P = partial, N = no, ? = unclear (could not be seen).

| Manual (device) | 1 Parts list | 2 Maker's order nos. | 3 Original component maker / MPN | 4 Specs to find equivalent | 5 Exploded / assembly drawings | 6 Schematic / wiring | 7 Board-level list | 8 Disassembly | 9 Troubleshooting | 10 Test / calibration values |
|---|---|---|---|---|---|---|---|---|---|---|
| Invacare Perfecto2 (O2 concentrator) | P | P | P | P | Y | N | N | Y | Y | Y |
| Graseby 3100 (syringe pump) | Y | Y | P | P | Y | Y | P | Y | Y | Y |
| MEDCAPTAIN SYS-6010 (infusion pump) | Y | Y | N | P | P | P | N | Y | Y | P |
| Gomco OptiVac G180 (suction) | Y | Y | N | P | ? | P | N | P | Y | P |
| Weinmann Accuvac Rescue (suction) | Y | Y | N | P | P | P | N | Y | Y | Y |
| Market Forge STM-E/EL (autoclave) | Y | Y | P | P | Y | Y | N | P | Y | Y |
| Thermo Megafuge 8 / ST8 (centrifuge) | Y | Y | P | P | ? | Y | P | Y | Y | Y |
| Nellcor N-550 (pulse oximeter) | Y | N | P | P | Y | Y | ? | Y | Y | Y |

## Counts per criterion (out of 8)

| Criterion | Yes | Partial | No | Unclear |
|---|---|---|---|---|
| 1 Parts list | 7 | 1 | 0 | 0 |
| 2 Maker's order numbers | 6 | 1 | 1 | 0 |
| 3 Original component maker / MPN | 0 | 5 | 3 | 0 |
| 4 Specs to find an equivalent | 0 | 8 | 0 | 0 |
| 5 Exploded / assembly drawings | 4 | 2 | 0 | 2 |
| 6 Schematic / wiring diagram | 4 | 3 | 1 | 0 |
| 7 Board-level component list | 0 | 2 | 5 | 1 |
| 8 Disassembly procedure | 6 | 2 | 0 | 0 |
| 9 Troubleshooting table | 8 | 0 | 0 | 0 |
| 10 Test / calibration values | 6 | 2 | 0 | 0 |

## Evidence per manual

### Invacare Perfecto2 (text read to the end; drawings not seen)
1. P: no parts list; front matter points to "Perfecto2 parts catalog, form 08_076"; compressor view has a numbered legend (p.41).
2. P: rebuild kit p/n 1153686 (p.34), gauge connector p/n 1131392 (p.85).
3. P: only "Thomas 2660" compressor (p.34); nothing for fan, capacitor, transformer.
4. P: valve coils 175 Ω / 80 Ω (pp.17-18), device 230 V 280 W (p.8); no capacitor, fan or transformer ratings.
5. Y: Figure 7.7 compressor (p.41), Figure 20.2 pilot valve (p.70), other assembly figures.
6. N: no schematic or wiring section in the contents or text; wiring is described in words (pp.53-62).
7. N: PC board appears only as a whole replaceable item.
8. Y: Sections 5-20, with tools (p.34, p.53) and torque (p.31).
9. Y: Section 4 (pp.16-22).
10. Y: pressures, alarm thresholds, leak rate, sieve bed check (pp.8-18, 71-86).

### Graseby 3100 (text stops at the 120k cap, inside Chapter 7)
1. Y: Chapter 7 Illustrated Parts List, general assembly items 1-34. Sub-assembly lists (Figs 7.2-7.6) not seen.
2. Y: e.g. motor and gearbox 0131-0015, main board 0131-0009, transformer 0127-0030.
3. P: batteries called "Cyclon" (p.1-3) and IC type numbers in schematics; no maker or MPN for motor, gearbox or display.
4. P: supply voltage, fuse ratings, 210:1 gearbox, 15° step motor (pp.1-3, 3-1); no motor voltage or current.
5. Y: Figures 7.1-7.6 listed (drawings themselves not viewable).
6. Y: Figures 4.1-4.11 (pp.4-7 to 4-18).
7. P: reference designators in schematics; whether Figs 7.5/7.6 carry board component lists is unclear.
8. Y: Chapters 2 and 5, screw counts and torques (pp.2-2, 5-4 to 5-10).
9. Y: fault code tables 5.1, 5.2; no symptom table seen.
10. Y: occlusion force, RV1 voltage table (p.4-5), Chapter 6 functional tests.

### MEDCAPTAIN SYS-6010 (text appears complete; images not seen)
1. Y: Section 8 (p.45), 13 entries.
2. Y: e.g. 60Z0020261; some numbers repeat on different parts (9114002321 is both a board and the pressure sensor).
3. N: no component maker or MPN named.
4. P: motor 42 mm, 48 steps, 18 V (p.18), battery 11.1 V 1500 mAh (p.11); sensors lack electrical specs.
5. P: disassembly figures 6.3-1 to 6.3-7 with numbered callouts; none labelled exploded view.
6. P: block diagram (p.8) and connector pin tables (pp.8-19); no schematic.
7. N: board and connector level only.
8. Y: Section 6 (pp.35-43), tools and screw counts; 6.4 Installation is empty.
9. Y: Section 5 (pp.31-34).
10. P: supply test points TP5/6/7/9 with ranges, flow check (p.22); no pressure or bubble sensor calibration.

### Gomco OptiVac G180 (text appears complete; images not seen)
1. Y: Section 7.0 (p.12), about 28 entries.
2. Y: e.g. L200019 pump, L200018 power supply.
3. N: only Allied is named.
4. P: pump 1/32 HP DC diaphragm (p.3), battery 12 V 3.4/5 Ah, fuses 4 A and 10 A (p.7); no power supply output or solenoid voltage.
5. ?: the text refers to no figure; images could not be seen.
6. P: "Electrical Schematic #1" (p.11) and pneumatic schematics (p.10); only connector labels readable.
7. N: control boards listed as whole parts.
8. P: Sections 4.5-4.13; only a flat screwdriver named, screw counts for battery and pump only.
9. Y: Section 6.0 (p.11).
10. P: vacuum range, flow, filter threshold (pp.3, 5); no calibration procedure or electrical test values.

### Weinmann Accuvac Rescue (text appears complete; images not seen)
1. Y: Section 10.1 (pp.27-28).
2. Y: e.g. vacuum pump WM 10694, PCB WM 10680.
3. N: no outside maker named.
4. P: motor 12 V 50 W 3.5 A, NiCd 2.8 Ah, fuse ratings (pp.30-31); no pump flow data for the part or size.
5. P: callout numbers in the overview and repair sections; drawings not readable.
6. P: Section 9.14 (p.26), connector and wire layout only.
7. N: board is one part; only F1, F2, X1-X5 identified.
8. Y: Sections 9.2-9.13, screwdriver sizes and screw counts; no torques.
9. Y: Section 8 (pp.12-14).
10. Y: vacuum build-up, leak and tolerance values (pp.10-11).

### Market Forge STM-E/EL (text complete; diagrams are images, not seen)
1. Y: Section 6 Illustrated Parts (pp.20-28).
2. Y: e.g. steam trap 10-4958, timer 10-6290.
3. P: "Barksdale" pressure switch named; no component MPNs seen.
4. P: heaters 9/12 kW (p.3), contactor 75 A and coil voltage; thin for timer, gauges, pressure switch.
5. Y: Section 6 illustrated parts, door figures (p.14).
6. Y: wiring diagrams pp.5-8 (titles only readable).
7. N: no circuit boards; control components listed as parts (p.25).
8. P: Section 5 short procedures (pp.14-19), tools not specified.
9. Y: Section 7 (p.29).
10. Y: pressure switch cut-in/out points, current checks (pp.17-18).

### Thermo Megafuge 8 / ST8 / SL8 (text complete up to the bulletins title page; bulletins not included)
1. Y: Chapter 7 (pp.7-2 to 7-6), organised by view.
2. Y: e.g. motor 20059030, latch 70903020. Some label-to-number pairings are scrambled in the extracted text.
3. P: IC type numbers on schematics (LPC1764, PS21964, L6228D, A8499); none for motor, latch, gas spring.
4. P: motor winding 5.6 Ω, brake resistor 120 Ω, latch 46 Ω (Chapter 2); no resistor wattage, motor rating or gas spring force.
5. ?: no captions or callouts in the text; view-organised parts pages may be pictures.
6. Y: Chapter 4 schematics (pp.4-2 to 4-9) with values and designators.
7. P: designators and values on schematics; no separate list.
8. Y: Chapter 5, screw counts and tools; no torques.
9. Y: Chapter 2 error codes (pp.2-4 to 2-12).
10. Y: test points (pp.2-13, 2-14), calibration (pp.6-3, 6-4).

### Nellcor N-550 (pp.103-133 beyond the 120k cap: not seen)
1. Y: Table 12 (pp.73-75).
2. N: Table 12 has item numbers only; readers are sent to an online parts page and Technical Services (p.73).
3. P: model codes only (fan DF0504SM, supply MD15-20, PIC17C56, fuse T2AL); no component maker.
4. P: battery 12 V 1.2 Ah, fuse 2 A 250 V 5x20 (p.82); nothing for fan or speaker.
5. Y: Figure 40 exploded view (p.76, image not seen).
6. Y: Figures 47-55 listed in the contents (pp.111-127); not read.
7. ?: parts locators (pp.129-133) not seen.
8. Y: disassembly guide (pp.55-71), tools and screws.
9. Y: Tables 5-11 (pp.44-53).
10. Y: charger 19.8-20.2 VDC (p.45), test values (pp.21-25); no routine calibration required.

## What this means for our parts database

- **The manual gives the device maker's part number, rarely the real component.** 6 of 8 give order numbers in full, but none identifies component makers and MPNs for its main parts (0 yes, 5 partial, 3 no). Equivalents (maker, MPN, compatible replacement) have to come from another source: labels and photos of opened devices, component datasheets, engineers' confirmed repairs.
- **Specs are never complete (8 of 8 partial).** Store spec fields per part class (e.g. motor: voltage, current, steps, frame size; fan: voltage, size, airflow), allow blanks, and record where each value came from (manual page, label photo, multimeter).
- **Repairs below board level are poorly served.** No manual clearly provides a board-level component list. Schematics with values (Graseby, Thermo, possibly Nellcor) are the exception. Treat a board as one part by default and allow child components.
- **Procedures and faults are the strongest content** (troubleshooting 8 of 8, disassembly 6 full and 2 partial). Fault-to-part links can often be seeded from manuals.
- **Keep both identifiers separate:** `maker_part_number` (OEM order number, may be absent, may be duplicated as in SYS-6010) and `manufacturer` + `mpn` (the underlying component), each with provenance and a confirmed/unconfirmed status.
- **A "missing" flag per field** is more useful than an empty cell: it tells engineers what to photograph or measure.

## Limits

- One model per device type (two suction units), so this is a spot check, not a statistic.
- Manuals were read through WebFetch (a small model's text extraction). Pictures were not seen, so drawing content is unverified. Page numbers may be off by one. Direct PDF download was blocked by this session's network settings.
- Graseby and Nellcor are longer than the 120k-character cap.
- Ratings for criteria 3-4 are one reader's judgement.
