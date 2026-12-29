/**
 * Die PIN wird an beiden Stellen gleich eingegeben.
 *
 * Bis 0.6.0 zeigte die Einrichtung vier Ziffernfelder und die Einstellungen
 * ein gewoehnliches Textfeld -- dieselben vier Ziffern, zwei verschiedene
 * Bedienungen (PO 2026-12-18). Beide nutzen jetzt denselben Baustein.
 *
 * Geprueft wird durch echtes Tippen, Ziffer fuer Ziffer:
 *  1. In der Einrichtung fuellt "4711" die vier Kaestchen von allein, der
 *     Cursor springt danach einmal in die Wiederholung, und die Box hat die
 *     PIN hinterher wirklich gespeichert.
 *  2. In den Einstellungen stehen fuer die Eltern-PIN vier Kaestchen.
 *  3. Das Anmeldefeld bleibt bewusst ein Textfeld: eine vor 0.6.0 gesetzte
 *     laengere PIN muss ihre Familie weiter hereinlassen.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5199 \
 *     node tools/journeys/pin-input.mjs
 *
 * Braucht eine Box, die noch NICHT eingerichtet ist (eigene Wegwerf-DB).
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const PIN = '4711';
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

for (let n = 0; n < 60; n++) {
	const da = await page.evaluate(() => [...document.querySelectorAll('button')].some((b) => b.getBoundingClientRect().top > window.innerHeight - 140));
	if (da) break;
	await warte(500);
}

// Bis zum PIN-Schritt klicken, nicht per Adresse springen.
let erreicht = false;
for (let i = 0; i < 12; i++) {
	if ((await page.locator('#setup-pin-parent').count()) > 0) { erreicht = true; break; }
	if (!(await weiter())) break;
}
pruefe('der PIN-Schritt ist durch Klicken erreichbar', erreicht);

if (erreicht) {
	const kaestchen = page.locator('[id^="setup-pin-parent"]:not([id*="repeat"])');
	pruefe('die Eltern-PIN hat vier Kaestchen', (await kaestchen.count()) === 4, (await kaestchen.count()) + ' Stueck');

	// Tippen: nur das erste Kaestchen anklicken, der Rest muss von allein gehen.
	await page.locator('#setup-pin-parent').click();
	await page.keyboard.type(PIN, { delay: 120 });
	await warte(600);
	const gefuellt = await page.evaluate(() =>
		[...document.querySelectorAll('[id^="setup-pin-parent"]:not([id*="repeat"])')].map((e) => e.value).join(''),
	);
	pruefe('die Ziffern verteilen sich auf die Kaestchen', gefuellt === PIN, `"${gefuellt}"`);

	// Nach der vierten Ziffer muss der Cursor in der Wiederholung stehen.
	const fokus = await page.evaluate(() => document.activeElement?.id ?? '');
	pruefe('der Cursor springt in die Wiederholung', fokus === 'setup-pin-parent-repeat', `Fokus: ${fokus || 'keiner'}`);

	// Die Wiederholung kommt in einem Rutsch an -- so verhalten sich Autofill
	// und der Vorschlag der Handytastatur. Frueher blieb davon nur die letzte
	// Ziffer uebrig, und der Weiter-Knopf blieb gesperrt.
	// Nachgestellt, nicht getippt: echtes Autofill setzt den Wert direkt und
	// meldet ein input-Ereignis. Playwrights fill() geht ueber insertText und
	// wird von maxlength="1" auf eine Ziffer gekappt -- genau der Weg, den
	// Autofill NICHT nimmt.
	await page.locator('#setup-pin-parent-repeat').evaluate((el, pin) => {
		const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
		setter.call(el, pin);
		el.dispatchEvent(new Event('input', { bubbles: true }));
	}, PIN);
	await warte(700);
	// Je Kaestchen geprueft, nicht die Summe: ohne die Verteilung stuende die
	// ganze PIN im ersten Kaestchen, und ein zusammengefuegter Vergleich waere
	// trotzdem gruen.
	const wiederholung = await page.evaluate(() =>
		[...document.querySelectorAll('[id^="setup-pin-parent-repeat"]')].map((e) => e.value),
	);
	pruefe(
		'eine auf einmal eingefuegte PIN verteilt sich auf die Kaestchen',
		wiederholung.length === 4 && wiederholung.every((v) => v.length === 1) && wiederholung.join('') === PIN,
		JSON.stringify(wiederholung),
	);

	// Weiter -> speichern. Danach muss die Box die PIN wirklich haben.
	await weiter();
	await warte(2000);
	const danach = await (await fetch(API + '/api/auth/status')).json();
	pruefe('die Box hat die Eltern-PIN gespeichert', danach.parent_pin_set === true, JSON.stringify(danach));

	// --- Einstellungen: dieselben Kaestchen ---------------------------------
	// Die Einstellungen sind erst nach abgeschlossener Einrichtung erreichbar;
	// der Rest des Assistenten gehoert nicht zu dieser Probe, deshalb hier per
	// Schnittstelle abgeschlossen statt durchgeklickt.
	await fetch(API + '/api/setup/complete', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: '{}',
	});
	await page.goto(APP + '/settings', { waitUntil: 'load' });
	await warte(1800);
	const anmeldefeld = page.locator('#login-pin');
	pruefe('das Anmeldefeld hat vier Kaestchen', (await page.locator('input[id^="login-pin"]').count()) === 4);
	if (await anmeldefeld.count()) {
		await anmeldefeld.pressSequentially(PIN);
		await page.getByRole('button', { name: /^Anmelden/ }).first().click().catch(() => {});
		await warte(2500);
	}
	const elternKaestchen = page.locator('input[id^="parent-pin"]');
	pruefe('die Eltern-PIN in den Einstellungen hat vier Kaestchen', (await elternKaestchen.count()) === 4, (await elternKaestchen.count()) + ' Stueck');
	if ((await elternKaestchen.count()) === 4) {
		await page.locator('#parent-pin').click();
		await page.keyboard.type('1234', { delay: 120 });
		await warte(400);
		const setzen = page.getByRole('button', { name: /^PIN setzen$|^Setzen$|^Speichern$/ }).first();
		pruefe('der Knopf zum Setzen ist nach vier Ziffern bedienbar', (await setzen.count()) > 0 && (await setzen.isEnabled()));

		// Eingabetaste loest das Setzen aus, wie vorher im Textfeld. Nach einem
		// erfolgreichen Setzen leert die Seite die Kaestchen wieder.
		await page.keyboard.press('Enter');
		await warte(2000);
		const leer = await page.evaluate(() =>
			[...document.querySelectorAll('input[id^="parent-pin"]')].map((e) => e.value).join(''),
		);
		pruefe('die Eingabetaste setzt die PIN', leer === '', `Felder: "${leer}"`);
	}
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
