/*---------------------------------------------------------------------------------------------
 *  Copyright (c) SAEngine contributors. All rights reserved.
 *  Licensed under the AGPL-3.0-only license. See LICENSE in the repository root for license information.
 *--------------------------------------------------------------------------------------------*/

import { Codicon } from '../../../../base/common/codicons.js';
import { joinPath } from '../../../../base/common/resources.js';
import { localize, localize2 } from '../../../../nls.js';
import { Action2, registerAction2 } from '../../../../platform/actions/common/actions.js';
import { IFileService } from '../../../../platform/files/common/files.js';
import { SyncDescriptor } from '../../../../platform/instantiation/common/descriptors.js';
import { ServicesAccessor } from '../../../../platform/instantiation/common/instantiation.js';
import { IOpenerService } from '../../../../platform/opener/common/opener.js';
import { Registry } from '../../../../platform/registry/common/platform.js';
import { EditorPaneDescriptor, IEditorPaneRegistry } from '../../../browser/editor.js';
import { EditorExtensions, IEditorFactoryRegistry } from '../../../common/editor.js';
import { IEditorService } from '../../../services/editor/common/editorService.js';
import { ISaengineProjectService, partById } from '../../../services/saengineProject/common/saengineProject.js';
import { DrawingPreviewEditor } from './drawingPreviewEditor.js';
import { DrawingPreviewInput, DrawingPreviewInputSerializer } from './drawingPreviewInput.js';
import { ExportsEditor } from './exportsEditor.js';
import { ExportsEditorInput, ExportsEditorInputSerializer } from './exportsEditorInput.js';
import { ProjectOpenContext as projectOpen } from './projectMenu.js';

const category = localize2('saengine.category', "SAEngine");

// --- Part 11: the exports page ---------------------------------------------------------------

Registry.as<IEditorPaneRegistry>(EditorExtensions.EditorPane).registerEditorPane(
	EditorPaneDescriptor.create(ExportsEditor, ExportsEditor.ID, localize('saengineExportsEditor', "SAEngine Exports")),
	[new SyncDescriptor(ExportsEditorInput)]
);
Registry.as<IEditorFactoryRegistry>(EditorExtensions.EditorFactory).registerEditorSerializer(ExportsEditorInput.ID, ExportsEditorInputSerializer);

// A generated drawing sheet (Exports > Drawings), as its picture with zoom and pan.
Registry.as<IEditorPaneRegistry>(EditorExtensions.EditorPane).registerEditorPane(
	EditorPaneDescriptor.create(DrawingPreviewEditor, DrawingPreviewEditor.ID, localize('saengineDrawingPreview', "SAEngine Drawing Sheet")),
	[new SyncDescriptor(DrawingPreviewInput)]
);
Registry.as<IEditorFactoryRegistry>(EditorExtensions.EditorFactory).registerEditorSerializer(DrawingPreviewInput.ID, DrawingPreviewInputSerializer);

registerAction2(class extends Action2 {
	constructor() {
		super({
			id: 'saengine.project.showExports',
			title: localize2('saengine.showExports', "Exports"),
			category,
			icon: Codicon.export,
			// W4C-30: always in the Command Palette as "SAEngine: Exports" (without a project the
			// page says none is open), so typing its title never falls through to another export.
			f1: true,
		});
	}

	override run(accessor: ServicesAccessor): Promise<unknown> {
		return accessor.get(IEditorService).openEditor(ExportsEditorInput.instance, { pinned: true });
	}
});

registerAction2(class extends Action2 {
	constructor() {
		super({
			id: 'saengine.exports.revealFolder',
			title: localize2('saengine.exports.revealFolder', "Open Exports Folder"),
			category,
			icon: Codicon.folderOpened,
			f1: false,
			precondition: projectOpen,
		});
	}

	override async run(accessor: ServicesAccessor): Promise<void> {
		const editorService = accessor.get(IEditorService);
		if (editorService.activeEditorPane instanceof ExportsEditor) {
			await editorService.activeEditorPane.revealFolder();
			return;
		}
		const project = accessor.get(ISaengineProjectService).project;
		const exportsPart = partById('exports');
		if (!project || !exportsPart) {
			return;
		}
		const folder = joinPath(project.root, exportsPart.folder);
		const fileService = accessor.get(IFileService);
		const openerService = accessor.get(IOpenerService);
		if (!await fileService.exists(folder)) {
			await fileService.createFolder(folder);
		}
		await openerService.open(folder, { openExternal: true });
	}
});

registerAction2(class extends Action2 {
	constructor() {
		super({
			id: 'saengine.exports.refresh',
			title: localize2('saengine.exports.refresh', "Refresh Exports"),
			category,
			icon: Codicon.refresh,
			f1: false,
			precondition: projectOpen,
		});
	}

	override async run(accessor: ServicesAccessor): Promise<void> {
		const editorService = accessor.get(IEditorService);
		const pane = editorService.activeEditorPane instanceof ExportsEditor
			? editorService.activeEditorPane
			: await editorService.openEditor(ExportsEditorInput.instance, { pinned: true });
		if (pane instanceof ExportsEditor) {
			await pane.scan();
		}
	}
});
