# FixMyMedTech — iFixit medical categories and generic bills of materials

*Research note, 23 Dec 2026. The machine-readable companion is `/tmp/research/generic_bom.json` (150 part classes, 37 device types, 369 flow edges).*

## 0. Summary of the approach

The platform holds three levels of BOM for each device:

| Level | Example (hematology analyzer) | Where it lives |
|---|---|---|
| **Device type** (generic, nomenclature-backed) | "Hematology analyzer, 3-part diff" (GMDN/EMDN/UMDNS code, iFixit category) | `device_types[]` |
| **Generic BOM** (functional part classes by subsystem) | stepper motor ×2–6, precision syringe/dilutor, solenoid valves ×10–30, counting bath, HGB LED + photodiode, SMPS | `device_types[].parts[]` → `part_classes[]` |
| **Specific BOM** (manufacturer part numbers on one model) | NEMA 17 42BYGH 1.8° 1.5 A; Hamilton syringe; Mean Well RPS-200-24; Thomas 2660 compressor | to be filled per model / per physical device from the `specs[]` fields of each part class |

Each generic BOM line names a **subsystem** (power, control, ui, sensing, actuation, fluidics, pneumatics, thermal, optics, structure, consumables or accessories). It is linked by **flows** of three kinds: **energy** (electrical, mechanical, thermal, radiant, acoustic), **signal** (information and control) and **material** (blood, reagent, air, O2, water, steam). This follows the *functional basis* (Stone & Wood): a device is modelled as a function structure, a chain of functions that transform energy, material and signal flows. In maintenance work the same picture is called a *functional block diagram*. The term for "logic diagram" that the founder is looking for is **functional block diagram** or **energy-material-signal (EMS) flow diagram**. The diagnostic method is **signal tracing / half-split troubleshooting along the flow chain** (see the separate flows research).

The troubleshooting order taught by Engineering World Health and Robert Malkin is: safety → inspect → user → **power supply** → boards/connectors → **inputs** (sensors, probes, samples) → **outputs** (energy delivered, displays). The subsystem tags in the JSON follow that order, so a diagnosis can walk the generic BOM from the start.

## 1. iFixit medical category tree (confirmed via the public API)

**API reachability:** `curl` from the sandbox was blocked by the egress proxy (HTTP 403 for www.ifixit.com). The **iFixit API v2.0 was reachable through WebFetch**: `https://www.ifixit.com/api/2.0/categories/<Name>` returns the children and ancestors. Every name below was read from the API (Dec 2026). Top-level path: `Root > Medical Device`.

**Medical Device** (10 children): Medical Imaging · Medical Furniture · Physical Therapy · Surgical Equipment · Medical Test and Measurement · Medical Support Equipment · Medical Training Manuals · Clinical Equipment · Laboratory Equipment · Prosthetics.

- **Clinical Equipment** (37): Blood Pressure Monitor, Anesthesia System, Dialysis, Pulse Oximeter, Aspirator and Suction, Audiometry, Sterilization, OB-GYN, Thermometer, Nerve Stimulator, Optometry, Traction Unit, Dental, Dermatology, Ophthalmology, Urology, Patient Monitor, Ultrasonic Treatment, Phototherapy, Regulator, Portable ICU, Enteral Feeding, Infant and Fetal Care, Hyper-Hypothermia and Heat Therapy Machine, Infusion and Syringe Pump, Electroconvulsive Therapy (ECT), Electrodiagnostic (EEG and EMG), Medical Camera System, Medical Exam Lighting, Medical Regulator, Medical Scale, Patient Bed Head, Veterinary, Wound Care, Blood Glucose Monitor, Respiratory therapy, Cardiovascular Equipment.
  - *Respiratory therapy* (13): Ventilator, CPAP, BiPAP, Respiratory Humidifier, Oxygen Concentrator, Respiratory Analyzer, Nebulizer, Capnography, Spirometry, Flowmeter, Inhaler Spacer, plus 2 model pages.
  - *Cardiovascular Equipment* → *Cardiac Equipment* (9): Defibrillator, Electrocardiograph (ECG EKG), Cardiac Monitor, Cardiology Camera, Circulatory Support System, EP Cardiac Stimulator, Pacemaker - External, LUCAS chest compression (2 pages); also *Vascular Equipment*.
  - *Infant and Fetal Care* (14): Fetal Monitor and Transducer, Infant Incubator, Infant Ventilator, Hearing Screener, Infant Measuring Device, Infant Phototherapy, Infant Warmer, Jaundice Meter, Neonatal Respiratory Monitor, plus model pages.
  - *Sterilization* (52 children, almost all by brand): Amsco, Getinge, Tuttnauer, Melag Autoclave, Midmark, SciCan, Steris, Runyes Autoclave, Prestige Medical, Branson/Sonicor ultrasonic cleaners, and others.
  - *Dental* (~50 children, by brand): A-dec, KaVo, Sirona, Planmeca, Durr, Cattani, Gendex, Midmark, and others.
- **Laboratory Equipment** (27): Microscope, Immunoassay, Anaerobic Chamber, Analytical Instruments, Clinical Lab Equipment, Cryoscopy, Electrophoresis, Gamma Counter, Gel Imaging, General Lab Equipment, Glass Washer and Dryer, Hematology, Histology and Pathology, JBAID, Laboratory Furniture and Safety, Luminometer, Osmometry, PCR, Scintillation Counter, Temperature Control, Thermal Cycler, Microplate Reader, Burette, Pipettes, Miscellaneous Laboratory Equipment, Preclinical Neuroscience Equipment, Bioreactor.
  - *General Lab Equipment*: Balance, Blood Mixer, **Centrifuge**, Drying Chamber, Freeze Dryer, **Laboratory Incubator**, **Laboratory Oven**, **Laboratory Refrigerator and Freezer**, Rotator, Orbital Shaker, plus about 26 model pages.
  - *Clinical Lab Equipment*: Cell Washing System, **Clinical Chemical Analysis**, Colony Counter, Microbiological Panel Reader, **Urinalysis**, plus model pages.
  - *Analytical Instruments*: Blot Processing, Chromatography, **Colorimeter**, Refractometer, **Spectroscopy**, Titrator, Turbidimeter, Vacuum Blotter, **pH Meter**.
  - *Hematology* (23 children, by brand): Beckman Coulter, Coulter, Abbott, HemoCue, Stago, Siemens, Abaxis and Nova chemistry analyzers, and others.
  - *Temperature Control*: Heating Table, **Water Bath**.
- **Medical Imaging** (16): Ultrasound, C Arms and Fluoroscopy, CT Scanner, Computed Radiography Digital X-Ray, Contrast Delivery System, Digital Imaging Processor, Laser Imager, MRI, Mammography, Mounting Systems, PET Scanner, X-Ray Displays, X-Ray Film Processors, X-Ray, Echographs, Camtronic Imaging Proccesor [sic].
- **Surgical Equipment** (39): Surgical Laser, Ablation, Angioplasty, Cryosurgical System, Nerve Integrity Monitor, **Electrosurgical Generator**, Intubation System, Cardiopulmonary Bypass, Colon Insufflation, Surgical Power Tool, Arthroscopy, Endoscopy, Bronchoscopy, Surgical Magnification, Surgical Microscope, Ultrasonic Surgical Aspirator, Vacuum Regulator, Surgical Stand, Surgical Pneumatic System, Surgical Navigation System(s), **Operating Table**, Laryngoscopy, Ultrasound Generator, Irrigation, Laparoscopy, Surgical Display, Surgical Slush Generator, Peripheral Nerve Block, Lesion Generator, Biopsy, Radiation Detector, **Smoke Evacuation System**, Aortic, Body Scanner Detection System, **Surgical Lighting**, Cochlear Implant Surgical Equipment, Sutures Equipment, plus one brand page.
- **Medical Furniture** (19): Wheelchair, Walker, **Hospital Beds and Mattresses**, Stretcher, Blanket and Fluid Warming Cabinet, Patient Lift, Decontamination System, Evacuation Chairs, Medical Cart, Medical Lighting System, Medical Power Strip, Medical Stand, Medical Stool, Medical Table, Medication and Supply Storage, Mounting Arm, Procedure Chair, Surgical Chairs, Buckets and Recipient Furniture.
- **Medical Support Equipment** (28): Patient Simulator, Medical Multimeter, **Medical Air Compressor**, Medical Air Filtration System, Anemometer, Barcode Scanner, Commercial-Industrial Laundry, Electronic Component, Field Hospital Sink, Food Warmer, Heat Sealing Machine, High-Density Mobile Shelving, Medical Blower, Medical Communications Systems, **Medical Gas Supply**, Medical Office Equipment, Medical Oscilloscope, Medical Software, Medical Waste Management System, Mobile Oxygen Storage Tank, Network Analyzer, Pressure Jet Burner, Respirator, Temperature Controller, **UPS and Power Control**, **Water Purification Systems**, Water Recovery System, C02 Meter [sic].
- **Physical Therapy** (13): Ultrasound Therapy, Bath Paraffin and Whirlpool, Cold and Hot Therapy, CPM Therapy, Diathermy, Dynamometer, Electrotherapy and Laser Therapy, Therapy Exercise Equipment, Traction Equipment, Activity Monitor, Physical Therapy Table, Miscellaneous Medical Therapy Equipment, plus one model page.
- **Medical Test and Measurement** (8): Oscilloscope, Ultrasound Wattmeter, Gas and Liquid Testing, Noise Testing, Data Logger, Electrical Testing, Repair Tools and Equipment, Survey Meter.

**Observations for the platform**
- The iFixit tree mixes **functional types** (Ventilator, Centrifuge) with **brand/model nodes** (most of the Sterilization, Dental and Hematology children). Map FixMyMedTech device types to the deepest *functional* node and treat brand nodes as manufacturer facets. Do not copy the tree as-is.
- iFixit has no dedicated node for several devices that matter in district hospitals: vaccine/solar fridges (closest is Laboratory Refrigerator and Freezer), hematology vs chemistry analyzers (both sit under the brand-heavy "Hematology" node), oxygen plants, and bubble CPAP.
- Category names make good URL slugs: `https://www.ifixit.com/Device/<Name_with_underscores>`. The API can be called live to show guide counts and links on each device-type page. Content is CC BY-NC-SA 3.0, so the platform can link to it but should not republish it commercially.

## 2. Alternative device-type lists (nomenclatures)

| List | Owner | Use for FixMyMedTech |
|---|---|---|
| **WHO MeDevIS** (Medical Devices Information System, launched July 2024) | WHO | Free global reference that consolidates about 2,300 device types from the WHO priority lists, with **both EMDN and GMDN codes**. The best canonical spine for device types in LMIC settings. |
| **WHO priority medical devices lists** (e.g. 2021 CVD/diabetes; COVID-19, oxygen, cancer and emergency lists) and **WHO technical specifications for 61 medical devices** | WHO | Specs per device (oxygen concentrator, pulse oximeter, patient monitor, infant warmer, phototherapy, suction, autoclave and others) list components, consumables and spare parts to procure. A good source for the generic BOM. |
| **GMDN** (Global Medical Device Nomenclature) | GMDN Agency | Used by FDA GUDID and many regulators. Free for healthcare providers after registration. Very granular term definitions. |
| **EMDN** (European Medical Device Nomenclature, based on the Italian CND) | European Commission | Free, open, hierarchical (category letter + numeric levels), used in EUDAMED. Easy to import. |
| **UMDNS** (Universal Medical Device Nomenclature System) | ECRI (German version from BfArM) | Long used in clinical engineering CMMS. Licensed. |

**Recommendation:** key `device_types` by an internal slug, then store `emdn_code`, `gmdn_code`, `medevis_id` and `ifixit_category` as optional cross-references.

## 3. Method for building a generic BOM (applies to every device type)

1. **Pick the type** from MeDevIS/EMDN and link the iFixit functional node.
2. **Decompose into the standard subsystems:** power (mains → PSU → battery), control (MCU/PC boards), user interface, sensing (inputs), actuation (outputs), the process medium (fluidics / pneumatics / thermal / optics, depending on what the device *transforms*), structure, and consumables/accessories.
3. **Within each subsystem, list the part classes** from the shared library (section 5). Use `qty_hint` ranges such as `0-1` for variant-dependent parts (e.g. halogen vs LED).
4. **Draw the flow chain** for the device's main function: energy chain (mains → … → output energy to the patient or sample), material chain (input medium → … → patient or waste) and signal chain (sensor → front-end → controller → actuator/display, closing the control loop).
5. **Validate against real sources**: WHO technical specifications, service-manual block diagrams (Frank's Hospital Workshop, iFixit service manuals) and teardown photos.
6. **Specific BOM:** for a given model or physical unit, create rows that point at a part class and fill its `specs[]` keys (e.g. stepper motor: NEMA 17, 1.8°, 1.5 A, 40 N·cm, 5 mm D-shaft), plus manufacturer part number, salvage status (working / untested / faulty) and the donor device ID.

## 4. Generic BOMs for the 37 launch device types


### Oxygen concentrator (PSA) (`oxygen_concentrator`)
*iFixit:* Medical Device > Clinical Equipment > Respiratory therapy > Oxygen Concentrator

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| accessories | Humidifier chamber / bubble humidifier (`humidifier_chamber`) | 1 | bubble humidifier | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | PSA cycle timing, alarms | medium |
| pneumatics | Air filter (inlet, HEPA, bacterial/viral) (`air_filter`) | 2 | cabinet + compressor inlet filters | low |
| pneumatics | Oil-less piston compressor (`oilless_compressor`) | 1 | pressurise room air (~20 psi) | high |
| pneumatics | Solenoid valve (`solenoid_valve`) | 2-4 | switch beds (or rotary valve) | high |
| pneumatics | Molecular sieve bed (zeolite column) (`molecular_sieve_bed`) | 2 | adsorb N2 (zeolite) | low |
| pneumatics | Product/accumulator tank (`air_tank`) | 1 | product O2 reservoir | medium |
| pneumatics | Pressure regulator (gas) (`pressure_regulator`) | 1 | product pressure regulation | high |
| pneumatics | Flowmeter (Thorpe tube / rotameter) (`flowmeter_rotameter`) | 1 | set L/min | high |
| pneumatics | Pressure relief / safety valve (`pressure_relief_valve`) | 1 | over-pressure protection | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry | medium |
| power | Mains rocker/power switch (`mains_switch`) | 1 | on/off | low |
| power | Motor start/run capacitor (`motor_capacitor`) | 1 | compressor run capacitor | medium |
| power | NiMH / NiCd battery pack (`battery_nimh`) | 0-1 | power-fail alarm battery | low |
| sensing | Oxygen sensor (galvanic cell, ultrasonic, paramagnetic) (`oxygen_sensor`) | 1 | OCSI purity check (ultrasonic/galvanic) | low |
| sensing | Pressure switch (`pressure_switch`) | 1 | low-pressure alarm | high |
| thermal | Condenser / evaporator coil (`heat_exchanger_coil`) | 1 | cool compressed air | low |
| thermal | Cooling fan (`cooling_fan`) | 1 | cabinet/compressor cooling | high |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | power-fail/low-O2 alarm | medium |
| ui | Hour meter (`hour_meter`) | 1 | run-hours | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → oilless_compressor (AC power to compressor)
- *energy*: mains_inlet_iec → main_controller_board (controller supply)
- *signal*: main_controller_board → solenoid_valve (bed switching cycle)
- *energy*: mains_inlet_iec → cooling_fan (cooling)
- *material*: room_air → air_filter → oilless_compressor → heat_exchanger_coil → solenoid_valve → molecular_sieve_bed → air_tank → pressure_regulator → flowmeter_rotameter → humidifier_chamber → patient (compressed air → ~93% O2)
- *material*: molecular_sieve_bed → solenoid_valve → room_air (N2 exhaust (purge))
- *signal*: air_tank → oxygen_sensor → main_controller_board → buzzer_speaker (purity monitoring → alarm)
- *signal*: oilless_compressor → pressure_switch → main_controller_board (pressure status)

### Multiparameter patient monitor (`patient_monitor`)
*iFixit:* Medical Device > Clinical Equipment > Patient Monitor

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | processing, alarms | medium |
| control | Communication module (RS232, USB, Ethernet, Wi-Fi, BT) (`comm_module`) | 0-1 | central station link | low |
| control | Data storage (SD card, eMMC, HDD/SSD, EEPROM) (`data_storage`) | 1 | trends, logs | medium |
| pneumatics | Diaphragm vacuum/air pump (`diaphragm_air_pump`) | 1 | NIBP cuff inflation | high |
| pneumatics | Solenoid valve (`solenoid_valve`) | 1-2 | NIBP deflation/dump valves | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 1 | backup battery | medium |
| power | Battery charger / power management board (`battery_charger_board`) | 1 | charging | low |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1-3 | isolated ECG/SpO2/temp/NIBP modules | low |
| sensing | ECG trunk cable and lead wires (`ecg_cable`) | 1 | ECG input | medium |
| sensing | SpO2 probe and extension cable (`spo2_probe`) | 1 | SpO2 input | medium |
| sensing | NIBP cuff and hose (`nibp_cuff_hose`) | 1 | NIBP input | medium |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1-2 | temperature probe | high |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 1-2 | NIBP cuff pressure (+ overpressure) | high |
| thermal | Cooling fan (`cooling_fan`) | 0-1 | cooling | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | waveform/numeric display | high |
| ui | Touchscreen digitizer (`touchscreen`) | 0-1 | input | medium |
| ui | Rotary encoder / knob (`rotary_encoder`) | 1 | navigation knob | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | keys | low |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | recorder | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → main_controller_board (DC rails)
- *energy*: smps_ac_dc → battery_charger_board → battery_liion (charging)
- *signal*: patient → ecg_cable → analog_frontend_board → main_controller_board (biopotential (mV))
- *signal*: patient → spo2_probe → analog_frontend_board (red/IR photoplethysmogram)
- *material*: main_controller_board → diaphragm_air_pump → nibp_cuff_hose → patient (air inflates cuff)
- *signal*: nibp_cuff_hose → pressure_sensor → analog_frontend_board → main_controller_board (oscillometric pressure)
- *signal*: main_controller_board → lcd_display (waveforms, numerics)
- *signal*: main_controller_board → buzzer_speaker (alarms)

### Pulse oximeter (handheld/tabletop) (`pulse_oximeter`)
*iFixit:* Medical Device > Clinical Equipment > Pulse Oximeter

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | SpO2 algorithm | medium |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 1 | or AA cells | medium |
| power | Battery charger / power management board (`battery_charger_board`) | 0-1 | charging | low |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | LED drive + photodiode amplification | low |
| sensing | SpO2 probe and extension cable (`spo2_probe`) | 1 | finger/ear probe (red 660 nm, IR 940 nm) | medium |
| structure | Enclosure / housing / panels (`enclosure`) | 1 | housing | low |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | SpO2/PR | high |
| ui | Push button / tactile switch (`push_button`) | 1-3 | controls | medium |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms/beep | medium |

**Flows:**
- *energy*: battery_liion → main_controller_board (DC power)
- *energy*: main_controller_board → analog_frontend_board → spo2_probe (LED drive pulses)
- *signal*: patient → spo2_probe → analog_frontend_board → main_controller_board (transmitted light → PPG)
- *signal*: main_controller_board → lcd_display (SpO2, pulse rate)

### Volumetric infusion pump (`infusion_pump`)
*iFixit:* Medical Device > Clinical Equipment > Infusion and Syringe Pump

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Stepper motor (`stepper_motor`) | 1 | drives pumping mechanism | high |
| consumables | Tubing (silicone, PVC, PU, PTFE) (`tubing`) | 1 | IV administration set | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | rate control, alarms | medium |
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 1 | stepper driver | medium |
| fluidics | Peristaltic pump head (`peristaltic_pump`) | 1 | linear peristaltic fingers / rotary head | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 1 | backup (or NiMH) | medium |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 1-2 | upstream/downstream occlusion | high |
| sensing | Air-in-line (ultrasonic bubble) detector (`air_bubble_detector`) | 1 | air-in-line | low |
| sensing | Optical slot/reflective interrupter, encoder disk (`optical_interrupter`) | 1-2 | motor rotation/door | high |
| sensing | Microswitch / door interlock / limit switch (`microswitch`) | 1 | door closed | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | rate/volume | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | entry | low |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → main_controller_board → motor_driver_board → stepper_motor → peristaltic_pump (drive power)
- *signal*: main_controller_board → motor_driver_board (step/dir commands)
- *material*: iv_bag → tubing → peristaltic_pump → tubing → patient (infusate)
- *signal*: tubing → pressure_sensor → main_controller_board (occlusion detection)
- *signal*: tubing → air_bubble_detector → main_controller_board → buzzer_speaker (air-in-line alarm)

### Syringe pump (`syringe_pump`)
*iFixit:* Medical Device > Clinical Equipment > Infusion and Syringe Pump

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Stepper motor (`stepper_motor`) | 1 | e.g. NEMA 14/17 or small can-stack | high |
| actuation | Timing belt / pulleys / gears (`belt_gear`) | 1 | reduction gearing | medium |
| consumables | Tubing (silicone, PVC, PU, PTFE) (`tubing`) | 1 | extension line | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | rate control | medium |
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 1 | stepper driver | medium |
| fluidics | Syringe drive (lead screw, half-nut, plunger clamp) (`syringe_drive`) | 1 | lead screw + half-nut + plunger clamp | medium |
| mechanical | Linear rail / guide rod and bearing (`linear_guide`) | 1-2 | guide rods | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 1 | backup | medium |
| sensing | Potentiometer (`potentiometer`) | 1 | linear pot for position/syringe size | medium |
| sensing | Load cell / strain gauge (`load_cell`) | 0-1 | occlusion force sensing | medium |
| sensing | Microswitch / door interlock / limit switch (`microswitch`) | 1-3 | clamp/plunger detection | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | entry | low |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → motor_driver_board → stepper_motor → belt_gear → syringe_drive (linear push)
- *signal*: main_controller_board → motor_driver_board (steps)
- *signal*: syringe_drive → load_cell → main_controller_board (occlusion force)
- *material*: syringe → tubing → patient (drug)

### Medical suction pump / aspirator (`suction_pump`)
*iFixit:* Medical Device > Clinical Equipment > Aspirator and Suction

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| consumables | Tubing (silicone, PVC, PU, PTFE) (`tubing`) | 1 | patient tubing | low |
| mechanical | Casters / wheels (`casters`) | 0-4 | mobile trolley | high |
| pneumatics | Diaphragm vacuum/air pump (`diaphragm_air_pump`) | 1 | vacuum source (or rotary vane / piston) | high |
| pneumatics | Rotary vane vacuum pump (`rotary_vane_pump`) | 0-1 | alternative vacuum source | medium |
| pneumatics | Pressure regulator (gas) (`pressure_regulator`) | 1 | vacuum regulator knob | high |
| pneumatics | Suction collection jar with overflow valve (`collection_jar`) | 1-2 | fluid collection + overflow float | low |
| pneumatics | Air filter (inlet, HEPA, bacterial/viral) (`air_filter`) | 1 | hydrophobic bacterial filter | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry | medium |
| power | Mains rocker/power switch (`mains_switch`) | 1 | on/off | low |
| power | Motor start/run capacitor (`motor_capacitor`) | 0-1 | motor capacitor | medium |
| ui | Analog gauge (manometer, pressure gauge) (`analog_gauge`) | 1 | vacuum gauge | medium |
| ui | Foot switch / foot pedal (`foot_switch`) | 0-1 | foot control | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → diaphragm_air_pump (motor drive)
- *material*: patient → tubing → collection_jar → air_filter → pressure_regulator → diaphragm_air_pump → room_air (aspirate → jar; air → exhaust)
- *signal*: pressure_regulator → analog_gauge → user (vacuum level)

### Steam sterilizer / autoclave (benchtop or vertical) (`autoclave`)
*iFixit:* Medical Device > Clinical Equipment > Sterilization

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Solenoid valve (`solenoid_valve`) | 1-4 | steam exhaust, water fill, air | high |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | cycle control (or PID + timer) | medium |
| control | Temperature controller (PID, panel-mount) (`temperature_controller_pid`) | 0-1 | simpler models | high |
| control | Timer / counter module (`timer_module`) | 0-1 | simpler models | medium |
| fluidics | Diaphragm liquid pump (`diaphragm_liquid_pump`) | 0-1 | water fill pump | high |
| fluidics | Reservoir / tank / bottle (`fluid_reservoir`) | 1-2 | clean + waste water tanks | low |
| mechanical | Pressure chamber / vessel (`pressure_vessel`) | 1 | chamber | low |
| mechanical | Gasket / seal / O-ring (`gasket_seal`) | 1 | door gasket | low |
| pneumatics | Pressure relief / safety valve (`pressure_relief_valve`) | 1 | safety valve | medium |
| pneumatics | Rotary vane vacuum pump (`rotary_vane_pump`) | 0-1 | vacuum pump (class B) | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry | medium |
| power | Relay / contactor (`relay_contactor`) | 1-2 | heater switching | high |
| power | Solid-state relay (SSR) (`solid_state_relay`) | 0-1 | heater switching | high |
| sensing | Microswitch / door interlock / limit switch (`microswitch`) | 1 | door interlock | high |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1-2 | PT100 chamber temperature | high |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 1 | chamber pressure | high |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 1-2 | overheat/dry-boil protection | high |
| sensing | Level sensor / float switch (`level_switch`) | 1-2 | water level | medium |
| thermal | Resistive heating element (cartridge, tubular, band, foil) (`heating_element`) | 1-3 | water/steam heating | high |
| thermal | Steam generator / boiler chamber (`steam_generator`) | 0-1 | separate boiler (class B) | low |
| ui | Analog gauge (manometer, pressure gauge) (`analog_gauge`) | 0-1 | pressure gauge | medium |
| ui | Character / segment LCD module (`character_lcd`) | 1 | status | high |
| ui | Push button / tactile switch (`push_button`) | 1-4 | cycle select | medium |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | cycle record | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → relay_contactor → heating_element (heater power)
- *signal*: main_controller_board → relay_contactor (heater on/off)
- *material*: fluid_reservoir → diaphragm_liquid_pump → pressure_vessel (water fill)
- *energy*: heating_element → pressure_vessel (heat → steam at 121/134 °C)
- *material*: pressure_vessel → solenoid_valve → fluid_reservoir (exhaust steam/condensate)
- *signal*: pressure_vessel → temperature_sensor → main_controller_board (temperature)
- *signal*: pressure_vessel → pressure_sensor → main_controller_board (pressure)
- *signal*: microswitch → main_controller_board (door interlock)

### Laboratory centrifuge (`centrifuge`)
*iFixit:* Medical Device > Laboratory Equipment > General Lab Equipment > Centrifuge

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Brushless DC motor (`bldc_motor`) | 0-1 | brushless motor (modern) | medium |
| actuation | AC motor (induction, shaded-pole, universal) (`ac_induction_motor`) | 0-1 | induction/universal (older) | medium |
| actuation | Brushed DC motor (`dc_motor_brushed`) | 0-1 | brushed (older; carbon brushes wear) | high |
| actuation | Solenoid (linear plunger) (`solenoid_actuator`) | 1 | lid lock | medium |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | speed/time control | medium |
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 1 | BLDC/inverter or triac speed control | medium |
| mechanical | Centrifuge rotor / buckets (`centrifuge_rotor`) | 1 | rotor/buckets | low |
| mechanical | Ball/roller bearing (`bearing`) | 2 | motor bearings | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 0-1 | logic supply | high |
| sensing | Hall-effect / tachometer sensor (`hall_sensor`) | 1 | speed sensing | high |
| sensing | Microswitch / door interlock / limit switch (`microswitch`) | 1 | lid interlock | high |
| structure | Enclosure / housing / panels (`enclosure`) | 1 | armoured bowl | low |
| thermal | Refrigeration compressor (hermetic) (`refrigeration_compressor`) | 0-1 | refrigerated models | medium |
| ui | Rotary encoder / knob (`rotary_encoder`) | 0-1 | setting | high |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 1 | rpm/time | low |
| ui | Push button / tactile switch (`push_button`) | 2-6 | controls | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → motor_driver_board → bldc_motor → centrifuge_rotor (rotation)
- *signal*: main_controller_board → motor_driver_board (speed setpoint)
- *signal*: centrifuge_rotor → hall_sensor → main_controller_board → led_7seg_display (rpm)
- *signal*: microswitch → main_controller_board → solenoid_actuator (lid interlock)
- *material*: specimen → centrifuge_rotor (blood/urine tubes separated)

### Hematology analyzer (3-/5-part diff) (`hematology_analyzer`)
*iFixit:* Medical Device > Laboratory Equipment > Hematology

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Stepper motor (`stepper_motor`) | 2-6 | probe X/Y, syringes, valves (NEMA 14/17) | high |
| consumables | Reagent packs / diluent / lyse (`reagents`) | 3-5 | diluent, lyse, cleaner | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | sequencer | medium |
| control | Embedded PC / single-board computer (`sbc_cpu_module`) | 0-1 | UI/data PC | high |
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 1-3 | stepper drivers | medium |
| control | Data storage (SD card, eMMC, HDD/SSD, EEPROM) (`data_storage`) | 1 | results database | medium |
| fluidics | Sample probe / needle (`sample_probe`) | 1 | aspiration needle | low |
| fluidics | Precision syringe / dilutor module (`precision_syringe_dilutor`) | 2-4 | sample/diluent/lyse syringes | medium |
| fluidics | Peristaltic pump head (`peristaltic_pump`) | 0-2 | waste/rinse | high |
| fluidics | Solenoid valve (`solenoid_valve`) | 10-30 | pinch/isolation valves | high |
| fluidics | Pinch valve (`pinch_valve`) | 0-10 | tubing valves | medium |
| fluidics | Flow cell / cuvette / counting chamber (`flow_cell_cuvette`) | 1-2 | WBC/RBC counting baths (aperture), HGB cuvette | low |
| fluidics | Tubing (silicone, PVC, PU, PTFE) (`tubing`) | many | internal fluid lines | low |
| mechanical | Linear rail / guide rod and bearing (`linear_guide`) | 1-2 | probe carriage | high |
| mechanical | Timing belt / pulleys / gears (`belt_gear`) | 1-2 | probe drive | medium |
| optics | LED light source / LED array (`led_module`) | 1 | HGB 540–555 nm LED | high |
| optics | Laser diode / laser module (`laser_diode`) | 0-1 | 5-part optical flow cytometry | medium |
| pneumatics | Diaphragm vacuum/air pump (`diaphragm_air_pump`) | 1 | vacuum/pressure for fluidics | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | impedance (Coulter) counting, HGB photometry | low |
| sensing | Photodiode / phototransistor / optical detector (`photodetector`) | 1 | HGB detector | medium |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 1 | vacuum/pressure | high |
| sensing | Level sensor / float switch (`level_switch`) | 1-4 | reagent/waste detection | medium |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Touchscreen digitizer (`touchscreen`) | 1 | input | medium |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | results | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → motor_driver_board → stepper_motor → precision_syringe_dilutor (motion)
- *signal*: main_controller_board → motor_driver_board (sequence)
- *signal*: main_controller_board → solenoid_valve (fluid routing)
- *material*: specimen → sample_probe → precision_syringe_dilutor → flow_cell_cuvette → waste (blood + diluent/lyse)
- *material*: reagents → tubing → solenoid_valve → flow_cell_cuvette (reagents)
- *signal*: flow_cell_cuvette → analog_frontend_board → main_controller_board (impedance pulses → cell counts)
- *signal*: led_module → flow_cell_cuvette → photodetector → analog_frontend_board (HGB absorbance)
- *signal*: main_controller_board → lcd_display (results)

### Clinical chemistry analyzer (semi-/fully automated) (`chemistry_analyzer`)
*iFixit:* Medical Device > Laboratory Equipment > Clinical Lab Equipment > Clinical Chemical Analysis

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Stepper motor (`stepper_motor`) | 1-8 | probe arm, reagent/sample trays | high |
| consumables | Reagent packs / diluent / lyse (`reagents`) | many | reagents | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | control | medium |
| control | Embedded PC / single-board computer (`sbc_cpu_module`) | 0-1 | PC/UI | high |
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 1-2 | drivers | medium |
| fluidics | Peristaltic pump head (`peristaltic_pump`) | 1 | sample aspiration (semi-auto) | high |
| fluidics | Precision syringe / dilutor module (`precision_syringe_dilutor`) | 0-2 | pipetting (auto) | medium |
| fluidics | Sample probe / needle (`sample_probe`) | 1-2 | probes | low |
| fluidics | Flow cell / cuvette / counting chamber (`flow_cell_cuvette`) | 1 | flow cell or cuvette rotor | low |
| fluidics | Solenoid valve (`solenoid_valve`) | 2-10 | wash | high |
| optics | Halogen / incandescent lamp (`halogen_lamp`) | 1 | light source (tungsten-halogen) | medium |
| optics | Optical filter / filter wheel (`optical_filter`) | 6-12 | filter wheel 340–700 nm | medium |
| optics | Lenses / condenser / collimating optics (`lens_condenser`) | 1-3 | optics | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| sensing | Photodiode / phototransistor / optical detector (`photodetector`) | 1-12 | photodiodes | medium |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | log-amp / ADC | low |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1-2 | cuvette temperature | high |
| thermal | Peltier (thermoelectric) module (`peltier_module`) | 1 | 37 °C incubation | high |
| thermal | Refrigeration compressor (hermetic) (`refrigeration_compressor`) | 0-1 | reagent cooling (auto) | medium |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 0-1 | keys | low |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | results | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → halogen_lamp (lamp power)
- *energy*: smps_ac_dc → peltier_module (thermostatting)
- *material*: specimen → sample_probe → peristaltic_pump → flow_cell_cuvette → waste (reacted sample)
- *signal*: halogen_lamp → lens_condenser → flow_cell_cuvette → optical_filter → photodetector → analog_frontend_board → main_controller_board (absorbance → concentration)
- *signal*: temperature_sensor → main_controller_board → peltier_module (37 °C control)
- *signal*: main_controller_board → lcd_display (results)

### Spectrophotometer / colorimeter (`spectrophotometer`)
*iFixit:* Medical Device > Laboratory Equipment > Analytical Instruments > Spectroscopy (also Colorimeter)

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Stepper motor (`stepper_motor`) | 1 | wavelength drive / filter wheel | high |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | measurement | medium |
| fluidics | Flow cell / cuvette / counting chamber (`flow_cell_cuvette`) | 1 | cuvette holder | low |
| optics | Halogen / incandescent lamp (`halogen_lamp`) | 1 | visible source | medium |
| optics | Analyzer photometer lamp (deuterium, tungsten, xenon) (`deuterium_tungsten_lamp`) | 0-1 | UV source | low |
| optics | Mirror / prism / beam splitter (`mirror_prism`) | 1-3 | monochromator grating/mirrors | medium |
| optics | Optical filter / filter wheel (`optical_filter`) | 0-8 | filters (colorimeter) | medium |
| optics | Lenses / condenser / collimating optics (`lens_condenser`) | 1-2 | slit/lens optics | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| sensing | Photodiode / phototransistor / optical detector (`photodetector`) | 1-2 | silicon photodiode / PMT | medium |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | amplifier/ADC | low |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | keys | low |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → halogen_lamp (lamp power)
- *signal*: halogen_lamp → mirror_prism → lens_condenser → flow_cell_cuvette → photodetector → analog_frontend_board → main_controller_board → lcd_display (transmitted light → absorbance)
- *signal*: main_controller_board → stepper_motor → mirror_prism (wavelength selection)

### Light microscope (binocular, brightfield) (`microscope`)
*iFixit:* Medical Device > Laboratory Equipment > Microscope

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| mechanical | Timing belt / pulleys / gears (`belt_gear`) | 1 | coarse/fine focus rack & pinion | medium |
| mechanical | Linear rail / guide rod and bearing (`linear_guide`) | 1-2 | stage movement | high |
| optics | LED light source / LED array (`led_module`) | 0-1 | LED illuminator | high |
| optics | Halogen / incandescent lamp (`halogen_lamp`) | 0-1 | 6 V/20 W halogen | medium |
| optics | Lenses / condenser / collimating optics (`lens_condenser`) | 1 | Abbe condenser + collector | medium |
| optics | Microscope objective (`objective_lens`) | 3-5 | 4x,10x,40x,100x oil | high |
| optics | Eyepiece / ocular (`eyepiece`) | 2 | 10x oculars | high |
| optics | Mirror / prism / beam splitter (`mirror_prism`) | 1-3 | binocular head prisms | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 0-1 | mains entry (or battery/mirror) | medium |
| power | Mains transformer (linear) (`linear_transformer`) | 0-1 | lamp transformer (halogen) | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 0-1 | LED driver supply | high |
| structure | Chassis / frame (`chassis_frame`) | 1 | stand | low |
| ui | Potentiometer (`potentiometer`) | 1 | brightness | medium |

**Flows:**
- *energy*: mains → linear_transformer → potentiometer → halogen_lamp (lamp power)
- *signal*: halogen_lamp → lens_condenser → specimen_slide → objective_lens → mirror_prism → eyepiece → user (image (light path))

### Electrocardiograph (12-lead) (`ecg`)
*iFixit:* Medical Device > Clinical Equipment > Cardiovascular Equipment > Cardiac Equipment > Electrocardiograph (ECG EKG)

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| consumables | Electrodes / defib pads / paddles (`electrode_pads`) | 10 | electrodes/bulbs/clamps | low |
| consumables | Recording paper / printer media (`recording_paper`) | 1 | paper | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | filtering, interpretation | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 1 | battery (or NiMH/SLA) | medium |
| power | Battery charger / power management board (`battery_charger_board`) | 1 | charging | low |
| power | DC/DC converter module (`dc_dc_converter`) | 1 | isolation barrier supply | medium |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | isolated 12-lead amplifier | low |
| sensing | ECG trunk cable and lead wires (`ecg_cable`) | 1 | 10-wire patient cable | medium |
| ui | Thermal printer mechanism (`thermal_printer`) | 1 | chart recorder | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | keys | low |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → dc_dc_converter → analog_frontend_board (isolated supply)
- *signal*: patient → electrode_pads → ecg_cable → analog_frontend_board → main_controller_board (biopotential)
- *signal*: main_controller_board → thermal_printer (trace printing)
- *signal*: main_controller_board → lcd_display (waveforms)

### Defibrillator / AED (`defibrillator`)
*iFixit:* Medical Device > Clinical Equipment > Cardiovascular Equipment > Cardiac Equipment > Defibrillator

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| consumables | Electrodes / defib pads / paddles (`electrode_pads`) | 1 | pads or paddles | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | control, rhythm analysis | medium |
| control | Data storage (SD card, eMMC, HDD/SSD, EEPROM) (`data_storage`) | 1 | event log | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Sealed lead-acid battery (SLA/VRLA) (`battery_sla`) | 0-1 | battery (older) | medium |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 0-1 | battery (newer) | medium |
| power | High-voltage generator / tank (`hv_generator`) | 1 | HV charging circuit (flyback) | low |
| power | High-voltage energy storage capacitor (`hv_capacitor`) | 1 | energy storage (~2–5 kV) | medium |
| power | Relay / contactor (`relay_contactor`) | 1-2 | HV discharge/dump relay | high |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | ECG via pads/leads, impedance | low |
| sensing | ECG trunk cable and lead wires (`ecg_cable`) | 0-1 | monitoring leads | medium |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Rotary encoder / knob (`rotary_encoder`) | 0-1 | energy select | high |
| ui | Push button / tactile switch (`push_button`) | 2-4 | charge/shock | medium |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | voice prompts | medium |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | event record | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → battery_sla → hv_generator → hv_capacitor (charging to kV)
- *energy*: hv_capacitor → relay_contactor → electrode_pads → patient (biphasic shock (J))
- *signal*: patient → electrode_pads → analog_frontend_board → main_controller_board (ECG + impedance)
- *signal*: main_controller_board → hv_generator (charge command)
- *signal*: push_button → main_controller_board → relay_contactor (shock command)

### Infant incubator (closed) (`infant_incubator`)
*iFixit:* Medical Device > Clinical Equipment > Infant and Fetal Care > Infant Incubator

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | AC motor (induction, shaded-pole, universal) (`ac_induction_motor`) | 0-1 | fan motor (older) | medium |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | air/skin servo control | medium |
| control | Heater/AC power driver board (triac, SSR) (`heater_driver_board`) | 1 | heater switching | medium |
| fluidics | Reservoir / tank / bottle (`fluid_reservoir`) | 1 | humidity water tray | low |
| mechanical | Casters / wheels (`casters`) | 4 | trolley | high |
| pneumatics | Air filter (inlet, HEPA, bacterial/viral) (`air_filter`) | 1 | inlet air filter | low |
| pneumatics | Solenoid valve (`solenoid_valve`) | 0-1 | O2 servo | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 2-3 | air + skin probe + safety | high |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 1 | over-temperature cutout | high |
| sensing | Humidity sensor (`humidity_sensor`) | 0-1 | RH (servo humidity) | medium |
| sensing | Oxygen sensor (galvanic cell, ultrasonic, paramagnetic) (`oxygen_sensor`) | 0-1 | O2 servo | low |
| structure | Enclosure / housing / panels (`enclosure`) | 1 | acrylic hood | low |
| thermal | Resistive heating element (cartridge, tubular, band, foil) (`heating_element`) | 1 | air heater (~200–400 W) | high |
| thermal | Cooling fan (`cooling_fan`) | 1 | circulation fan/impeller | high |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 1 | temperature displays | low |
| ui | Push button / tactile switch (`push_button`) | 3-6 | controls | medium |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → heater_driver_board → heating_element (heater power)
- *signal*: main_controller_board → heater_driver_board (PWM/relay)
- *material*: room_air → air_filter → cooling_fan → heating_element → fluid_reservoir → enclosure (warmed humidified air)
- *signal*: enclosure → temperature_sensor → main_controller_board (air temperature)
- *signal*: patient → temperature_sensor → main_controller_board (skin temperature (servo))
- *signal*: thermal_cutout → heater_driver_board (safety cutoff)

### Infant radiant warmer (`infant_warmer`)
*iFixit:* Medical Device > Clinical Equipment > Infant and Fetal Care > Infant Warmer

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | servo control | medium |
| control | Heater/AC power driver board (triac, SSR) (`heater_driver_board`) | 1 | heater switching (SSR/triac) | medium |
| mechanical | Casters / wheels (`casters`) | 4 | mobility | high |
| optics | Halogen / incandescent lamp (`halogen_lamp`) | 0-1 | exam light | medium |
| optics | LED light source / LED array (`led_module`) | 0-1 | exam light | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1 | skin probe | high |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 1 | safety | high |
| structure | Chassis / frame (`chassis_frame`) | 1 | column/bed | low |
| thermal | Radiant heater (quartz/ceramic IR) (`radiant_heater`) | 1 | quartz/ceramic IR heater (~500–800 W) | medium |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 1 | display | low |
| ui | Push button / tactile switch (`push_button`) | 3-6 | controls | medium |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → heater_driver_board → radiant_heater → patient (infrared heat)
- *signal*: patient → temperature_sensor → main_controller_board → heater_driver_board (skin-servo loop)

### Neonatal phototherapy unit (`phototherapy`)
*iFixit:* Medical Device > Clinical Equipment > Infant and Fetal Care > Infant Phototherapy

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 0-1 | timer/intensity | medium |
| control | Timer / counter module (`timer_module`) | 0-1 | hour meter | medium |
| mechanical | Articulating / spring-balanced arm (`articulating_arm`) | 0-1 | lamp positioning | medium |
| mechanical | Casters / wheels (`casters`) | 4 | stand | high |
| optics | LED light source / LED array (`led_module`) | 1-4 | blue LEDs 450–470 nm | high |
| optics | Fluorescent / UV / CCFL lamp (`fluorescent_lamp`) | 0-6 | blue tubes (older) | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Mains rocker/power switch (`mains_switch`) | 1 | on/off | low |
| thermal | Cooling fan (`cooling_fan`) | 0-1 | LED cooling | high |
| thermal | Heat sink (`heat_sink`) | 1 | LED heat sink | medium |
| ui | Potentiometer (`potentiometer`) | 0-1 | intensity | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → led_module (LED drive)
- *energy*: led_module → patient (blue light (irradiance µW/cm²/nm))
- *energy*: led_module → heat_sink → cooling_fan → room_air (waste heat)

### ICU/transport ventilator (`ventilator`)
*iFixit:* Medical Device > Clinical Equipment > Respiratory therapy > Ventilator

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| accessories | Humidifier chamber / bubble humidifier (`humidifier_chamber`) | 0-1 | heated humidifier | low |
| consumables | Patient circuit / masks / hoses (`patient_circuit`) | 1 | circuit, expiratory valve | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | ventilation modes | medium |
| control | Embedded PC / single-board computer (`sbc_cpu_module`) | 0-1 | UI | high |
| pneumatics | Blower / turbine (`blower_turbine`) | 0-1 | turbine-driven models | high |
| pneumatics | Pressure regulator (gas) (`pressure_regulator`) | 1-2 | air/O2 inlet regulators | high |
| pneumatics | Solenoid valve (`solenoid_valve`) | 1-4 | proportional inspiratory/O2 blending valves | high |
| pneumatics | Check valve / one-way valve (`check_valve`) | 2 | inlet check valves | medium |
| pneumatics | Pressure relief / safety valve (`pressure_relief_valve`) | 1 | safety valve | medium |
| pneumatics | Air filter (inlet, HEPA, bacterial/viral) (`air_filter`) | 1-2 | inlet + bacterial filters | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 1 | internal battery | medium |
| sensing | Flow sensor (mass flow, hot-wire, differential, turbine) (`flow_sensor`) | 1-2 | inspiratory/expiratory flow | medium |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 2-4 | airway pressure | high |
| sensing | Oxygen sensor (galvanic cell, ultrasonic, paramagnetic) (`oxygen_sensor`) | 1 | FiO2 | low |
| thermal | Cooling fan (`cooling_fan`) | 1 | cooling | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Touchscreen digitizer (`touchscreen`) | 0-1 | input | medium |
| ui | Rotary encoder / knob (`rotary_encoder`) | 1 | knob | high |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → blower_turbine (turbine drive)
- *material*: oxygen_supply → pressure_regulator → solenoid_valve → patient_circuit → patient (O2/air mix)
- *material*: room_air → air_filter → blower_turbine → patient_circuit (air)
- *material*: patient → patient_circuit → room_air (exhaled gas)
- *signal*: patient_circuit → flow_sensor → main_controller_board (flow)
- *signal*: patient_circuit → pressure_sensor → main_controller_board (airway pressure)
- *signal*: main_controller_board → solenoid_valve (valve control loop)
- *signal*: oxygen_sensor → main_controller_board → buzzer_speaker (FiO2 alarm)

### CPAP / BiPAP device (`cpap`)
*iFixit:* Medical Device > Clinical Equipment > Respiratory therapy > CPAP

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| accessories | Humidifier chamber / bubble humidifier (`humidifier_chamber`) | 0-1 | heated humidifier | low |
| consumables | Patient circuit / masks / hoses (`patient_circuit`) | 1 | mask/tubing | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | pressure control | medium |
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 1 | BLDC driver | medium |
| pneumatics | Blower / turbine (`blower_turbine`) | 1 | BLDC blower | high |
| pneumatics | Air filter (inlet, HEPA, bacterial/viral) (`air_filter`) | 1 | inlet filter | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 1 | pressure | high |
| sensing | Flow sensor (mass flow, hot-wire, differential, turbine) (`flow_sensor`) | 0-1 | flow (BiPAP/auto) | medium |
| thermal | Resistive heating element (cartridge, tubular, band, foil) (`heating_element`) | 0-1 | humidifier heater plate | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Push button / tactile switch (`push_button`) | 1-4 | controls | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → motor_driver_board → blower_turbine (blower drive)
- *material*: room_air → air_filter → blower_turbine → humidifier_chamber → patient_circuit → patient (pressurised air)
- *signal*: patient_circuit → pressure_sensor → main_controller_board → motor_driver_board (pressure loop)

### Anesthesia machine (continuous flow) (`anesthesia_machine`)
*iFixit:* Medical Device > Clinical Equipment > Anesthesia System

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| consumables | Patient circuit / masks / hoses (`patient_circuit`) | 1 | breathing circuit, CO2 absorber | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 0-1 | integrated ventilator | medium |
| mechanical | Casters / wheels (`casters`) | 4 | trolley | high |
| pneumatics | Pressure regulator (gas) (`pressure_regulator`) | 2-4 | cylinder/pipeline regulators | high |
| pneumatics | Flowmeter (Thorpe tube / rotameter) (`flowmeter_rotameter`) | 2-3 | O2/N2O/air flowmeters | high |
| pneumatics | Anesthetic vaporizer (`vaporizer`) | 1-2 | agent vaporizer | medium |
| pneumatics | Check valve / one-way valve (`check_valve`) | 2-4 | unidirectional valves | medium |
| pneumatics | Pressure relief / safety valve (`pressure_relief_valve`) | 1-2 | APL/relief | medium |
| pneumatics | Solenoid valve (`solenoid_valve`) | 0-2 | ventilator drive | high |
| pneumatics | Pneumatic fittings, manifolds, hoses (`pneumatic_fittings`) | many | manifold & hoses | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Sealed lead-acid battery (SLA/VRLA) (`battery_sla`) | 0-1 | backup | medium |
| sensing | Pressure switch (`pressure_switch`) | 1 | O2 failure alarm | high |
| sensing | Oxygen sensor (galvanic cell, ultrasonic, paramagnetic) (`oxygen_sensor`) | 0-1 | FiO2 | low |
| sensing | Flow sensor (mass flow, hot-wire, differential, turbine) (`flow_sensor`) | 0-1 | spirometry | medium |
| ui | Analog gauge (manometer, pressure gauge) (`analog_gauge`) | 2-4 | pressure gauges | medium |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | O2 failure whistle/alarm | medium |

**Flows:**
- *material*: oxygen_supply → pressure_regulator → flowmeter_rotameter → vaporizer → patient_circuit → patient (fresh gas + agent)
- *signal*: pressure_regulator → pressure_switch → buzzer_speaker (O2 supply failure alarm)
- *signal*: patient_circuit → analog_gauge → user (airway pressure)

### Electrosurgical unit (ESU / diathermy) (`electrosurgical_unit`)
*iFixit:* Medical Device > Surgical Equipment > Electrosurgical Generator

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| consumables | Electrodes / defib pads / paddles (`electrode_pads`) | 1 | neutral plate, pencil | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | mode/power control | medium |
| electronics | RF power stage (electrosurgery) (`rf_generator_board`) | 1 | RF power stage | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Isolation / toroidal transformer (`isolation_transformer`) | 1 | output transformer (isolated) | medium |
| power | Relay / contactor (`relay_contactor`) | 1-3 | output switching | high |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 1 | return-electrode monitoring (REM) | low |
| thermal | Cooling fan (`cooling_fan`) | 1 | cooling | high |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 1 | power display | low |
| ui | Push button / tactile switch (`push_button`) | 4-8 | controls | medium |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | activation tone | medium |
| ui | Foot switch / foot pedal (`foot_switch`) | 1 | cut/coag foot pedal | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → rf_generator_board → isolation_transformer → electrode_pads → patient (RF current (300 kHz–4 MHz))
- *signal*: patient → electrode_pads → analog_frontend_board → main_controller_board (return-electrode contact quality)
- *signal*: main_controller_board → rf_generator_board (power/mode)

### Diagnostic ultrasound scanner (`ultrasound_scanner`)
*iFixit:* Medical Device > Medical Imaging > Ultrasound

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Embedded PC / single-board computer (`sbc_cpu_module`) | 1 | image processing | high |
| control | Data storage (SD card, eMMC, HDD/SSD, EEPROM) (`data_storage`) | 1 | image storage | medium |
| electronics | Ultrasound beamformer / transmit-receive board (`ultrasound_beamformer`) | 1 | TX/RX | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 0-1 | portable models | medium |
| sensing | Ultrasound probe/transducer (`ultrasound_transducer`) | 1-3 | probes | high |
| thermal | Cooling fan (`cooling_fan`) | 1-4 | cooling | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | monitor | high |
| ui | Touchscreen digitizer (`touchscreen`) | 0-1 | input | medium |
| ui | Rotary encoder / knob (`rotary_encoder`) | 2-8 | gain/depth knobs | high |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | console | low |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | video printer | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → ultrasound_beamformer → ultrasound_transducer → patient (acoustic pulses)
- *signal*: patient → ultrasound_transducer → ultrasound_beamformer → sbc_cpu_module → lcd_display (echoes → image)

### General radiography X-ray system (`xray_general`)
*iFixit:* Medical Device > Medical Imaging > X-Ray

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | AC motor (induction, shaded-pole, universal) (`ac_induction_motor`) | 0-1 | rotating anode stator | medium |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | exposure control (kV, mA, ms) | medium |
| mechanical | Ball/roller bearing (`bearing`) | 2-4 | column/stand | high |
| optics | X-ray tube insert and housing (`xray_tube`) | 1 | tube insert/housing | low |
| optics | X-ray collimator (`collimator`) | 1 | beam limitation + light | low |
| optics | Halogen / incandescent lamp (`halogen_lamp`) | 0-1 | collimator light | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains (often 3-phase) | medium |
| power | Relay / contactor (`relay_contactor`) | 1-3 | mains contactor | high |
| power | High-voltage generator / tank (`hv_generator`) | 1 | HV generator/tank | low |
| sensing | X-ray image receptor (flat panel / CR cassette / film cassette) (`xray_detector`) | 1 | film/CR/DR receptor | low |
| structure | Chassis / frame (`chassis_frame`) | 1 | tube stand/column | low |
| ui | Push button / tactile switch (`push_button`) | 2 | prep/expose hand switch | medium |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 1 | kV/mAs display | low |

**Flows:**
- *energy*: mains → mains_inlet_iec → relay_contactor → hv_generator → xray_tube (kV/mA)
- *signal*: main_controller_board → hv_generator (exposure parameters)
- *energy*: xray_tube → collimator → patient → xray_detector (X-ray beam)
- *signal*: xray_detector → image_processor (image)

### Automatic blood pressure monitor (NIBP) (`bp_monitor`)
*iFixit:* Medical Device > Clinical Equipment > Blood Pressure Monitor

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | oscillometric algorithm | medium |
| pneumatics | Diaphragm vacuum/air pump (`diaphragm_air_pump`) | 1 | cuff pump | high |
| pneumatics | Solenoid valve (`solenoid_valve`) | 1-2 | deflation/dump valves | high |
| power | NiMH / NiCd battery pack (`battery_nimh`) | 0-1 | AA cells or adapter | low |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 0-1 | adapter | high |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 1 | cuff pressure | high |
| sensing | NIBP cuff and hose (`nibp_cuff_hose`) | 1 | cuff | medium |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | segment LCD | high |
| ui | Push button / tactile switch (`push_button`) | 1-3 | controls | medium |

**Flows:**
- *material*: battery_nimh → main_controller_board → diaphragm_air_pump → nibp_cuff_hose → patient (cuff inflation)
- *signal*: nibp_cuff_hose → pressure_sensor → main_controller_board → lcd_display (oscillations → SYS/DIA)

### Nebulizer (compressor or mesh) (`nebulizer`)
*iFixit:* Medical Device > Clinical Equipment > Respiratory therapy > Nebulizer

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Piezo / ultrasonic transducer (mesh, nebulizer, scaler) (`piezo_transducer`) | 0-1 | mesh/ultrasonic | low |
| consumables | Patient circuit / masks / hoses (`patient_circuit`) | 1 | nebulizer cup, mask | low |
| pneumatics | Oil-less piston compressor (`oilless_compressor`) | 0-1 | piston compressor (jet type) | high |
| pneumatics | Air filter (inlet, HEPA, bacterial/viral) (`air_filter`) | 1 | inlet filter | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains | medium |
| power | Mains rocker/power switch (`mains_switch`) | 1 | switch | low |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 1 | motor thermal protection | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → oilless_compressor (motor drive)
- *material*: room_air → air_filter → oilless_compressor → patient_circuit → patient (aerosolised medication)

### Dental chair and unit (`dental_unit`)
*iFixit:* Medical Device > Clinical Equipment > Dental

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Linear actuator (electric) (`linear_actuator`) | 0-2 | chair lift/back (electric) | high |
| actuation | Brushed DC motor (`dc_motor_brushed`) | 0-1 | micromotor | high |
| actuation | Piezo / ultrasonic transducer (mesh, nebulizer, scaler) (`piezo_transducer`) | 0-1 | ultrasonic scaler | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | chair/instrument control | medium |
| fluidics | Reservoir / tank / bottle (`fluid_reservoir`) | 1 | clean water bottle | low |
| mechanical | Hydraulic pump / cylinder (`hydraulic_pump_cylinder`) | 0-1 | chair lift (hydraulic) | medium |
| optics | LED light source / LED array (`led_module`) | 1 | operating light | high |
| pneumatics | Solenoid valve (`solenoid_valve`) | 4-10 | air/water to handpieces | high |
| pneumatics | Pressure regulator (gas) (`pressure_regulator`) | 1-2 | air/water regulators | high |
| pneumatics | Pneumatic fittings, manifolds, hoses (`pneumatic_fittings`) | many | tubing/blocks | medium |
| pneumatics | Diaphragm vacuum/air pump (`diaphragm_air_pump`) | 0-1 | saliva ejector/suction | high |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains | medium |
| power | Mains transformer (linear) (`linear_transformer`) | 1 | 24 V supply | medium |
| ui | Analog gauge (manometer, pressure gauge) (`analog_gauge`) | 1 | air pressure | medium |
| ui | Push button / tactile switch (`push_button`) | several | foot control/panel | medium |
| ui | Foot switch / foot pedal (`foot_switch`) | 1 | foot control | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → linear_transformer → main_controller_board (low-voltage supply)
- *material*: compressed_air → pressure_regulator → solenoid_valve → handpiece → patient (drive air & coolant water)
- *energy*: main_controller_board → linear_actuator (chair motion)

### Operating / examination lamp (`operating_lamp`)
*iFixit:* Medical Device > Surgical Equipment > Surgical Lighting (also Clinical Equipment > Medical Exam Lighting)

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| mechanical | Articulating / spring-balanced arm (`articulating_arm`) | 1 | spring arm | medium |
| mechanical | Gas spring / spring (`gas_spring`) | 0-2 | arm balance | high |
| optics | LED light source / LED array (`led_module`) | 0-many | LED arrays | high |
| optics | Halogen / incandescent lamp (`halogen_lamp`) | 0-2 | halogen bulbs (older) | medium |
| optics | Lenses / condenser / collimating optics (`lens_condenser`) | 1 | reflector/optics | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 0-1 | LED driver | high |
| power | Mains transformer (linear) (`linear_transformer`) | 0-1 | halogen transformer | medium |
| thermal | Cooling fan (`cooling_fan`) | 0-1 | cooling | high |
| thermal | Heat sink (`heat_sink`) | 1 | LED heat sink | medium |
| ui | Potentiometer (`potentiometer`) | 0-1 | dimmer | medium |
| ui | Push button / tactile switch (`push_button`) | 0-4 | controls | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → led_module (LED drive)
- *energy*: led_module → lens_condenser → surgical_field (light (lux, CCT))

### Electric hospital bed (`hospital_bed_electric`)
*iFixit:* Medical Device > Medical Furniture > Hospital Beds and Mattresses

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Linear actuator (electric) (`linear_actuator`) | 2-4 | height/back/knee actuators | high |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | control box | medium |
| mechanical | Casters / wheels (`casters`) | 4 | central-brake casters | high |
| mechanical | Gas spring / spring (`gas_spring`) | 0-2 | CPR release | high |
| power | Mains power cord (`power_cord`) | 1 | mains | low |
| power | Mains transformer (linear) (`linear_transformer`) | 1 | control box transformer (24 V) | medium |
| power | Sealed lead-acid battery (SLA/VRLA) (`battery_sla`) | 0-1 | emergency battery | medium |
| sensing | Microswitch / door interlock / limit switch (`microswitch`) | 2-8 | limit switches | high |
| structure | Chassis / frame (`chassis_frame`) | 1 | frame | low |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 1 | hand-set/pendant | low |

**Flows:**
- *energy*: mains → power_cord → linear_transformer → main_controller_board → linear_actuator (24 V DC motor power)
- *signal*: membrane_keypad → main_controller_board (commands)

### Vaccine refrigerator / cold box (compressor or solar direct-drive) (`vaccine_refrigerator`)
*iFixit:* Medical Device > Laboratory Equipment > General Lab Equipment > Laboratory Refrigerator and Freezer

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Motor driver board (stepper/DC/BLDC) (`motor_driver_board`) | 0-1 | DC compressor controller | medium |
| control | Temperature controller (PID, panel-mount) (`temperature_controller_pid`) | 0-1 | thermostat | high |
| mechanical | Gasket / seal / O-ring (`gasket_seal`) | 1 | door seal | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 0-1 | mains | medium |
| power | Voltage stabilizer / AVR (`voltage_stabilizer_avr`) | 0-1 | stabilizer | medium |
| power | Sealed lead-acid battery (SLA/VRLA) (`battery_sla`) | 0-1 | solar battery (battery-based) | medium |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 0-1 | mechanical thermostat | high |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1-2 | cabinet + logger | high |
| sensing | Temperature data logger (30-day / USB) (`data_logger`) | 1 | 30-day temperature logger | medium |
| thermal | Refrigeration compressor (hermetic) (`refrigeration_compressor`) | 1 | compressor (AC or DC Danfoss/Secop BD) | medium |
| thermal | Condenser / evaporator coil (`heat_exchanger_coil`) | 2 | condenser/evaporator | low |
| thermal | Thermal insulation (`thermal_insulation`) | 1 | cabinet insulation, ice lining | low |
| thermal | Cooling fan (`cooling_fan`) | 0-1 | condenser fan | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → refrigeration_compressor (compressor drive)
- *energy*: refrigeration_compressor → heat_exchanger_coil → room_air (heat rejection)
- *signal*: temperature_sensor → temperature_controller_pid → refrigeration_compressor (2–8 °C control)

### Laboratory water bath (`water_bath`)
*iFixit:* Medical Device > Laboratory Equipment > Temperature Control > Water Bath

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Temperature controller (PID, panel-mount) (`temperature_controller_pid`) | 1 | PID controller | high |
| fluidics | Circulation / water pump (`circulation_pump`) | 0-1 | circulator | medium |
| fluidics | Reservoir / tank / bottle (`fluid_reservoir`) | 1 | tank | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains | medium |
| power | Solid-state relay (SSR) (`solid_state_relay`) | 0-1 | heater switching | high |
| power | Relay / contactor (`relay_contactor`) | 0-1 | heater switching | high |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1 | PT100/NTC | high |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 1 | over-temperature/dry-boil | high |
| thermal | Resistive heating element (cartridge, tubular, band, foil) (`heating_element`) | 1 | immersion/underfloor heater | high |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 0-1 | display | low |

**Flows:**
- *energy*: mains → mains_inlet_iec → solid_state_relay → heating_element → fluid_reservoir (heat)
- *signal*: fluid_reservoir → temperature_sensor → temperature_controller_pid → solid_state_relay (PID loop)

### Laboratory incubator / drying oven (`lab_incubator`)
*iFixit:* Medical Device > Laboratory Equipment > General Lab Equipment > Laboratory Incubator (also Laboratory Oven)

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Temperature controller (PID, panel-mount) (`temperature_controller_pid`) | 1 | controller | high |
| mechanical | Gasket / seal / O-ring (`gasket_seal`) | 1 | door seal | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains | medium |
| power | Solid-state relay (SSR) (`solid_state_relay`) | 0-1 | heater switching | high |
| power | Relay / contactor (`relay_contactor`) | 0-1 | heater switching | high |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 1 | sensor | high |
| sensing | Thermostat / thermal cutout (bimetal) (`thermal_cutout`) | 1 | over-temp | high |
| thermal | Resistive heating element (cartridge, tubular, band, foil) (`heating_element`) | 1-2 | heaters | high |
| thermal | Cooling fan (`cooling_fan`) | 0-1 | air circulation | high |
| thermal | Thermal insulation (`thermal_insulation`) | 1 | insulation | low |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 0-1 | display | low |

**Flows:**
- *energy*: mains → mains_inlet_iec → solid_state_relay → heating_element (heat)
- *signal*: temperature_sensor → temperature_controller_pid → solid_state_relay (control loop)

### Blood glucose meter (point-of-care) (`glucometer`)
*iFixit:* Medical Device > Clinical Equipment > Blood Glucose Monitor

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | amperometric measurement | medium |
| power | Coin/RTC backup battery (`coin_cell_rtc`) | 1-2 | CR2032 cells | low |
| sensing | Analog front-end / sensor board (isolated) (`analog_frontend_board`) | 0-1 | potentiostat (often on main board) | low |
| structure | Enclosure / housing / panels (`enclosure`) | 1 | housing | low |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | segment LCD | high |
| ui | Push button / tactile switch (`push_button`) | 1-3 | buttons | medium |

**Flows:**
- *energy*: coin_cell_rtc → main_controller_board (power)
- *signal*: specimen → test_strip → analog_frontend_board → main_controller_board → lcd_display (enzymatic current → mg/dL)

### Fetal Doppler / CTG monitor (`fetal_monitor`)
*iFixit:* Medical Device > Clinical Equipment > Infant and Fetal Care > Fetal Monitor and Transducer

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | FHR processing | medium |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains entry, fuse, EMI filtering | medium |
| power | Switch-mode power supply (AC/DC) (`smps_ac_dc`) | 1 | low-voltage DC rails | high |
| power | Lithium-ion / LiPo battery pack (`battery_liion`) | 0-1 | battery | medium |
| sensing | Doppler/CTG transducer (`doppler_transducer`) | 1-2 | US transducer (1–2 MHz) | medium |
| sensing | Pressure sensor / transducer (`pressure_sensor`) | 0-1 | TOCO transducer | high |
| ui | LCD/TFT display panel (`lcd_display`) | 1 | display | high |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | heart sound | medium |
| ui | Thermal printer mechanism (`thermal_printer`) | 0-1 | CTG trace | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → smps_ac_dc → doppler_transducer → patient (ultrasound)
- *signal*: patient → doppler_transducer → main_controller_board → buzzer_speaker (Doppler shift → FHR + audio)

### Operating table (hydraulic/electro-hydraulic) (`operating_table`)
*iFixit:* Medical Device > Surgical Equipment > Operating Table

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Solenoid valve (`solenoid_valve`) | 0-8 | hydraulic valves | high |
| actuation | Linear actuator (electric) (`linear_actuator`) | 0-4 | electric versions | high |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 0-1 | control | medium |
| mechanical | Hydraulic pump / cylinder (`hydraulic_pump_cylinder`) | 1-6 | pump + cylinders | medium |
| mechanical | Casters / wheels (`casters`) | 4 | base | high |
| power | Mains power cord (`power_cord`) | 0-1 | mains | low |
| power | Sealed lead-acid battery (SLA/VRLA) (`battery_sla`) | 0-1 | battery | medium |
| structure | Chassis / frame (`chassis_frame`) | 1 | frame/column | low |
| ui | Membrane keypad / front-panel overlay (`membrane_keypad`) | 0-1 | hand pendant | low |

**Flows:**
- *energy*: mains → power_cord → main_controller_board → hydraulic_pump_cylinder (hydraulic pressure)
- *signal*: membrane_keypad → main_controller_board → solenoid_valve (movement commands)

### Oxygen regulator / flowmeter / humidifier (`oxygen_flowmeter_regulator`)
*iFixit:* Medical Device > Clinical Equipment > Regulator; Respiratory therapy > Flowmeter

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| accessories | Humidifier chamber / bubble humidifier (`humidifier_chamber`) | 1 | bubble humidifier | low |
| mechanical | Gasket / seal / O-ring (`gasket_seal`) | 1 | bodok seal | low |
| pneumatics | Pressure regulator (gas) (`pressure_regulator`) | 1 | cylinder regulator | high |
| pneumatics | Flowmeter (Thorpe tube / rotameter) (`flowmeter_rotameter`) | 1 | Thorpe tube | high |
| pneumatics | Pneumatic fittings, manifolds, hoses (`pneumatic_fittings`) | 1-3 | pin-index/BS 341/DISS connections | medium |
| ui | Analog gauge (manometer, pressure gauge) (`analog_gauge`) | 1 | content gauge | medium |

**Flows:**
- *material*: oxygen_supply → pressure_regulator → flowmeter_rotameter → humidifier_chamber → patient (O2 at set L/min)
- *signal*: pressure_regulator → analog_gauge → user (cylinder pressure)

### UPS / voltage stabilizer for medical equipment (`ups_power`)
*iFixit:* Medical Device > Medical Support Equipment > UPS and Power Control

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | input | medium |
| power | Voltage stabilizer / AVR (`voltage_stabilizer_avr`) | 0-1 | AVR | medium |
| power | UPS inverter/charger board (`ups_inverter_board`) | 1 | inverter/charger | medium |
| power | Sealed lead-acid battery (SLA/VRLA) (`battery_sla`) | 1-many | batteries | medium |
| power | Relay / contactor (`relay_contactor`) | 1-3 | transfer relays | high |
| power | Mains transformer (linear) (`linear_transformer`) | 0-1 | inverter transformer | medium |
| thermal | Cooling fan (`cooling_fan`) | 1 | cooling | high |
| ui | LED 7-segment / indicator display (`led_7seg_display`) | 0-1 | status | low |
| ui | Buzzer / speaker / alarm transducer (`buzzer_speaker`) | 1 | alarms | medium |

**Flows:**
- *energy*: mains → mains_inlet_iec → ups_inverter_board → battery_sla (charging)
- *energy*: battery_sla → ups_inverter_board → relay_contactor → load (backup AC output)

### Ultrasonic cleaner (`ultrasonic_cleaner`)
*iFixit:* Medical Device > Clinical Equipment > Sterilization (Branson/Sonicor Ultrasonic Cleaner)

| Subsystem | Part class | Qty | Role | Salvage |
|---|---|---|---|---|
| actuation | Piezo / ultrasonic transducer (mesh, nebulizer, scaler) (`piezo_transducer`) | 2-6 | transducers (~40 kHz) | low |
| control | Main controller board (MCU/CPU) (`main_controller_board`) | 1 | generator/timer | medium |
| control | Timer / counter module (`timer_module`) | 0-1 | timer | medium |
| fluidics | Reservoir / tank / bottle (`fluid_reservoir`) | 1 | stainless tank | low |
| power | Mains inlet (IEC connector, fuse drawer, EMI filter) (`mains_inlet_iec`) | 1 | mains | medium |
| sensing | Temperature sensor (NTC, PT100/PT1000, thermocouple) (`temperature_sensor`) | 0-1 | sensor | high |
| thermal | Resistive heating element (cartridge, tubular, band, foil) (`heating_element`) | 0-1 | bath heater | high |

**Flows:**
- *energy*: mains → mains_inlet_iec → main_controller_board → piezo_transducer → fluid_reservoir (ultrasonic cavitation)

## 5. Generic part-class library (150 classes)

Salvage value: **high** means widely reusable across devices or in generic repair (fans, steppers, solenoid valves, SMPS, PID controllers, casters). **medium** means reusable within the same family or with care. **low** means model-specific, a consumable, or unsafe to reuse.


### power

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `mains_inlet_iec` | Mains inlet (IEC connector, fuse drawer, EMI filter) | connector type (C14/C20); current rating A; fuse rating & type (T/F); integrated EMI filter y/n | medium | Check earth continuity before reuse; replace fuses only with same rating/type. |
| `power_cord` | Mains power cord | plug type (C/E/F/G); conductor cross-section mm²; length m; hospital-grade y/n | low | Discard if insulation cracked; verify protective earth. |
| `fuse` | Fuse / fuse holder | rating A; type (T slow / F fast); size (5x20, 6.3x32); voltage rating | low | Never bypass or up-rate; a blown fuse signals a downstream fault. |
| `mains_switch` | Mains rocker/power switch | poles (SP/DP); current rating; illuminated y/n | low | Double-pole switches are required on Class I medical devices. |
| `emi_filter` | EMI/line filter module | current rating; leakage current µA; topology | medium | Y-capacitors raise leakage current; use medical-grade (low-leakage) filters in patient devices. |
| `smps_ac_dc` | Switch-mode power supply (AC/DC) | input range V; output voltage(s) V; power W; medical rating (IEC 60601, 2xMOPP); form factor/footprint | high | Primary bulk capacitor holds ~400 V DC after unplugging: wait/discharge before touching. Only medical-rated (2xMOPP) units for patient-connected devices. |
| `linear_transformer` | Mains transformer (linear) | primary V (110/220/240, taps); secondary V/A; VA rating; frame/core type | medium | Confirm primary tap matches 220–240 V local mains; heavy—secure mounting. |
| `isolation_transformer` | Isolation / toroidal transformer | VA rating; primary/secondary V; leakage current | medium | Medical isolation transformers limit leakage; test insulation before reuse. |
| `dc_dc_converter` | DC/DC converter module | input range V; output V; power W; isolated y/n; isolation kV | medium | Isolated converters in patient front-ends define the patient isolation barrier—replace like for like. |
| `battery_charger_board` | Battery charger / power management board | chemistry supported; charge current; input V | low | Mismatched chargers overcharge cells (fire, venting). |
| `battery_sla` | Sealed lead-acid battery (SLA/VRLA) | voltage V; capacity Ah; terminal type (F1/F2); dimensions mm; manufacture date | medium | Contains sulfuric acid and lead; test capacity before reuse; recycle properly. |
| `battery_liion` | Lithium-ion / LiPo battery pack | chemistry (Li-ion/LiFePO4/LiPo); nominal V; capacity mAh; cell config (e.g. 3S2P); BMS/fuel-gauge IC; connector | medium | Fire risk: never puncture, crush or short; discard swollen packs; transport rules (UN38.3) apply. |
| `battery_nimh` | NiMH / NiCd battery pack | voltage V; capacity mAh; cell size (AA/SC); connector | low | NiCd contains cadmium (toxic); recycle. |
| `coin_cell_rtc` | Coin/RTC backup battery | type (CR2032 etc.); soldered or socketed | low | Removing it may erase configuration/calibration in some devices—record settings first. |
| `voltage_stabilizer_avr` | Voltage stabilizer / AVR | input range V; output V; VA rating; topology (relay/servo) | medium | Internal autotransformer carries mains; servo types have moving parts. |
| `ups_inverter_board` | UPS inverter/charger board | VA rating; battery bus V; waveform (sine/modified) | medium | Can output mains voltage from batteries even when unplugged. |
| `relay_contactor` | Relay / contactor | coil voltage (AC/DC); contact rating A; contact form (SPDT, DPDT, NO); footprint | high | Mains-rated contacts; verify coil voltage before installing. |
| `solid_state_relay` | Solid-state relay (SSR) | control voltage; load current A; load voltage; zero-cross y/n; heatsink required | high | SSRs fail short (heater stuck on)—always pair with an independent thermal cutout. |
| `motor_capacitor` | Motor start/run capacitor | capacitance µF; voltage rating VAC; type (run/start) | medium | Can hold charge—discharge before handling. |
| `hv_generator` | High-voltage generator / tank | output kV; mA; power kW; frequency (HF/line); oil-filled y/n | low | LETHAL voltages; oil may contain PCBs in old units; only trained personnel. |
| `hv_capacitor` | High-voltage energy storage capacitor | capacitance µF; voltage kV; energy J | medium | LETHAL stored energy (defibrillators 2–5 kV); discharge with proper resistor and verify with meter; never short-circuit. |

### electronics

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `main_controller_board` | Main controller board (MCU/CPU) | board part number; MCU/CPU part number; firmware version; supply rails; connectors | medium | Holds device configuration/calibration; usually model-specific. May store patient data—wipe. |
| `sbc_cpu_module` | Embedded PC / single-board computer | CPU; RAM; storage; OS; interfaces (LVDS, USB, Ethernet) | high | May contain patient data (wipe before reuse); licensed software. |
| `analog_frontend_board` | Analog front-end / sensor board (isolated) | channels; isolation barrier; ADC resolution; sensor type | low | Defines patient isolation; replacements must keep isolation and leakage limits. |
| `motor_driver_board` | Motor driver board (stepper/DC/BLDC) | driver IC (A4988, DRV8825, TMC); motor type; current A; supply V; control interface (step/dir, PWM) | medium | Heatsinks can be hot; never disconnect motors while powered. |
| `heater_driver_board` | Heater/AC power driver board (triac, SSR) | load W; switching (triac/SSR/relay); control signal | medium | Mains-live components on board. |
| `rf_generator_board` | RF power stage (electrosurgery) | output power W; frequency kHz; modes (cut/coag) | low | RF burns; high voltage; isolated output must be preserved. |
| `ultrasound_beamformer` | Ultrasound beamformer / transmit-receive board | channels; TX voltage; probe connector | low | TX pulse voltages ~±100 V. |
| `temperature_controller_pid` | Temperature controller (PID, panel-mount) | panel size (48x48 etc.); input (K, PT100, NTC); output (relay/SSR/4-20 mA); supply V | high | Standalone controllers are very reusable; keep an independent over-temperature cutout. |
| `timer_module` | Timer / counter module | range; supply V; output contact | medium | — |
| `comm_module` | Communication module (RS232, USB, Ethernet, Wi-Fi, BT) | interface; chipset; connector | low | Wi-Fi/BT modules may hold credentials. |
| `data_storage` | Data storage (SD card, eMMC, HDD/SSD, EEPROM) | type; capacity; interface | medium | Contains patient data—wipe or destroy (GDPR / local data laws). |
| `thermal_printer` | Thermal printer mechanism | paper width mm; interface; supply V; head resolution dpi | high | Head gets hot; cutter blades. |
| `cooling_fan` | Cooling fan | size mm (40/60/80/92/120); voltage V; current A; airflow CFM; bearing type; connector/pins (2/3/4) | high | Dust can carry biological contamination—clean/disinfect. |
| `buzzer_speaker` | Buzzer / speaker / alarm transducer | type (piezo/magnetic/speaker); voltage; impedance Ω; SPL dB | medium | Alarm sound level is a safety function—don't substitute a quieter part. |
| `cable_harness` | Internal cable harness / connectors | connector family (JST, Molex, ribbon); pin count; length | medium | — |
| `pcb_passive_components` | Discrete components (capacitors, MOSFETs, regulators, ICs) | part number; package; rating | medium | Electrolytic capacitors age; recover only from boards from known-good devices. |

### ui

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `lcd_display` | LCD/TFT display panel | diagonal inch; resolution; interface (LVDS, RGB, SPI, MIPI); backlight (LED/CCFL); panel part number | high | CCFL backlights contain mercury. |
| `character_lcd` | Character / segment LCD module | format (16x2, 20x4); controller (HD44780); backlight | high | — |
| `led_7seg_display` | LED 7-segment / indicator display | digits; colour; common anode/cathode | low | — |
| `ccfl_inverter` | CCFL backlight inverter | input V; output (kV AC); lamp count | low | ~1 kV AC output; lamps contain mercury. |
| `touchscreen` | Touchscreen digitizer | type (resistive/capacitive); size; controller interface | medium | Disinfect; glass cuts. |
| `membrane_keypad` | Membrane keypad / front-panel overlay | key count; connector; tail length | low | Usually model-specific. |
| `push_button` | Push button / tactile switch | type (momentary/latching); rating; mounting | medium | — |
| `rotary_encoder` | Rotary encoder / knob | pulses per rev; push switch y/n; shaft type | high | — |
| `potentiometer` | Potentiometer | resistance Ω; taper (lin/log); shaft; turns | medium | — |
| `indicator_lamp` | Indicator LED / pilot lamp | colour; voltage; mounting size mm | low | — |
| `analog_gauge` | Analog gauge (manometer, pressure gauge) | range; units; connection thread; accuracy class | medium | Mercury sphygmomanometers/thermometers: handle as hazardous waste (Minamata Convention). |
| `foot_switch` | Foot switch / foot pedal | pedals; type (pneumatic/electric); connector; IP rating (IPX8) | high | Surgical foot switches must be liquid-proof. |
| `hour_meter` | Hour meter | voltage; display type | medium | — |

### sensors

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `temperature_sensor` | Temperature sensor (NTC, PT100/PT1000, thermocouple) | type; R25 / class / thermocouple type; range °C; probe form | high | Patient temperature probes must be matched to the monitor's curve (e.g. YSI 400). |
| `thermal_cutout` | Thermostat / thermal cutout (bimetal) | trip temperature °C; reset (auto/manual); rating A | high | An independent safety cutout—never bypass. |
| `thermal_fuse` | Thermal fuse (one-shot) | cutoff °C; rating A | low | Single-use safety device; replace with identical rating. |
| `pressure_sensor` | Pressure sensor / transducer | range (kPa, mmHg, cmH2O); type (gauge/abs/diff); output (mV, V, I2C); port size | high | Re-calibrate after transplant; blood-pressure transducers that touched blood are single-use. |
| `pressure_switch` | Pressure switch | set point; adjustable y/n; contact rating; port thread | high | — |
| `flow_sensor` | Flow sensor (mass flow, hot-wire, differential, turbine) | range L/min; gas; principle; output | medium | Patient-circuit flow sensors may be contaminated—disinfect. |
| `oxygen_sensor` | Oxygen sensor (galvanic cell, ultrasonic, paramagnetic) | principle; range %; output mV; expiry/life | low | Galvanic cells contain lead and KOH electrolyte; expire ~1–2 years. |
| `level_switch` | Level sensor / float switch | type (float, conductive, optical); contact; media | medium | — |
| `photodetector` | Photodiode / phototransistor / optical detector | spectral range nm; package; active area | medium | — |
| `optical_interrupter` | Optical slot/reflective interrupter, encoder disk | slot width; output type; supply V | high | — |
| `hall_sensor` | Hall-effect / tachometer sensor | type (switch/linear); supply V | high | — |
| `microswitch` | Microswitch / door interlock / limit switch | rating A; actuator type; form (SPDT) | high | Door interlocks (autoclave, centrifuge) are safety-critical. |
| `load_cell` | Load cell / strain gauge | capacity kg; sensitivity mV/V; type (beam/S/platform) | medium | — |
| `air_bubble_detector` | Air-in-line (ultrasonic bubble) detector | tubing OD; sensitivity µL | low | Safety-critical in infusion; model-specific. |
| `humidity_sensor` | Humidity sensor | range %RH; output; accuracy | medium | — |
| `spo2_probe` | SpO2 probe and extension cable | connector (DB9/Nellcor/Masimo); LED technology; adult/paed/neonate | medium | Compatibility is technology-specific (Nellcor vs Masimo vs generic); disinfect. |
| `ecg_cable` | ECG trunk cable and lead wires | lead count (3/5/10/12); connector; defib-proof y/n; IEC/AHA colours | medium | Use defibrillation-proof cables on monitors; disinfect. |
| `nibp_cuff_hose` | NIBP cuff and hose | cuff size; connector type; single/double tube | medium | Disinfect between patients. |
| `ultrasound_transducer` | Ultrasound probe/transducer | type (convex, linear, phased, endocavity); centre frequency MHz; connector; element count | high | Inspect lens for cracks (electrical leakage); high-level disinfection for endocavity. |
| `xray_detector` | X-ray image receptor (flat panel / CR cassette / film cassette) | size; pixel pitch; interface | low | Very fragile; model-locked. |
| `doppler_transducer` | Doppler/CTG transducer | frequency MHz; connector | medium | — |
| `data_logger` | Temperature data logger (30-day / USB) | range; interval; alarm thresholds | medium | Vaccine cold-chain loggers are WHO PQS-qualified. |

### actuators

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `stepper_motor` | Stepper motor | frame size (NEMA 8/11/14/17/23); step angle °; rated current A/phase; voltage V; holding torque N·cm; shaft (D-cut, diameter mm, length); wires (4/6/8) | high | — |
| `dc_motor_brushed` | Brushed DC motor | voltage V; no-load rpm; stall current A; shaft diameter; can size | high | — |
| `bldc_motor` | Brushless DC motor | voltage V; Kv / rpm; poles; sensors (hall/sensorless); driver | medium | — |
| `gear_motor` | Gearmotor (DC/AC with gearbox) | voltage V; output rpm; gear ratio; torque N·m | high | — |
| `ac_induction_motor` | AC motor (induction, shaded-pole, universal) | voltage/frequency; power W; rpm; capacitor µF; mounting | medium | Heavy; capacitor-run motors need correct capacitor. |
| `linear_actuator` | Linear actuator (electric) | stroke mm; force N; voltage V; speed mm/s; limit switches | high | Pinch hazard; pairs with control box and hand-set. |
| `solenoid_valve` | Solenoid valve | coil voltage (12/24 VDC, 230 VAC); NC/NO; orifice mm; pressure range; media (air, O2, water, steam); ports (1/8", 1/4" BSP) | high | Oxygen service: must be oxygen-clean (no oil/grease)—fire risk. |
| `solenoid_actuator` | Solenoid (linear plunger) | voltage; stroke; force; duty cycle | medium | — |
| `pinch_valve` | Pinch valve | tubing OD; NC/NO; voltage | medium | — |
| `piezo_transducer` | Piezo / ultrasonic transducer (mesh, nebulizer, scaler) | frequency kHz; drive voltage; diameter | low | — |

### fluidics

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `peristaltic_pump` | Peristaltic pump head | rollers; tubing ID/wall mm; flow range mL/min; motor (stepper/DC); mounting | high | Previous fluid may be biohazardous; replace tubing. |
| `diaphragm_liquid_pump` | Diaphragm liquid pump | voltage; flow mL/min; head pressure; media compatibility | high | Decontaminate before reuse. |
| `circulation_pump` | Circulation / water pump | voltage; flow L/min; head m; temperature rating | medium | — |
| `syringe_drive` | Syringe drive (lead screw, half-nut, plunger clamp) | lead screw pitch mm; stroke mm; syringe sizes supported | medium | — |
| `precision_syringe_dilutor` | Precision syringe / dilutor module | volume µL; resolution; valve type | medium | Reagent residues; biohazard. |
| `tubing` | Tubing (silicone, PVC, PU, PTFE) | material; ID/OD mm; length; pressure rating | low | Single-use when patient- or sample-contacting. |
| `check_valve` | Check valve / one-way valve | cracking pressure; port size; material | medium | — |
| `rotary_shear_valve` | Multi-port / rotary valve | ports; actuation; media | low | Model-specific in analyzers. |
| `sample_probe` | Sample probe / needle | length; ID; coating; level-sense y/n | low | Sharps + biohazard. |
| `flow_cell_cuvette` | Flow cell / cuvette / counting chamber | path length mm; material (quartz, glass, plastic); volume | low | Biohazard; fragile. |
| `fluid_reservoir` | Reservoir / tank / bottle | volume L; material; ports | low | Waste containers are biohazard. |
| `liquid_filter` | Liquid filter / strainer | micron rating; connection | low | — |

### pneumatics

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `oilless_compressor` | Oil-less piston compressor | flow L/min; max pressure bar; voltage/Hz; power W; heads (single/twin); make/model (Thomas, Gast) | high | Hot after running; rebuild kits (cups, valves) restore performance. |
| `diaphragm_air_pump` | Diaphragm vacuum/air pump | flow L/min; max vacuum kPa / pressure; voltage; power | high | Suction pumps: may be contaminated—decontaminate; check overflow protection. |
| `rotary_vane_pump` | Rotary vane vacuum pump | flow m³/h; ultimate vacuum; oil/oil-less; power | medium | Oil contaminated with aspirated material in suction units. |
| `blower_turbine` | Blower / turbine | voltage; max pressure cmH2O; flow L/min; motor type (BLDC) | high | Inlet filter integrity matters for patient air. |
| `molecular_sieve_bed` | Molecular sieve bed (zeolite column) | volume; zeolite type (13X/LiX); column length | low | Zeolite dust is irritant; moisture-contaminated sieve is dead. |
| `pressure_regulator` | Pressure regulator (gas) | inlet/outlet pressure; flow; gas type; connection (pin-index, DISS, BSP) | high | Oxygen-clean only; never oil/grease (fire/explosion). |
| `flowmeter_rotameter` | Flowmeter (Thorpe tube / rotameter) | range L/min; gas calibration; connection | high | Gas-specific calibration; oxygen-clean. |
| `pressure_relief_valve` | Pressure relief / safety valve | set pressure; port; gas/steam rating | medium | Safety-critical—replace, don't adjust, unless certified. |
| `air_tank` | Product/accumulator tank | volume L; pressure rating | medium | — |
| `air_filter` | Air filter (inlet, HEPA, bacterial/viral) | grade (HEPA H13, 0.3 µm); size; connection | low | Used filters are potentially infectious. |
| `pneumatic_fittings` | Pneumatic fittings, manifolds, hoses | thread (BSP/NPT/M5); tube OD; material | medium | Oxygen service requires oxygen-compatible materials. |
| `vaporizer` | Anesthetic vaporizer | agent; mount (Selectatec); range % | medium | Agent-specific; residual agent; needs calibration. |
| `humidifier_chamber` | Humidifier chamber / bubble humidifier | volume; heated y/n; connections | low | Infection risk (Legionella, Pseudomonas). |
| `collection_jar` | Suction collection jar with overflow valve | volume L; overflow protection | low | Biohazard. |

### thermal

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `heating_element` | Resistive heating element (cartridge, tubular, band, foil) | power W; voltage V; form & dimensions; resistance Ω | high | Mains-live; burn hazard; check insulation resistance (≥1 MΩ). |
| `radiant_heater` | Radiant heater (quartz/ceramic IR) | power W; voltage; type; length | medium | Burns; quartz tubes fragile. |
| `peltier_module` | Peltier (thermoelectric) module | size mm; Imax A; Vmax V; Qmax W | high | — |
| `refrigeration_compressor` | Refrigeration compressor (hermetic) | refrigerant (R134a, R600a, R290); voltage/Hz; HP/displacement; start type | medium | Refrigerant recovery required; R600a/R290 are flammable. |
| `heat_exchanger_coil` | Condenser / evaporator coil | type; refrigerant; dimensions | low | — |
| `heat_sink` | Heat sink | dimensions; thermal resistance °C/W | medium | — |
| `steam_generator` | Steam generator / boiler chamber | volume L; pressure rating bar; heater W | low | Pressure vessel—only reuse with valid pressure test. |
| `thermal_insulation` | Thermal insulation | material; thickness | low | Old units may use asbestos—do not disturb. |

### optics

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `led_module` | LED light source / LED array | wavelength nm or CCT K; power W; forward V/I; CRI | high | Blue (450–470 nm) phototherapy LEDs: eye protection. |
| `halogen_lamp` | Halogen / incandescent lamp | voltage V; power W; base (G4, GY6.35); reflector | medium | Hot; don't touch quartz with fingers. |
| `fluorescent_lamp` | Fluorescent / UV / CCFL lamp | length; power W; spectrum (blue, UV-C); base | low | Contains mercury; UV-C damages eyes/skin. |
| `deuterium_tungsten_lamp` | Analyzer photometer lamp (deuterium, tungsten, xenon) | type; power; hours | low | Xenon/deuterium: UV and high-voltage ignition. |
| `objective_lens` | Microscope objective | magnification; NA; type (achromat/plan); thread (RMS); parfocal length; oil/dry | high | Fungus is common in humid climates—store with desiccant. |
| `eyepiece` | Eyepiece / ocular | magnification; field number; tube diameter mm | high | — |
| `lens_condenser` | Lenses / condenser / collimating optics | focal length; diameter; coating | medium | — |
| `optical_filter` | Optical filter / filter wheel | centre wavelength nm; bandwidth; diameter | medium | — |
| `mirror_prism` | Mirror / prism / beam splitter | type; dimensions; coating | medium | — |
| `light_guide` | Fiber-optic light guide / cable | diameter; length; connector | medium | — |
| `image_sensor_camera` | Camera / image sensor module | sensor; resolution; interface | medium | — |
| `laser_diode` | Laser diode / laser module | wavelength nm; power mW; class | medium | Eye hazard (class 3B/4). |
| `xray_tube` | X-ray tube insert and housing | kV max; focal spots mm; anode (rotating/stationary); heat units | low | Ionizing radiation; oil-filled housing; beryllium window—do not abrade. Radiation-regulator rules apply. |
| `collimator` | X-ray collimator | field size; lamp; shutter type | low | Contains lead shielding. |

### mechanical

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `enclosure` | Enclosure / housing / panels | material; dimensions | low | — |
| `chassis_frame` | Chassis / frame | material; dimensions | low | — |
| `casters` | Casters / wheels | diameter mm; stem type (threaded M10/M12, plate); brake y/n; load kg | high | — |
| `lead_screw` | Lead screw / ball screw and nut | diameter; pitch mm; length; nut type | medium | — |
| `linear_guide` | Linear rail / guide rod and bearing | rail size; length; bearing type | high | — |
| `bearing` | Ball/roller bearing | code (608, 6201); bore/OD/width; seal type | high | — |
| `belt_gear` | Timing belt / pulleys / gears | pitch (GT2, MXL, T5); teeth; width; material | medium | — |
| `gas_spring` | Gas spring / spring | force N; stroke; end fittings | high | — |
| `articulating_arm` | Articulating / spring-balanced arm | reach; load; joint type | medium | Spring-balanced arms store energy—lock before dismantling. |
| `hinge_latch` | Hinges, latches, handles | type; size | low | — |
| `fasteners` | Screws, nuts, standoffs | thread (M2–M8); head type; length; material | low | — |
| `gasket_seal` | Gasket / seal / O-ring | material (silicone, EPDM, Viton); dimensions; temperature rating | low | Door gaskets on pressure vessels are safety-critical. |
| `pressure_vessel` | Pressure chamber / vessel | volume L; design pressure bar; material | low | Reuse only with a valid pressure test/certification. |
| `centrifuge_rotor` | Centrifuge rotor / buckets | max rpm / RCF; capacity; tube sizes; model compatibility | low | Never reuse across models or past its rated life—rotor failure is explosive. |
| `hydraulic_pump_cylinder` | Hydraulic pump / cylinder | pressure; stroke; oil type | medium | Pressurised oil. |

### consumables

| Slug | Name | Specs to record | Salvage | Safety |
|---|---|---|---|---|
| `electrode_pads` | Electrodes / defib pads / paddles | type; connector; expiry | low | Expired pads are unsafe; single-use. |
| `recording_paper` | Recording paper / printer media | width mm; type (thermal, Z-fold); grid | low | — |
| `reagents` | Reagent packs / diluent / lyse | type; volume; expiry | low | Chemical hazard (cyanide in some lyse reagents); expired is waste. |
| `filter_consumable` | Consumable filters (bacterial, HEPA, water) | type; size | low | Potentially infectious. |
| `patient_circuit` | Patient circuit / masks / hoses | size; material; single/multi-use | low | Single-use; infection control. |

## 6. Cross-cutting salvage and safety rules (for the parts-exchange feature)

- **Decontaminate first.** Anything that touched blood, body fluids, aspirate or patient gas (suction pumps, analyzer fluidics, ventilator expiratory paths, humidifiers) must be decontaminated and labelled before it is listed as a donor part.
- **Stored energy:** defibrillator HV capacitors (kV, lethal), SMPS bulk capacitors (~400 V DC), motor run capacitors, CCFL inverters, X-ray HV tanks, spring-balanced arms, gas springs, pressure vessels.
- **Hazardous materials:** mercury (CCFL backlights, fluorescent/UV tubes, sphygmomanometers, thermometers; Minamata Convention), lead (SLA batteries, X-ray shielding, galvanic O2 cells), lithium batteries (fire; UN38.3 transport), refrigerants (R600a/R290 flammable; recovery required), possible PCB-containing oil in old X-ray tanks, asbestos insulation in old ovens and autoclaves, cyanide-containing hematology lyse reagents.
- **Do not salvage for clinical reuse:** centrifuge rotors across models or past their rated life, single-use patient circuits and transducers, expired electrodes/pads/reagents, used filters, pressure relief valves (replace them instead), thermal fuses.
- **Oxygen service:** regulators, valves and fittings from O2 devices must stay oil- and grease-free. An oxygen-cleaned part reused on air is fine; the reverse is not.
- **Patient isolation:** analog front-ends, isolated DC/DC converters, medical SMPS (2xMOPP) and ECG cables keep IEC 60601 leakage limits. Replace like for like and do a safety test (leakage current, earth bond) after the repair.
- **Data:** controller boards, SBCs and storage may hold patient data. Wipe them before listing.

## 7. Sources

- iFixit API v2.0 category endpoints, read Dec 2026: https://www.ifixit.com/api/2.0/categories/Medical_Device (and `/Clinical_Equipment`, `/Laboratory_Equipment`, `/Medical_Imaging`, `/Surgical_Equipment`, `/Medical_Support_Equipment`, `/Medical_Test_and_Measurement`, `/Medical_Furniture`, `/Physical_Therapy`, `/Respiratory_therapy`, `/Cardiovascular_Equipment`, `/Cardiac_Equipment`, `/Infant_and_Fetal_Care`, `/Sterilization`, `/Dental`, `/Clinical_Lab_Equipment`, `/General_Lab_Equipment`, `/Analytical_Instruments`, `/Temperature_Control`, `/Hematology`)
- iFixit Medical Device hub: https://www.ifixit.com/Device/Medical_Device ; https://www.ifixit.com/biomed
- iFixit, "Introducing the World's Largest Medical Repair Database, Free for Everyone": https://www.iFixit.com/News/41440/introducing-the-worlds-largest-medical-repair-database-free-for-everyone ; "How iFixit Built Its Free Medical Database": https://www.ifixit.com/News/41634/how-ifixit-built-its-free-medical-database
- Example service manual on iFixit (oxygen concentrator component breakdown): https://www.ifixit.com/Document/KQFrpkgAOxnWAlmE/DeVilbiss%20525%20Series%205-Liter%20Compact%20Oxygen%20Concentrator%20Service%20Manual.pdf ; Puritan-Bennett Companion 492a (Frank's Hospital Workshop copy): https://manualzz.com/doc/1214277/companion%C2%AE-4923-and---frank-s-hospital-workshop ; Invacare Perfect O2 V technical manual: https://www.oxygentimes.com/storage/serviceManual/Invacare%20Perfect%20O2%20V-%20Technical%20manual%20-%20Oxygen%20Times.pdf
- Malkin / Engineering World Health troubleshooting method (from *Medical Instrumentation in the Developing World*): https://slidetodoc.com/troubleshooting-medical-equipment-from-medical-instrumentation-in-the/ ; EWH library: https://library.ewh.org ; Duke DHT lab, evidence-based BMET curriculum: https://dhtlab.pratt.duke.edu/files/2024/An_Evidence-Based_Curriculum_for_Biomedical_Technicians_Assistants_in_Resource-Poor_Settings.pdf
- WHO technical specifications for 61 medical devices: https://www.who.int/publications/m/item/who-technical-specifications-for-61-medical-devices ; tech-specs hub: https://www.who.int/teams/health-product-policy-and-standards/assistive-and-medical-technology/medical-devices/management-use/tech-specs ; WHO oxygen therapy technical specs (concentrator components): https://www.rsu.lv/sites/default/files/book_download/who-2019-ncov-meddev-ts-o2t.v2-eng.pdf
- WHO priority medical devices: https://www.who.int/activities/prioritizing-medical-devices ; CVD/diabetes list: https://www.who.int/publications/i/item/9789240027978
- WHO MeDevIS: https://www.who.int/news/item/08-07-2024-medevis-platform-announced-to-boost-access-to-medical-technologies-and-devices ; WHO nomenclature page: https://www.who.int/teams/health-product-policy-and-standards/assistive-and-medical-technology/medical-devices/nomenclature
- EMDN: https://health.ec.europa.eu/medical-devices-topics-interest/european-medical-devices-nomenclature-emdn_en ; GMDN white paper: https://www.gmdnagency.org/wp-content/uploads/2024/08/GMDN-white-paper_Medical-Device-Nomenclature-GMDN-website-version.pdf ; UMDNS (ECRI): https://www.ecri.org/solutions/umdns ; BfArM UMDNS/EMDN: https://www.bfarm.de/EN/Code-systems/Terminologies/UMDNS-EMDN/UMDNS/_node.html ; Johner Institute on EMDN vs UMDNS: https://blog.johner-institute.com/regulatory-affairs/emdn-and-umdns-codes/
- Sierra Leone standard equipment list by facility level (an example of a district-hospital priority set): https://mohs.gov.sl/download/71/pharmaceutical-service/18099/standard-list-of-equipment-2022-consolidated-different-levels-of-hc-facilities.pdf
- Functional basis (energy/material/signal flows): Stone, R. B. & Wood, K. L. (2000), "Development of a Functional Basis for Design", *J. Mech. Des.* 122(4):359–370 (not fetched this session; cited from the literature).

**Caveat:** the generic BOMs were synthesised from these sources and from general biomedical-engineering knowledge of typical architectures. They are not copied from specific service manuals. Quantities are indicative ranges. Validate each type against one or two real service manuals (Frank's Hospital Workshop, iFixit) before treating it as authoritative.
