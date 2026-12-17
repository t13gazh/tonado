/**
 * Guards the shared button against being rebuilt by hand.
 *
 *   node tools/check-button-usage.mjs            check
 *   node tools/check-button-usage.mjs --update   write the baseline
 *
 * Why a check and not a note in the guideline: the project already had a
 * 548-line design guideline, and 146 of 171 buttons ignored it, in 99
 * different class chains. A document cannot stop that; a failing check can.
 *
 * It counts, per file, the places that paint a primary surface by hand
 * (`bg-primary` inside a class attribute) outside lib/components/ui/. The
 * numbers that exist today are recorded as a baseline, so the check does not
 * demand a big-bang migration -- it only fails when a file grows a NEW one, or
 * when a file is missing from the baseline entirely.
 *
 * Lowering a number is always allowed and should be followed by --update.
 */
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';

const WURZEL = 'web/src';
const BASELINE = 'tools/button-usage-baseline.json';
const AUSNAHME = 'lib/components/ui/';

function dateien(verzeichnis) {
	const out = [];
	for (const eintrag of readdirSync(verzeichnis)) {
		const pfad = join(verzeichnis, eintrag);
		if (statSync(pfad).isDirectory()) out.push(...dateien(pfad));
		else if (eintrag.endsWith('.svelte')) out.push(pfad);
	}
	return out;
}

// Only a class attribute that sits inside a <button> or an <a> counts. The
// first version matched any class="...bg-primary...", which also caught slider
// thumbs and progress bars: it reported two hand-built buttons in a file that
// had none left.
//
// What it does NOT catch, said plainly so nobody mistakes it for a wall:
// class={expression}, single quotes, and ghost buttons that paint no surface.
// It is a ratchet against the most common shape, not a gate against every one.
//
// The tag pattern has to allow a ">" inside {...}, because Svelte is full
// of them: onclick={() => ...}. Stopping at the first ">" hid 57 of 94
// hand-built buttons, including every one in files that were therefore
// missing from the baseline entirely.
const TAG = /<(button|a)\b(?:[^>{]|\{[^}]*\})*>/g;
const FARBFLAECHE = /\bbg-(primary|red-|green-|amber-|blue-|surface-light|surface-lighter)/;

function zaehlen() {
	const treffer = {};
	for (const pfad of dateien(WURZEL)) {
		const rel = relative(WURZEL, pfad).split('\\').join('/');
		if (rel.startsWith(AUSNAHME)) continue;
		const inhalt = readFileSync(pfad, 'utf8');
		let n = 0;
		for (const tag of inhalt.matchAll(TAG)) {
			const klasse = tag[0].match(/class="([^"]*)"/);
			if (klasse && FARBFLAECHE.test(klasse[1])) n += 1;
		}
		if (n > 0) treffer[rel] = n;
	}
	return treffer;
}

const jetzt = zaehlen();

if (process.argv.includes('--update')) {
	writeFileSync(BASELINE, JSON.stringify(jetzt, null, '\t') + '\n', 'utf8');
	const summe = Object.values(jetzt).reduce((a, b) => a + b, 0);
	console.log(`Baseline geschrieben: ${Object.keys(jetzt).length} Dateien, ${summe} Stellen.`);
	process.exit(0);
}

let alt;
try {
	alt = JSON.parse(readFileSync(BASELINE, 'utf8'));
} catch {
	console.error(`Keine Baseline unter ${BASELINE}. Einmal mit --update anlegen.`);
	process.exit(2);
}

const meldungen = [];
let schlimm = 0;
for (const [datei, n] of Object.entries(jetzt)) {
	const vorher = alt[datei];
	if (vorher === undefined) {
		meldungen.push(`NEU   ${datei}: ${n} Stelle(n) bauen einen Knopf von Hand`);
		schlimm++;
	} else if (n > vorher) {
		meldungen.push(`MEHR  ${datei}: ${vorher} -> ${n}`);
		schlimm++;
	} else if (n < vorher) {
		meldungen.push(`weniger ${datei}: ${vorher} -> ${n}  (gut -- Baseline mit --update nachziehen)`);
	}
}
for (const datei of Object.keys(alt)) {
	if (jetzt[datei] === undefined) {
		meldungen.push(`leer  ${datei}: keine mehr (gut -- Baseline mit --update nachziehen)`);
	}
}

console.log(meldungen.length ? meldungen.join('\n') : 'Unveraendert gegenueber der Baseline.');
const summe = Object.values(jetzt).reduce((a, b) => a + b, 0);
console.log(`\nVon Hand gebaute Primaerflaechen: ${summe} in ${Object.keys(jetzt).length} Dateien.`);

if (schlimm > 0) {
	console.error(`\n${schlimm} Datei(en) bauen neue Knoepfe von Hand. Bitte <Button> aus lib/components/ui/ nutzen.`);
	process.exit(1);
}
process.exit(0);
