"""The fabrication exports of ``11 Exports`` (alpha 9 L10), each made only when asked (the
Exports page's rows, the CLI's ``saengine export``); the structural drawing set is not touched:

- ``Shop Drawings/``: the steel shop drawings (:mod:`saengine.drawings.sheets.shop`): one DXF
  per sheet (``SD-101 ...``), ``shop-drawings.pdf`` with every sheet, and ``shop-drawings.json``
  (what was written, the assembly and part marks with their sheets);
- ``nc/``: one DSTV NC file per part mark (:mod:`.dstv`), ``<part mark>.nc1``;
- ``bvbs/``: the BVBS records of the bar marks of the bar bending schedule (:mod:`.bvbs`), one
  file ``<schedule>.abs``; the bars are detailed as the drawings detail them (the kept design
  checks and required steel of the analysis run and the bar marks of the last drawing set:
  :func:`saengine.pipeline.drawings.kept_detailing_inputs`).

All run under the project's code pack (its ``fabrication`` and ``barSchedule`` tables, its hole
sizes) with Project Settings › Drawings › Fabrication. Each answer is ``{folder, files, notes,
problems}`` (absolute paths) and the shop drawings' ``sheets`` too; the RPC wrappers
(``fabrication/shopDrawings``, ``fabrication/nc``, ``fabrication/bvbs``) answer ``{error}`` when
nothing can be made.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from saengine.fabrication.nc_export import (  # noqa: F401 - other modules import them from here
    FILES,
    NC_FOLDER,
    SETTINGS_FILE,
    SHOP_FOLDER,
    SHOP_RECORD,
    FabricationError,
    _drawing_of,
    _libraries,
    _model,
    _pack,
    _Project,
    _project,
    _read,
    _shop_record,
    _supplied_notes,
    export_nc,
    fabrication_model,
)

BVBS_FOLDER = "11 Exports/bvbs"
SHOP_PDF = "shop-drawings.pdf"


# ─────────────────────────────────── shop drawings ───────────────────────────────────


def export_shop_drawings(project_root: str | Path) -> dict[str, Any]:
    """The steel shop drawings into ``11 Exports/Shop Drawings`` (see the module notes)."""
    from saengine.drawings.sheets.build import write_drawings
    from saengine.drawings.sheets.layout import TitleInfo
    from saengine.drawings.sheets.model import SteelSet
    from saengine.drawings.sheets.project import building_of
    from saengine.drawings.sheets.shop import sheet_of_marks, shop_categories, shop_sheets
    from saengine.drawings.sheets.standards import Standard
    from saengine.drawings.sheets.steel import steel_members

    p = _project(project_root)
    notes: list[str] = []
    with _pack(p):
        model, opts = _model(p)
        bim, objects, materials = _libraries(p)
        plan = None
        if p.texts["floorPlan"]:
            from saengine.library.floorplan import FloorPlan

            try:
                plan = FloorPlan.model_validate_json(p.texts["floorPlan"])
            except ValueError:
                notes.append("The floor plan cannot be read: the marking plans have no grids.")
        building = building_of(bim, objects, plan)
        steel = SteelSet(steel_members(bim, objects, materials))
        size = p.fabrication.sheetSize
        cats, problems = shop_categories(
            model,
            building,
            steel,
            size,
            opts.weld_symbols,
            float(p.drawings.get("planScale") or 100),
            float(p.drawings.get("elevationScale") or 50),
        )
        standard = None
        if p.drawings.get("standard"):
            standard = Standard.from_dict(p.drawings["standard"])
            problems += standard.problems
        info = TitleInfo.from_dict(p.title)
        sheets = shop_sheets(cats, size, info, standard)
    folder = p.root / SHOP_FOLDER
    written = write_drawings(sheets, folder, png=False, pdf_name=SHOP_PDF, problems=problems)
    marks = sheet_of_marks(sheets)
    record = {
        "schema": "saengine.shopDrawings/1",
        "generatedAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "size": size,
        "weldSymbols": opts.weld_symbols,
        "sheets": [
            {k: (Path(v).name if k in ("dxf", "png") and v else v) for k, v in row.items()}
            for row in written["sheets"]
        ],
        "assemblies": [
            {
                "mark": a.mark,
                "quantity": a.quantity,
                "members": a.members,
                "sheet": marks.get(a.mark),
            }
            for a in model.marked()
        ],
        "parts": [
            {"mark": part.mark, "quantity": n, "name": part.name, "sheet": marks.get(part.mark)}
            for part, n in model.parts()
        ],
    }
    (folder / SHOP_RECORD).write_text(json.dumps(record, indent=2), encoding="utf-8")
    files = [r["dxf"] for r in written["sheets"]] + ([written["pdf"]] if written["pdf"] else [])
    return {
        "folder": str(folder),
        "files": files,
        "sheets": written["sheets"],
        "pdf": written["pdf"],
        "assemblies": len(model.marked()),
        "parts": len(model.parts()),
        "notes": [*notes, *model.notes, *_supplied_notes(model)],
        "problems": [*model.problems(), *problems],
    }


# ─────────────────────────────────── NC files ───────────────────────────────────


# ─────────────────────────────────── BVBS ───────────────────────────────────


def export_bvbs(project_root: str | Path) -> dict[str, Any]:
    """The BVBS records of the bar schedule's bar marks into ``11 Exports/bvbs``."""
    from saengine.design import bbs
    from saengine.design.detailing import detailing_model
    from saengine.fabrication.bvbs import FILE_EXTENSION, BvbsHeader, records, write_bvbs
    from saengine.pipeline.detailing_inputs import kept_detailing_inputs

    p = _project(project_root)
    inputs = kept_detailing_inputs(p.root)
    options = {
        "method": p.drawings.get("developmentLength", "simplified"),
        "curtail": p.drawings.get("curtail", True),
    }
    with _pack(p):
        try:
            detailing = detailing_model(
                p.root,
                design_report=inputs["design_report"],
                required=inputs["required"],
                options=options,
                previous=inputs["previous"],
            )
        except ValueError as error:
            raise FabricationError(f"The reinforcement could not be detailed: {error}") from error
        schedule = bbs.bar_schedule(detailing)
        if not schedule.rows:
            raise FabricationError("The bar bending schedule has no bars.")
        header = BvbsHeader(
            project=p.title.get("number") or p.title.get("project", ""),
            drawing=p.fabrication.bvbsDrawing or "BBS",
            revision=str(p.title.get("revision") or "0"),
        )
        lines, notes = records(schedule, header)
    folder = p.root / BVBS_FOLDER
    path = write_bvbs(lines, folder, header.drawing)
    for old in folder.glob(f"*{FILE_EXTENSION}"):
        if old != path:
            try:
                old.unlink()
            except OSError:
                pass
    return {
        "folder": str(folder),
        "files": [str(path)],
        "marks": len(lines),
        "notes": [*notes, *schedule.notes],
        "problems": [],
    }


# ─────────────────────────────────── RPC ───────────────────────────────────


def _rpc(fn: Any, params: dict[str, Any]) -> dict[str, Any]:
    root = params.get("projectRoot")
    if not root:
        return {"error": "No project."}
    try:
        return fn(root)
    except FabricationError as error:
        return {"error": str(error)}
    except (ValueError, OSError) as error:
        text = str(error).strip()
        return {"error": text.splitlines()[0] if text else type(error).__name__}


def rpc_shop_drawings(params: dict[str, Any]) -> dict[str, Any]:
    """``fabrication/shopDrawings`` ``{projectRoot}``: :func:`export_shop_drawings`."""
    return _rpc(export_shop_drawings, params)


def rpc_nc(params: dict[str, Any]) -> dict[str, Any]:
    """``fabrication/nc`` ``{projectRoot}``: :func:`export_nc`."""
    return _rpc(export_nc, params)


def rpc_bvbs(params: dict[str, Any]) -> dict[str, Any]:
    """``fabrication/bvbs`` ``{projectRoot}``: :func:`export_bvbs`."""
    return _rpc(export_bvbs, params)
