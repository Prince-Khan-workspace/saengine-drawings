/*---------------------------------------------------------------------------------------------
 *  Copyright (c) SAEngine contributors. All rights reserved.
 *  Licensed under the AGPL-3.0-only license. See LICENSE in the repository root for license information.
 *--------------------------------------------------------------------------------------------*/

import { URI } from '../../../../base/common/uri.js';
import { localize, localize2 } from '../../../../nls.js';
import { Action2, MenuId, registerAction2 } from '../../../../platform/actions/common/actions.js';
import { CommandsRegistry } from '../../../../platform/commands/common/commands.js';
import { ServicesAccessor } from '../../../../platform/instantiation/common/instantiation.js';
import { INotificationService, Severity } from '../../../../platform/notification/common/notification.js';
import { ProgressLocation } from '../../../../platform/progress/common/progress.js';
import { ISaengineProjectService } from '../../../services/saengineProject/common/saengineProject.js';
import { ProjectOpenContext } from '../../saengineProject/browser/projectMenu.js';
import { ExchangeFormat } from '../../saengineAutomation/common/automationModel.js';
import { bag, callBackendWith, saveProjectParts } from '../../saengineAutomation/electron-browser/automationBackend.js';
import { IServices, openProject, services } from '../../saengineAutomation/electron-browser/automationActions.js';

const category = localize2('saengine.category', "SAEngine");

/** `saengine.export.exchange` `{projectRoot, format}`: the backend of the exchange exports. */
export const EXPORT_EXCHANGE_COMMAND = 'saengine.export.exchange';
/** `saengine.drawings.automate` `{actions, sheets?}`: drawing automation on the open project's sheets. */
export const DRAWINGS_AUTOMATE_COMMAND = 'saengine.drawings.automate';

CommandsRegistry.registerCommand(EXPORT_EXCHANGE_COMMAND, (accessor, args: { readonly projectRoot: string; readonly format: ExchangeFormat; readonly outPath?: string }) =>
	callBackendWith(accessor, 'export/exchange', { projectRoot: args.projectRoot, format: args.format, ...(args.outPath ? { outPath: args.outPath } : {}) }));

const EXPORTS: readonly { readonly format: ExchangeFormat; readonly id: string; readonly title: ReturnType<typeof localize2> }[] = [
	{ format: 's2k', id: 'saengine.export.s2k', title: localize2('export.s2k', "Export Analysis Model as .s2k Text") },
	{ format: 'f2k', id: 'saengine.export.f2k', title: localize2('export.f2k', "Export Slab Model as SAFE .f2k Text") },
	{ format: 'std', id: 'saengine.export.std', title: localize2('export.std', "Export Analysis Model as .std Commands") },
	{ format: 'saf', id: 'saengine.export.saf', title: localize2('export.saf', "Export Analysis Model as SAF (.xlsx)") },
	{ format: 'sdnf', id: 'saengine.export.sdnf', title: localize2('export.sdnf', "Export Steelwork as SDNF") },
	{ format: 'cis2', id: 'saengine.export.cis2', title: localize2('export.cis2', "Export Analysis Model as CIS/2 (LPM/6)") },
	{ format: 'webViewer', id: 'saengine.export.webViewer', title: localize2('export.webViewer', "Export Web Viewer for Reviewers") },
];

async function exportAs(s: IServices, format: ExchangeFormat): Promise<void> {
	const project = openProject(s);
	if (!project) {
		return;
	}
	const notificationService = s.notifications;
	const editorService = s.editors;
	const openerService = s.opener;
	await saveProjectParts(s.textFiles, project);
	const answer = bag(await s.progress.withProgress(
		{ location: ProgressLocation.Notification, title: localize('export.running', "Deriving the analysis model and writing the export...") },
		() => s.call('export/exchange', { projectRoot: project.root.fsPath, format }),
	));
	if (typeof answer.error === 'string' || typeof answer.path !== 'string') {
		notificationService.error(localize('export.failed', "The export failed: {0}", String(answer.error ?? localize('export.noAnswer', "no answer from the backend"))));
		return;
	}
	const path = answer.path;
	const readable = typeof answer.readablePath === 'string' ? answer.readablePath : undefined;
	const report = bag(answer.report);
	const left = (Array.isArray(report.skipped) ? report.skipped.length : 0) + (Array.isArray(report.approximated) ? report.approximated.length : 0);
	notificationService.prompt(Severity.Info,
		format === 'webViewer'
			? localize('export.webDone', "Wrote the web viewer to {0}. Reviewers open index.html in any browser.", path)
			: left
				? localize('export.doneWithNotes', "Wrote {0}. {1} kinds of things were left out or approximated: see the export report.", path, left)
				: localize('export.done', "Wrote {0}.", path),
		[
			...(readable ? [{ label: localize('export.openReport', "Open Export Report"), run: () => editorService.openEditor({ resource: URI.file(readable) }) }] : []),
			...(format === 'webViewer' ? [{ label: localize('export.openBrowser', "Open in Browser"), run: () => openerService.open(URI.file(path), { openExternal: true }) }] : []),
		]);
}

for (const entry of EXPORTS) {
	registerAction2(class extends Action2 {
		constructor() {
			super({
				id: entry.id,
				title: entry.title,
				category,
				f1: true,
				...(entry.format === 'f2k' ? { menu: { id: MenuId.MenubarFileMenu, group: '4_save_print', order: 5, when: ProjectOpenContext } } : {}),
			});
		}
		override run(accessor: ServicesAccessor): Promise<void> {
			return exportAs(services(accessor), entry.format);
		}
	});
}

registerAction2(class extends Action2 {
	constructor() {
		super({
			id: 'saengine.export.detailingNote',
			title: localize2('export.detailingNote', "How to Send the Model to Steel Detailing Software"),
			category,
			f1: true,
		});
	}
	override run(accessor: ServicesAccessor): void {
		accessor.get(INotificationService).info(localize('export.detailingNoteText', "There is no proprietary link to detailing programs. Export IFC (the building model, with the steel members' profiles) and open it there; SDNF and CIS/2 are written too for programs that read them."));
	}
});

CommandsRegistry.registerCommand(DRAWINGS_AUTOMATE_COMMAND, async (accessor, args: { readonly actions: readonly string[]; readonly sheets?: readonly string[] }) => {
	const project = accessor.get(ISaengineProjectService).project;
	if (!project) {
		return { error: 'No project is open.' };
	}
	return callBackendWith(accessor, 'drawings/automate', { projectRoot: project.root.fsPath, actions: args.actions, ...(args.sheets?.length ? { sheets: args.sheets } : {}) });
});

const DRAWING_ACTIONS: readonly { readonly id: string; readonly action: string; readonly title: ReturnType<typeof localize2> }[] = [
	{ id: 'saengine.drawings.autoDimension', action: 'dimension', title: localize2('drawings.autoDimension', "Auto-Dimension Drawing Sheets") },
	{ id: 'saengine.drawings.autoTag', action: 'tag', title: localize2('drawings.autoTag', "Auto-Tag Drawing Sheets") },
	{ id: 'saengine.drawings.autoArrange', action: 'arrange', title: localize2('drawings.autoArrange', "Arrange Drawing Labels") },
	{ id: 'saengine.drawings.undoAutomation', action: 'undo', title: localize2('drawings.undoAutomation', "Undo Drawing Automation") },
];

for (const entry of DRAWING_ACTIONS) {
	registerAction2(class extends Action2 {
		constructor() {
			super({ id: entry.id, title: entry.title, category, f1: true });
		}
		override async run(accessor: ServicesAccessor): Promise<void> {
			const s = services(accessor);
			const project = openProject(s);
			if (!project) {
				return;
			}
			const notificationService = s.notifications;
			const answer = bag(await s.progress.withProgress(
				{ location: ProgressLocation.Notification, title: localize('drawings.automating', "Working on the drawing sheets...") },
				() => s.call('drawings/automate', { projectRoot: project.root.fsPath, actions: [entry.action] }),
			));
			if (typeof answer.error === 'string') {
				notificationService.info(answer.error);
				return;
			}
			const sheets = Array.isArray(answer.sheets) ? answer.sheets.map(bag) : [];
			const counts = sheets.map(s => bag(bag(s.results)[entry.action]));
			const total = counts.reduce((sum, c) => sum + Number(c.added ?? c.moved ?? c.removed ?? 0), 0);
			const failed = sheets.filter(s => typeof s.error === 'string').length;
			notificationService.info(localize('drawings.automated', "{0} sheet(s) done, {1} change(s){2}. Regenerating the drawings draws the sheets again without them.", sheets.length - failed, total, failed ? localize('drawings.automatedFailed', "; {0} sheet(s) could not be read", failed) : ''));
		}
	});
}
