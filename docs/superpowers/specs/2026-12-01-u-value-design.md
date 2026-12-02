# U-Value: design

Date: 1 December 2026. Status: agreed with the owner in a grilling session; awaiting approval of this document.

## Why
Early in a project, people who aren't thermal specialists need to choose a wall, roof or floor build-up and the
insulation thickness that meets Part L, without going to a manufacturer's online calculator every time.
It is a **guide**, not a certified calculation (building control still gets the manufacturer's or BBA calc).
It must be easy to read at a glance, and correct underneath (BS EN ISO 6946 as applied by BRE BR 443, 2019).

Anti-goals: a certified calculation; a tool that needs thermal knowledge to use; changing the model without asking.

## Scope of version 1
In: wall, roof and exposed (upper/over-outside) floor types; England, Approved Document L 2021 and 2026,
dwellings and other buildings, new / new element in existing / renovated element; thickness finder; insulation
library (Soprema, Knauf, Rockwool + generic); fire warning by building height; a single winter condensation check;
updating the Revit type.

Out (named so nobody builds them): ground floors (BS EN ISO 13370); monthly condensation and drying-out for UK
locations; an "Add product" form, personal lists and sending; writing λ into Revit materials (thermal assets are
shared between materials, so editing one can change others); windows and doors; Wales, Scotland, Ireland;
a printed or certified report.

## Approaches (owner picked 1)
1. **One window, all live** (picked): settings strip, layer table, results; every change recalculates.
   Fastest for "100 or 125 mm?" and matches Transmittal and Shared Parameters.
2. Step-by-step wizard: simpler screens, but trying thicknesses means going back and forth.
3. A panel docked beside the model: nice for browsing types, but fragile in pyRevit on IronPython 2.7.

## The window (one live window)
Ribbon: new panel **Fabric** in the BAD Tools tab, button **U-Value**, `context: doc-project`.

1. **Type**: opens on the type of the selected wall/roof/floor, else a type picker; "Start blank" is a choice.
2. **Settings strip** (remembered per project): Building (Dwelling / Other building), Work (New building /
   Extension or new element / Renovating an existing element), Height (under 11 m / 11-18 m / 18 m and over),
   Regulations (Automatic by date / 2021 / 2026), Inside humidity (from building type, with override).
   For roofs in "Other building" new work under the 2021 edition, also Flat / Pitched (the limits differ).
3. **Layer table**: outside surface, each layer, inside surface. Per layer: kind, material, thickness, λ, R,
   and where λ came from (Library / Revit / Typed / ISO 6946). Kinds:
   - Solid layer (brick, block, board, membrane)
   - Insulation (continuous)
   - Insulation between timber (timber size and spacing, or "BR 443 default")
   - Insulation between steel (light steel frame)
   - Air gap: unventilated / slightly ventilated / well ventilated
   - Roof space (ventilated loft above ceiling insulation)
   The tool fills the technical numbers; an **Advanced** fold-out shows them (timber fraction, ΔU terms,
   upper and lower resistance limits).
4. **Insulation**: the layer marked as insulation gets a kind (PIR / Glass wool / Stone wool), then a product
   filtered to the application (cavity, frame, roof, floor, rainscreen), starting on the best λ, or "Generic"
   with a typed λ (for a datasheet value). Shown: λ for the current thickness, Euroclass, sizes it comes in.
5. **Results** (live): U = 0.xx W/m²K ✓/✗ against the target, the target and where it comes from (e.g.
   "AD L 2021 Vol 1, Table 4.1, wall 0.26"); "Needs more: at least N mm" or "Could use less: N mm (U = …)",
   using the next real size; the fire line; the condensation line.
6. **Update build-up** (the one primary button):
   - type not placed in the model: update it (one transaction, Undo-able);
   - type placed: show how many elements use it and which way they will grow (see "Model updates"), then
     **Update this type** or **Save as new type** (name suggested, e.g. `Ext Wall_125 PIR`).

Mockups are rendered to PNG and approved by the owner before the XAML is built (house rule).

## Calculation (plain Python, no Revit, tested without Revit)
All in `lib/uvalue/` (new package), following `lib/transmittal/naming.py`: pure functions, CPython tests.

- **Surface resistances** (BR 443 §3, high emissivity): Rse 0.04; Rsi wall 0.13, roof 0.10 (heat up),
  floor 0.17 (heat down). Well-ventilated air layer: ignore layers outside it, Rse = Rsi of the same direction
  (BR 443 4.7.3 gives 0.13 walls, 0.10 roofs for high-emissivity faces).
- **Air layers**: unventilated cavity in masonry R 0.18 (BR 443 4.7.1); thin airspaces behind linings: 15 mm 0.17,
  22 mm 0.18 (BR 443 4.6). Slightly ventilated (e.g. timber-frame cavity with weep vents every 1.2 m): half the
  unventilated value, per ISO 6946 6.9.3 (to verify against the standard in the build).
- **Bridged layers**: BS EN ISO 6946 combined method: upper limit (parallel paths) and lower limit (layer by
  layer), U from the mean of the two. Timber fraction: walls 0.15 default (BR 443 4.4.1); joists/rafters
  width/spacing + 0.01 (4.5); ceiling joists 0.128; floor joists 0.108; plasterboard on battens 0.118 (600)
  / 0.157 (400); dabs 0.20 at λ 0.43. Softwood λ 0.13.
- **Light steel frame**: BRE Digest 465 method (BR 443 points to it). To research and verify in the build; if the
  method can't be confirmed, steel is left out of v1 and the kind is hidden.
- **Corrections ΔU** (BS EN ISO 6946 Annex F via BR 443 4.8): air gaps Level 1 (ΔU'' 0.01) by default, Level 2
  (0.04) for partial-fill boards not fixed to the inner leaf, Level 0 for two staggered layers; wall ties
  automatically when insulation sits between two masonry leaves: stainless 17 W/mK, 12.5 mm², 2.5 per m²;
  ΔU = Σ, applied only if ≥ 3% of U (BR 443 4.8). Both use (R_insulation / R_total)² weighting.
- **λ by thickness**: a product's λ can change with thickness (bands); the band for the current thickness is used.
- **Thickness finder**: try the product's sizes in order (generic: the size list in config), first one that
  meets the target is the answer; also report the next size down if it meets ("could use less").
- **Condensation (single winter check)**: Glaser method at one winter condition: temperature and vapour pressure
  through the layers from the thermal and vapour resistances; where vapour pressure exceeds saturation at an
  interface, "risk at <layer>". Default condition (config, owner to confirm): outside 0 °C / 90% RH, inside 20 °C,
  inside vapour pressure from the humidity class (BS EN ISO 13788 Annex A classes, excess at 0 °C outside:
  class 2 offices 540 Pa, class 3 dwellings 810 Pa, class 4 high 1080 Pa; to verify). Also the inside surface
  temperature factor fRsi vs 0.75 for mould risk (BRE IP1/06). Result lines: "No condensation risk ✓",
  "Risk at <interface>: add a vapour control layer on the warm side ✗".
  Vapour resistance per layer: μ (or Sd for membranes) from the library; air layers 0.

## Fire line (by height, external walls only)
From the Euroclass of every layer kind "insulation": under 11 m, just shown; 11-18 m with Building = Dwelling,
any insulation worse than A2-s1,d0: "Approved Document B recommends A2-s1,d0 or better at 11-18 m (residential).
<Product> is class <x>." 18 m and over: "Not allowed in external walls of relevant buildings (Regulation 7(2))."
Wording to be checked against Approved Document B Volume 1 and Regulation 7(2) when building (the owner checks it).

## Model updates
- Placed instances are counted per type (walls / roofs / floors of that type).
- Walls grow away from their **Location Line** (`WALL_KEY_REF_PARAM`): Finish Face: Exterior / Core Face: Exterior
  keep the outer face (the wall grows inwards, rooms shrink); centrelines move both faces; interior lines move the
  outer face. The confirmation lists the counts per group, e.g. "30 keep their outer face; 8 on centreline: both
  faces move". Floors and roofs: state which face stays (floors keep their top, roofs their base).
- Only the insulation layer's width changes (`CompoundStructure.SetLayerWidth`, `SetCompoundStructure`), one
  transaction named "BAD Tools: U-Value", so Revit's Undo reverts it. "Save as new type" = `Duplicate(name)` first.
- Per-type choices that Revit can't hold (layer kinds, timber spacing, product) are stored on the type in one
  Extensible Storage string (JSON); project settings the same way on Project Information. Written only on Update.

## Data (files in BAD Tools, so updates reach everyone through Check for updates)
- `config/uvalue/regulations.json`: the limit tables below, by edition, volume, work, element; with
  table references and the 2026 start date (24 March 2027; 24 September 2027 for higher-risk buildings).
- `config/uvalue/materials.json`: generic materials (BR 443 §3 values below; others from CIBSE Guide A /
  BS EN ISO 10456, each with its source), name-match keywords for Revit materials, μ values.
- `config/uvalue/insulation.json`: products below, with λ bands, sizes, Euroclass, applications, μ, source URL.
  Sizes and μ not stated on the product pages are collected from the datasheets during the build.
- `config/uvalue/conditions.json`: surface resistances, air layers, timber defaults, ΔU defaults, condensation
  condition and humidity classes, generic insulation sizes.
Edited by the owner; everything cites its source.

### Limits read from the official PDFs (W/m²K)
AD L 2021 Vol 1 (dwellings): Table 4.1 new: roof 0.16, wall 0.26, floor 0.18, party wall 0.20.
Table 4.2 new element in existing: roof 0.15, wall 0.18, floor 0.18.
Table 4.3 renovated, threshold → improved: roof 0.35 → 0.16; wall cavity 0.70 → 0.55; wall internal/external
insulation 0.70 → 0.30; floor 0.70 → 0.25.
AD L 2026 Vol 1: Tables 3.1-3.3, same values as 2021.
AD L 2021 Vol 2 (other buildings): Table 4.1 new and new/replacement: flat roof 0.18, pitched roof 0.16,
wall 0.26, floor 0.18. Table 4.2 renovated, threshold → improved: pitched roof at ceiling 0.35 → 0.16, at rafters
0.35 → 0.18, flat 0.35 → 0.18; wall cavity 0.70 → 0.55; wall internal/external 0.70 → 0.30; floor 0.70 → 0.25.
AD L 2026 Vol 2: Table 3.1 roof 0.18, wall 0.26, floor 0.18; Table 3.2 roof 0.35 → 0.18, wall cavity
0.70 → 0.55, wall internal/external 0.70 → 0.30, floor 0.70 → 0.25.
Renovation rule: an element worse than the threshold is upgraded to the improved value; the window states both.

### Insulation products (manufacturers' pages, 1 Dec 2026)
| Product | λ W/mK | Euroclass | Sizes mm | Use |
|---|---|---|---|---|
| Soprema SOPRATHERM CW4000 (ex-Celotex) | 0.022 | F | 40-100 | partial-fill cavity |
| Soprema SOPRATHERM GA4000 / XR4000 | 0.022 | F | 50-100 / 110-200 | frame, roof, floor, lining |
| Soprema SOPRATHERM TB4000 | 0.022 | F | 20-40 | linings, upstands |
| Soprema Thermaclass Cavity Wall 21 | 0.021 | F | 90, 115, 140 | full-fill cavity |
| Soprema SOPRATHERM G | 0.027 (25-70), 0.025 (80-110), 0.024 (120-150) | E | 25-150 | flat roof |
| Knauf DriTherm Cavity Slab 32 / 34 / 37 | 0.032 / 0.034 / 0.037 | A1 | datasheet | full-fill cavity |
| Knauf FrameTherm Roll 32 / Slab 32 | 0.032 | A1 | datasheet | frame |
| Knauf Loft Roll 44 | 0.044 | A1 | datasheet | loft |
| Knauf OmniFit Thermal and Sound Slab | 0.035 | A1 | datasheet | general |
| Rockwool Full Fill Cavity Batt | 0.037 | A1 | datasheet | full-fill cavity |
| Rockwool RainScreen Duo Slab | 0.034 (50-80), 0.035 (90-230) | A1 | 50-230 | rainscreen |
| Rockwool Flexi | 0.038 (50-120), 0.035 (≥140) | A1 | 50-180 | frame, rafters |
| Rockwool HardRock Multi-Fix (DD) | 0.039 | A2-s1,d0 | datasheet | flat roof |
Generic: PIR 0.022, glass wool 0.032 / 0.035 / 0.037 / 0.044, stone wool 0.035 / 0.037.

### Generic materials (BR 443 2019 §3)
Brick outer leaf 0.77, inner leaf 0.56; mortar outer 0.94, inner 0.88; reinforced concrete 2.30; screed 1.15;
limestone 1.40; sandstone/granite 2.30; plasterboard 0.21 (dense/fire/acoustic 0.25); softwood, plywood, OSB 0.13;
hardwood 0.18; particleboard/fibreboard 0.14; mild steel 50; stainless 17; aluminium 160.
Blocks (dense, medium, aircrete), render, plaster, tiles, membranes: CIBSE Guide A / manufacturers, during the build.

## Files
- `BAD Tools.tab/Fabric.panel/UValue.pushbutton/` (script.py, bundle.yaml with `context: doc-project`, icons
  from `tools/make_icons.ps1`); `BAD Tools.tab/bundle.yaml` panel order gets Fabric.
- `lib/uvalue/`: `calc.py` (U, combined method, ΔU, thickness finder), `condensation.py`, `data.py` (loads and
  validates the JSON), `revit_io.py` (read type layers, count and group instances, update/duplicate type,
  extensible storage), `dialog.py` + `UValueWindow.xaml` (theme rules as the other windows), `fire.py` (the
  fire line; tiny, may live in calc.py).
- `tests/test_uvalue_calc.py`, `tests/test_uvalue_condensation.py`, `tests/test_uvalue_data.py`.
- Errors through `bonneytools.problem`; About lists the new tool; CLAUDE.md gets a short U-Value section.

## How we know it's right
- Calc tests against published worked examples: BR 443 / BRE examples for a masonry cavity wall, a timber-frame
  wall (combined method) and a pitched roof; and against Revit's own U for a simple unbridged type with
  surface resistances removed.
- Manufacturer calculators (Knauf, Soprema) for two of the same build-ups: within ±0.01 W/m²K.
- Data test: every number in the JSON files has a source, every limit table is complete for every
  edition × volume × work × element.
- The owner tests in Revit 2024: open on a placed wall type, change thickness, Update this type, Undo.

## Update scope (owner's decision)
Update changes **only the insulation layer**: its width, and its Revit material when a different product was
picked (a material named after the product is found, or made by duplicating the layer's current material).
Layers are never added, removed or reordered. "Start blank" is a calculator only: Update is disabled there,
with the reason shown.

## Calls made after the builder check (owner to check)
- **Building** has three choices, not two: Dwelling / Residential or institutional (student accommodation, care
  home, hospital, boarding) / Other building. The two non-dwelling choices use Volume 2 limits. The "18 m and
  over: not allowed (Regulation 7(2))" line applies only to Dwelling and Residential or institutional; Other
  building at 18 m+ just shows the Euroclass.
- **Renovation**: the layer table is the proposed (after) build-up, checked against the *improved* value; the
  threshold is shown as a note ("applies if the existing element is worse than 0.70"). Anyone can enter the
  existing build-up the same way to read its U against the threshold. The wall sub-case is inferred: insulation
  between two masonry leaves = cavity, otherwise internal/external. The roof sub-case (pitched at ceiling /
  at rafters / flat) is asked only when the table differs (Volume 2 renovation, Volume 2 2021 new roofs).
- **Lofts**: Ceiling types are in scope as "roof" elements (heat flow up, Rsi 0.10), for insulation over a
  ceiling under a ventilated roof space (the "Roof space" layer kind). Ceilings keep their underside when they grow.
- **Rainscreen brackets and flat-roof fixings** are not calculated in v1. When a rainscreen or mechanically fixed
  flat-roof product is chosen, the result says: "Brackets/fixings not included: the real U will be higher. Use
  the manufacturer's calculation before finalising."
- **Regulations: Automatic** uses today's date; the tooltip says the edition really depends on when the building
  notice / plans were deposited and work started (Circular Letter 01/2026), so pick the edition by hand near the
  changeover.

## Left to the builder (decide and note)
Exact layout and wording (after mockup approval); name matching rules for Revit materials; the generic size list;
how "Start blank" chooses an element type; icon.
