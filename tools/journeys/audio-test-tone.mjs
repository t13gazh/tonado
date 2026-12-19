/**
 * Die Tonprobe im Audio-Schritt des Assistenten.
 *
 * Zwei Dinge, die nur ein echter Klick zeigt:
 *
 * 1. Spielt die Box gerade, antwortet die Box mit 409 und einem Satz, der
 *    sagt, was zu tun ist ("Die Box spielt gerade. Bitte die Wiedergabe
 *    anhalten ..."). Vorher stand dort eine Pauschalmeldung, und der Ausgang
 *    sah defekt aus. Dieser Satz muss ankommen -- und stehen bleiben: er
 *    verlangt eine Handlung, und wer dabei zur Box schaut statt aufs Handy,
 *    liest ihn sonst nie.
 * 2. Die Erfolgsmeldung verschwindet von selbst, der Fehler nicht. Und ein
 *    zweiter Versuch darf die frische Meldung nicht vom Timer des ersten
 *    weggewischt bekommen.
 *
 * Die Antwort der Box wird im Browser abgefangen (page.route), nicht auf der
 * Box erzeugt: "Karte belegt" laesst sich auf einem Entwicklungsrechner ohne
 * Soundkarte nicht herstellen, und geprueft wird hier die Oberflaeche.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5199 \
 *     node tools/journeys/audio-test-tone.mjs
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

const BELEGT = 'Die Box spielt gerade. Bitte die Wiedergabe anhalten und den Ton noch einmal testen.';

const status = await (await fetch(API + '/api/setup/status')).json();
pruefe('die Box ist noch nicht eingerichtet', status.is_complete === false, `Schritt "${status.current_step}"`);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Die Antwort der Tonprobe wird hier gesetzt, je Lauf.
let antwort = { status: 409, body: { detail: BELEGT } };
await page.route('**/api/setup/test-audio', async (route) => {
	await route.fulfill({
		status: antwort.status,
		contentType: 'application/json',
		body: JSON.stringify(antwort.body),
	});
});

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

// Erst auf die Oberflaeche warten: beim ersten Aufruf uebersetzt Vite noch
// (gemessen: bis zu 6 s), und ohne das endet der Weg sofort mit "kein Knopf".
for (let n = 0; n < 60; n++) {
	const da = await page.evaluate(() => [...document.querySelectorAll("button")].some((b) => b.getBoundingClientRect().top > window.innerHeight - 140));
	if (da) break;
	await warte(500);
}

// Bis zum Audio-Schritt durchklicken, nicht per Adresse springen: ein Schritt,
// der nur ueber die Adresse erreichbar ist, ist fuer Eltern nicht da.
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
	console.log('     Schritt: ' + schritt);
	if (/audio/i.test(schritt)) { erreicht = true; break; }
	if (!(await weiter())) break;
}
// Der Testknopf erscheint erst, wenn ein Ausgang gewaehlt ist -- ohne Auswahl
// gaebe es nichts zu testen. Also hier waehlen, nicht spaeter.
if (erreicht) {
	const wahl = page.locator('div[class*="overflow-y-auto"] button').first();
	if ((await wahl.count()) > 0) { await wahl.click(); await warte(800); }
}
const testKnopf = page.getByRole('button', { name: /ton testen/i }).first();
if (erreicht && (await testKnopf.count()) === 0) {
	erreicht = false;
	console.log('HINW Audio-Schritt erreicht, aber kein Testknopf nach der Auswahl');
}
pruefe('der Audio-Schritt ist durch Klicken erreichbar', erreicht);

if (erreicht) {
	const masse = await testKnopf.boundingBox();
	pruefe('der Testknopf ist mindestens 44 px hoch', (masse?.height ?? 0) >= 44, `${Math.round(masse?.height ?? 0)} px`);

	// --- Fall 1: die Box spielt gerade -----------------------------------
	await testKnopf.click();
	await warte(1200);
	const meldung = page.locator('[role="status"]');
	const text1 = (await meldung.first().textContent())?.trim() ?? '';
	pruefe('der Satz der Box steht da, nicht die Pauschalmeldung', text1.includes('spielt gerade'), text1 || '(leer)');
	pruefe('er steht in einer Live-Region', (await meldung.count()) > 0 && (await meldung.first().getAttribute('aria-live')) === 'polite');

	await warte(6500);
	const text2 = (await meldung.first().textContent())?.trim() ?? '';
	pruefe('er steht nach 7 s immer noch da', text2.includes('spielt gerade'), text2 || '(leer)');

	// --- Fall 2: es hat geklappt ------------------------------------------
	antwort = { status: 200, body: { success: true } };
	await testKnopf.click();
	await warte(1200);
	const text3 = (await meldung.first().textContent())?.trim() ?? '';
	pruefe('der Fehler ist beim naechsten Versuch weg', !text3.includes('spielt gerade'), text3 || '(leer)');
	pruefe('die Erfolgsmeldung steht da', text3.length > 0, text3);

	await warte(4500);
	const text4 = (await meldung.first().textContent())?.trim() ?? '';
	pruefe('die Erfolgsmeldung verschwindet von selbst', text4.length === 0, text4 || '(leer)');

	// --- Fall 3: zwei Versuche kurz hintereinander ------------------------
	await testKnopf.click();
	await warte(1000);
	await testKnopf.click();   // zweiter Versuch, waehrend der erste Timer laeuft
	await warte(3400);         // der alte Timer waere jetzt faellig gewesen
	const text5 = (await meldung.first().textContent())?.trim() ?? '';
	pruefe('der Timer des ersten Versuchs loescht die zweite Meldung nicht', text5.length > 0, text5 || '(leer)');
}

await browser.close();
console.log(fehler === 0 ? '\nAlles gruen.' : `\n${fehler} Pruefung(en) fehlgeschlagen.`);
process.exit(fehler === 0 ? 0 : 1);
