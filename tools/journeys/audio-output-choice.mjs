/**
 * Die Auswahl des Audio-Ausgangs im Assistenten ist eine echte Wahlgruppe.
 *
 * Befund der UI-Pruefung vom 2026-12-19: Die Liste malt Radio-Punkte und
 * verhaelt sich wie eine Auswahl, war aber eine Reihe gewoehnlicher Knoepfe --
 * ohne Gruppennamen, ohne "ausgewaehlt" fuer die Sprachausgabe und ohne
 * Pfeiltasten. Wer nicht sehen kann, hoerte vier gleichwertige Knoepfe und
 * nicht, welcher gerade gilt.
 *
 * Geprueft wird durch Klicken und Tippen, nicht durch Lesen des Quelltexts.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5199 \
 *     node tools/journeys/audio-output-choice.mjs
 *
 * Braucht eine Box, die noch NICHT eingerichtet ist (eigene Wegwerf-DB).
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const status = await (await fetch(API + '/api/setup/status')).json();
pruefe('die Box ist noch nicht eingerichtet', status.is_complete === false, `Schritt "${status.current_step}"`);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();
// Zwei Ausgaenge unterschieben: ein Entwicklungsrechner meldet keinen, und mit
// einem einzigen Punkt liesse sich die Pfeiltaste nicht pruefen. Die Antwort
// der Box wird dabei nicht erfunden, sondern nur um die Audio-Liste ergaenzt.
const AUSGAENGE = [
	{ name: 'Klinke', type: 'analog', device: 'analog', recommended: false },
	{ name: 'HDMI', type: 'hdmi', device: 'hdmi', recommended: true },
];
for (const muster of ['**/api/setup/status*', '**/api/setup/detect*']) {
	await page.route(muster, async (route) => {
		const antwort = await route.fetch();
		let daten;
		try {
			daten = await antwort.json();
		} catch {
			return route.fulfill({ response: antwort });
		}
		if (daten && typeof daten === 'object') {
			if (daten.hardware) daten.hardware.audio = AUSGAENGE;
			else if (Array.isArray(daten.audio)) daten.audio = AUSGAENGE;
		}
		await route.fulfill({ response: antwort, body: JSON.stringify(daten) });
	});
}

await page.goto(APP + '/setup', { waitUntil: 'load' });

/** Die Hauptaktion der Fusszeile: der Knopf ganz rechts in der untersten Reihe. */
async function weiter() {
	const knoepfe = await page.evaluate(() =>
		[...document.querySelectorAll('button')]
			.map((b) => {
				const r = b.getBoundingClientRect();
				return { text: (b.textContent ?? '').trim(), oben: Math.round(r.top), links: Math.round(r.left) };
			})
			.filter((k) => k.text && k.oben > window.innerHeight - 140),
	);
	if (knoepfe.length === 0) return false;
	const unterste = Math.max(...knoepfe.map((k) => k.oben));
	const haupt = knoepfe.filter((k) => k.oben === unterste).sort((a, b) => b.links - a.links)[0];
	if (!haupt || /zurück|zuruck/i.test(haupt.text)) return false;
	const knopf = page.getByRole('button', { name: haupt.text, exact: true }).last();
	if (!(await knopf.isEnabled())) {
		const ohne = page.getByRole('button', { name: /ohne internet/i }).first();
		const wahl = (await ohne.count()) > 0 ? ohne : page.locator('div[class*="overflow-y-auto"] button').first();
		if ((await wahl.count()) > 0 && (await wahl.isEnabled())) { await wahl.click(); await warte(1200); }
	}
	for (let n = 0; n < 16 && !(await knopf.isEnabled()); n++) await warte(500);
	if (!(await knopf.isEnabled())) return false;
	await knopf.click();
	await warte(1500);
	return true;
}

// Erst auf die Oberflaeche warten: beim ersten Aufruf uebersetzt Vite noch.
for (let n = 0; n < 60; n++) {
	const da = await page.evaluate(() => [...document.querySelectorAll('button')].some((b) => b.getBoundingClientRect().top > window.innerHeight - 140));
	if (da) break;
	await warte(500);
}

const schrittName = () =>
	page.evaluate(
		() =>
			[...document.querySelectorAll('span')]
				.find((s) => s.className.includes('text-primary') && (s.className.includes('text-2xs') || s.className.includes('text-[10px]')))
				?.textContent?.trim() ?? '?',
	);

let erreicht = false;
for (let i = 0; i < 10; i++) {
	const schritt = await schrittName();
	if (/audio/i.test(schritt)) { erreicht = true; break; }
	if (!(await weiter())) break;
}
pruefe('der Audio-Schritt ist durch Klicken erreichbar', erreicht);

if (erreicht) {
	const gruppe = page.locator('[role="radiogroup"]');
	pruefe('die Ausgaenge stehen in einer Wahlgruppe', (await gruppe.count()) > 0);
	if ((await gruppe.count()) > 0) {
		pruefe('die Gruppe hat einen Namen', !!(await gruppe.first().getAttribute('aria-label')));
		const wahl = gruppe.first().getByRole('radio');
		const anzahl = await wahl.count();
		pruefe('die Gruppe enthaelt Wahlpunkte', anzahl > 0, anzahl + ' Stueck');

		if (anzahl > 1) {
			// Ersten waehlen, dann mit der Pfeiltaste weiter: danach muss ein
			// anderer Punkt als ausgewaehlt gelten.
			await wahl.nth(0).click();
			await warte(1200);
			const ersterAn = await wahl.nth(0).getAttribute('aria-checked');
			pruefe('ein Klick setzt "ausgewaehlt"', ersterAn === 'true');

			// Pfeiltaste bewegt nur den Fokus. Sie darf NICHT auswaehlen: ein
			// ueberquerter Verstaerker-Eintrag schreibt sonst die Firmware-Datei
			// um und merkt einen Neustart vor, und der naechste Eintrag nimmt
			// das nicht zurueck.
			await wahl.nth(0).focus();
			await page.keyboard.press('ArrowDown');
			await warte(1200);
			const fokusAufZwei = await wahl.nth(1).evaluate((el) => el === document.activeElement);
			pruefe('die Pfeiltaste bewegt den Fokus', fokusAufZwei);
			pruefe(
				'die Pfeiltaste waehlt noch nicht aus',
				(await wahl.nth(1).getAttribute('aria-checked')) === 'false',
				'aria-checked=' + (await wahl.nth(1).getAttribute('aria-checked')),
			);

			// Erst Enter waehlt.
			await page.keyboard.press('Enter');
			await warte(1500);
			const zweiterAn = await wahl.nth(1).getAttribute('aria-checked');
			pruefe('Enter waehlt den Ausgang unter dem Fokus', zweiterAn === 'true');

			const tabbar = await page.evaluate(() => {
				const r = [...document.querySelectorAll('[role="radio"]')];
				return r.filter((e) => e.getAttribute('tabindex') === '0').length;
			});
			pruefe('genau ein Punkt liegt im Tab-Weg', tabbar === 1, tabbar + ' Stueck');
		} else {
			console.log('HINW nur ein Ausgang vorhanden — Pfeiltasten nicht pruefbar');
		}
	}
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
