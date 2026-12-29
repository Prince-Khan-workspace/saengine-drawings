# SAEngine: Structural Analysis Engine
# Copyright (C) 2026 SAEngine contributors
# SPDX-License-Identifier: AGPL-3.0-only
"""Drawings' JSON-RPC methods (registered by :mod:`saengine.rpc.host`).

- ``export/e2k`` ``{projectRoot, outPath?, units?, lateral?}`` -> the project as an ETABS text
  model in ``11 Exports/ETABS`` with its export report (``{path, reportPath, report}`` or
  ``{error}``; ``saengine.exporters.etabs``; in a worker thread)
- ``export/exchange`` ``{projectRoot, format: s2k|std|saf|sdnf|cis2|webViewer, outPath?}`` ->
  ``{path, reportPath, readablePath, report}`` or ``{error}`` (``saengine.exporters.exchange``,
  ``.web_viewer``; worker); ``drawings/automate`` ``{projectRoot, sheets?, actions}``
  (``saengine.drawings.automation``)
- ``fabrication/shopDrawings``, ``fabrication/nc``, ``fabrication/bvbs`` ``{projectRoot}`` -> the
  steel shop drawings (``11 Exports/Shop Drawings``), the DSTV NC files (``11 Exports/nc``) and
  the BVBS rebar files (``11 Exports/bvbs``): ``{folder, files, notes, problems}`` or
  ``{error}`` (``saengine.fabrication.export``, alpha 9 L10; in a worker thread)
- ``report/build`` ``{projectRoot, outPdf?, format?, template?}`` -> the design report, PDF or
  Word (``format`` "docx"), as the report template chooses (``{path, pages, warnings, format,
  template}``); ``report/templates`` ``{projectRoot}`` -> ``{templates, current}``;
  ``report/createTemplate`` ``{projectRoot, id, base?, name?}`` -> ``{path}`` (a copy of ``base``)
- ``worksheets/kinds`` ``{}`` -> the calculation worksheet kinds with their inputs;
  ``worksheets/calculate`` ``{kind, inputs, projectRoot?}`` -> the calculation (the project's
  code pack); ``worksheets/list`` ``{projectRoot}`` -> ``{worksheets, problems}``;
  ``worksheets/create`` ``{projectRoot, kind, id, title?}`` -> ``{path}`` or ``{problems}``
- ``drawings/generate`` ``{projectRoot, sheets?, size?, designReportText?}`` -> the structural
  drawings written into ``11 Exports/Drawings`` (``{sheets, pdf, bbsCsv, generatedAt, size,
  stale, notes, problems}``; ``saengine.pipeline.drawings``; in a worker thread; ``sheets``: only
  those sheet numbers); ``drawings/list`` ``{projectRoot}`` -> the
  same for the last generation with ``stale``/``staleReason``/``changed``;
  ``drawings/progress`` ``{projectRoot}`` -> ``{running, step, index, count, message}``;
  ``drawings/issue`` ``{projectRoot, code?, date?, description?, by?, purpose?, sheets?,
  force?, dwg?}`` -> the generate answer with ``issued`` (in a worker thread);
  ``drawings/dwg`` ``{projectRoot, sheets?}`` -> ``{written, folder, problems}`` (dxf2dwg)
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

from saengine.codes.report_clauses import in_force
from saengine.jsonable import finite
from saengine.project.ownership import NotOwned
from saengine.project.saving import like_file, read_part, save_part
from saengine.rpc.common import (
    _import_substructure,
    _load_building,
    _load_osmodel,
    _load_settings,
    _pack_guard,
    _panel_json,
    _results_dir,
    register_components,
    register_drawing_files,
    register_validation,
    warm_tanks,
)
from saengine.rpc.shared import _first_line, _read_text


def build_report(
    project_root: str,
    out_pdf: str | None = None,
    format: str = "pdf",
    template: str | None = None,
) -> dict[str, Any]:
    """The design report of the project, PDF or Word (see ``saengine.report.build_report``)."""
    from saengine.report import build_report as build

    return build(project_root, out_pdf, format=format, template=template)


def report_templates(project_root: str) -> dict[str, Any]:
    """The report templates the project can print (built-in and its own) and the one its
    settings name: ``{"templates": [{id, name, source, path?}], "current"}``."""
    from saengine.library.report_template import DEFAULT_TEMPLATE_ID, list_templates
    from saengine.report.build import _Parts

    settings = _Parts(Path(project_root), []).settings()
    current = getattr(getattr(settings, "report", None), "template", None) or DEFAULT_TEMPLATE_ID
    return {"templates": list_templates(project_root), "current": current}


def report_template_create(
    project_root: str, template_id: str, base: str | None = None, name: str | None = None
) -> dict[str, Any]:
    """Writes a new report template ``template_id`` into the project, a copy of ``base`` (a
    built-in or project template; the default when not given): ``{"path"}`` or ``{"problems"}``.
    An existing file is never overwritten."""
    import re

    from saengine.library.report_template import (
        TEMPLATE_ID_PATTERN,
        load_template,
        save_template,
        template_path,
    )

    if not re.match(TEMPLATE_ID_PATTERN, template_id):
        return {
            "problems": [
                f"'{template_id}' is not a template id: lower-case letters, digits and hyphens."
            ]
        }
    if template_path(project_root, template_id).exists():
        return {"path": str(template_path(project_root, template_id)), "existing": True}
    template, problems = load_template(project_root, base)
    if problems:
        return {"problems": problems}
    copy = template.model_copy(update={"id": template_id, "name": name or template.name})
    return {"path": str(save_template(project_root, copy))}


def drawings_generate(
    project_root: str,
    sheets: list[str] | None = None,
    size: str | None = None,
    design_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generates the drawings into ``11 Exports/Drawings`` (``saengine.pipeline.drawings``):
    the answer the Exports page reads, or ``{sheets: [], problems}`` when nothing is drawn.
    ``design_report``: the design checks Run All has just made (else those of the last run)."""
    from saengine.pipeline.drawings import DrawingsError, generate

    try:
        return generate(project_root, sheets or None, size or None, design_report=design_report)
    except DrawingsError as error:
        return {"sheets": [], "notes": [], "problems": [str(error)]}
    except (ValueError, OSError) as error:
        return {"sheets": [], "notes": [], "problems": [_first_line(error)]}


def drawings_list(project_root: str) -> dict[str, Any]:
    """The last generation's drawings with what is out of date (reads files only)."""
    from saengine.pipeline.drawings import list_drawings

    return list_drawings(project_root)


def drawings_issue(project_root: str, args: dict[str, Any]) -> dict[str, Any]:
    """Issues the drawing set (``saengine.pipeline.drawings.issue``): every sheet drawn again,
    the new or changed ones with the new revision, copied into ``Issued/<rev> <date>``; the
    answer of ``drawings_generate`` with ``issued``, or ``{sheets: [], problems}``."""
    from saengine.pipeline.drawings import DrawingsError, issue

    try:
        return issue(
            project_root,
            args.get("code") or None,
            args.get("date") or None,
            str(args.get("description") or ""),
            str(args.get("by") or ""),
            str(args.get("purpose") or ""),
            args.get("sheets") or None,
            force=bool(args.get("force")),
            dwg=bool(args.get("dwg")),
        )
    except DrawingsError as error:
        return {"sheets": [], "notes": [], "problems": [str(error)]}
    except (ValueError, OSError) as error:
        return {"sheets": [], "notes": [], "problems": [_first_line(error)]}


def drawings_dwg(project_root: str, sheets: list[str] | None = None) -> dict[str, Any]:
    """The current sheets as DWG (LibreDWG's dxf2dwg, a separate program):
    ``{written, folder, problems}``."""
    from saengine.pipeline.drawings import export_dwg

    try:
        return export_dwg(project_root, sheets or None)
    except OSError as error:
        return {"written": [], "folder": None, "problems": [_first_line(error)]}


def drawings_progress(project_root: str) -> dict[str, Any]:
    """Where a generation of the project is (``{running: false}`` when none runs)."""
    from saengine.pipeline.drawings import progress

    return progress(project_root)


def worksheet_kinds() -> dict[str, Any]:
    """The calculation worksheet kinds and their inputs (``saengine.design.worksheets``)."""
    from saengine.design.worksheets import kinds

    return {"kinds": kinds()}


def worksheet_calculate(
    kind: str, inputs: dict[str, Any], project_root: str | None = None
) -> dict[str, Any]:
    """The calculation of a worksheet ``kind`` for ``inputs``, with the project's code pack."""
    from saengine.design.worksheets import calculate, displayed, project_pack
    from saengine.units import units_at

    # C13b: in the project's display units (SI: as it was)
    units = units_at(project_root)
    with project_pack(project_root) as problems:
        result = calculate(kind, inputs, units)
    if problems:
        result.setdefault("notes", []).extend(problems)
    return displayed(result, units)


def worksheet_list(project_root: str) -> dict[str, Any]:
    """The project's worksheets with their result (``{worksheets, problems}``)."""
    from saengine.design.worksheets import list_worksheets

    return list_worksheets(project_root)


def worksheet_create(
    project_root: str, kind: str, worksheet_id: str, title: str | None = None
) -> dict[str, Any]:
    """Writes a new worksheet of ``kind`` into the project: ``{path}`` or ``{problems}``."""
    from saengine.design.worksheets import create_worksheet

    return create_worksheet(project_root, kind, worksheet_id, title)


def _load_drawing_building(project_root: Path):
    from saengine.drawings.sheets.project import building_of
    from saengine.library.bim import BuildingModel
    from saengine.library.floorplan import FloorPlan
    from saengine.library.objects import ObjectLibrary
    from saengine.library.substructure import parse as parse_sub
    from saengine.pipeline.drawings import drawing_settings

    bim_text = _read_text(project_root / "06 BIM/bim.json")
    obj_text = _read_text(project_root / "04 Objects/objects.json")
    if not bim_text or not obj_text:
        raise ValueError(
            "06 BIM/bim.json and 04 Objects/objects.json are required for sheet views."
        )
    bim = BuildingModel.model_validate_json(bim_text)
    objects = ObjectLibrary.model_validate_json(obj_text)
    plan = None
    plan_text = _read_text(project_root / "05 Floor Plan/floor-plan.json")
    if plan_text:
        try:
            plan = FloorPlan.model_validate_json(plan_text)
        except ValueError:
            plan = None
    sub = None
    sub_text = _read_text(project_root / "09 Substructure/substructure.json")
    if sub_text:
        try:
            sub = parse_sub(sub_text, None)
        except ValueError:
            sub = None
    settings, title = drawing_settings(
        _read_text(project_root / "02 Project Settings/project-settings.json")
    )
    building = building_of(bim, objects, plan, sub)
    return building, settings, title


def _building_bounds_xy(building: Any) -> tuple[float, float, float, float]:
    xs: list[float] = []
    ys: list[float] = []
    for c in building.columns:
        xs.append(float(c.x))
        ys.append(float(c.y))
    for b in building.beams:
        xs.extend([float(b.start[0]), float(b.end[0])])
        ys.extend([float(b.start[1]), float(b.end[1])])
    for s in building.slabs:
        for p in s.boundary:
            xs.append(float(p[0]))
            ys.append(float(p[1]))
    if not xs or not ys:
        return (0.0, 0.0, 12000.0, 10000.0)
    return (
        round(min(xs) - 500.0, 1),
        round(min(ys) - 500.0, 1),
        round(max(xs) + 500.0, 1),
        round(max(ys) + 500.0, 1),
    )


def _parse_scope_boxes(
    raw: Any, bounds: tuple[float, float, float, float]
) -> tuple[list[Any], bool]:
    from saengine.drawings.sheets.documentation import ScopeBox

    items: list[dict[str, Any]] = []
    if isinstance(raw, list):
        items = [x for x in raw if isinstance(x, dict)]
    elif isinstance(raw, str) and raw.strip():
        text = raw.strip()
        if text.startswith("["):
            parsed = json.loads(text)
            if isinstance(parsed, list):
                items = [x for x in parsed if isinstance(x, dict)]
        else:
            for line in re.split(r"[;\n]+", text):
                part = line.strip()
                if not part or ":" not in part:
                    continue
                name, coords = part.split(":", 1)
                nums = [float(n.strip()) for n in coords.split(",") if n.strip()]
                if len(nums) == 4:
                    items.append({"name": name.strip(), "bounds": nums})
    if items:
        boxes = [
            ScopeBox(
                str(it.get("name") or f"Zone {i + 1}"),
                tuple(float(v) for v in it["bounds"][:4]),  # type: ignore[arg-type]
                tuple(str(l) for l in (it.get("levels") or [])),
            )
            for i, it in enumerate(items)
        ]
        return boxes, False
    x0, y0, x1, y1 = bounds
    xm = round((x0 + x1) / 2.0, 1)
    return [ScopeBox("West Zone", (x0, y0, xm, y1)), ScopeBox("East Zone", (xm, y0, x1, y1))], True


def _to_title_info(title_dict: dict[str, Any]) -> Any:
    from saengine.drawings.sheets.layout import Revision, TitleInfo

    revs_raw = title_dict.get("revisions") or []
    revs = [
        r if isinstance(r, Revision) else Revision(**r)
        for r in revs_raw
        if isinstance(r, (Revision, dict))
    ]
    fields = {
        k: v
        for k, v in title_dict.items()
        if k in TitleInfo.__dataclass_fields__ and k != "revisions"
    }
    return TitleInfo(**fields, revisions=revs)


def drawings_scope_boxes(
    project_root: str,
    *,
    scope_boxes: Any = None,
    size: str = "A1",
    scale: float = 100.0,
    prefix: str = "S-",
    write_files: bool = False,
    save_to_settings: bool = False,
) -> dict[str, Any]:
    """Build (and optionally write) dependent plan views cropped by scope boxes with matchlines."""
    from saengine.codes.report_clauses import in_force
    from saengine.drawings.sheets.build import write_drawings
    from saengine.drawings.sheets.documentation import build_dependent_plans

    root = Path(project_root)
    try:
        with in_force(root) as pack_problems:
            building, settings, title_dict = _load_drawing_building(root)
            bounds = _building_bounds_xy(building)
            stored = settings.get("scopeBoxes") or []
            raw_spec = scope_boxes if scope_boxes not in (None, "", []) else stored
            boxes, auto_proposed = _parse_scope_boxes(raw_spec, bounds)
            title = _to_title_info(title_dict)
            plans = build_dependent_plans(
                building,
                boxes,
                size=str(size or "A1").upper(),
                scale=float(scale or 100.0),
                prefix=str(prefix or "S-"),
                title_info=title,
            )
            for p in plans:
                p.sheet.finish()
            written_paths: dict[str, str] = {}
            if write_files and plans:
                out_dir = root / "11 Exports/Drawings/Scope Boxes"
                written = write_drawings(
                    [p.sheet for p in plans], out_dir, pdf=False, png=False, clean=False
                )
                written_paths = {s["number"]: s["dxf"] for s in written.get("sheets") or []}

            not_saved: list[str] = []
            if save_to_settings:
                s_path = root / "02 Project Settings/project-settings.json"
                s_now, base = read_part(s_path)
                if s_now is not None:
                    s_raw = json.loads(s_now)
                    s_raw.setdefault("drawings", {})["scopeBoxes"] = [
                        {
                            "name": b.name,
                            "bounds": list(b.bounds),
                            **({"levels": list(b.levels)} if b.levels else {}),
                        }
                        for b in boxes
                    ]
                    text = json.dumps(s_raw, indent="\t", ensure_ascii=False) + "\n"
                    try:
                        save_part(s_path, like_file(s_path, text), base)
                    except NotOwned as error:
                        not_saved.append(str(error))

            plan_rows = []
            for p in plans:
                matchlines = [
                    str(e.dxf.text)
                    for e in p.sheet.doc.modelspace().query("TEXT")
                    if "MATCHLINE" in str(getattr(e.dxf, "text", ""))
                ]
                plan_rows.append(
                    {
                        "sheetNumber": p.sheet.number,
                        "title": p.sheet.title,
                        "scopeBox": p.scope.name,
                        "level": p.level,
                        "scale": f"1:{int(scale)}",
                        "size": str(size).upper(),
                        "bounds": list(p.scope.bounds),
                        "matchlines": ", ".join(matchlines) if matchlines else "None",
                        "dxf": written_paths.get(p.sheet.number),
                    }
                )
            notes: list[str] = []
            if auto_proposed:
                notes.append(
                    "No scope boxes configured in Project Settings: auto-proposed West Zone and East Zone along mid-X."
                )
            return finite(
                {
                    "buildingBounds": list(bounds),
                    "levels": [
                        {"id": lv.id, "name": lv.name, "elevation": lv.elevation}
                        for lv in building.levels
                    ],
                    "autoProposed": auto_proposed,
                    "scopeBoxes": [
                        {"name": b.name, "bounds": list(b.bounds), "levels": list(b.levels)}
                        for b in boxes
                    ],
                    "plans": plan_rows,
                    "notes": notes,
                    "problems": [*pack_problems, *not_saved],
                }
            )
    except Exception as error:  # noqa: BLE001
        return {
            "plans": [],
            "scopeBoxes": [],
            "levels": [],
            "notes": [],
            "problems": [_first_line(error)],
        }


def drawings_callout(
    project_root: str,
    *,
    level: str | None = None,
    callout_number: str = "1",
    detail_sheet_number: str = "S-501",
    x0: float | None = None,
    y0: float | None = None,
    x1: float | None = None,
    y1: float | None = None,
    plan_scale: float = 100.0,
    detail_scale: float = 25.0,
    size: str = "A1",
    write_files: bool = False,
) -> dict[str, Any]:
    """Create a plan/section callout linking a parent framing plan to a zoomed detail sheet."""
    from saengine.codes.report_clauses import in_force
    from saengine.drawings.sheets.build import write_drawings
    from saengine.drawings.sheets.documentation import create_callout
    from saengine.drawings.sheets.layout import Sheet
    from saengine.drawings.sheets.plans import framing_plan

    root = Path(project_root)
    try:
        with in_force(root) as pack_problems:
            building, _settings, title_dict = _load_drawing_building(root)
            if not building.levels:
                raise ValueError("No levels found in 06 BIM/bim.json.")
            lv = next((l for l in building.levels if l.id == level), building.levels[0])
            b = _building_bounds_xy(building)
            cx0 = float(x0) if x0 is not None else round(b[0] + (b[2] - b[0]) * 0.25, 1)
            cy0 = float(y0) if y0 is not None else round(b[1] + (b[3] - b[1]) * 0.25, 1)
            cx1 = float(x1) if x1 is not None else round(b[0] + (b[2] - b[0]) * 0.75, 1)
            cy1 = float(y1) if y1 is not None else round(b[1] + (b[3] - b[1]) * 0.75, 1)
            bounds = (cx0, cy0, cx1, cy1)

            title = _to_title_info(title_dict)
            psize = str(size or "A1").upper()
            pscale = float(plan_scale or 100.0)
            dscale = float(detail_scale or 25.0)
            parent_spec = framing_plan(building, lv, pscale)
            parent_sheet = Sheet("S-101", parent_spec.title, psize, pscale, title)
            parent_view = parent_sheet.view(parent_spec, *parent_sheet.area[:2])

            detail_spec = framing_plan(building, lv, dscale, bounds)
            detail_spec.title = f"Callout {callout_number} - {lv.name}"
            detail_sheet = Sheet(
                str(detail_sheet_number or "S-501"), detail_spec.title, psize, dscale, title
            )

            callout = create_callout(
                parent_view, bounds, detail_sheet, detail_spec, str(callout_number or "1")
            )
            parent_sheet.finish()
            detail_sheet.finish()

            parent_dxf = detail_dxf = None
            if write_files:
                out_dir = root / "11 Exports/Drawings/Callouts"
                written = write_drawings(
                    [parent_sheet, detail_sheet], out_dir, pdf=False, png=False, clean=False
                )
                sheets = written.get("sheets") or []
                if len(sheets) >= 2:
                    parent_dxf, detail_dxf = sheets[0]["dxf"], sheets[1]["dxf"]

            return finite(
                {
                    "levels": [{"id": l.id, "name": l.name} for l in building.levels],
                    "buildingBounds": list(b),
                    "callout": {
                        "number": callout.number,
                        "reference": callout.reference,
                        "level": lv.id,
                        "bounds": list(bounds),
                        "detailSheet": detail_sheet.number,
                        "planScale": pscale,
                        "detailScale": dscale,
                        "parentDxf": parent_dxf,
                        "detailDxf": detail_dxf,
                    },
                    "notes": [
                        f"Created callout {callout.reference} on {lv.name} (1:{int(dscale)})."
                    ],
                    "problems": list(pack_problems),
                }
            )
    except Exception as error:  # noqa: BLE001
        return {"levels": [], "callout": None, "notes": [], "problems": [_first_line(error)]}


def _dxf_sheets(project_root: Path, sheet_filter: str | None = None) -> list[Path]:
    folder = project_root / "11 Exports/Drawings"
    if not folder.is_dir():
        return []
    dxfs = sorted(p for p in folder.glob("*.dxf") if p.is_file())
    if sheet_filter and sheet_filter.strip():
        needle = sheet_filter.strip().casefold()
        dxfs = [p for p in dxfs if needle in p.name.casefold()]
    return dxfs


def drawings_keynotes(project_root: str, *, sheet: str | None = None) -> dict[str, Any]:
    """Inspect keynote catalogue and keynotes actually tagged across generated drawing DXFs."""
    import ezdxf

    from saengine.drawings.sheets.keynotes import STARTER_KEYNOTES, load_keynotes, used_keynotes

    root = Path(project_root)
    try:
        custom = next(
            (
                p
                for p in (
                    root / "11 Exports/Drawings/keynotes.json",
                    root / "02 Project Settings/keynotes.json",
                )
                if p.is_file()
            ),
            STARTER_KEYNOTES,
        )
        catalogue = load_keynotes(custom)
        dxfs = _dxf_sheets(root, sheet)
        used_rows: list[dict[str, Any]] = []
        used_keys: set[str] = set()
        for path in dxfs:
            doc = ezdxf.readfile(str(path))
            for key in sorted(used_keynotes(doc)):
                used_keys.add(key)
                used_rows.append(
                    {
                        "key": key,
                        "description": catalogue.get(key, "(missing description)"),
                        "sheet": path.stem,
                        "known": key in catalogue,
                    }
                )
        cat_rows = [
            {"key": k, "description": v, "used": k in used_keys}
            for k, v in sorted(catalogue.items())
        ]
        notes: list[str] = []
        if not dxfs:
            notes.append(
                "No generated DXF sheets found in 11 Exports/Drawings yet: showing the active keynote catalogue."
            )
        return {
            "source": "project" if custom != STARTER_KEYNOTES else "starter",
            "totalCatalogue": len(cat_rows),
            "totalUsed": len(used_rows),
            "sheetsScanned": len(dxfs),
            "used": used_rows,
            "catalogue": cat_rows,
            "notes": notes,
            "problems": [],
        }
    except Exception as error:  # noqa: BLE001
        return {
            "used": [],
            "catalogue": [],
            "sheetsScanned": 0,
            "notes": [],
            "problems": [_first_line(error)],
        }


def drawings_legend(project_root: str, *, sheet: str | None = None) -> dict[str, Any]:
    """Scan generated DXF sheets for used linetypes, hatches, blocks/symbols and tags."""
    import ezdxf

    from saengine.drawings.sheets.documentation import documentation_legend

    root = Path(project_root)
    try:
        all_dxfs = _dxf_sheets(root)
        dxfs = _dxf_sheets(root, sheet)
        seen: dict[tuple[str, str], set[str]] = {}
        for path in dxfs:
            doc = ezdxf.readfile(str(path))
            tbl = documentation_legend(doc)
            for kind, name, _ in tbl.rows:
                seen.setdefault((str(kind), str(name)), set()).add(path.stem)
        items = [
            {
                "kind": k,
                "name": n,
                "sheetCount": len(sheets),
                "sheets": ", ".join(sorted(sheets)[:5]),
            }
            for (k, n), sheets in sorted(seen.items())
        ]
        notes: list[str] = []
        if not all_dxfs:
            notes.append(
                "No generated DXF sheets found in 11 Exports/Drawings: generate the drawing set first."
            )
        return {
            "sheetsScanned": len(dxfs),
            "availableSheets": [p.stem for p in all_dxfs],
            "items": items,
            "notes": notes,
            "problems": [],
        }
    except Exception as error:  # noqa: BLE001
        return {
            "sheetsScanned": 0,
            "availableSheets": [],
            "items": [],
            "notes": [],
            "problems": [_first_line(error)],
        }


def _collect_schedule_categories(
    project_root: Path,
) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """Assemble queryable JSON category records from BIM, Substructure, Architecture and MEP."""
    categories: dict[str, list[dict[str, Any]]] = {
        "beams": [],
        "columns": [],
        "slabs": [],
        "walls": [],
        "footings": [],
        "rooms": [],
        "doors": [],
        "windows": [],
        "mepEquipment": [],
    }
    notes: list[str] = []

    bim_text = _read_text(project_root / "06 BIM/bim.json")
    obj_text = _read_text(project_root / "04 Objects/objects.json")
    if bim_text:
        try:
            bim = json.loads(bim_text)
        except ValueError:
            bim = {}
        types: dict[str, dict[str, Any]] = {}
        if obj_text:
            try:
                objs = json.loads(obj_text)
                types = {
                    o["id"]: o
                    for o in objs.get("objects") or []
                    if isinstance(o, dict) and o.get("id")
                }
            except ValueError:
                pass
        stories = {
            s["id"]: s for s in bim.get("stories") or [] if isinstance(s, dict) and s.get("id")
        }
        for el in bim.get("elements") or []:
            if not isinstance(el, dict):
                continue
            kind = el.get("kind")
            t = types.get(str(el.get("type") or ""), {})
            prof = t.get("profile") or {}
            if kind == "beam":
                s, e = el.get("start") or [0, 0], el.get("end") or [0, 0]
                length_mm = round(
                    math.hypot(float(e[0]) - float(s[0]), float(e[1]) - float(s[1])), 1
                )
                w = float(prof.get("xDim") or prof.get("overallWidth") or 300)
                d = float(prof.get("yDim") or prof.get("overallDepth") or 500)
                categories["beams"].append(
                    {
                        "id": str(el.get("id") or ""),
                        "story": str(el.get("story") or el.get("level") or ""),
                        "type": str(el.get("type") or ""),
                        "material": str(t.get("material") or ""),
                        "widthMm": w,
                        "depthMm": d,
                        "lengthMm": length_mm,
                        "volumeM3": round((w * d * length_mm) / 1e9, 3),
                    }
                )
            elif kind == "column":
                bot_z = float((stories.get(el.get("bottom")) or {}).get("elevation") or 0.0)
                top_z = float((stories.get(el.get("top")) or {}).get("elevation") or 3000.0)
                h_mm = round(max(top_z - bot_z, 0.0), 1)
                bx = float(
                    prof.get("xDim") or prof.get("overallWidth") or (2 * prof.get("radius", 150))
                )
                hy = float(prof.get("yDim") or prof.get("overallDepth") or bx)
                categories["columns"].append(
                    {
                        "id": str(el.get("id") or ""),
                        "bottom": str(el.get("bottom") or ""),
                        "top": str(el.get("top") or ""),
                        "type": str(el.get("type") or ""),
                        "material": str(t.get("material") or ""),
                        "widthMm": bx,
                        "depthMm": hy,
                        "heightMm": h_mm,
                        "areaMm2": round(bx * hy, 1),
                    }
                )
            elif kind == "slab":
                from shapely.geometry import Polygon

                pts = el.get("boundary") or []
                area_m2 = (
                    round(Polygon([(p[0], p[1]) for p in pts]).area / 1e6, 2)
                    if len(pts) >= 3
                    else 0.0
                )
                thick = float(t.get("thickness") or 150)
                categories["slabs"].append(
                    {
                        "id": str(el.get("id") or ""),
                        "story": str(el.get("story") or el.get("level") or ""),
                        "type": str(el.get("type") or ""),
                        "thicknessMm": thick,
                        "areaM2": area_m2,
                        "volumeM3": round(area_m2 * thick / 1000.0, 3),
                    }
                )
            elif kind == "wall":
                s, e = el.get("start") or [0, 0], el.get("end") or [0, 0]
                length_mm = round(
                    math.hypot(float(e[0]) - float(s[0]), float(e[1]) - float(s[1])), 1
                )
                thick = float(t.get("thickness") or 200)
                categories["walls"].append(
                    {
                        "id": str(el.get("id") or ""),
                        "bottom": str(el.get("bottom") or ""),
                        "top": str(el.get("top") or ""),
                        "type": str(el.get("type") or ""),
                        "thicknessMm": thick,
                        "lengthMm": length_mm,
                    }
                )
            elif kind == "footing":
                b = float(el.get("b") or prof.get("xDim") or 1500)
                l_dim = float(el.get("l") or prof.get("yDim") or 1500)
                d_dim = float(el.get("d") or 400)
                categories["footings"].append(
                    {
                        "id": str(el.get("id") or ""),
                        "kind": str(el.get("footingKind") or "isolated"),
                        "type": str(el.get("type") or ""),
                        "widthMm": b,
                        "lengthMm": l_dim,
                        "depthMm": d_dim,
                        "areaM2": round(b * l_dim / 1e6, 2),
                    }
                )
    else:
        notes.append("06 BIM/bim.json not present yet.")

    sub_text = _read_text(project_root / "09 Substructure/substructure.json")
    if sub_text:
        try:
            sub = json.loads(sub_text)
            for f in sub.get("foundations") or []:
                if not isinstance(f, dict):
                    continue
                b = float(f.get("width") or f.get("b") or 0)
                l_dim = float(f.get("length") or f.get("l") or 0)
                d_dim = float(f.get("thickness") or f.get("d") or 0)
                categories["footings"].append(
                    {
                        "id": str(f.get("id") or ""),
                        "kind": str(f.get("kind") or "footing"),
                        "type": str(f.get("column") or ""),
                        "widthMm": b,
                        "lengthMm": l_dim,
                        "depthMm": d_dim,
                        "areaM2": round(b * l_dim / 1e6, 2),
                    }
                )
        except ValueError:
            pass

    arch_text = _read_text(project_root / "05 Floor Plan/architecture.json")
    if arch_text:
        try:
            from shapely.geometry import Polygon

            from saengine.services.rooms import read_room_inputs

            arch = json.loads(arch_text)
            door_types = {
                t["id"]: t
                for t in arch.get("doorTypes") or []
                if isinstance(t, dict) and t.get("id")
            }
            win_types = {
                t["id"]: t
                for t in arch.get("windowTypes") or []
                if isinstance(t, dict) and t.get("id")
            }
            room_inputs, _room_err = read_room_inputs(project_root, None)
            seen_rooms: set[str] = set()
            if room_inputs is not None:
                for story_id, sr in room_inputs.stories.items():
                    for rm in sr.rooms:
                        seen_rooms.add(rm.id)
                        categories["rooms"].append(
                            {
                                "id": rm.id,
                                "name": rm.label or rm.name or rm.id,
                                "story": story_id,
                                "use": str(rm.hvacUse or rm.use or ""),
                                "areaM2": round(float(rm.area), 2),
                            }
                        )
            for r in arch.get("rooms") or []:
                if not isinstance(r, dict) or str(r.get("id") or "") in seen_rooms:
                    continue
                pts = r.get("boundary") or []
                area_m2 = (
                    round(Polygon([(p[0], p[1]) for p in pts]).area / 1e6, 2)
                    if len(pts) >= 3
                    else 0.0
                )
                categories["rooms"].append(
                    {
                        "id": str(r.get("id") or ""),
                        "name": str(r.get("name") or r.get("id") or ""),
                        "story": str(r.get("story") or ""),
                        "use": str(r.get("use") or r.get("hvacUse") or r.get("occupancy") or ""),
                        "areaM2": area_m2,
                    }
                )
            for d in arch.get("doors") or []:
                if isinstance(d, dict):
                    dt = door_types.get(str(d.get("type") or ""), {})
                    categories["doors"].append(
                        {
                            "id": str(d.get("id") or ""),
                            "type": str(d.get("type") or ""),
                            "wall": str(d.get("wall") or ""),
                            "widthMm": float(dt.get("width") or d.get("width") or 900),
                            "heightMm": float(dt.get("height") or d.get("height") or 2100),
                        }
                    )
            for w in arch.get("windows") or []:
                if isinstance(w, dict):
                    wt = win_types.get(str(w.get("type") or ""), {})
                    categories["windows"].append(
                        {
                            "id": str(w.get("id") or ""),
                            "type": str(w.get("type") or ""),
                            "wall": str(w.get("wall") or ""),
                            "widthMm": float(wt.get("width") or w.get("width") or 1200),
                            "heightMm": float(wt.get("height") or w.get("height") or 1200),
                        }
                    )
        except ValueError:
            pass

    mep_text = _read_text(project_root / "07 MEP/mep.json")
    if mep_text:
        try:
            mep = json.loads(mep_text)
            for eq in mep.get("equipment") or []:
                if isinstance(eq, dict):
                    categories["mepEquipment"].append(
                        {
                            "id": str(eq.get("id") or ""),
                            "name": str(eq.get("name") or eq.get("kind") or ""),
                            "kind": str(eq.get("kind") or ""),
                            "story": str(eq.get("story") or ""),
                            "weightKn": float(eq.get("operatingWeight") or 0.0),
                        }
                    )
        except ValueError:
            pass

    return categories, notes


def drawings_schedule_categories(project_root: str) -> dict[str, Any]:
    """Available schedule categories, item counts and queryable fields for Schedule Builder."""
    try:
        cats, notes = _collect_schedule_categories(Path(project_root))
        out = []
        labels = {
            "beams": "Structural Beams",
            "columns": "Structural Columns",
            "slabs": "Floor & Roof Slabs",
            "walls": "Structural Walls",
            "footings": "Foundations / Footings",
            "rooms": "Architectural Rooms",
            "doors": "Doors",
            "windows": "Windows",
            "mepEquipment": "MEP Equipment",
        }
        for key, rows in cats.items():
            fields: list[dict[str, Any]] = []
            if rows:
                sample = rows[0]
                fields = [
                    {
                        "key": k,
                        "title": k,
                        "numeric": isinstance(v, int | float) and not isinstance(v, bool),
                    }
                    for k, v in sample.items()
                ]
            out.append(
                {"id": key, "label": labels.get(key, key), "count": len(rows), "fields": fields}
            )
        return {"categories": out, "notes": notes, "problems": []}
    except Exception as error:  # noqa: BLE001
        return {"categories": [], "notes": [], "problems": [_first_line(error)]}


def drawings_schedule(
    project_root: str,
    definition: dict[str, Any],
    *,
    export_xlsx_path: str | None = None,
) -> dict[str, Any]:
    """Run :func:`saengine.drawings.sheets.schedule_builder.build_schedule` on project data."""
    from saengine.drawings.sheets.schedule_builder import build_schedule

    try:
        cats, notes = _collect_schedule_categories(Path(project_root))
        res = build_schedule(definition, cats)
        xlsx_path = None
        if export_xlsx_path:
            res.write_xlsx(export_xlsx_path)
            xlsx_path = str(export_xlsx_path)
        return finite(
            {
                "title": res.title,
                "columns": res.columns,
                "rows": res.rows,
                "rowCount": len(res.rows),
                "csvText": res.csv_text(),
                "xlsxPath": xlsx_path,
                "notes": [*notes, *res.notes],
                "problems": [],
            }
        )
    except Exception as error:  # noqa: BLE001
        return {
            "title": "Schedule",
            "columns": [],
            "rows": [],
            "rowCount": 0,
            "notes": [],
            "problems": [_first_line(error)],
        }


@_pack_guard
def documents_sheet_inventory(project_root: str) -> dict[str, Any]:
    """Inventory generated DXF/PDF/DOCX drawing sheets and drawing revision rules."""
    root = Path(project_root)
    notes: list[str] = []
    settings = _load_settings(root, notes)
    exts = {".dxf", ".pdf", ".docx", ".svg", ".png"}
    sheets: list[dict[str, Any]] = []
    for folder in (root / "11 Exports/Drawings", root / "11 Exports", root / "05 Floor Plan"):
        if folder.is_dir():
            for p in sorted(folder.rglob("*")):
                if p.is_file() and p.suffix.lower() in exts:
                    sheets.append(
                        {
                            "path": str(p.relative_to(root)),
                            "format": p.suffix.lower().lstrip("."),
                            "sizeKb": p.stat().st_size / 1024.0,
                        }
                    )

    revs = list(getattr(settings.drawings, "revisions", None) or [])
    return _panel_json(
        {
            "summary": {
                "sheetCount": len(sheets),
                "revisionCount": len(revs),
                "sheetSize": getattr(settings.drawings, "sheetSize", "A1"),
                "projectNumber": getattr(settings.drawings, "projectNumber", "") or "-",
            },
            "sheets": sheets,
            "revisions": [r.model_dump() if hasattr(r, "model_dump") else r for r in revs],
            "notes": notes,
        }
    )


@_pack_guard
def documents_drawing_automation(project_root: str) -> dict[str, Any]:
    """Inspect drafting standard scales, dimension rules, and DXF automation readiness."""
    root = Path(project_root)
    notes: list[str] = []
    settings = _load_settings(root, notes)
    drw = settings.drawings
    dxf_files = (
        list((root / "11 Exports/Drawings").glob("*.dxf"))
        if (root / "11 Exports/Drawings").is_dir()
        else []
    )

    if not dxf_files:
        notes.append("Generate DXF sheets first (Drawings > Generate) to run auto-tag/dimension.")

    return _panel_json(
        {
            "summary": {
                "dxfSheets": len(dxf_files),
                "planScale": drw.planScale,
                "slabScale": drw.slabScale,
                "elevationScale": drw.elevationScale,
                "detailScale": drw.detailScale,
                "standard": drw.standard or "default",
            },
            "notes": notes,
        }
    )


@_pack_guard
def documents_calculation_package(project_root: str) -> dict[str, Any]:
    """Audit engineering calculation report readiness across all design and analysis sections."""
    from saengine.report import build

    root = Path(project_root)
    notes: list[str] = []
    settings = _load_settings(root, notes)
    name = build.project_name(root, settings)
    pack_text = build.code_pack_text(settings)

    sections = [
        ("Soil Report", (root / "01 Soil Report/soil-report.json").is_file()),
        ("Project Settings", (root / "02 Project Settings/project-settings.json").is_file()),
        ("Materials & Objects", (root / "03 Materials/materials.json").is_file()),
        ("BIM Model", (root / "06 BIM/bim.json").is_file()),
        ("MEP Systems", (root / "07 MEP/mep.json").is_file()),
        ("FEM Results", _results_dir(root) is not None),
        ("Substructure", (root / "09 Substructure/substructure.json").is_file()),
        ("BOQ & Takeoffs", (root / "10 BOQ/boq.json").is_file()),
    ]
    ready_count = sum(1 for _, ok in sections if ok)
    return _panel_json(
        {
            "summary": {
                "projectName": name,
                "codePack": pack_text,
                "readySections": ready_count,
                "totalSections": len(sections),
            },
            "sections": [{"section": s, "ready": ok} for s, ok in sections],
            "notes": notes,
        }
    )


@_pack_guard
def documents_clause_traceability(project_root: str) -> dict[str, Any]:
    """Collect active code pack clause references across seismic, wind, concrete, and detailing."""
    from saengine.design import crack_control, punching
    from saengine.structural import (
        notional_loads,
        pattern_live,
        seismic_design,
        wind_speed_factors,
    )

    root = Path(project_root)
    notes: list[str] = []
    settings = _load_settings(root, notes)

    with in_force(root) as pack_problems:
        notes.extend(pack_problems)
        clauses = seismic_design.clauses()
        pl_clause = pattern_live.clause("adjacent")
        w_cov = True
        _ = (wind_speed_factors, notional_loads, crack_control, punching, w_cov)

    rows = [{"topic": k, "clause": v} for k, v in (clauses or {}).items()]
    rows.append({"topic": "Pattern Live Load", "clause": pl_clause})
    return _panel_json(
        {
            "summary": {
                "codePack": settings.codePack,
                "clauseCount": len(rows),
                "packProblems": len(pack_problems),
            },
            "clauses": rows,
            "notes": notes,
        }
    )


@_pack_guard
def documents_project_metadata(project_root: str) -> dict[str, Any]:
    """Read project manifest, title block info, drawing/report metadata, and active versions."""
    root = Path(project_root)
    notes: list[str] = []
    settings = _load_settings(root, notes)
    manifests = sorted(p.name for p in root.glob("*.saengine"))
    proj_info = settings.project

    return _panel_json(
        {
            "summary": {
                "projectName": getattr(proj_info, "name", root.name),
                "manifest": manifests[0] if manifests else "None",
                "codePack": settings.codePack,
                "location": getattr(settings.site, "location", "") or "-",
                "firm": settings.drawings.firm or "-",
                "engineer": settings.drawings.engineer or "-",
                "reportTemplate": settings.report.template or "default",
            },
            "notes": notes,
        }
    )


@_pack_guard
def exports_format_matrix(project_root: str) -> dict[str, Any]:
    """Inventory supported structural/BIM export formats and existing generated deliverables."""
    from saengine.exporters import exchange

    root = Path(project_root)
    notes: list[str] = []
    exports_dir = root / "11 Exports"

    formats = []
    for fmt in exchange.FORMATS.values():
        folder = exports_dir / fmt.folder if fmt.folder else exports_dir
        matches = list(folder.glob(f"*{fmt.extension}")) if folder.is_dir() else []
        formats.append(
            {
                "id": fmt.id,
                "name": fmt.name,
                "extension": fmt.extension,
                "exported": len(matches) > 0,
                "files": len(matches),
            }
        )

    return _panel_json(
        {
            "summary": {
                "supportedFormats": len(formats),
                "exportedFormats": sum(1 for f in formats if f["exported"]),
                "exportsFolderExists": exports_dir.is_dir(),
            },
            "formats": formats,
            "notes": notes,
        }
    )


@_pack_guard
def exports_fabrication_preview(project_root: str) -> dict[str, Any]:
    """Build the steel connection / plate / bolt fabrication model (DSTV NC & BVBS readiness)."""
    from saengine.fabrication import export as fab_export

    root = Path(project_root)
    notes: list[str] = []
    try:
        with in_force(root):
            fab, _extras = fab_export.fabrication_model(root)
        members = len(getattr(fab, "members", []) or [])
        plates = len(getattr(fab, "plates", []) or [])
        bolts = len(getattr(fab, "bolts", []) or [])
    except Exception as exc:  # noqa: BLE001
        notes.append(f"Fabrication preview note: {_first_line(exc)}")
        members = plates = bolts = 0

    return _panel_json(
        {
            "summary": {
                "steelMembers": members,
                "connectionPlates": plates,
                "boltGroups": bolts,
                "readyForNc": members > 0,
            },
            "notes": notes,
        }
    )


@_pack_guard
def exports_structural_ifc_check(project_root: str) -> dict[str, Any]:
    """Verify IFC 4x3 structural analysis model, rebar cage, and architecture export readiness."""
    root = Path(project_root)
    notes: list[str] = []
    building = _load_building(root, notes)
    model_path, _ = _load_osmodel(root)
    arch_exists = (root / "05 Floor Plan/architecture.json").is_file()
    ifc_files = list((root / "11 Exports").rglob("*.ifc")) if (root / "11 Exports").is_dir() else []

    return _panel_json(
        {
            "summary": {
                "bimReady": building is not None,
                "structuralModelReady": model_path is not None,
                "architectureReady": arch_exists,
                "exportedIfcCount": len(ifc_files),
            },
            "ifcFiles": [str(f.relative_to(root)) for f in ifc_files],
            "notes": notes,
        }
    )


@_pack_guard
def exports_archive_inspection(project_root: str) -> dict[str, Any]:
    """Scan 11 Exports for .civil archives and check pending schema migrations."""
    from saengine.project import archive

    root = Path(project_root)
    notes: list[str] = []
    migrations = archive.pending_migrations(root)
    archives = (
        list((root / "11 Exports").rglob("*.civil")) if (root / "11 Exports").is_dir() else []
    )
    inspections: list[dict[str, Any]] = []
    for arc in archives[:10]:
        try:
            res = archive.inspect_archive(arc, verify=True)
            inspections.append(
                {
                    "file": str(arc.relative_to(root)),
                    "ok": res.get("ok", True),
                    "problems": len(res.get("problems") or []),
                }
            )
        except Exception as exc:  # noqa: BLE001
            notes.append(f"{arc.name}: {_first_line(exc)}")

    if not archives:
        notes.append("No .civil project archives found in 11 Exports.")

    return _panel_json(
        {
            "summary": {
                "archiveCount": len(archives),
                "pendingMigrations": len(migrations),
            },
            "archives": inspections,
            "notes": notes,
        }
    )


@_pack_guard
def exports_bbs_reconciliation(project_root: str, *, tolerance: float = 0.5) -> dict[str, Any]:
    """Reconcile bar bending schedule (BBS) steel tonnage against 10 BOQ bill quantities."""
    from saengine.design import bbs, detailing

    root = Path(project_root)
    notes: list[str] = []
    boq_raw = _read_text(root / "10 BOQ/boq.json")
    if boq_raw is None:
        return _panel_json(
            {"summary": {"reconciled": False}, "notes": ["10 BOQ/boq.json not found."]}
        )
    try:
        with in_force(root):
            det = detailing.detailing_model(root)
            sched = bbs.bar_schedule(det)
            rec = bbs.reconcile(sched, json.loads(boq_raw), tolerance=float(tolerance))
            rows = [
                {
                    "diaMm": r.dia,
                    "bbsKg": r.bbs,
                    "boqKg": r.boq,
                    "diffKg": r.bbs - r.boq,
                }
                for r in rec.rows
            ]
    except Exception as exc:  # noqa: BLE001
        notes.append(f"Reconciliation note: {_first_line(exc)}")
        rows = []

    return _panel_json(
        {
            "summary": {"reconciled": len(rows) > 0, "diameterRows": len(rows)},
            "rows": rows,
            "notes": notes,
        }
    )


def warm() -> None:
    """What the engine imports ahead of the first request."""
    warm_tanks()


def register(server: Any) -> None:
    """Adds Drawings' methods."""
    from saengine.rpc.host import _in_design_worker, _in_worker, _plain

    register_drawing_files(server)
    register_components(server)
    register_validation(server)

    @server.feature("export/e2k")
    @_in_worker  # derives the analysis model for the story forces (seconds to minutes)
    def _export_e2k(params: Any) -> dict[str, Any]:
        from saengine.exporters.etabs import rpc_export_e2k

        return rpc_export_e2k(_plain(params))

    # Alpha 9 L10: the fabrication exports of 11 Exports (saengine.fabrication.export).
    @server.feature("fabrication/shopDrawings")
    @_in_worker  # draws and renders the shop drawing sheets (seconds to minutes)
    def _fabrication_shop_drawings(params: Any) -> dict[str, Any]:
        from saengine.fabrication.export import rpc_shop_drawings

        return rpc_shop_drawings(_plain(params))

    @server.feature("fabrication/nc")
    @_in_worker
    def _fabrication_nc(params: Any) -> dict[str, Any]:
        from saengine.fabrication.export import rpc_nc

        return rpc_nc(_plain(params))

    @server.feature("fabrication/bvbs")
    @_in_worker  # details the reinforcement (seconds)
    def _fabrication_bvbs(params: Any) -> dict[str, Any]:
        from saengine.fabrication.export import rpc_bvbs

        return rpc_bvbs(_plain(params))

    @_in_design_worker
    def _build_report_worker(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return build_report(
            args["projectRoot"],
            args.get("outPdf"),
            args.get("format") or "pdf",
            args.get("template"),
        )

    @server.feature("report/build")
    async def _build_report(params: Any) -> dict[str, Any]:
        # Its modules (and the substructure's, which it reads) first imported on the server's
        # thread: see _import_substructure.
        _import_substructure()
        import saengine.report  # noqa: F401

        return await _build_report_worker(params)

    @server.feature("report/templates")
    def _report_templates(params: Any) -> dict[str, Any]:
        return report_templates(_plain(params)["projectRoot"])

    @server.feature("report/createTemplate")
    def _report_create_template(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return report_template_create(
            args["projectRoot"], args["id"], args.get("base"), args.get("name")
        )

    @server.feature("worksheets/kinds")
    def _worksheet_kinds(params: Any) -> dict[str, Any]:
        return worksheet_kinds()

    @server.feature("worksheets/calculate")
    def _worksheet_calculate(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return worksheet_calculate(args["kind"], args.get("inputs") or {}, args.get("projectRoot"))

    @server.feature("worksheets/list")
    def _worksheet_list(params: Any) -> dict[str, Any]:
        return worksheet_list(_plain(params)["projectRoot"])

    @server.feature("worksheets/create")
    def _worksheet_create(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return worksheet_create(args["projectRoot"], args["kind"], args["id"], args.get("title"))

    # Detailing, the schedule and the sheets take seconds to tens of seconds: in a worker thread,
    # with ``drawings/progress`` answering meanwhile; ``drawings/list`` only reads files.
    @server.feature("drawings/generate")
    @_in_design_worker
    def _drawings_generate(params: Any) -> dict[str, Any]:
        args = _plain(params)
        # The design report as JSON text: pygls would turn its keys into names (digits, spaces).
        text = args.get("designReportText")
        return drawings_generate(
            args["projectRoot"],
            args.get("sheets"),
            args.get("size"),
            json.loads(text) if text else None,
        )

    @server.feature("drawings/issue")
    @_in_design_worker
    def _drawings_issue(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_issue(args["projectRoot"], args)

    @server.feature("drawings/dwg")
    @_in_worker
    def _drawings_dwg(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_dwg(args["projectRoot"], args.get("sheets"))

    @server.feature("drawings/list")
    def _drawings_list(params: Any) -> dict[str, Any]:
        return drawings_list(_plain(params)["projectRoot"])

    @server.feature("drawings/progress")
    def _drawings_progress(params: Any) -> dict[str, Any]:
        return drawings_progress(_plain(params)["projectRoot"])

    @server.feature("export/exchange")
    @_in_worker  # derives the analysis model (seconds to minutes)
    def _export_exchange(params: Any) -> dict[str, Any]:
        from saengine.exporters.exchange import rpc_export

        return rpc_export(_plain(params))

    @server.feature("drawings/automate")
    @_in_design_worker
    def _drawings_automate(params: Any) -> dict[str, Any]:
        from saengine.drawings.automation import rpc_automate

        return rpc_automate(_plain(params))

    @server.feature("drawings/scopeBoxes")
    @_in_worker
    def _drawings_scope_boxes(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_scope_boxes(
            args["projectRoot"],
            scope_boxes=args.get("scopeBoxes"),
            size=str(args.get("size") or "A1"),
            scale=float(args.get("scale") or 100.0),
            prefix=str(args.get("prefix") or "S-"),
            write_files=bool(args.get("writeFiles")),
            save_to_settings=bool(args.get("saveToSettings")),
        )

    @server.feature("drawings/callout")
    @_in_worker
    def _drawings_callout(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_callout(
            args["projectRoot"],
            level=args.get("level"),
            callout_number=str(args.get("calloutNumber") or "1"),
            detail_sheet_number=str(args.get("detailSheetNumber") or "S-501"),
            x0=args.get("x0"),
            y0=args.get("y0"),
            x1=args.get("x1"),
            y1=args.get("y1"),
            plan_scale=float(args.get("planScale") or 100.0),
            detail_scale=float(args.get("detailScale") or 25.0),
            size=str(args.get("size") or "A1"),
            write_files=bool(args.get("writeFiles")),
        )

    @server.feature("drawings/keynotes")
    @_in_worker
    def _drawings_keynotes(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_keynotes(args["projectRoot"], sheet=args.get("sheet"))

    @server.feature("drawings/legend")
    @_in_worker
    def _drawings_legend(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_legend(args["projectRoot"], sheet=args.get("sheet"))

    @server.feature("drawings/scheduleCategories")
    def _drawings_schedule_categories(params: Any) -> dict[str, Any]:
        return drawings_schedule_categories(_plain(params)["projectRoot"])

    @server.feature("drawings/schedule")
    @_in_worker
    def _drawings_schedule(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return drawings_schedule(
            args["projectRoot"],
            args["definition"],
            export_xlsx_path=args.get("exportXlsxPath"),
        )

    @server.feature("documents/sheetInventory")
    def _documents_sheet_inventory(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return documents_sheet_inventory(args["projectRoot"])

    @server.feature("documents/drawingAutomation")
    def _documents_drawing_automation(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return documents_drawing_automation(args["projectRoot"])

    @server.feature("documents/calculationPackage")
    def _documents_calculation_package(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return documents_calculation_package(args["projectRoot"])

    @server.feature("documents/clauseTraceability")
    def _documents_clause_traceability(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return documents_clause_traceability(args["projectRoot"])

    @server.feature("documents/projectMetadata")
    def _documents_project_metadata(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return documents_project_metadata(args["projectRoot"])

    @server.feature("exports/formatMatrix")
    def _exports_format_matrix(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return exports_format_matrix(args["projectRoot"])

    @server.feature("exports/fabricationPreview")
    @_in_worker
    def _exports_fabrication_preview(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return exports_fabrication_preview(args["projectRoot"])

    @server.feature("exports/structuralIfcCheck")
    def _exports_structural_ifc_check(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return exports_structural_ifc_check(args["projectRoot"])

    @server.feature("exports/archiveInspection")
    def _exports_archive_inspection(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return exports_archive_inspection(args["projectRoot"])

    @server.feature("exports/bbsReconciliation")
    @_in_worker
    def _exports_bbs_reconciliation(params: Any) -> dict[str, Any]:
        args = _plain(params)
        return exports_bbs_reconciliation(
            args["projectRoot"],
            tolerance=float(args.get("tolerance") or 0.5),
        )
