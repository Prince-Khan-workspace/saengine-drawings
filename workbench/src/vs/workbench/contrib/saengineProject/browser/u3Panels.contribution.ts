/*---------------------------------------------------------------------------------------------
 *  Copyright (c) SAEngine contributors. All rights reserved.
 *  Licensed under the AGPL-3.0-only license. See LICENSE in the repository root for license information.
 *--------------------------------------------------------------------------------------------*/

import { Codicon } from '../../../../base/common/codicons.js';
import { URI } from '../../../../base/common/uri.js';
import { localize } from '../../../../nls.js';
import { mayChange, thisProgram } from '../../../../platform/saengine/common/program.js';
import { DataPanelRow, DataPanelScalar, DataPanelValues, IDataPanelFieldOption, IEngineDataPanelDescriptor } from './engineDataPanelRegistry.js';
import { partById } from '../../../services/saengineProject/common/saengineProject.js';
import { openPart } from './projectParts.js';
import { asArray, asBag, asStrings, formatUnknown, num, parseList, registerPanelCommand, str } from './dataPanelTools.js';

function openExportsAction(id: string, label: string): IEngineDataPanelDescriptor['secondaryActions'] {
	return [{
		id,
		label,
		icon: Codicon.files,
		run: async ctx => {
			if (!ctx.project) {
				return;
			}
			const part = partById('exports');
			if (part) {
				await openPart(ctx.project, part, {
					editorService: ctx.editorService,
					fileService: ctx.fileService,
					openerService: ctx.openerService,
					commandService: ctx.commandService,
				});
			}
		},
	}];
}

registerPanelCommand({
	id: 'saengine.drawings.scopeBoxes',
	title: localize('u3.scopeBoxes.title', "Scope Boxes & Dependent Views"),
	part: 'exports',
	icon: Codicon.layout,
	help: localize('u3.scopeBoxes.help', "Crop floor framing plans by named scope boxes with automatic key plans and matchlines between shared edges."),
	fields: [
		{
			key: 'scopeBoxes',
			label: localize('u3.scopeBoxes.spec', "Scope boxes (Name: x0,y0,x1,y1 [; ...])"),
			type: 'text',
			defaultValue: '',
			placeholder: localize('u3.scopeBoxes.placeholder', "Leave blank to use Project Settings or auto-split West/East zones"),
		},
		{
			key: 'size',
			label: localize('u3.scopeBoxes.size', "Sheet size"),
			type: 'select',
			defaultValue: 'A1',
			options: [
				{ value: 'A1', label: 'A1' },
				{ value: 'A2', label: 'A2' },
				{ value: 'A3', label: 'A3' },
			],
		},
		{ key: 'scale', label: localize('u3.scopeBoxes.scale', "Scale (1:N)"), type: 'number', defaultValue: 100, min: 10, step: '10' },
		{ key: 'prefix', label: localize('u3.scopeBoxes.prefix', "Prefix"), type: 'text', defaultValue: 'S-' },
		{ key: 'writeFiles', label: localize('u3.scopeBoxes.write', "Write DXF sheets"), type: 'checkbox', defaultValue: true },
		...(mayChange(thisProgram, 'settings', ['drawings.scopeBoxes']) ? [{ key: 'saveToSettings', label: localize('u3.scopeBoxes.save', "Save boxes to Settings"), type: 'checkbox' as const, defaultValue: false }] : []),
	],
	secondaryActions: openExportsAction('openExports', localize('u3.openExports', "Open Drawing Set")),
	run: async (ctx, values) => {
		const raw = asBag(await ctx.engineRequest('drawings/scopeBoxes', {
			projectRoot: ctx.project!.root.fsPath,
			scopeBoxes: String(values.scopeBoxes || ''),
			size: String(values.size || 'A1'),
			scale: Number(values.scale) || 100,
			prefix: String(values.prefix || 'S-'),
			writeFiles: Boolean(values.writeFiles),
			saveToSettings: Boolean(values.saveToSettings),
		}));
		const plans = asArray(raw.plans).map(asBag);
		const boxes = asArray(raw.scopeBoxes).map(asBag);
		const rows: DataPanelRow[] = plans.map(p => ({
			sheet: str(p.sheetNumber),
			title: str(p.title),
			scopeBox: str(p.scopeBox),
			level: str(p.level),
			scale: str(p.scale),
			bounds: asArray(p.bounds).map(v => typeof v === 'number' ? Math.round(v) : v).join(', '),
			matchlines: str(p.matchlines, 'None'),
			dxf: str(p.dxf, '–'),
		}));
		const outputFiles = plans
			.filter(p => typeof p.dxf === 'string' && p.dxf)
			.map(p => ({ label: localize('u3.scopeBoxes.openDxf', "Open {0}.dxf", str(p.sheetNumber)), path: str(p.dxf) }));
		const problems = asStrings(raw.problems);
		const emptyState = !rows.length && problems.length ? {
			title: localize('u3.scopeBoxes.emptyTitle', "Build the Building Model first"),
			text: localize('u3.scopeBoxes.emptyText', "Generate or save 06 BIM and 04 Objects before cropping dependent sheet views."),
			action: {
				id: 'openBim',
				label: localize('u3.openBim', "Open BIM Model"),
				icon: Codicon.symbolStructure,
				run: () => void ctx.commandService.executeCommand('saengine.ribbon.openSection.bim.summary'),
			},
		} : undefined;
		return {
			metrics: [
				{ label: localize('u3.scopeBoxes.count', "Scope Boxes"), value: String(boxes.length), tone: boxes.length ? 'ok' : 'neutral' },
				{ label: localize('u3.scopeBoxes.sheets', "Dependent Sheets"), value: String(rows.length), tone: rows.length ? 'ok' : 'warn' },
				{ label: localize('u3.scopeBoxes.mode', "Source"), value: raw.autoProposed ? localize('u3.scopeBoxes.auto', "Auto Split") : localize('u3.scopeBoxes.custom', "Defined") },
			],
			tables: [{
				id: 'plans',
				title: localize('u3.scopeBoxes.tableTitle', "Dependent Plans & Matchlines"),
				columns: [
					{ key: 'sheet', title: localize('u3.col.sheet', "Sheet") },
					{ key: 'title', title: localize('u3.col.title', "Title") },
					{ key: 'scopeBox', title: localize('u3.col.scopeBox', "Scope Box") },
					{ key: 'level', title: localize('u3.col.level', "Level") },
					{ key: 'scale', title: localize('u3.col.scale', "Scale") },
					{ key: 'matchlines', title: localize('u3.col.matchlines', "Matchlines") },
					{ key: 'bounds', title: localize('u3.col.bounds', "Bounds [mm]") },
					{ key: 'dxf', title: localize('u3.col.dxf', "DXF File") },
				],
				rows,
			}],
			outputFiles,
			notes: asStrings(raw.notes),
			problems,
			emptyState,
		};
	},
});

registerPanelCommand({
	id: 'saengine.drawings.callouts',
	title: localize('u3.callouts.title', "Sheet Callouts"),
	part: 'exports',
	icon: Codicon.search,
	help: localize('u3.callouts.help', "Create a plan callout bubble on a parent framing plan linked to a zoomed detail sheet."),
	autoRun: false,
	runLabel: localize('u3.callouts.run', "Create Callout Sheet"),
	fields: [
		{ key: 'level', label: localize('u3.callouts.level', "Level"), type: 'select', defaultValue: '', options: [{ value: '', label: localize('u3.defaultFirst', "First Level") }] },
		{ key: 'calloutNumber', label: localize('u3.callouts.num', "Callout #"), type: 'text', defaultValue: '1' },
		{ key: 'detailSheetNumber', label: localize('u3.callouts.target', "Detail Sheet #"), type: 'text', defaultValue: 'S-501' },
		{ key: 'planScale', label: localize('u3.callouts.planScale', "Plan Scale (1:N)"), type: 'number', defaultValue: 100, min: 10, step: '10' },
		{ key: 'detailScale', label: localize('u3.callouts.detailScale', "Detail Scale (1:N)"), type: 'number', defaultValue: 25, min: 5, step: '5' },
		{ key: 'x0', label: localize('u3.callouts.x0', "Crop Min X [mm]"), type: 'number', defaultValue: 0 },
		{ key: 'y0', label: localize('u3.callouts.y0', "Crop Min Y [mm]"), type: 'number', defaultValue: 0 },
		{ key: 'x1', label: localize('u3.callouts.x1', "Crop Max X [mm]"), type: 'number', defaultValue: 6000 },
		{ key: 'y1', label: localize('u3.callouts.y1', "Crop Max Y [mm]"), type: 'number', defaultValue: 6000 },
		{ key: 'writeFiles', label: localize('u3.callouts.write', "Write DXF sheets"), type: 'checkbox', defaultValue: true },
	],
	loadInitial: async ctx => {
		if (!ctx.project) {
			return undefined;
		}
		const preview = asBag(await ctx.engineRequest('drawings/callout', { projectRoot: ctx.project.root.fsPath, writeFiles: false }));
		const levels = asArray(preview.levels).map(asBag);
		const bounds = asArray(preview.buildingBounds).map(v => typeof v === 'number' ? Math.round(v) : 0);
		if (!levels.length) {
			return undefined;
		}
		const x0 = bounds.length >= 4 ? Math.round(bounds[0] + (bounds[2] - bounds[0]) * 0.25) : 0;
		const y0 = bounds.length >= 4 ? Math.round(bounds[1] + (bounds[3] - bounds[1]) * 0.25) : 0;
		const x1 = bounds.length >= 4 ? Math.round(bounds[0] + (bounds[2] - bounds[0]) * 0.75) : 6000;
		const y1 = bounds.length >= 4 ? Math.round(bounds[1] + (bounds[3] - bounds[1]) * 0.75) : 6000;
		return {
			options: { level: levels.map(l => ({ value: str(l.id), label: `${str(l.name)} (${str(l.id)})` })) },
			values: { level: str(levels[0].id), x0, y0, x1, y1 },
		};
	},
	run: async (ctx, values) => {
		const raw = asBag(await ctx.engineRequest('drawings/callout', {
			projectRoot: ctx.project!.root.fsPath,
			level: String(values.level || '') || undefined,
			calloutNumber: String(values.calloutNumber || '1'),
			detailSheetNumber: String(values.detailSheetNumber || 'S-501'),
			planScale: Number(values.planScale) || 100,
			detailScale: Number(values.detailScale) || 25,
			x0: Number(values.x0),
			y0: Number(values.y0),
			x1: Number(values.x1),
			y1: Number(values.y1),
			writeFiles: Boolean(values.writeFiles),
		}));
		const co = asBag(raw.callout);
		const rows: DataPanelRow[] = co.reference ? [{
			reference: str(co.reference),
			level: str(co.level),
			detailSheet: str(co.detailSheet),
			planScale: `1:${str(co.planScale)}`,
			detailScale: `1:${str(co.detailScale)}`,
			bounds: asArray(co.bounds).join(', '),
			detailDxf: str(co.detailDxf, '–'),
		}] : [];
		const outputFiles = [];
		if (typeof co.parentDxf === 'string' && co.parentDxf) {
			outputFiles.push({ label: localize('u3.callouts.openParent', "Open Parent Plan DXF"), path: co.parentDxf });
		}
		if (typeof co.detailDxf === 'string' && co.detailDxf) {
			outputFiles.push({ label: localize('u3.callouts.openDetail', "Open Callout Detail DXF"), path: co.detailDxf });
		}
		return {
			metrics: [
				{ label: localize('u3.callouts.ref', "Callout Reference"), value: str(co.reference, '–'), tone: co.reference ? 'ok' : 'warn' },
				{ label: localize('u3.callouts.detailScaleMetric', "Detail Scale"), value: co.detailScale ? `1:${str(co.detailScale)}` : '–' },
			],
			tables: [{
				id: 'callouts',
				title: localize('u3.callouts.table', "Callout Reference"),
				columns: [
					{ key: 'reference', title: localize('u3.col.reference', "Reference") },
					{ key: 'level', title: localize('u3.col.level', "Level") },
					{ key: 'detailSheet', title: localize('u3.col.detailSheet', "Target Sheet") },
					{ key: 'planScale', title: localize('u3.col.planScale', "Plan Scale") },
					{ key: 'detailScale', title: localize('u3.col.detailScale', "Detail Scale") },
					{ key: 'bounds', title: localize('u3.col.bounds', "Bounds [mm]") },
					{ key: 'detailDxf', title: localize('u3.col.detailDxf', "Detail DXF") },
				],
				rows,
			}],
			outputFiles,
			notes: asStrings(raw.notes),
			problems: asStrings(raw.problems),
		};
	},
});

registerPanelCommand({
	id: 'saengine.drawings.keynotes',
	title: localize('u3.keynotes.title', "Keynotes & Used-Key Legend"),
	part: 'exports',
	icon: Codicon.tag,
	help: localize('u3.keynotes.help', "Lists keynotes from the active catalogue and shows every keynote key actually tagged on generated DXF sheets."),
	fields: [
		{ key: 'sheet', label: localize('u3.keynotes.sheetFilter', "Filter sheet name"), type: 'text', defaultValue: '', placeholder: localize('u3.optionalAllSheets', "All sheets in 11 Exports/Drawings") },
	],
	secondaryActions: openExportsAction('openExports', localize('u3.openExports', "Open Drawing Set")),
	run: async (ctx, values) => {
		const raw = asBag(await ctx.engineRequest('drawings/keynotes', {
			projectRoot: ctx.project!.root.fsPath,
			sheet: String(values.sheet || '') || undefined,
		}));
		const usedRows: DataPanelRow[] = asArray(raw.used).map(asBag).map(r => ({
			key: str(r.key),
			description: str(r.description),
			sheet: str(r.sheet),
			status: r.known ? 'Pass' : 'Missing',
		}));
		const catRows: DataPanelRow[] = asArray(raw.catalogue).map(asBag).map(r => ({
			key: str(r.key),
			description: str(r.description),
			usedOnSheets: r.used ? 'Yes' : 'No',
		}));
		return {
			metrics: [
				{ label: localize('u3.keynotes.catalogueCount', "Catalogue Keys"), value: String(raw.totalCatalogue ?? catRows.length) },
				{ label: localize('u3.keynotes.usedCount', "Used on Sheets"), value: String(raw.totalUsed ?? usedRows.length), tone: usedRows.length ? 'ok' : 'neutral' },
				{ label: localize('u3.keynotes.sheetsScanned', "DXFs Scanned"), value: String(raw.sheetsScanned ?? 0) },
			],
			tables: [
				{
					id: 'catalogue',
					title: localize('u3.keynotes.catTab', "Keynote Catalogue"),
					columns: [
						{ key: 'key', title: localize('u3.col.key', "Key") },
						{ key: 'description', title: localize('u3.col.description', "Description") },
						{ key: 'usedOnSheets', title: localize('u3.col.used', "Used on Sheets") },
					],
					rows: catRows,
				},
				{
					id: 'used',
					title: localize('u3.keynotes.usedTab', "Used on Sheets"),
					columns: [
						{ key: 'key', title: localize('u3.col.key', "Key") },
						{ key: 'description', title: localize('u3.col.description', "Description") },
						{ key: 'sheet', title: localize('u3.col.sheet', "Sheet") },
						{ key: 'status', title: localize('u3.col.status', "Status"), type: 'status' },
					],
					rows: usedRows,
					emptyMessage: localize('u3.keynotes.noneUsed', "No keynote tags found across scanned DXF sheets (see Catalogue tab for available keys)."),
				},
			],
			notes: asStrings(raw.notes),
			problems: asStrings(raw.problems),
		};
	},
});

registerPanelCommand({
	id: 'saengine.drawings.legend',
	title: localize('u3.legend.title', "Drawing Legend"),
	part: 'exports',
	icon: Codicon.listFlat,
	help: localize('u3.legend.help', "Inspects generated DXF sheets and builds a per-set legend of linetypes, hatch patterns, symbols and annotation tags."),
	fields: [
		{ key: 'sheet', label: localize('u3.legend.sheetFilter', "Filter sheet name"), type: 'text', defaultValue: '', placeholder: localize('u3.optionalAllSheets', "All sheets in 11 Exports/Drawings") },
	],
	secondaryActions: openExportsAction('openExports', localize('u3.legend.generateDrawings', "Generate Drawings")),
	run: async (ctx, values) => {
		const raw = asBag(await ctx.engineRequest('drawings/legend', {
			projectRoot: ctx.project!.root.fsPath,
			sheet: String(values.sheet || '') || undefined,
		}));
		const items: DataPanelRow[] = asArray(raw.items).map(asBag).map(r => ({
			kind: str(r.kind),
			name: str(r.name),
			sheetCount: num(r.sheetCount) ?? 0,
			sheets: str(r.sheets),
		}));
		const scanned = num(raw.sheetsScanned) ?? 0;
		const emptyState = !items.length && !scanned ? {
			title: localize('u3.legend.emptyTitle', "Generate the Drawing Set first"),
			text: localize('u3.legend.emptyText', "No DXF sheets exist in 11 Exports/Drawings yet; generate drawings to populate the sheet legend."),
			action: {
				id: 'openExports',
				label: localize('u3.openExports', "Open Drawing Set"),
				icon: Codicon.files,
				run: () => void ctx.commandService.executeCommand('saengine.project.showExports'),
			},
		} : undefined;
		return {
			metrics: [
				{ label: localize('u3.legend.scanned', "Sheets Scanned"), value: String(scanned), tone: scanned ? 'ok' : 'warn' },
				{ label: localize('u3.legend.entries', "Legend Symbols"), value: String(items.length) },
			],
			tables: [{
				id: 'legend',
				title: localize('u3.legend.table', "Legend Items"),
				columns: [
					{ key: 'kind', title: localize('u3.col.type', "Type") },
					{ key: 'name', title: localize('u3.col.name', "Name") },
					{ key: 'sheetCount', title: localize('u3.col.sheetCount', "Sheets"), type: 'number', align: 'right' },
					{ key: 'sheets', title: localize('u3.col.usedOn', "Used On") },
				],
				rows: items,
			}],
			notes: asStrings(raw.notes),
			problems: asStrings(raw.problems),
			emptyState,
		};
	},
});

function buildScheduleDefinition(values: DataPanelValues): { [key: string]: unknown } {
	const category = String(values.category || 'beams');
	const fieldKeys = parseList(String(values.fields || 'id, story, type, widthMm, depthMm, lengthMm'));
	const fields: { key: string; title: string; expression?: string }[] = fieldKeys.map(k => ({ key: k, title: k }));
	const calcRaw = String(values.calculated || '').trim();
	if (calcRaw) {
		for (const exprPart of parseList(calcRaw)) {
			const eqIdx = exprPart.indexOf('=');
			if (eqIdx > 0) {
				const k = exprPart.slice(0, eqIdx).trim();
				const expr = exprPart.slice(eqIdx + 1).trim();
				if (k && expr) {
					fields.push({ key: k, title: k, expression: expr });
				}
			}
		}
	}
	const filters: { field: string; operator: string; value: string | number }[] = [];
	const filterField = String(values.filterField || '').trim();
	const filterValue = String(values.filterValue || '').trim();
	if (filterField && filterValue) {
		const n = Number(filterValue);
		filters.push({
			field: filterField,
			operator: String(values.filterOp || 'contains'),
			value: Number.isFinite(n) && filterValue !== '' ? n : filterValue,
		});
	}
	const sortField = String(values.sortField || '').trim();
	const groupBy = parseList(String(values.groupBy || ''));
	const totals = parseList(String(values.totals || ''));
	return {
		name: String(values.name || `${category} Schedule`),
		category,
		fields,
		filters,
		sort: sortField ? [{ field: sortField, order: String(values.sortOrder || 'asc') }] : [],
		groupBy,
		totals,
		itemize: values.itemize !== false,
	};
}

registerPanelCommand({
	id: 'saengine.drawings.scheduleBuilder',
	title: localize('u3.sched.title', "Schedule Builder"),
	part: 'exports',
	icon: Codicon.table,
	help: localize('u3.sched.help', "Query model elements by category with custom fields, arithmetic expressions (key=expr), filters, grouping, sorting and totals."),
	fields: [
		{ key: 'name', label: localize('u3.sched.name', "Title"), type: 'text', defaultValue: localize('u3.sched.defaultName', "Element Schedule") },
		{
			key: 'category',
			label: localize('u3.sched.category', "Category"),
			type: 'select',
			defaultValue: 'beams',
			options: [
				{ value: 'beams', label: localize('u3.sched.beams', "Structural Beams") },
				{ value: 'columns', label: localize('u3.sched.columns', "Structural Columns") },
				{ value: 'slabs', label: localize('u3.sched.slabs', "Floor & Roof Slabs") },
				{ value: 'walls', label: localize('u3.sched.walls', "Structural Walls") },
				{ value: 'footings', label: localize('u3.sched.footings', "Foundations / Footings") },
				{ value: 'rooms', label: localize('u3.sched.rooms', "Architectural Rooms") },
				{ value: 'doors', label: localize('u3.sched.doors', "Doors") },
				{ value: 'windows', label: localize('u3.sched.windows', "Windows") },
				{ value: 'mepEquipment', label: localize('u3.sched.mepEq', "MEP Equipment") },
			],
		},
		{ key: 'fields', label: localize('u3.sched.fields', "Fields (comma-separated)"), type: 'text', defaultValue: 'id, story, type, widthMm, depthMm, lengthMm' },
		{ key: 'calculated', label: localize('u3.sched.calc', "Calculated (key=expr)"), type: 'text', defaultValue: '', placeholder: 'e.g. areaM2=widthMm*lengthMm/1000000' },
		{ key: 'filterField', label: localize('u3.sched.filterField', "Filter field"), type: 'text', defaultValue: '', placeholder: localize('u3.optional', "Optional") },
		{
			key: 'filterOp',
			label: localize('u3.sched.filterOp', "Filter op"),
			type: 'select',
			defaultValue: 'contains',
			options: [
				{ value: 'contains', label: 'contains' },
				{ value: '==', label: '==' },
				{ value: '!=', label: '!=' },
				{ value: '>', label: '>' },
				{ value: '>=', label: '>=' },
				{ value: '<', label: '<' },
				{ value: '<=', label: '<=' },
			],
		},
		{ key: 'filterValue', label: localize('u3.sched.filterVal', "Filter value"), type: 'text', defaultValue: '' },
		{ key: 'groupBy', label: localize('u3.sched.group', "Group by"), type: 'text', defaultValue: '', placeholder: 'e.g. story' },
		{ key: 'sortField', label: localize('u3.sched.sort', "Sort by"), type: 'text', defaultValue: 'id' },
		{ key: 'sortOrder', label: localize('u3.sched.order', "Order"), type: 'select', defaultValue: 'asc', options: [{ value: 'asc', label: 'Ascending' }, { value: 'desc', label: 'Descending' }] },
		{ key: 'totals', label: localize('u3.sched.totals', "Totals fields"), type: 'text', defaultValue: 'count', placeholder: 'e.g. count, lengthMm' },
		{ key: 'itemize', label: localize('u3.sched.itemize', "Itemize every instance"), type: 'checkbox', defaultValue: true },
	],
	loadInitial: async ctx => {
		if (!ctx.project) {
			return undefined;
		}
		const cats = asBag(await ctx.engineRequest('drawings/scheduleCategories', { projectRoot: ctx.project.root.fsPath }));
		const list = asArray(cats.categories).map(asBag);
		if (!list.length) {
			return undefined;
		}
		const options: IDataPanelFieldOption[] = list.map(c => ({
			value: str(c.id),
			label: `${str(c.label)} (${str(c.count)})`,
		}));
		const firstNonEmpty = list.find(c => (num(c.count) ?? 0) > 0) ?? list[0];
		const fields = asArray(firstNonEmpty.fields).map(f => str(asBag(f).key)).filter(Boolean);
		return {
			options: { category: options },
			values: {
				category: str(firstNonEmpty.id, 'beams'),
				...(fields.length ? { fields: fields.join(', '), sortField: fields[0] } : {}),
			},
		};
	},
	run: async (ctx, values) => {
		const definition = buildScheduleDefinition(values);
		const raw = asBag(await ctx.engineRequest('drawings/schedule', {
			projectRoot: ctx.project!.root.fsPath,
			definition,
		}));
		const cols = asStrings(raw.columns);
		const rawRows = asArray(raw.rows).map(asArray);
		const tableRows: DataPanelRow[] = rawRows.map(cells => {
			const record: { [key: string]: DataPanelScalar } = {};
			cols.forEach((col, i) => {
				const cell = cells[i];
				record[`c${i}`] = typeof cell === 'string' || typeof cell === 'number' || typeof cell === 'boolean' ? cell : '';
			});
			return record;
		});
		const problems = asStrings(raw.problems);
		const emptyState = !tableRows.length && !problems.length ? {
			title: localize('u3.sched.emptyTitle', "No matching elements in {0}", String(values.category)),
			text: localize('u3.sched.emptyText', "Choose another category with elements or model elements in the Floor Plan / Architecture first."),
		} : undefined;
		return {
			metrics: [
				{ label: localize('u3.sched.categoryMetric', "Category"), value: String(values.category) },
				{ label: localize('u3.sched.rowsMetric', "Rows"), value: String(raw.rowCount ?? tableRows.length), tone: tableRows.length ? 'ok' : 'warn' },
				{ label: localize('u3.sched.colsMetric', "Columns"), value: String(cols.length) },
			],
			tables: [{
				id: 'schedule',
				title: str(raw.title, localize('u3.sched.fallbackTitle', "Schedule")),
				columns: cols.map((c, i) => ({ key: `c${i}`, title: c })),
				rows: tableRows,
			}],
			notes: asStrings(raw.notes),
			problems,
			emptyState,
		};
	},
	secondaryActions: [{
		id: 'exportXlsx',
		label: localize('u3.sched.exportXlsx', "Export Excel (.xlsx)..."),
		icon: Codicon.table,
		run: async (ctx, values) => {
			if (!ctx.project) {
				return;
			}
			const safe = String(values.category || 'schedule').replace(/[^a-zA-Z0-9_-]/g, '-');
			const target = await ctx.fileDialogService.showSaveDialog({
				title: localize('u3.sched.saveXlsx', "Save Schedule as Excel"),
				defaultUri: URI.joinPath(ctx.project.root, '11 Exports', `${safe}-schedule.xlsx`),
				filters: [{ name: localize('u3.sched.xlsxFilter', "Excel Workbook"), extensions: ['xlsx'] }],
			});
			if (!target) {
				return;
			}
			const res = asBag(await ctx.engineRequest('drawings/schedule', {
				projectRoot: ctx.project.root.fsPath,
				definition: buildScheduleDefinition(values),
				exportXlsxPath: target.fsPath,
			}));
			if (res.xlsxPath) {
				ctx.notificationService.info(localize('u3.sched.xlsxSaved', "Exported schedule workbook to {0}.", str(res.xlsxPath)));
			} else if (asStrings(res.problems).length) {
				ctx.notificationService.error(asStrings(res.problems).join('; '));
			}
		},
	}],
});

registerPanelCommand({
	id: 'saengine.export.e2kOptions',
	title: localize('u3.e2k.title', "ETABS Export Options (.e2k)"),
	part: 'exports',
	icon: Codicon.export,
	help: localize('u3.e2k.help', "Export the structural BIM model as an ETABS text model (.e2k) with unit system (kN-m or N-mm) and lateral load representation options."),
	autoRun: false,
	runLabel: localize('u3.e2k.run', "Export ETABS .e2k"),
	fields: [
		{
			key: 'units',
			label: localize('u3.e2k.units', "Units"),
			type: 'select',
			defaultValue: 'kN-m',
			options: [
				{ value: 'kN-m', label: 'kN, m, °C' },
				{ value: 'N-mm', label: 'N, mm, °C' },
			],
		},
		{
			key: 'lateral',
			label: localize('u3.e2k.lateral', "Lateral Loads"),
			type: 'select',
			defaultValue: 'loads',
			options: [
				{ value: 'loads', label: localize('u3.e2k.latLoads', "Derived story forces (WX, WY, EX, EY)") },
				{ value: 'coefficient', label: localize('u3.e2k.latCoeff', "ETABS BNBC seismic user coefficient") },
			],
		},
		{ key: 'outPath', label: localize('u3.e2k.outPath', "Output .e2k file (blank = 11 Exports/ETABS)"), type: 'file', defaultValue: '', saveMode: true, filters: [{ name: 'ETABS', extensions: ['e2k'] }] },
	],
	secondaryActions: openExportsAction('openExports', localize('u3.e2k.openAllExports', "Open All Exports")),
	run: async (ctx, values) => {
		const raw = asBag(await ctx.commandService.executeCommand('saengine.export.e2k', {
			projectRoot: ctx.project!.root.fsPath,
			units: String(values.units || 'kN-m') as 'kN-m' | 'N-mm',
			lateral: String(values.lateral || 'loads') as 'loads' | 'coefficient',
			outPath: String(values.outPath || '') || undefined,
		}));
		if (typeof raw.error === 'string' && raw.error) {
			return { tables: [], problems: [raw.error] };
		}
		const report = asBag(raw.report);
		const exported = asBag(report.exported);
		const warnings = asStrings(report.warnings);
		const skipped = asArray(report.skipped).map(s => formatUnknown(s));
		const rows: DataPanelRow[] = [
			...Object.entries(exported).map(([k, v]) => ({ item: k, countOrNote: str(v), kind: 'Exported' })),
			...warnings.map(w => ({ item: localize('u3.e2k.warn', "Warning"), countOrNote: w, kind: 'Warning' })),
			...skipped.map(s => ({ item: localize('u3.e2k.skipped', "Skipped"), countOrNote: s, kind: 'Warn' })),
		];
		const outputFiles = [];
		if (typeof raw.path === 'string' && raw.path) {
			outputFiles.push({ label: localize('u3.e2k.openE2k', "Open .e2k File"), path: raw.path });
		}
		if (typeof raw.readablePath === 'string' && raw.readablePath) {
			outputFiles.push({ label: localize('u3.e2k.openReport', "Open Export Report (.md)"), path: raw.readablePath });
		}
		return {
			metrics: [
				{ label: localize('u3.e2k.unitsMetric', "Units"), value: String(values.units) },
				{ label: localize('u3.e2k.warningsMetric', "Warnings"), value: String(warnings.length), tone: warnings.length ? 'warn' : 'ok' },
				{ label: localize('u3.e2k.skippedMetric', "Skipped"), value: String(skipped.length), tone: skipped.length ? 'warn' : 'ok' },
			],
			tables: [{
				id: 'e2k',
				title: localize('u3.e2k.reportTab', "ETABS Export Summary"),
				columns: [
					{ key: 'item', title: localize('u3.col.item', "Category / Item") },
					{ key: 'countOrNote', title: localize('u3.col.details', "Count / Note") },
					{ key: 'kind', title: localize('u3.col.status', "Status"), type: 'status' },
				],
				rows,
			}],
			outputFiles,
			problems: [],
		};
	},
});
