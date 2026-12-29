/*---------------------------------------------------------------------------------------------
 *  Copyright (c) SAEngine contributors. All rights reserved.
 *  Licensed under the AGPL-3.0-only license. See LICENSE in the repository root for license information.
 *--------------------------------------------------------------------------------------------*/

/*
 * The screens of SAEngine Drawings. In its tree this file takes the place of the single app's list of
 * the same name (scripts/split/assemble.py). What every program has stays in workbench.common.main.ts.
 */

// The ribbon tools
import './contrib/saengineReport/browser/drawingsRibbon.contribution.js';

// The editors that open a JSON file of the project in a form
import './contrib/saengineLibrary/browser/libraryEditors.contribution.js';

// The drawings, the design report, the worksheets and the exports
import './contrib/saengineReport/browser/saengineReport.contribution.js';
import './contrib/saengineReport/browser/documentDataPanels.contribution.js';
import './contrib/saengineProject/browser/u3Panels.contribution.js';
import './contrib/saengineProject/browser/exports.contribution.js';

// Whether a project is open, its units and code pack, and the Properties panel
import './contrib/saengineModel/browser/projectState.contribution.js';

// No AI assistant yet, so no chat either
import './contrib/saengineProject/browser/noAssistant.contribution.js';
