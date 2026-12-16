/**
 * Compares two inventory runs and reports what changed about the controls.
 *
 *   node tools/ui-inventory-diff.mjs <before-dir> <after-dir>
 *
 * Reports, per state: controls that vanished, controls that appeared, and
 * controls whose disabled flag or size changed. A control is matched by its
 * kind and label, so a change of colour, spacing or class chain produces no
 * noise -- which is exactly what a refactor of shared building blocks needs.
 *
 * Exits non-zero when something vanished or became disabled, since that is the
 * shape a regression takes.
 *
 * Known noise: size differences of one to four pixels usually mean the two runs
 * had different seeded data, so one page had a scrollbar and the other did not.
 * Only the vanished and newly-disabled counts are robust against that; treat
 * the size list as something to skim, not as a verdict.
 */
import { readFileSync } from 'node:fs';

const [, , vorherDir, nachherDir] = process.argv;
if (!vorherDir || !nachherDir) {
	console.error('Aufruf: node tools/ui-inventory-diff.mjs <vorher> <nachher>');
	process.exit(2);
}

const vorher = JSON.parse(readFileSync(`${vorherDir}/inventory.json`, 'utf8'));
const nachher = JSON.parse(readFileSync(`${nachherDir}/inventory.json`, 'utf8'));
// `type="button"` is the default for a <button> and says nothing about what
// the control is. Writing it out explicitly -- as the shared component does --
// must not read as "the old control vanished and a new one appeared".
const normKind = (kind) => (kind === 'button:button' ? 'button' : kind);
const schluessel = (c) => `${normKind(c.kind)}|${c.label}`;

let verschwunden = 0;
let neuDeaktiviert = 0;
let erschienen = 0;
let groesse = 0;
const zeilen = [];

const zustaende = [...new Set([...Object.keys(vorher), ...Object.keys(nachher)])].sort();
for (const zustand of zustaende) {
	const a = vorher[zustand];
	const b = nachher[zustand];
	if (!a) { zeilen.push(`  ${zustand}: NUR NACHHER vorhanden`); continue; }
	if (!b) { zeilen.push(`  ${zustand}: NUR VORHER vorhanden -- Zustand nicht mehr erreichbar!`); verschwunden++; continue; }

	const karteA = new Map(a.map((c) => [schluessel(c), c]));
	const karteB = new Map(b.map((c) => [schluessel(c), c]));

	for (const [k, c] of karteA) {
		const nach = karteB.get(k);
		if (!nach) { zeilen.push(`  ${zustand}: WEG        ${k}`); verschwunden++; continue; }
		if (!c.disabled && nach.disabled) { zeilen.push(`  ${zustand}: GESPERRT   ${k}`); neuDeaktiviert++; }
		// Groessenaenderungen sind beim Vereinheitlichen gewollt; nur berichten.
		if (c.w !== nach.w || c.h !== nach.h) {
			zeilen.push(`  ${zustand}: Groesse    ${k}  ${c.w}x${c.h} -> ${nach.w}x${nach.h}`);
			groesse++;
		}
	}
	for (const k of karteB.keys()) {
		if (!karteA.has(k)) { zeilen.push(`  ${zustand}: NEU        ${k}`); erschienen++; }
	}
}

console.log(zeilen.length ? zeilen.join('\n') : '  keine Unterschiede');
console.log('');
console.log(`verschwunden: ${verschwunden}   neu gesperrt: ${neuDeaktiviert}   neu: ${erschienen}   Groesse geaendert: ${groesse}`);
const schlimm = verschwunden + neuDeaktiviert;
console.log(schlimm === 0
	? 'Kein Bedienelement ist verlorengegangen oder gesperrt worden.'
	: `${schlimm} Befund(e), die wie eine Regression aussehen -- jeden einzeln erklaeren.`);
process.exit(schlimm === 0 ? 0 : 1);
