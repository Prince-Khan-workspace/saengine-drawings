/*---------------------------------------------------------------------------------------------
 *  Copyright (c) SAEngine contributors. All rights reserved.
 *  Licensed under the AGPL-3.0-only license. See LICENSE in the repository root for license information.
 *--------------------------------------------------------------------------------------------*/

import { IntervalTimer } from '../../../../base/common/async.js';
import { localize } from '../../../../nls.js';
import { CommandsRegistry } from '../../../../platform/commands/common/commands.js';
import { IFemSolverService } from '../../../../platform/saengine/common/femSolver.js';
import { ISaengineJobsService } from '../../../services/saengineProject/common/saengineJobs.js';
import { resolvePython } from '../../saengineProject/electron-browser/pythonRuntime.js';

/** The design report of the project, PDF or Word. Internal: the report commands call it by id. */
CommandsRegistry.registerCommand('saengine.report.build', async (accessor, args: { projectRoot: string; outPdf?: string; format?: 'pdf' | 'docx'; template?: string }) => {
	const python = resolvePython(accessor);
	return accessor.get(IFemSolverService).buildReport(python, args.projectRoot, args.outPdf, { format: args.format, template: args.template });
});

/** The report templates the project can print. Internal: the report commands call it by id. */
CommandsRegistry.registerCommand('saengine.report.templates', async (accessor, args: { projectRoot: string }) => {
	const python = resolvePython(accessor);
	return accessor.get(IFemSolverService).reportTemplates(python, args.projectRoot);
});

/** Writes a new report template into the project. Internal: the report commands call it by id. */
CommandsRegistry.registerCommand('saengine.report.createTemplate', async (accessor, args: { projectRoot: string; id: string; base?: string; name?: string }) => {
	const python = resolvePython(accessor);
	return accessor.get(IFemSolverService).createReportTemplate(python, args.projectRoot, args.id, args.base, args.name);
});

/**
 * The calculation worksheets (`saengine.design.worksheets`): `{method, params}` with method one
 * of `worksheets/kinds`, `worksheets/calculate`, `worksheets/list`, `worksheets/create`.
 * Internal: the worksheet editor and commands call it by id.
 */
CommandsRegistry.registerCommand('saengine.worksheets.request', async (accessor, method: 'worksheets/kinds' | 'worksheets/calculate' | 'worksheets/list' | 'worksheets/create', params: object) => {
	const python = resolvePython(accessor);
	return accessor.get(IFemSolverService).engine(python, method, params ?? {});
});

/**
 * The structural drawings of `11 Exports/Drawings` (`saengine.pipeline.drawings`): generate
 * (detailing, bar bending schedule, sheet DXFs, the PDF set and the previews; seconds to minutes,
 * in a backend worker thread, its step shown in the window's progress), and list (the last
 * generation with what is out of date: reads files only). Internal: the Exports page, the sheet
 * previews and Run All call them by id (drawingsModel.ts).
 */
interface IDrawingsCommandArgs {
	readonly projectRoot: string;
	readonly sheets?: readonly string[];
	readonly size?: string;
	/** The design checks Run All has just made, as JSON text (else the backend reads the last run's). */
	readonly designReportText?: string;
}

interface IDrawingsProgress {
	readonly running?: boolean;
	readonly index?: number;
	readonly count?: number;
	readonly message?: string;
}

CommandsRegistry.registerCommand('saengine.drawings.generate', async (accessor, args: IDrawingsCommandArgs) => {
	const python = resolvePython(accessor);
	const solver = accessor.get(IFemSolverService);
	const params = {
		projectRoot: args.projectRoot,
		...(args.sheets?.length ? { sheets: args.sheets } : {}),
		...(args.size ? { size: args.size } : {}),
		...(args.designReportText ? { designReportText: args.designReportText } : {}),
	};
	return accessor.get(ISaengineJobsService).run({ title: localize('drawings.generating', "Generating drawings") }, async (_progress, job) => {
		const poll = new IntervalTimer();
		poll.cancelAndSet(() => {
			solver.engine(python, 'drawings/progress', { projectRoot: args.projectRoot }).then(raw => {
				const state = raw as IDrawingsProgress | undefined;
				if (state?.running && state.message && state.index && state.count) {
					job.report(localize('drawings.generatingStep', "{0} ({1} of {2})", state.message, state.index, state.count));
				}
			}, () => { /* the generation's own answer reports failures */ });
		}, 700);
		try {
			return await solver.engine(python, 'drawings/generate', params);
		} finally {
			poll.dispose();
		}
	});
});

/**
 * Integrator glue: the backend of the ETABS export (the Exports page calls it by id,
 * `saengine.export.e2k` `{projectRoot}`): `export/e2k` writes `11 Exports/ETABS/<project>.e2k`
 * and its export report (saengine.exporters.etabs) and answers `{path, reportPath, report}`, or
 * `{error}` when the project cannot be exported.
 */
CommandsRegistry.registerCommand('saengine.export.e2k', async (accessor, args: { readonly projectRoot: string; readonly outPath?: string; readonly units?: 'kN-m' | 'N-mm'; readonly lateral?: 'loads' | 'coefficient' }) => {
	const python = resolvePython(accessor);
	return accessor.get(IFemSolverService).engine(python, 'export/e2k', {
		projectRoot: args.projectRoot,
		...(args.outPath ? { outPath: args.outPath } : {}),
		...(args.units ? { units: args.units } : {}),
		...(args.lateral ? { lateral: args.lateral } : {}),
	});
});

/**
 * Alpha 9 L10: the backends of the fabrication exports (the Exports page calls them by id):
 * `saengine.export.shopDrawings`, `saengine.export.nc` and `saengine.export.bvbs` `{projectRoot}`
 * write the steel shop drawings, the DSTV NC files and the BVBS rebar files into `11 Exports`
 * (saengine.fabrication.export) and answer `{folder, files, notes, problems}`, or `{error}`.
 */
for (const [command, method] of [
	['saengine.export.shopDrawings', 'fabrication/shopDrawings'],
	['saengine.export.nc', 'fabrication/nc'],
	['saengine.export.bvbs', 'fabrication/bvbs'],
] as const) {
	CommandsRegistry.registerCommand(command, async (accessor, args: { readonly projectRoot: string }) => {
		const python = resolvePython(accessor);
		return accessor.get(IFemSolverService).engine(python, method, { projectRoot: args.projectRoot });
	});
}

CommandsRegistry.registerCommand('saengine.drawings.list', async (accessor, args: { readonly projectRoot: string }) => {
	const python = resolvePython(accessor);
	return accessor.get(IFemSolverService).engine(python, 'drawings/list', { projectRoot: args.projectRoot });
});

/**
 * Issuing the drawing set (`drawings/issue`, saengine.pipeline.drawings.issue): every sheet drawn
 * again, those new or changed since their last issue with the new revision in their title block,
 * copied into `11 Exports/Drawings/Issued/<rev> <date>` with the drawing register. Minutes for a
 * large set, so the window's progress follows `drawings/progress` as for generate. The Exports
 * page calls it by id (drawingsModel.ts).
 */
CommandsRegistry.registerCommand('saengine.drawings.issue', async (accessor, args: { readonly projectRoot: string;[key: string]: unknown }) => {
	const python = resolvePython(accessor);
	const solver = accessor.get(IFemSolverService);
	return accessor.get(ISaengineJobsService).run({ title: localize('drawings.issuing', "Issuing drawings") }, async (_progress, job) => {
		const poll = new IntervalTimer();
		poll.cancelAndSet(() => {
			solver.engine(python, 'drawings/progress', { projectRoot: args.projectRoot }).then(raw => {
				const state = raw as IDrawingsProgress | undefined;
				if (state?.running && state.message && state.index && state.count) {
					job.report(localize('drawings.generatingStep', "{0} ({1} of {2})", state.message, state.index, state.count));
				}
			}, () => { /* the issue's own answer reports failures */ });
		}, 700);
		try {
			return await solver.engine(python, 'drawings/issue', { ...args });
		} finally {
			poll.dispose();
		}
	});
});

/**
 * The current sheets as DWG (`drawings/dwg`): LibreDWG's dxf2dwg, a separate GPL program of the
 * setup's DWG component, run by the backend as its own process (never linked).
 */
CommandsRegistry.registerCommand('saengine.drawings.dwg', async (accessor, args: { readonly projectRoot: string; readonly sheets?: readonly string[] }) => {
	const python = resolvePython(accessor);
	const solver = accessor.get(IFemSolverService);
	return accessor.get(ISaengineJobsService).run({ title: localize('drawings.writingDwg', "Writing DWG drawings") }, () =>
		solver.engine(python, 'drawings/dwg', { projectRoot: args.projectRoot, ...(args.sheets?.length ? { sheets: args.sheets } : {}) }));
});
