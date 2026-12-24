# Validation of generic BOM templates against service manuals (2026-12-24)

## Answer to "how do we know it's relevant?"
Today we mostly don't. Against 8 manuals (7 device types), pooled recall is 71/154 = 46% and precision 71/123 = 58%. This is a first spot check (one model per type, two for suction), not a validation.

| device type | manual | recall | precision | precision, ignoring unfound optional parts |
|---|---|---|---|---|
| oxygen_concentrator | Invacare Perfecto2 | 16/26 = 62% | 16/20 = 80% | 84% |
| infusion_pump | MEDCAPTAIN SYS-6010 | 13/22 = 59% | 13/15 = 87% | 87% |
| syringe_pump | Graseby 3100 | 8/18 = 44% | 8/16 = 50% | 53% |
| suction_pump | Gomco OptiVac G180 | 7/16 = 44% | 7/12 = 58% | 88% |
| suction_pump | Weinmann Accuvac Rescue | 3/9 = 33% | 3/12 = 25% | 38% |
| autoclave | Market Forge STM-E/EL | 11/25 = 44% | 11/24 = 46% | 61% |
| centrifuge | Megafuge 8 / ST8 | 8/21 = 38% | 8/16 = 50% | 67% |
| pulse_oximeter | Nellcor N-550 (benchtop) | 5/17 = 29% | 5/8 = 62% | 71% |

## Method and limits
- Manual set M = distinct part classes named in the parts list OR component descriptions I could read. Template set T = the template's part_class set. recall = |M∩T|/|M|, precision = |M∩T|/|T|.
- Concepts with no class in part_classes are written NEW:x and count against recall.
- Excluded from both sides: screws, nuts, washers, clips, labels, documentation, packaging, casing/covers/brackets/feet (`enclosure`, `chassis_frame`, `fasteners`), and consumable or optional accessories that are not part of the device.
- A function integrated on a board counts as found (frequency inverter or MOSFET drive = motor_driver_board; on-board power pack = smps_ac_dc). This flatters the scores slightly.
- PDFs were read through WebFetch, which returns a small model's extraction of the page, not raw text, and caps long files at 120k characters. Wording is paraphrased, page numbers can be off by one (Perfecto2 and SYS-6010 are partly inferred). Spot-check pages before treating a patch as verified.
- Lists are often incomplete, so "not found" does not mean "absent from the device"; precision is a lower bound.
- Single rater mapping. Market Forge is a mechanically controlled electric sterilizer, unlike MCU tabletop units, so its autoclave "not found" items are weak evidence.
- Ambiguous mappings: Gomco "12 V battery" mapped to battery_sla (chemistry not stated); DC/"vacuum" pumps mapped to diaphragm_air_pump (type not stated).

## What the misses have in common (suggested rules)
1. Plumbing and wiring classes exist in the vocabulary but are left out of templates: cable_harness (missing in 7 of 8 manuals), fuse, power_cord, pneumatic_fittings, indicator_lamp.
2. Battery chemistry is assumed Li-ion; older devices used SLA (Graseby, N-550) or NiCd (Weinmann). Use a "battery (any chemistry)" slot.
3. Suction templates have no battery, control PCB or PSU, so portable DC units are badly covered. Consider mains and portable variants.
4. Architecture varies by model (linear transformer vs SMPS, VFD/LED vs LCD, opto vs potentiometer sensing). A generic BOM needs "one of" groups, not single classes.

## Template corrections
`/tmp/research2/template_patches.json`: additions only, default qty_hint "0-1" because each rests on one model. No removals: one manual cannot show a part is absent from a whole device type. Candidates to review with more manuals: syringe_pump potentiometer (Graseby uses opto sensing), centrifuge solenoid_actuator (ST8 latch uses a stepper), pulse_oximeter lcd_display should become a "display, any type" slot.
New classes to create first: muffler, circuit_breaker, vfd_display, pole_clamp, anti_free_flow_clamp, drop_sensor, manual_valve, steam_trap, brake_resistor, rotor_bowl, vibration_sensor, vibration_mount, equipotential_terminal.

## Extracting parts lists from manual PDFs: published evidence
- Exploded diagrams: the Enginuity benchmark (https://arxiv.org/html/2606.03410) asks vision-language models to list called-out components; recall 0.61–0.87 (n=494), OCR+heuristics 0.01. Description wording matched poorly (penalised token F1 0.03–0.18).
- Tables: Soric et al. (https://arxiv.org/pdf/2511.16134) report near-perfect table detection on standard sets but full-extraction TEDS F1 below 0.90 for all tools (Docling 0.69–0.86 in the examples read); general VLMs raised false positives on table-free pages.
- A parser benchmark with LLM judging (https://arxiv.org/html/2603.18652v1) scores Gemini 3 Pro/Flash highest (about 9.5/10) on 100 synthetic pages.
- I found no published accuracy figure for end-to-end BOM extraction from medical service manuals. Recommendation: parts-list tables first, LLM mapping to part_class with page citation, human confirmation, and measure on a hand-labelled set.

## Sources read
- <https://www.dhcare.com/sites/eu/files/csv_migration/product_docs/technical_docs/DTEC003108_perfecto2servicemanual.pdf>
- <https://ia801807.us.archive.org/10/items/manual_Graseby_3100_Syringe_Pump_Service_Manual/Graseby_3100_Syringe_Pump_Service_Manual.pdf>
- <https://cdn.shopify.com/s/files/1/0559/0201/1463/files/SYS-6010_service_manual_V2.0.pdf>
- <https://www.apria.com/hubfs/User%20Manual/Allied_Gomco-OptiVac-G180-Portable-Aspirator_Operation-Service-Manual_09-11-1.pdf>
- <https://ia801900.us.archive.org/11/items/manual_Weinmann_Accuvac_Rescue_Aspirator_WM_10600_Service_and_Repair_Instructions/Weinmann_Accuvac_Rescue_Aspirator_WM_10600_Service_and_Repair_Instructions.pdf>
- <https://www.uvic.ca/medsci/assets/docs/research-facilities/autoclave-market-forge-stm-el-manual.pdf>
- <https://dn710002.ca.archive.org/0/items/manual_Thermo_Scientific_Heraeus_Megafuge_8_Sorvall_ST8_SL8_Service_Manual/Thermo_Scientific_Heraeus_Megafuge_8_Sorvall_ST8_SL8_Service_Manual.pdf>
- <https://ia601900.us.archive.org/10/items/manual_Nellcor_N-550_Service_manual/Nellcor_N-550_Service_manual.pdf>
- Midmark M9/M11 (partial: enclosure and plumbing tables only; not scored) <https://sterilizers.com/manuals/Midmark/M9-M11-Service-Manual.pdf>. Lists condensing tank, bellows, pressure relief valve, temperature probe, level sensor assembly.

## Not read / not scored
- patient_monitor: no parts list obtained. Mindray BeneView T5 and ePM parts chapters and Criticare 506N3 tables fall past the text cap; so this template is unvalidated.
- Perfecto2 parts catalog (form 08_076) not found. Graseby 3100 sub-assembly lists (figs 7.2–7.6) and Midmark pp. 6-6 onward cut off.
- Alaris 8100, Baxter Flo-Gard 6301, B. Braun Vista basic, Nellcor N-600x, Graseby 3400: parts lists not in the readable text. Fazzini suction manual has no parts list.
- DeVilbiss concentrator not attempted. The other ~30 templates are unchecked.

## Per-manual mapping

### Invacare Perfecto2 service manual -> oxygen_concentrator
recall 16/26=62%  precision 16/20=80%  precision(ignoring unfound optional) 16/19=84%
Confirmed: air_filter, air_tank, buzzer_speaker, cooling_fan, flowmeter_rotameter, heat_exchanger_coil, hour_meter, main_controller_board, mains_switch, molecular_sieve_bed, motor_capacitor, oilless_compressor, oxygen_sensor, pressure_regulator, pressure_relief_valve, solenoid_valve
In template, not found: battery_nimh, humidifier_chamber, mains_inlet_iec, pressure_switch
In manual, missing from template: NEW:circuit_breaker, NEW:muffler, cable_harness, check_valve, indicator_lamp, linear_transformer, pneumatic_fittings, power_cord, pressure_sensor, tubing

| manual entry | page | part_class |
|---|---|---|
| compressor (Thomas 2660) | 34,41 | oilless_compressor |
| inlet HEPA, outlet HEPA, cabinet filter | 24-26 | air_filter |
| muffler / exhaust canister | 26-28 | NEW:muffler |
| heat exchanger assembly | 51 | heat_exchanger_coil |
| regulator (product tank) | 48 | pressure_regulator |
| check valves | 46 | check_valve |
| sieve beds | 44 | molecular_sieve_bed |
| 4-way valve / P.E. valve | 42,65-69 | solenoid_valve |
| manifold, hose fittings | 65-69 | pneumatic_fittings |
| capacitor | 33 | motor_capacitor |
| cooling fan | 55 | cooling_fan |
| P.C. board | 58 | main_controller_board |
| transformer | 61 | linear_transformer |
| on/off switch | 62 | mains_switch |
| flowmeter | 63 | flowmeter_rotameter |
| hour meter | 64 | hour_meter |
| line cord | 80 | power_cord |
| circuit breaker | 16 | NEW:circuit_breaker |
| compressor relief valve / relief 241 kPa | 8,15 | pressure_relief_valve |
| product tank | 48 | air_tank |
| oxygen sensor | 82-83 | oxygen_sensor |
| pressure sensor | 15,81 | pressure_sensor |
| panel indicator lights | 83 | indicator_lamp |
| audible alarm | 12 | buzzer_speaker |
| silicone/PVC tubing | 86 | tubing |
| main wiring harness | 81 | cable_harness |

### Graseby 3100 service manual -> syringe_pump
recall 8/18=44%  precision 8/16=50%  precision(ignoring unfound optional) 8/15=53%
Confirmed: belt_gear, buzzer_speaker, linear_guide, main_controller_board, membrane_keypad, motor_driver_board, stepper_motor, syringe_drive
In template, not found: battery_liion, lcd_display, load_cell, mains_inlet_iec, microswitch, potentiometer, smps_ac_dc, tubing
In manual, missing from template: NEW:pole_clamp, NEW:vfd_display, battery_charger_board, battery_sla, bearing, cable_harness, lead_screw, linear_transformer, optical_interrupter, power_cord

| manual entry | page | part_class |
|---|---|---|
| motor and gearbox assembly | 7-2 | stepper_motor |
| 210:1 gearbox | 3-2 | belt_gear |
| leadscrew assembly | 7-2 | lead_screw |
| support tube | 3-1,7-2 | linear_guide |
| bearing clamp / leadscrew bearing brackets | 7-2 | bearing |
| syringe/plunger clamp assemblies, half nut | 7-1,7-2 | syringe_drive |
| opto sensors board, size-sensor flags, occlusion slotted disc | 3-2,3-3,7-2 | optical_interrupter |
| membrane switch panels | 7-1 | membrane_keypad |
| main board assembly | 7-2 | main_controller_board |
| MOSFET stepper drive (on main board) | 3-1 | motor_driver_board |
| regulator board assembly | 7-2 | battery_charger_board |
| AC power transformer | 7-2 | linear_transformer |
| AC power cordset | 7-5 | power_cord |
| sealed lead acid cells x3 | 1-3,7-2 | battery_sla |
| opto, mains and battery cable assemblies | 7-2 | cable_harness |
| sounder | 4-3 | buzzer_speaker |
| vacuum fluorescent display | 1-1 | NEW:vfd_display |
| pole clamp assembly | 7-2 | NEW:pole_clamp |

### MEDCAPTAIN SYS-6010 service manual v2.0 -> infusion_pump
recall 13/22=59%  precision 13/15=87%  precision(ignoring unfound optional) 13/15=87%
Confirmed: air_bubble_detector, battery_liion, buzzer_speaker, lcd_display, main_controller_board, mains_inlet_iec, microswitch, motor_driver_board, optical_interrupter, peristaltic_pump, pressure_sensor, smps_ac_dc, stepper_motor
In template, not found: membrane_keypad, tubing
In manual, missing from template: NEW:anti_free_flow_clamp, NEW:drop_sensor, battery_charger_board, comm_module, dc_dc_converter, hall_sensor, indicator_lamp, push_button, touchscreen

| manual entry | page | part_class |
|---|---|---|
| 11.1 V Li-ion pack | 11,45 | battery_liion |
| anti-free-flow clamp | 45 | NEW:anti_free_flow_clamp |
| SYS02 module / interface boards | 45 | main_controller_board |
| pressure sensor + detection board | 17,45 | pressure_sensor |
| power control board | 45 | battery_charger_board |
| DC-DC power board | 45 | dc_dc_converter |
| AC-DC power board | 45 | smps_ac_dc |
| alarm lamp board | 45 | indicator_lamp |
| peristaltic pump control board | 45 | motor_driver_board |
| optical disc + couplers, position board | 17,45 | optical_interrupter |
| hall switch board | 18,45 | hall_sensor |
| air bubble sensor | 18,45 | air_bubble_detector |
| door micro switches | 18 | microswitch |
| infusion and door-open stepper motors | 17-19 | stepper_motor |
| peristaltic pump components | 6 | peristaltic_pump |
| 2.4 in TFT | 14 | lcd_display |
| resistive touch layer | 14 | touchscreen |
| HOME / ON-OFF / OPEN keys | 5 | push_button |
| speaker and buzzer | 12 | buzzer_speaker |
| drop sensor | 7 | NEW:drop_sensor |
| AC inlet | 6 | mains_inlet_iec |
| USB/BUS sockets | 12-14 | comm_module |

### Allied/Gomco OptiVac G180 op+service manual -> suction_pump
recall 7/16=44%  precision 7/12=58%  precision(ignoring unfound optional) 7/8=88%
Confirmed: air_filter, analog_gauge, collection_jar, diaphragm_air_pump, mains_inlet_iec, pressure_regulator, tubing
In template, not found: casters, foot_switch, mains_switch, motor_capacitor, rotary_vane_pump
In manual, missing from template: battery_sla, cable_harness, fuse, main_controller_board, membrane_keypad, pneumatic_fittings, power_cord, smps_ac_dc, solenoid_valve

| manual entry | page | part_class |
|---|---|---|
| regulator assembly | 12 | pressure_regulator |
| control panel overlay | 12 | membrane_keypad |
| bulkhead fitting | 12 | pneumatic_fittings |
| tubing 1/4 and 3/8 in | 12 | tubing |
| control board DC | 12 | main_controller_board |
| wire harness | 12 | cable_harness |
| solenoid valve NC | 12 | solenoid_valve |
| IEC connector | 12 | mains_inlet_iec |
| vacuum gauge | 12 | analog_gauge |
| power supply 115/230 V | 12 | smps_ac_dc |
| pump, DC (type not stated) | 12 | diaphragm_air_pump |
| fuse kit | 12 | fuse |
| power cords | 12 | power_cord |
| 12 V battery (chemistry not stated) | 12 | battery_sla |
| bacteria filter | 12 | air_filter |
| canister / container | 12 | collection_jar |

### Weinmann Accuvac Rescue WM 10600 service instructions -> suction_pump
recall 3/9=33%  precision 3/12=25%  precision(ignoring unfound optional) 3/8=38%
Confirmed: collection_jar, diaphragm_air_pump, tubing
In template, not found: air_filter, analog_gauge, casters, foot_switch, mains_inlet_iec, mains_switch, motor_capacitor, pressure_regulator, rotary_vane_pump
In manual, missing from template: NEW:muffler, battery_nimh, cable_harness, fuse, main_controller_board, membrane_keypad

| manual entry | page | part_class |
|---|---|---|
| membrane keyboard | 27 | membrane_keypad |
| re-usable canister | 27 | collection_jar |
| muffler | 27 | NEW:muffler |
| fuses F1, F2, vehicle plug | 27,28 | fuse |
| NiCad power pack | 27 | battery_nimh |
| vacuum pump (type not stated) | 27 | diaphragm_air_pump |
| PCB | 28 | main_controller_board |
| pressure measurement tube | 28 | tubing |
| internal wiring harness | 28 | cable_harness |

### Market Forge STM-E/STM-EL sterilizer manual -> autoclave
recall 11/25=44%  precision 11/24=46%  precision(ignoring unfound optional) 11/18=61%
Confirmed: analog_gauge, gasket_seal, heating_element, level_switch, pressure_relief_valve, pressure_vessel, relay_contactor, solenoid_valve, temperature_sensor, thermal_cutout, timer_module
In template, not found: character_lcd, diaphragm_liquid_pump, fluid_reservoir, main_controller_board, mains_inlet_iec, microswitch, pressure_sensor, push_button, rotary_vane_pump, solid_state_relay, steam_generator, temperature_controller_pid, thermal_printer
In manual, missing from template: NEW:manual_valve, NEW:steam_trap, bearing, cable_harness, data_logger, fuse, heat_exchanger_coil, hinge_latch, indicator_lamp, linear_transformer, mains_switch, pneumatic_fittings, pressure_switch, thermal_insulation

| manual entry | page | part_class |
|---|---|---|
| steam condensing unit | 2 | heat_exchanger_coil |
| thermostat | 14 | thermal_cutout |
| 3/8 solenoid | 14 | solenoid_valve |
| water stop / drain ball / exhaust valve | 14,16,20 | NEW:manual_valve |
| copper tubing, exhaust line, nipple | 2,16 | pneumatic_fittings |
| door gasket | 15 | gasket_seal |
| door assembly, springs, lock | 15,26-27 | hinge_latch |
| bronze / spring bearings | 15,16 | bearing |
| steam trap | 20,21 | NEW:steam_trap |
| safety valve | 20 | pressure_relief_valve |
| pressure switch | 21 | pressure_switch |
| contactor, relay | 21 | relay_contactor |
| timer | 21 | timer_module |
| pressure and temperature gauges | 21,25 | analog_gauge |
| terminal block, wire harness | 21,28 | cable_harness |
| fuse holder | 21 | fuse |
| low water cut-off | 21 | level_switch |
| transformer | 21 | linear_transformer |
| body/back/bottom insulation | 23 | thermal_insulation |
| cylinder | 23 | pressure_vessel |
| elements (bottom cover for elements) | 23 | heating_element |
| pilot lights | 25 | indicator_lamp |
| switch | 25 | mains_switch |
| temperature recorder | 28 | data_logger |
| replacement probe | 28 | temperature_sensor |

### Thermo Heraeus Megafuge 8 / Sorvall ST8 service manual -> centrifuge
recall 8/21=38%  precision 8/16=50%  precision(ignoring unfound optional) 8/12=67%
Confirmed: ac_induction_motor, centrifuge_rotor, hall_sensor, main_controller_board, mains_inlet_iec, microswitch, motor_driver_board, smps_ac_dc
In template, not found: bearing, bldc_motor, dc_motor_brushed, led_7seg_display, push_button, refrigeration_compressor, rotary_encoder, solenoid_actuator
In manual, missing from template: NEW:brake_resistor, NEW:rotor_bowl, NEW:vibration_mount, NEW:vibration_sensor, cable_harness, emi_filter, gas_spring, gasket_seal, hinge_latch, lcd_display, mains_switch, membrane_keypad, stepper_motor

| manual entry | page | part_class |
|---|---|---|
| backlit LCD | 7-2,3-2 | lcd_display |
| overlay keypad | 7-2 | membrane_keypad |
| gasket | 7-3 | gasket_seal |
| keypad and display cables | 7-3 | cable_harness |
| brake resistor | 7-3 | NEW:brake_resistor |
| latch / AutoLock, hinge | 7-3,7-5 | hinge_latch |
| 3-phase induction motor | 3-2,7-6 | ac_induction_motor |
| harmonic choke | 7-3 | emi_filter |
| mains inlet filter | 7-4 | mains_inlet_iec |
| main board | 7-3 | main_controller_board |
| frequency inverter (on main board) | 3-3 | motor_driver_board |
| power switch | 7-4 | mains_switch |
| gas spring | 7-4 | gas_spring |
| bowl | 7-5 | NEW:rotor_bowl |
| accelerometer under sensor cover | 3-5 | NEW:vibration_sensor |
| Hall speed sensor | 3-5 | hall_sensor |
| latch micro switches | 3-5 | microswitch |
| latch stepper motor | 3-5 | stepper_motor |
| on-board power pack | 3-4 | smps_ac_dc |
| AV mount kit | 7-6 | NEW:vibration_mount |
| rotors (technical data, not a spare) | 1-1 | centrifuge_rotor |

### Nellcor N-550 service manual -> pulse_oximeter
recall 5/17=29%  precision 5/8=62%  precision(ignoring unfound optional) 5/7=71%
Confirmed: analog_frontend_board, buzzer_speaker, main_controller_board, push_button, spo2_probe
In template, not found: battery_charger_board, battery_liion, lcd_display
In manual, missing from template: NEW:equipotential_terminal, NEW:pole_clamp, battery_sla, cable_harness, cooling_fan, emi_filter, fuse, indicator_lamp, led_7seg_display, mains_inlet_iec, power_cord, smps_ac_dc

| manual entry | page | part_class |
|---|---|---|
| seven front-panel buttons | 3 | push_button |
| digits + 10-segment LED bar | 2 | led_7seg_display |
| 12 V 1.2 Ah lead acid | 73,82 | battery_sla |
| main PCB, front PCB | 73-75 | main_controller_board |
| power supply (SMPS) | 73-75 | smps_ac_dc |
| fan | 73-75 | cooling_fan |
| speaker | 73-75 | buzzer_speaker |
| internal cables, ground cable | 73-75 | cable_harness |
| MP-506 SpO2 module | 73-75 | analog_frontend_board |
| fuse | 73-75 | fuse |
| ferrite cores | 73-75 | emi_filter |
| pole mount clamp | 73-75 | NEW:pole_clamp |
| ground pin terminal | 73-75 | NEW:equipotential_terminal |
| alarm indication antenna / LEDs | 73-75 | indicator_lamp |
| SpO2 sensors and cable | 73-75 | spo2_probe |
| power cables | 73-75 | power_cord |
| AC power connector | 3 | mains_inlet_iec |

PATCH COUNTS {'oxygen_concentrator': 10, 'syringe_pump': 10, 'infusion_pump': 9, 'suction_pump': 11, 'autoclave': 14, 'centrifuge': 13, 'pulse_oximeter': 12}
