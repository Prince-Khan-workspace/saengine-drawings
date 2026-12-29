/*---------------------------------------------------------------------------------------------
 *  Copyright (c) SAEngine contributors. All rights reserved.
 *  Licensed under the AGPL-3.0-only license. See LICENSE in the repository root for license information.
 *--------------------------------------------------------------------------------------------*/

import { localize } from '../../../../nls.js';
import { registerU6ePanels } from '../../saengineRibbon/browser/u6ePanels.js';

registerU6ePanels([
	{ id: 'documents.drawingAutomation', method: 'documents/drawingAutomation', part: 'documents', title: localize('u6e.docs.drawingAutomation', "Drawing Automation Review") },
	{ id: 'documents.drawingList', method: 'drawings/list', part: 'documents', title: localize('u6e.docs.drawingList', "Drawing Inventory") },
	{ id: 'documents.sheetInventory', method: 'documents/sheetInventory', part: 'documents', title: localize('u6e.docs.sheetInventory', "Sheet Inventory") },
	{ id: 'documents.projectMetadata', method: 'documents/projectMetadata', part: 'documents', title: localize('u6e.docs.projectMetadata', "Project Metadata") },
	{ id: 'documents.clauseTraceability', method: 'documents/clauseTraceability', part: 'documents', title: localize('u6e.docs.clauseTraceability', "Clause Traceability") },
	{ id: 'documents.scheduleCategories', method: 'drawings/scheduleCategories', part: 'documents', title: localize('u6e.docs.scheduleCategories', "Schedule Categories") },
	{ id: 'documents.calculationPackage', method: 'documents/calculationPackage', part: 'documents', title: localize('u6e.docs.calculationPackage', "Calculation Package") },
	{ id: 'documents.worksheetInventory', method: 'worksheets/list', part: 'documents', title: localize('u6e.docs.worksheetInventory', "Worksheet Inventory") },
	{ id: 'exports.formatMatrix', method: 'exports/formatMatrix', part: 'output', title: localize('u6e.exports.formatMatrix', "Export Format Matrix") },
	{ id: 'exports.fabricationPreview', method: 'exports/fabricationPreview', part: 'output', title: localize('u6e.exports.fabricationPreview', "Fabrication Preview") },
	{ id: 'exports.structuralIfcCheck', method: 'exports/structuralIfcCheck', part: 'output', title: localize('u6e.exports.structuralIfcCheck', "Structural IFC Check") },
	{ id: 'exports.archiveInspection', method: 'exports/archiveInspection', part: 'output', title: localize('u6e.exports.archiveInspection', "Archive Inspection") },
	{ id: 'exports.bbsReconciliation', method: 'exports/bbsReconciliation', part: 'output', title: localize('u6e.exports.bbsReconciliation', "Bar Schedule Reconciliation") },
]);
