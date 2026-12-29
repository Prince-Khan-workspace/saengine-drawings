# SAEngine Drawings

The engineer produces the project's deliverables: the drawing set, the bar bending schedule, the calculation report and the exchange and fabrication files. The program details the reinforcement and draws the sheets from the model and design results. Edits that the engineer makes to the DXF sheets are carried over when the sheets are drawn again.

> **Status: first export, 0.1.0.** This repository holds the code of SAEngine Drawings: its Python modules, its screens, its tests and its program definition; the history of its files comes from [saengine](https://github.com/Prince-Khan-workspace/saengine), at commit `abd11ea9a047`. Exported files are edited there and arrive here with the next export; this repository's own files are described in [AGENTS.md](AGENTS.md).

## Tabs

| Tab | What is on it |
| --- | --- |
| **Sheets** | The structural, architectural, MEP, post-tensioning and precast sheets, Generate Drawings, previews and revisions. |
| **Calc Report** | The design report as PDF and Word, report templates and calculation worksheets. |
| **Schedules** | Bar bending schedule, column and beam schedules and user-defined schedules. |
| **Export** | Analysis exchange files, shop drawings, NC and BVBS files, the web viewer folder, and the archive, publishing and batch export tools. |

## What the code already does

These exist in the single app today and move here.

- Details the bars of the members with marks, shapes, lengths and laps. ([detailing.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/drawings/detailing.py))
- Writes the drawing set as one DXF per sheet, one PDF of all sheets and a PNG preview of each. ([build.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/drawings/sheets/build.py))
- Makes bar bending schedules from the detailing model, to the schedule standard named by the code pack. ([bbs.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/drawings/bbs.py))
- Carries the engineer's own DXF edits into regenerated sheets, draws revision clouds and keeps a drawing register. ([revisions.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/drawings/sheets/revisions.py))
- Builds the calculation report from the project's settings, analysis, design checks, foundations and bill, for PDF and Word output. ([build.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/report/build.py))
- Edits calculation worksheets with inputs on one side and a recalculated calculation with formulas and clauses on the other. ([worksheetEditor.ts](https://github.com/Prince-Khan-workspace/saengine/blob/beta/workbench/src/vs/workbench/contrib/saengineReport/browser/worksheetEditor.ts))
- Edits report templates that choose the report's sections, detail, cover, letterhead and printed members. ([reportTemplateEditor.ts](https://github.com/Prince-Khan-workspace/saengine/blob/beta/workbench/src/vs/workbench/contrib/saengineReport/browser/reportTemplateEditor.ts))
- Exports the analysis model to the exchange formats .s2k, .f2k, .std, SAF, SDNF and CIS/2, each with an export report. ([exchange.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/exporters/exchange.py))
- Writes steel shop drawings, DSTV NC files per part mark and BVBS records for bar bending machines. ([export.py](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/fabrication/export.py))

## Project files

**Edits or publishes**

- 11 Exports/Drawings/: DXF sheets, drawings.pdf, previews, bbs.csv, drawings.json and issued sets
- 11 Exports/report.pdf and 11 Exports/report.docx
- 11 Exports/report-templates/ and 11 Exports/worksheets/
- 11 Exports/Shop Drawings/, 11 Exports/nc/ and 11 Exports/bvbs/
- Analysis exchange files and 11 Exports/Web Viewer/
- To be added: the detailed bars and bar bending schedule as a published result for BOQ

**Reads, never edits**

| What | From |
| --- | --- |
| Building model and storeys (06 BIM/bim.json) | [SAEngine 3D BIM](https://github.com/Prince-Khan-workspace/saengine-bim) |
| Grids, member loads and architecture (05 Floor Plan/floor-plan.json, loads.json, architecture.json) | [SAEngine Floor Plan](https://github.com/Prince-Khan-workspace/saengine-floorplan) |
| Object types and bars (04 Objects/objects.json) and materials (03 Materials/materials.json) | [SAEngine Libraries](https://github.com/Prince-Khan-workspace/saengine-libraries) |
| Title block, drawing settings and code pack (02 Project Settings/project-settings.json) | [SAEngine Codes](https://github.com/Prince-Khan-workspace/saengine-codes) |
| Analysis model, results, design checks and required steel (08 FEM/model.osmodel, model.results) | [SAEngine FEM](https://github.com/Prince-Khan-workspace/saengine-fem) |
| Foundations, excavations and their checks (09 Substructure/substructure.json) | [SAEngine Substructure](https://github.com/Prince-Khan-workspace/saengine-substructure) |
| Boreholes, bearing and site data (01 Soil Report/soil-report.json) | [SAEngine Soil](https://github.com/Prince-Khan-workspace/saengine-soil) |
| The bill of quantities (10 BOQ/boq.json) | [SAEngine BOQ](https://github.com/Prince-Khan-workspace/saengine-boq) |
| MEP model, rooms and services (07 MEP/mep.json) | [SAEngine Coordination](https://github.com/Prince-Khan-workspace/saengine-coordination) |
| Plumbing, HVAC, electrical and fire results for sheets and report chapters, today computed by calling those packages | [SAEngine Plumbing](https://github.com/Prince-Khan-workspace/saengine-plumbing), [SAEngine HVAC](https://github.com/Prince-Khan-workspace/saengine-hvac), [SAEngine Electrical](https://github.com/Prince-Khan-workspace/saengine-electrical), [SAEngine Fire](https://github.com/Prince-Khan-workspace/saengine-fire) |

## The work, in order

1. List every value report/build.py takes from another program, and agree a published result with a schema for each.
2. Move the detailing and design calculations shared with FEM, Substructure and the worksheets into [SAEngine Core](https://github.com/Prince-Khan-workspace/saengine-core).
3. Let each program supply its report chapter as data, so the report prints it without importing that program.
4. Move drawing generation out of the Hub's pipeline package, then publish the detailed bars and the bar bending schedule for BOQ.
5. Move the Exports page, drawing list and preview out of saengineProject, and the document form imported from saengineLibrary in 7 lines into [SAEngine Shell](https://github.com/Prince-Khan-workspace/saengine-shell).
6. Settle with [SAEngine 3D BIM](https://github.com/Prince-Khan-workspace/saengine-bim) which exchange files stay here, and agree which program writes each folder of 11 Exports, since the bill, IFC and floor plan exports also go there.
7. Create the repository with file history, pin [SAEngine Core](https://github.com/Prince-Khan-workspace/saengine-core) and [SAEngine Shell](https://github.com/Prince-Khan-workspace/saengine-shell) versions, and build the installer.

## Done when

- [ ] scripts/ci/check_imports.py reports no import from drawings, report, exporters, fabrication or their feature files into another program.
- [ ] The installed program opens the Sample Frame and writes the drawing set and the report from published results with no other SAEngine program installed.
- [ ] The Sample Frame gives the same sheets as the single app.
- [ ] A missing or outdated result is named in the report and on the general notes sheet.

## What has to be untangled first

137 imports in this program's code reach into another program today.

| With | Imports | Repair |
| --- | ---: | --- |
| [SAEngine FEM](https://github.com/Prince-Khan-workspace/saengine-fem) | 82 | Thirty-six are in report/build.py: replace them with results that FEM publishes per topic. Move the bar, detailing, connection and section calculations used by the detailing, sheets and worksheets into the core. |
| [SAEngine Hub](https://github.com/Prince-Khan-workspace/saengine-hub) | 15 | Move pipeline/drawings.py into this repository, and the project file lookup, status and summaries into the core. The exporters call rpc.handlers to derive the analysis model and storey response: read FEM's published model and results instead. The web viewer's IFC file comes from pipeline.exports: use the core's IFC writer. |
| [SAEngine Soil](https://github.com/Prince-Khan-workspace/saengine-soil) | 7 | Print the published soil and site results in the report; move the bearing and earth pressure functions used by the worksheets into the core. |
| [SAEngine Substructure](https://github.com/Prince-Khan-workspace/saengine-substructure) | 7 | Read the published foundation and excavation results; move the footing calculation used by a worksheet and the footing hand-over test into the core. |
| [SAEngine BOQ](https://github.com/Prince-Khan-workspace/saengine-boq) | 6 | Read 10 BOQ/boq.json; move the piece and quantity helpers used by the detailing and sheets into the core. |
| [SAEngine 3D BIM](https://github.com/Prince-Khan-workspace/saengine-bim) | 5 | All five are exporters using importers.common, shapes and neutral: move the neutral exchange model into the core. |
| [SAEngine Coordination](https://github.com/Prince-Khan-workspace/saengine-coordination) | 5 | Move the equipment load, room and geometry helpers into the core and read the MEP model from the project. |
| [SAEngine Electrical](https://github.com/Prince-Khan-workspace/saengine-electrical) | 3 | Read published panel schedules and results for the electrical sheets and report chapter. |
| [SAEngine Floor Plan](https://github.com/Prince-Khan-workspace/saengine-floorplan) | 2 | Both import features.plan_common: move the shared plan helpers into the core. |
| [SAEngine HVAC](https://github.com/Prince-Khan-workspace/saengine-hvac) | 2 | Read the published HVAC results for the report chapter. |
| [SAEngine Plumbing](https://github.com/Prince-Khan-workspace/saengine-plumbing) | 2 | Read the published plumbing results for the sheets and the report chapter. |
| [SAEngine Fire](https://github.com/Prince-Khan-workspace/saengine-fire) | 1 | Read the published fire results instead of importing fire.chapter. |

<details>
<summary>Code that moves in</summary>

| Path in the single app | What |
| --- | --- |
| [`python/src/saengine/drawings`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/python/src/saengine/drawings) | Detailing, bar bending schedules, cages and sheets; the bar and detailing rules that other programs use go to [SAEngine Core](https://github.com/Prince-Khan-workspace/saengine-core) |
| [`python/src/saengine/report`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/python/src/saengine/report) | The report document, its PDF and Word output and the worksheets; clauses.py goes to [SAEngine Core](https://github.com/Prince-Khan-workspace/saengine-core) |
| [`python/src/saengine/exporters`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/python/src/saengine/exporters) | Analysis exchange writers and the web viewer export; revit_link.py goes to 3D BIM, and the analytical model builder to [SAEngine Core](https://github.com/Prince-Khan-workspace/saengine-core) |
| [`python/src/saengine/fabrication`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/python/src/saengine/fabrication) | The steel fabrication model, DSTV and BVBS output |
| [`python/src/saengine/features`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/python/src/saengine/features) | Only the files named documents_* and exports_*, and export.py |
| [`python/src/saengine/pipeline/drawings.py`](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/pipeline/drawings.py) | Generation and currency check of the drawing set. The import check counts this file with the Hub today; it belongs with the drawings |
| [`python/src/saengine/pipeline/exports.py`](https://github.com/Prince-Khan-workspace/saengine/blob/beta/python/src/saengine/pipeline/exports.py) | Only the report, drawing and fabrication exports; the bill exports go to BOQ, the DXF floor plans to Floor Plan and the IFC export to 3D BIM |
| [`workbench/src/vs/workbench/contrib/saengineReport`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/workbench/src/vs/workbench/contrib/saengineReport) | Report commands, template editor and worksheet editor |
| [`workbench/src/vs/workbench/contrib/saengineProject/browser`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/workbench/src/vs/workbench/contrib/saengineProject/browser) | Only the Exports page and the drawing list and preview (exportsEditor.ts, drawingsSection.ts, drawingPreviewEditor.ts and their models) |
| [`packages/web-viewer`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/packages/web-viewer) | The browser viewer used by the web viewer export |
| [`python/tests`](https://github.com/Prince-Khan-workspace/saengine/tree/beta/python/tests) | Only the drawing, schedule, report, export and fabrication tests (test_drawings_*, test_drawing_revisions.py, test_bbs_standards.py, test_report*, test_export_etabs.py, test_fabrication_*) |

</details>

## Not here

- IFC exchange of the building model: in [SAEngine 3D BIM](https://github.com/Prince-Khan-workspace/saengine-bim)
- DXF and DWG import and floor plan drafting: in [SAEngine Floor Plan](https://github.com/Prince-Khan-workspace/saengine-floorplan)
- Design checks and required reinforcement: in [SAEngine FEM](https://github.com/Prince-Khan-workspace/saengine-fem)
- Rates, costing and measured quantities: in [SAEngine BOQ](https://github.com/Prince-Khan-workspace/saengine-boq)
- Title block and drawing settings: in [SAEngine Codes](https://github.com/Prince-Khan-workspace/saengine-codes)

## The suite

| | |
| --- | --- |
| Shared | [Core](https://github.com/Prince-Khan-workspace/saengine-core) · [Shell](https://github.com/Prince-Khan-workspace/saengine-shell) |
| Hub | [Hub](https://github.com/Prince-Khan-workspace/saengine-hub) |
| Setup | [Soil](https://github.com/Prince-Khan-workspace/saengine-soil) · [Codes](https://github.com/Prince-Khan-workspace/saengine-codes) · [Libraries](https://github.com/Prince-Khan-workspace/saengine-libraries) |
| Modeling | [Floor Plan](https://github.com/Prince-Khan-workspace/saengine-floorplan) · [3D BIM](https://github.com/Prince-Khan-workspace/saengine-bim) |
| MEP | [Plumbing](https://github.com/Prince-Khan-workspace/saengine-plumbing) · [HVAC](https://github.com/Prince-Khan-workspace/saengine-hvac) · [Electrical](https://github.com/Prince-Khan-workspace/saengine-electrical) · [Fire](https://github.com/Prince-Khan-workspace/saengine-fire) · [Coordination](https://github.com/Prince-Khan-workspace/saengine-coordination) |
| Analysis | [FEM](https://github.com/Prince-Khan-workspace/saengine-fem) · [Substructure](https://github.com/Prince-Khan-workspace/saengine-substructure) |
| Deliverables | [BOQ](https://github.com/Prince-Khan-workspace/saengine-boq) · **Drawings** |

The programs install and run separately. They work on the same project folder.

## Licence

AGPL-3.0. See [LICENSE](LICENSE).
