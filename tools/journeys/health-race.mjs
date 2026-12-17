/**
 * A slow, failing health request must not undo a fast, successful one.
 *
 * The case: the box is booting, the parent taps "retry". The request that was
 * already in flight is the slow failing one; it returns after the fresh
 * successful one. Without a guard it writes "offline" over the good answer and
 * the app claims the box is away for another thirty seconds.
 *
 *   node tools/journeys/health-race.mjs
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Der Weg, auf dem das wirklich passiert:
//  1. Die Box ist weg, die App zeigt den Offline-Schirm.
//  2. Die naechste Abfrage haengt (die Box bootet und antwortet gar nicht).
//  3. Waehrenddessen tippt das Elternteil auf "Erneut versuchen" -- und DIESE
//     Abfrage ist erfolgreich, weil die Box inzwischen da ist.
//  4. Danach scheitert die haengende alte Abfrage.
// Ohne Wache schreibt Schritt 4 "offline" ueber das gute Ergebnis aus Schritt 3.
let zustand = 'weg'; // weg -> haengt -> da
let haengendeAnfrage = null;

await page.route('**/api/system/health', async (route) => {
	if (zustand === 'weg') return route.abort('connectionrefused');
	if (zustand === 'haengt') {
		// Festhalten und erst spaeter scheitern lassen.
		zustand = 'da';
		haengendeAnfrage = (async () => {
			await wait(9000);
			await route.abort('connectionrefused').catch(() => {});
		})();
		return;
	}
	route.continue();
});

await page.goto(APP + '/cards', { waitUntil: 'load' });
await wait(2500);

const offlineDa = (await page.evaluate(() => document.body.innerText)).includes('antwortet gerade nicht');
pruefe('Offline-Schirm erscheint', offlineDa);

// Die naechste Abfrage haengen lassen und dann "Erneut versuchen" druecken.
zustand = 'haengt';
await wait(3500);
const retry = page.getByRole('button', { name: /Erneut versuchen/ }).first();
pruefe('Wiederholen-Knopf da', (await retry.count()) > 0);
await retry.click().catch(() => {});
await wait(2500);

const nachKlick = await page.evaluate(() => document.body.innerText);
pruefe('nach dem Wiederholen ist der Offline-Schirm weg', !nachKlick.includes('antwortet gerade nicht'));

// Jetzt scheitert die alte, haengende Anfrage.
await wait(8000);
const nachEinschlag = await page.evaluate(() => document.body.innerText);
pruefe(
	'die alte Antwort kippt die Anzeige NICHT zurueck',
	!nachEinschlag.includes('antwortet gerade nicht'),
	nachEinschlag.includes('antwortet gerade nicht') ? 'Offline-Schirm ist zurueck' : '',
);

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
