/**
 * Eine Sicherung einzuspielen zeigt denselben Wartezustand wie ein Neustart.
 *
 * Befund der UI-Pruefung vom 2026-12-19: Der Knopf blieb waehrend des
 * Einspielens bedienbar, ein zweiter Klick spielte zweimal ein, und auf dem
 * Bildschirm stand nichts darueber, dass gerade etwas laeuft -- obwohl dabei
 * jede Figur und jede Einstellung ueberschrieben wird.
 *
 * Die Box antwortet hier absichtlich langsam (abgefangene Antwort mit
 * Verzoegerung), sonst waere der Wartezustand zu kurz, um ihn zu sehen.
 *
 *   TONADO_PIN=4711 TONADO_API=http://127.0.0.1:8080 \
 *     TONADO_APP=http://localhost:5199 node tools/journeys/restore-busy.mjs
 *
 * Braucht eine eingerichtete Box mit Eltern-PIN.
 */
import { starteBrowser } from '../browser.mjs';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const PIN = process.env.TONADO_PIN ?? '4711';
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const dir = mkdtempSync(join(tmpdir(), 'tonado-restore-'));
const datei = join(dir, 'sicherung.json');
writeFileSync(datei, JSON.stringify({ version: 1, cards: [], config: {} }));

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Anmelden
await page.goto(APP + '/settings', { waitUntil: 'load' });
await warte(1800);
const feld = page.locator('#login-pin, input[type="password"], input[inputmode="numeric"]').first();
if (await feld.count()) {
	await feld.fill(PIN);
	await page.getByRole('button', { name: /^Anmelden/ }).first().click().catch(() => {});
	await warte(2500);
}

// Die Box laesst sich Zeit mit der Antwort.
await page.route('**/api/system/restore*', async (route) => {
	await warte(4000);
	await route.fulfill({
		status: 200,
		contentType: 'application/json',
		body: JSON.stringify({ imported: { cards: 0, config: 0 } }),
	});
});

await page.goto(APP + '/settings/system', { waitUntil: 'load' });
await warte(2500);

const knopf = page.getByRole('button', { name: /wiederherstellen|einspielen/i }).first();
if (!(await knopf.count())) {
	pruefe('der Knopf "Sicherung einspielen" ist sichtbar', false);
} else {
	pruefe('der Knopf "Sicherung einspielen" ist sichtbar', true);
	// Ueber den Knopf, nicht ueber das versteckte Feld: so laeuft der Weg, den
	// Eltern gehen -- Knopf, Dateiauswahl, Rueckfrage.
	const [auswahl] = await Promise.all([page.waitForEvent('filechooser'), knopf.click()]);
	await auswahl.setFiles(datei);
	await warte(1200);

	// Rueckfrage bestaetigen
	const ja = page.getByRole('button', { name: /^Wiederherstellen$|^Einspielen$|^Ja/ }).first();
	if (await ja.count()) {
		await ja.click();
	}
	await warte(1200);

	const overlay = page.locator('[role="alertdialog"]');
	pruefe('der Wartezustand erscheint', (await overlay.count()) > 0);
	if ((await overlay.count()) > 0) {
		const text = (await overlay.first().innerText()).trim();
		pruefe('er sagt, was gerade passiert', /Sicherung/i.test(text), text.split('\n')[0]);
		// Die Seite dahinter darf nicht mehr bedienbar sein.
		const gesperrt = await page.evaluate(() => document.querySelectorAll('[inert]').length);
		pruefe('die Seite dahinter ist gesperrt', gesperrt > 0, gesperrt + ' Bereiche');
		const nochmal = page.getByRole('button', { name: /wiederherstellen|einspielen/i }).first();
		const bedienbar = (await nochmal.count()) > 0 && (await nochmal.isEnabled()) && !(await nochmal.evaluate((el) => !!el.closest('[inert]')));
		pruefe('ein zweiter Klick ist nicht moeglich', !bedienbar);
	}

	await warte(5000);
	pruefe('der Wartezustand verschwindet wieder', (await page.locator('[role="alertdialog"]').count()) === 0);
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
