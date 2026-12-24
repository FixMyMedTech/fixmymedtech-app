# Specific BOM, part harvesting & parts exchange: research for FixMyMedTech

*Prepared 2026-12-23. These are research notes for the "specific bill of materials" feature. Claims that come from fetched sources carry a link. Claims marked **(unverified)** come from general domain knowledge and should be checked before they are published.*

---

## 0. Why it matters (evidence base)

- **Scale of broken equipment.** Perry & Malkin (2011) audited 112,040 devices in 16 countries and found **38.3% out of service** in developing countries. They found no documentation supporting the often-quoted ">50%" figure. They also report that at least 50% of service and operator manuals were missing, and cite Malkin & Keane's finding that about **66% of out-of-service equipment could be returned to service with locally available materials for under $50** ([Springer, MBEC 49:719](https://link.springer.com/doi/10.1007/s11517-011-0786-3)). The often-quoted "40–70% out of order" range is repeated in [Paustian et al., Frontiers in Health Services 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12443703/). Their Ugandan fieldwork documented more than 1,400 devices. Unrepairable devices were abandoned "mostly due to missing spare parts", and volunteers went through the hospital's own "equipment graveyard" for parts. That graveyard search is the manual version of what FixMyMedTech would systematise.
- **Spare parts are the biggest barrier in sub-Saharan Africa.** In the NEST360 hospitals (Kenya, Malawi, Nigeria, Tanzania), spare-parts availability was still only about 15% in 2023, even though tools rose to 62% and repair capacity to 94%. Parts shortage was the most-reported repair barrier: 69–100% of hospitals per country ([Wainaina et al., J Glob Health 2026;16:04270](https://jogh.org/2026/jogh-16-04270)).
- **Demand is invisible to suppliers.** PATH's Kenya study (2025) listed 188 spare parts for 12 priority devices. It found demand is "reactive and ad hoc" and that suppliers don't know which brands and models facilities own, so they can't stock locally. PATH recommends publishing device counts by brand and model, publishing supplier catalogues, and pooling procurement ([PATH report](https://media.path.org/documents/KE_RCE_spare_parts_report_final.pdf)). A platform that knows device model → BOM → installed base can produce that forecast as a by-product.
- **High-income settings have the same problem.** In US PIRG's 2026 survey of 107 biomeds, 79% had been denied service information and about 83% reported downtime waiting for repair materials ([PIRG Hospital Repair Restrictions II](https://pirg.org/edfund/resources/hospital-repair-restrictions-ii/)).
- **Usually only one or two parts fail.** In a typical repair, locating the fault is the main job, and local substitutes often work ([Srinivasan, Community Eye Health 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2767127/)). So a donor device is mostly made of good parts.

---

## 1. Building a specific BOM from a real device

### 1.1 Sources, best first

| Source | What you get | Notes |
|---|---|---|
| **OEM service manual** (exploded views + spare-parts list) | OEM part numbers (PN), assembly hierarchy, sometimes the MPN of motors, pumps and PSUs | The best source. Often found via [iFixit's medical device archive](https://www.ifixit.com/News/41440/introducing-the-worlds-largest-medical-repair-database-free-for-everyone), which has 13,000+ manuals from hundreds of manufacturers and includes the Frank's Hospital Workshop collection, described as "the unofficial biomed bible". Index the parts-list pages of each manual. |
| **Frank's Hospital Workshop** (Tanzania) | Service manuals, repair notes, and teaching material for typical LMIC devices | Use it as a catalogue of which models matter in East and Central Africa. |
| **OEM spare-part catalogues / parts portals** | OEM PN ↔ description, sometimes price | OEM PNs often wrap a commodity part (an OEM "power supply assy" may be a relabelled Mean Well or Delta unit) **(unverified in general; check case by case)**. |
| **iFixit guides and parts pages** | Teardown photos, step order, fastener types | Good for consumer-adjacent devices (monitors, pulse oximeters, laptops in imaging carts). |
| **FCC ID internal photos** ([fccid.io](https://fccid.io/document/9148325)) | High-resolution internal photos of anything with a radio, filed before launch | Useful for wireless patient monitors, telemetry, pulse oximeters, and infusion pumps with Wi-Fi. Search by the FCC ID on the label. |
| **Teardown photos + vision LLM** | Markings read from ICs, motor labels, PSU nameplates | Academic work exists on PCB marking detection and recognition ([arXiv 2307.13105](https://arxiv.org/pdf/2307.13105)) and on vision-language PCB benchmarks ([UniPCB, arXiv 2601.19222](https://arxiv.org/html/2601.19222)). In practice a frontier vision LLM reads nameplates and large IC markings well. Tiny SMD codes ("top marks") need a lookup table and human confirmation. |
| **Community knowledge** (EBME forums, biomed WhatsApp groups) | "Pump X's motor is a standard Y" cross-references | Capture this as *cross-reference* records with an author and a confidence level. |

### 1.2 Field teardown workflow (phone only)

1. **Identify the device**: photograph the rating plate (manufacturer, model, serial, UDI/GTIN barcode, FCC ID, mains rating). The platform already has the device. Attach the BOM to the **model** (`DeviceModel`), not the individual unit, and keep per-unit deviations (replaced parts) on the unit.
2. **Safety first**: decontaminate the device (§4), unplug it, discharge capacitors (defibrillator and X-ray HV parts especially), and remove batteries.
3. **Layer by layer**: before each disassembly step, take one wide photo plus close-ups of every label. Name each photo with a step number (L1, L2…). This becomes a crude exploded view and is reusable as a disassembly guide (an iFixit-style step list).
4. **Tag each module**: a module is an assembly you would swap as one unit: PSU, main board, display, pump, motor, valve block, sensor, keypad, battery pack, fan, cables. For each, capture:
   - a photo of the nameplate or markings → the vision LLM proposes `manufacturer + MPN + key specs`
   - the human confirms or corrects (one tap)
   - the generic class it maps to (from the generic BOM: "DC power supply", "stepper motor", "peristaltic pump head")
   - its condition: working / untested / faulty / damaged
5. **Fasteners and connectors**: record fasteners by type, not by count (e.g. "M3×8 ISO 7380 button head, ×12"). Record connectors by family (JST-XH 2.54, Molex Micro-Fit 3.0).
6. **Resolve MPNs**: the backend queries a parts database for the confirmed MPN and stores its specs, datasheet URL, lifecycle status (active/NRND/EOL) and alternates.
7. **Publish**: the per-unit harvest list becomes inventory items ("available from donor unit #123 at Hospital Z").

### 1.3 Tools and APIs

- **Octopart / Nexar API** (GraphQL): `supSearchMpn` / `supMultiMatch` for MPN lookup, keyword search, distributor offers, stock and pricing, and **"similar parts"** (functional alternates) ([Altium/Nexar docs](https://www.altium.com/documentation/altium-developer-center/octopart/api)). There is a free tier with limited matched parts per month; check current quotas at portal.nexar.com **(unverified)**. This is the best single source for electronics.
- **Digi-Key API v4 / Mouser Search API**: both are free with registration. Digi-Key has parametric search and substitutes **(unverified detail)**.
- **LCSC / JLCPCB**: large catalogue of Chinese parts with cheap stock. LCSC has BOM upload ([lcsc.com/bom](https://lcsc.com/bom)), and community CLIs fetch LCSC info and datasheets ([bom-helper](https://pypi.org/project/bom-helper/)). This matters for the Chinese-made devices common in Cameroon (Mindray, Edan, Contec, etc.).
- **Kitspace + 1-click BOM**: a simple open BOM table format (reference, qty, description, per-retailer part numbers) that fills retailer carts ([1clickBOM](https://www.Github.com/kitspace/1clickBOM)). Its columns are a good template for the CSV export.
- **KiCad BOM export**, **OpenBOM**, **Odoo MRP**: useful if a hospital already runs Odoo. Odoo's `mrp.bom` (multi-level BOM, product variants) is a reasonable reference for the data model. Integration isn't needed for the MVP.
- **Mechanical parts**: no Octopart equivalent exists. Describe them by standard plus dimensions (ISO 7380 M3×8, 608ZZ bearing, NEMA 17, Watson-Marlow 313D pump head, Ø4×6 mm silicone tube).

### 1.4 What to store per part (data model)

**Part / component master (`component`)**
- `generic_class` (FK to the generic BOM taxonomy, e.g. `power.supply.acdc`, `motion.stepper`, `fluidics.peristaltic_head`, `sensing.photodiode`)
- `manufacturer`, `mpn`: the canonical key when known
- `oem_part_numbers[]`: (oem, pn, device_models[]). One physical part can carry several OEM PNs.
- `specs` (JSONB, class-specific keys with SI units): for a PSU, `v_out=24, i_out=6.5, p=150, input=100-240VAC, form=enclosed, mounting=…`; for a stepper, `frame=NEMA17, length_mm=40, i_phase=1.7, step_deg=1.8, shaft_mm=5, holding_Ncm=40`
- `datasheet_url`, `lifecycle`, `rohs`, `image`
- `form_fit_function_notes`
- `safety_class`: `critical` (patient-applied part, mains insulation, gas path, alarm path) / `functional` / `cosmetic`
- `reuse_policy`: `never` / `with_test` / `ok` (see §4)
- `external_ids`: `{octopart_id, digikey_pn, lcsc_c, eclass, unspsc, wikidata_qid}`

**Cross-reference (`component_xref`)**: `(a, b, relation, evidence, author, confidence)`. Relations: `identical` (same MPN, other label) / `form_fit_function` / `drop_in_with_caveat` / `functional_substitute`.

**BOM line (`model_bom_line`)**: `device_model, parent_line (hierarchy), component, qty, refdes/location, is_field_replaceable, source (manual p.X / teardown photo / community)`.

**NEMA 17 shows why specs matter more than names.** NEMA 17 fixes only the 1.7 in (43.2 mm) faceplate. Length (20–60 mm), holding torque (13–65 N·cm), phase current (0.33–2.5 A), step angle (1.8°/0.9°) and connector all vary ([RepRap wiki](https://www.reprap.org/wiki/NEMA_17_Stepper_motor)). "NEMA 17" therefore guarantees *fit*, not *function*. Matching must check current, torque, length and step angle, plus driver compatibility.

---

## 2. Interoperability standards and data formats

| Standard | What it is | Adopt? |
|---|---|---|
| **IPC-2581** | XML for PCB design and manufacturing data, including the BOM ([IPC-2581C TOC](https://www.ipc.org/TOC/IPC-2581C-toc.pdf)) | No. It targets PCB fabrication, not field repair. |
| **IPC-1752A** | XML materials declaration (substances, RoHS) ([IPC](https://www.electronics.org/materials-declaration-data-exchange-standards-homepage)) | No. Store a `rohs` flag only. |
| **STEP AP242** | 3D CAD + PMI + assembly structure | No for the MVP. Allow linking a STEP/STL for 3D-printable parts later. |
| **ECLASS** | 4-level hierarchy (segment → main group → group → subgroup) with standard property lists at the leaf; ETIM is a member and the two are harmonising; **needs a paid licence** ([Wikipedia](https://en.wikipedia.org/wiki/ECl@ss)) | Store `eclass` as an optional external ID. Don't depend on it, because of the licence. Its *property lists* are a good model for the `specs` keys. |
| **ETIM** | Electrotechnical product classification, freely available, strong for electrical wholesale (PSUs, motors, cables) **(unverified licence detail)** | A good optional mapping for electrical parts sourced in Europe. |
| **UNSPSC** | 8-digit, 4-level procurement codes, free to use **(unverified licence detail)** | Store as an optional mapping. Hospital procurement systems and donors use it. |
| **GS1 GTIN** | Trade-item barcode | Store when present on packaging. Most internal parts have none. |
| **schema.org `Product`** | Has `mpn`, `gtin`, `manufacturer`, and **`isAccessoryOrSparePartFor`** ([schema.org](https://attic.schema.org/isAccessoryOrSparePartFor)) | **Yes, cheaply.** Emit JSON-LD on public part pages for discoverability, and model the harvested part → donor model link with `isAccessoryOrSparePartFor`. |
| **Wikidata** | Items for manufacturers and some component families. Properties include manufacturer (P176) and has part(s) (P527) **(unverified property IDs)** | Optional `wikidata_qid` for manufacturers and generic classes only. |
| **Open Know-How / OKH-LOSH** | Metadata for open hardware modules (licence, functional category, documentation, BOM links). OKH-LOSH is RDF/TTL, built on DIN SPEC 3105, and archived in 2024 with the successor at iop-alliance/OpenKnowHow ([GitHub](https://github.com/OPEN-NEXT/OKH-LOSH), [IoPA](https://www.internetofproduction.org/openknowhow)) | Use it for 3D-printable or open-source replacement parts (knobs, battery doors, open syringe-pump designs). Link to an OKH manifest. |
| **Open Repair Data Standard (ORDS) v0.3** | Repair-event records: `id, partner_product_category, product_category, brand, year_of_manufacture, product_age, problem, repair_status (Fixed/Repairable/End of life), repair_barrier_if_end_of_life (spare parts unavailable / too expensive / can't open / no info / no equipment / worn out), group_identifier, event_date, data_provider, country (ISO-3), record_date` ([standard.openrepair.org](https://standard.openrepair.org/standard.html)) | **Yes, as an export format.** Our fault reports map almost 1:1. ORDS has no medical categories (it uses consumer ones such as "Battery/charger/adapter" and "Misc"), so use `partner_product_category` = GMDN/EMDN term and propose a medical extension to the Open Repair Alliance. The `repair_barrier` codes are valuable and should be captured on our "cannot repair" outcome. |
| **GMDN** | Global device nomenclature, used in GUDID. Licensed, though free for some users **(unverified)** | Store a `gmdn_code` on `DeviceModel` when known (from GUDID). |
| **EMDN** | EU nomenclature (based on Italian CND), alphanumeric hierarchy (e.g. `Z1206`), **free** online browser ([EC](https://health.ec.europa.eu/medical-devices-topics-interest/european-medical-devices-nomenclature-emdn_en), [browser](https://webgate.ec.europa.eu/dyna2/emdn/A)) | **Yes.** Use it as the device-type taxonomy key alongside the iFixit categories. It is free and hierarchical. |
| **FDA GUDID / AccessGUDID** | Free API: `GET https://accessgudid.nlm.nih.gov/api/v2/devices/lookup.json?di=…` or `?udi=…` returns brand, `versionModelNumber`, `catalogNumber`, company, **GMDN term + definition**, sterilisation, MRI safety, and more ([API docs](https://accessgudid.nlm.nih.gov/resources/developers/device_lookup_api)) | **Yes.** Scan the UDI barcode → auto-fill model, manufacturer and GMDN. |

**Minimal recommendation.** Our own `generic_class` taxonomy (from the generic-BOM work) + `manufacturer` + `mpn` + `oem_pn[]` + `specs` JSONB is the core. Add optional slots for `unspsc`, `eclass`, `etim` and `wikidata` that can be filled later by a mapping table (class → code), not per part. At device level: `gmdn`, `emdn`, `gtin/udi_di`. Exports: ORDS CSV for repair events, schema.org JSON-LD for public part pages, and Kitspace-style BOM CSV.

---

## 3. Existing platforms and initiatives

- **iFixit Medical Device Repair** (2020–): the largest free manual repository (13k+ manuals) ([iFixit](https://www.ifixit.com/News/41440/introducing-the-worlds-largest-medical-repair-database-free-for-everyone)). It tracks documents and guides, not part inventories. FixMyMedTech should *link* to it and not duplicate it.
- **Frank's Hospital Workshop**: manuals plus practical repair tips aimed at LMIC hospitals.
- **Engineering World Health / Malkin lab (Duke)**: established that most broken equipment can be repaired locally and cheaply ([Perry & Malkin 2011](https://link.springer.com/doi/10.1007/s11517-011-0786-3)). EWH runs BMET training and has shipped refurbished equipment and parts **(unverified current programmes)**.
- **NEST360**: tracks BMET workshop readiness, including spare-parts availability as a scored domain ([JoGH 2026](https://jogh.org/2026/jogh-16-04270)). These are useful KPIs for our dashboards.
- **PATH Kenya spare-parts model**: an Excel tool that forecasts parts budgets from device counts and failure rates ([PATH](https://media.path.org/documents/KE_RCE_spare_parts_report_final.pdf)). FixMyMedTech can generate this automatically from the installed base and fault history.
- **African startups**: MedShare-like and on-demand biomed services (e.g. [Medfixers](https://vc4a.com/ventures/medfixers/), [Mavens MedShare](https://vc4a.com/ventures/mavens-medshare-ltd/)). They work on service and equipment sharing; no public part-level harvesting database was found.
- **Open Repair Alliance / Restart Project (Fixometer) / Repair Café (RepairMonitor) / Fixit Clinic**: these community repair networks pool data via ORDS (tens of thousands of repair attempts published at [openrepair/data](https://github.com/openrepair/data)). They track product category, brand, age, problem, outcome and barrier, **not parts**. This is the gap where FixMyMedTech can be first.
- **Free giveaways (Kleinanzeigen "zu verschenken", eBay, Freecycle)**: an informal donor-device supply in Germany. Practical idea: a "potential donor" listing form (photo of rating plate → model → predicted harvestable parts from the model BOM), so a contributor in Germany can decide whether picking up a free device is worth it and post the harvested parts.
- **Hospital practice in high-income settings is conservative.** Irish HSE guidance says pre-used parts "should generally not be used", that they are allowed only exceptionally after a documented risk assessment, and that a part must not be reused if its history is unknown. It also requires spare-part traceability for recalls ([HSE §5.1.6](https://www.hse.ie/eng/services/publications/corporate/medical-device-equipment-management-best-practice-guidance.pdf)). A UK biomed on EBME notes that managers often forbid reusing old parts, even whole boards ([EBME](https://www.ebme.co.uk/forums/ubbthreads.php/posts/77471)). In LMICs, cannibalising the graveyard is routine but undocumented ([Paustian 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12443703/)). **The platform's value is to make that practice documented and traceable**, which is exactly what the HSE rule demands ("known history").

---

## 4. Regulatory and safety considerations

### 4.1 Legal frame
- **FDA, "Remanufacturing of Medical Devices" final guidance (May 2024).** *Servicing* means repair or maintenance that returns a device to the OEM's safety and performance specifications and intended use. *Remanufacturing* means any act that **significantly changes** performance, safety specs or intended use, and it carries manufacturer obligations. The guidance gives six guiding principles: intended use; individual and cumulative effects; whether a new submission would be needed; **component dimensional and performance specifications**; a risk-based approach; and **documenting decisions**. It includes a flowchart and worked examples ([FDA](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/remanufacturing-medical-devices), [Morgan Lewis summary](https://www.morganlewis.com/pubs/2024/05/fda-clarifies-distinction-between-device-remanufacturing-and-servicing-in-final-guidance)). Fitting a part with identical specs is servicing. A "close enough" substitute that changes performance can become remanufacturing.
- **EU MDR Art. 23 (parts and components).** Anyone who *places on the market* an item meant to replace a defective or worn part must ensure it doesn't adversely affect safety or performance, and must keep evidence for authorities. If the item significantly changes performance, safety or intended purpose, it becomes a device in its own right ([MDR Art. 23 text](https://advisera.com/13485academy/mdr/parts-and-components/)). A hospital-to-hospital *trading* feature brushes against this. Recommendation: present the platform as a **documentation and matching tool between professional maintainers**, not a seller, and require part-level evidence (test record, donor history) for every listing. Get legal review before monetised trades.
- **Cameroon / LMIC regulation**: generally less prescriptive. Following WHO maintenance guidance and keeping records is the defensible baseline. WHO's *Decommissioning medical devices* (2019) covers why, when and how to decommission ([WHO](https://www.who.int/publications/i/item/9789241517041)), and WHO's *Decontamination and reprocessing of medical devices* covers cleaning ([WHO](https://www.who.int/publications/i/item/9789241549851)).
- **Electrical safety after repair: IEC 62353** ("Recurrent test and test after repair of medical electrical equipment", [IEC](https://webstore.iec.ch/publication/6913)). After any repair that touches mains, power supply or applied parts, perform a visual inspection, protective-earth resistance, equipment and applied-part leakage, insulation where applicable, and a functional test. IEC 60601-1 is the *design* standard; harvested parts should not change the device's 60601 compliance basis. In practice that means **mains PSUs must be medical-grade (2×MOPP) where the original was**. An industrial Mean Well LRS-150-24 is *not* a drop-in for a medical PSU even at the same 24 V / 6.5 A, unless it sits behind the device's own isolation. This is the most important "same specs ≠ same part" trap.

### 4.2 "Same MPN" vs "OEM-certified"
- **Same MPN** (e.g. the identical Hamamatsu photodiode or STM32F103 used by the OEM): electrically identical. OEM boards may still need firmware, calibration constants or OEM selection or binning.
- **OEM PN**: may imply incoming inspection, firmware, calibration or test that the bare MPN lacks.
- **Form-fit-function substitute**: needs an engineer's documented justification. This is the FDA's "component specifications" principle.

### 4.3 Rules the platform could display (traffic-light per part class)

🔴 **Never harvest or reuse**
- Single-use and patient-contact disposables: tubing sets, filters, sensors labelled single-use, electrodes, bacterial/viral filters, O2 sensor cells past expiry.
- Batteries past their date, swollen, deep-discharged Li-ion, or of unknown history.
- Parts from devices with an **open recall or field safety notice** on that part.
- Fluid- or gas-path parts from a donor with unknown or failed decontamination (blood analyser fluidics, ventilator expiratory path).
- Pressure vessels and regulators past service life; X-ray tubes and HV cables without HV test.

🟠 **Reuse only with test + record** (part history known, IEC 62353 / functional test after fitting)
- Mains PSUs (check medical grade and isolation class), main boards (firmware and serial pairing), pumps and valves (leak test), motors (current and torque check), displays, touch panels, alarm buzzers and speakers (the alarm path is safety-critical), sensors needing calibration (pressure transducers, flow sensors, photometers).

🟢 **Generally fine**
- Fasteners, knobs, housings, feet, castors, fans (verify rating), standard cables and connectors, LEDs, keypads (after cleaning).

**Mandatory metadata on every harvested part**: donor device (model + serial), donor history (why decommissioned, last PM date), decontamination done (who, when, method), condition (tested OK / untested / faulty), test evidence (photo or file), harvested by, date. This meets the HSE "known history" and traceability requirement and the FDA "document decisions" principle.

**Donor intake checklist (show before teardown)**: decontaminate per WHO; check recall status; remove and dispose of batteries; discharge HV; wear PPE for analyser fluidics.

---

## 5. Matching logic proposal

### 5.1 Need / offer objects
- **Need**: `device_model`, optional `bom_line` (picked from the model's BOM diagram, e.g. tapping the PSU block), or a free spec ("24 V 6.5 A PSU"), plus urgency, location and the linked fault report.
- **Offer / stock item**: `component` (or an unresolved photo + class), qty, condition, location/org, `donor_unit`, reuse-policy status, visibility (org / network / public).

### 5.2 Tiered match score (highest first)
1. **Exact MPN** (manufacturer + normalised MPN: strip packaging, tape-and-reel suffixes and case).
2. **Same OEM PN**, or an OEM PN mapped to that MPN.
3. **Curated cross-reference** `identical` / `form_fit_function` (confidence-weighted, community-validated).
4. **Same model's BOM line**: a donor of the same device model has this part → "harvestable from unit #… at Hospital Y". This is the killer feature: it needs no MPN at all, only a model-level BOM.
5. **Generic class + spec compatibility**: per-class rule functions, e.g.
   - PSU: `v_out` equal (±2%), `i_out ≥ need`, input range covers local mains (Cameroon 220–230 V/50 Hz), isolation class ≥ original (medical-grade required if original was), form factor/mounting fits.
   - Stepper: same frame, `i_phase` within driver capability, holding torque ≥ need, length ≤ space, same step angle, shaft Ø and flat.
   - Peristaltic head: same tube ID/wall, same roller count, rpm range.
   - Fan: size, voltage, airflow ≥, connector.
   Output: `compatible` / `compatible with caveats (list)` / `incompatible`.
6. **Purchasable alternative**: fall back to Nexar/Octopart "similar parts" and distributor stock (LCSC/Digi-Key) with price and lead time, so the engineer can compare "free from 40 km away" with "buy, 3 weeks".

Rank by `match tier → safety class compatibility → condition (tested > untested) → distance/transport cost → donor history completeness`. Always show *why* something matched and which caveats need checking. Matching never auto-approves fitting. The engineer confirms, and the fault workflow's "diagnosed → approved" step records the part used (traceability).

### 5.3 Incentives (community points)
- Points for: a confirmed MPN identification (verified by a second user), a new model BOM line with photo, a cross-reference that later leads to a successful repair, a harvested part logged with full history, a part given that closes a fault report (biggest reward, tied to the `resolved` state), and ORDS-compatible repair outcomes.
- Penalties or decay for listings that turn out wrong or unavailable. Reputation is per user and per org.
- Hospital-level "parts given / received" balance (a time-bank style ledger, not money) to keep exchange fair without triggering MDR "placing on the market" concerns.
- Leaderboards by country, and badges for "first teardown of model X".
- Data dividend: aggregated parts-demand forecasts (the PATH recommendation) published for local suppliers.

### 5.4 MVP sequencing
1. `component`, `model_bom_line` and `stock_item` tables. Rating-plate photo → model. Module nameplate photo → vision LLM → MPN suggestion → human confirm.
2. Same-model donor matching (tier 4) + exact MPN (tier 1).
3. PSU / fan / stepper spec matchers (tier 5) for the most common power and motion parts.
4. Nexar/LCSC enrichment, ORDS export, schema.org JSON-LD, GUDID UDI scan.
