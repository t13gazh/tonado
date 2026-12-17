/**
 * Checks that the app honours "reduce motion" for every animation it uses.
 *
 * Tailwind does not switch its own animate-* utilities off, so each one needs
 * a rule. app.css states them once; this proves it.
 *
 * It reads the class combinations out of web/src rather than keeping its own
 * list. An earlier version tested a bare probe div per class and reported
 * everything green while the real Spinner stood dead still: the component
 * carries `animate-spin motion-reduce:animate-pulse`, and the global rule --
 * not being in Tailwind's layer -- beat the utility. A check that does not use
 * the real markup proves nothing about the real markup.
 *
 *   node tools/check-reduced-motion.mjs      (needs the vite dev server)
 *
 * Exits non-zero when something still moves that should not, or stands still
 * that should keep a gentle sign of life.
 */
import { starteBrowser } from './browser.mjs';
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';

/** Animations that may keep a slowed-down pulse: they mean "busy". */
const DARF_PULSIEREN = new Set(['animate-spin', 'animate-pulse']);

function svelteDateien(verzeichnis) {
	const out = [];
	for (const eintrag of readdirSync(verzeichnis)) {
		const pfad = join(verzeichnis, eintrag);
		if (statSync(pfad).isDirectory()) out.push(...svelteDateien(pfad));
		else if (eintrag.endsWith('.svelte') || eintrag.endsWith('.css')) out.push(pfad);
	}
	return out;
}

// Jede im Quelltext vorkommende Kombination aus animate-* und motion-reduce:*
// sammeln -- genau so, wie sie am Element steht.
const kombinationen = new Map();
for (const pfad of svelteDateien('web/src')) {
	const inhalt = readFileSync(pfad, 'utf8');
	for (const treffer of inhalt.matchAll(/class="([^"]*animate-[^"]*)"/g)) {
		const klassen = treffer[1]
			.split(/\s+/)
			.filter((k) => k.startsWith('animate-') || k.startsWith('motion-reduce:'));
		if (!klassen.length) continue;
		const schluessel = klassen.join(' ');
		if (!kombinationen.has(schluessel)) kombinationen.set(schluessel, pfad);
	}
}

if (kombinationen.size === 0) {
	console.error('Keine animate-*-Klassen gefunden — pruefe den Suchpfad.');
	process.exit(2);
}

const browser = await starteBrowser();

async function messen(reduziert) {
	const ctx = await browser.newContext({
		viewport: { width: 390, height: 844 },
		reducedMotion: reduziert ? 'reduce' : 'no-preference',
	});
	const page = await ctx.newPage();
	await page.goto(APP + '/', { waitUntil: 'load' });
	await new Promise((r) => setTimeout(r, 1500));
	const werte = await page.evaluate((liste) => {
		const out = {};
		for (const klassen of liste) {
			const el = document.createElement('div');
			el.className = klassen;
			el.style.width = '20px';
			el.style.height = '20px';
			document.body.appendChild(el);
			const cs = getComputedStyle(el);
			out[klassen] = { name: cs.animationName, dauer: parseFloat(cs.animationDuration) || 0 };
			el.remove();
		}
		return out;
	}, [...kombinationen.keys()]);
	await ctx.close();
	return werte;
}

const normal = await messen(false);
const reduziert = await messen(true);
await browser.close();

let fehler = 0;
console.log('Kombination'.padEnd(46) + 'normal'.padEnd(16) + 'bei "Bewegung reduzieren"');
for (const [klassen, datei] of kombinationen) {
	const n = normal[klassen];
	const r = reduziert[klassen];
	const basis = klassen.split(/\s+/).find((k) => k.startsWith('animate-'));
	let urteil = '  ok';

	if (n.name === 'none') {
		urteil = '  (unbenutzt im Bau)';
	} else if (DARF_PULSIEREN.has(basis)) {
		// Darf weiterlaufen, muss aber langsamer sein -- sonst misst die
		// Pruefung nichts, und stehenbleiben darf es auch nicht.
		if (r.name === 'none') { urteil = `  <-- STEHT STILL (${datei})`; fehler++; }
		else if (r.dauer <= n.dauer) { urteil = `  <-- UNVERAENDERT (${datei})`; fehler++; }
		else urteil = `  ok (verlangsamt auf ${r.dauer}s)`;
	} else if (r.name !== 'none') {
		urteil = `  <-- BEWEGT SICH WEITER (${datei})`;
		fehler++;
	}
	console.log(klassen.slice(0, 44).padEnd(46) + `${n.name} ${n.dauer}s`.padEnd(16) + `${r.name} ${r.dauer}s`.padEnd(22) + urteil);
}

console.log(
	fehler === 0
		? `\n${kombinationen.size} Kombination(en) aus dem Quelltext geprueft, alle halten sich an die Einstellung.`
		: `\n${fehler} Kombination(en) ignorieren die Einstellung.`,
);
process.exit(fehler === 0 ? 0 : 1);
