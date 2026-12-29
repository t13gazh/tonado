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
const PIN = process.env.TONADO_PIN ?? '';
if (!PIN) {
	// Ohne Anmeldung ist die Systemseite zu. Das stillschweigend zu
	// ueberspringen hiesse, einen gruenen Lauf zu melden, der nichts geprueft
	// hat -- und ein Fehlschlag hier liest sich wie ein Produktfehler.
	console.log('FEHL TONADO_PIN fehlt -- die Systemseite ist nur angemeldet erreichbar');
	process.exit(1);
}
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
	await feld.pressSequentially(PIN);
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
	const erfolg = page.locator('[role="alertdialog"]');
	pruefe('die Erfolgsmeldung bleibt stehen', (await erfolg.count()) > 0 && /eingespielt/.test(await erfolg.first().innerText()));
	await erfolg.getByRole('button').first().click().catch(() => {});
	await warte(800);
	pruefe('und laesst sich schliessen', (await erfolg.count()) === 0);

	// --- Zweiter Fall: die Box lehnt die Datei ab --------------------------
	// Ein Fehlschlag darf nicht aussehen wie ein Erfolg: frueher verschwand
	// das Vollbild in beiden Faellen, und das einzige Wort dazu stand in einem
	// Band am Seitenanfang, an dem man vorbeigescrollt ist.
	await page.unroute('**/api/system/restore*');
	await page.route('**/api/system/restore*', async (route) => {
		await warte(800);
		await route.fulfill({
			status: 400,
			contentType: 'application/json',
			body: JSON.stringify({ detail: 'Diese Datei stammt nicht von Tonado.' }),
		});
	});
	const knopf2 = page.getByRole('button', { name: /wiederherstellen|einspielen/i }).first();
	const [auswahl2] = await Promise.all([page.waitForEvent('filechooser'), knopf2.click()]);
	await auswahl2.setFiles(datei);
	await warte(1200);
	const ja2 = page.getByRole('button', { name: /^Wiederherstellen$|^Einspielen$|^Ja/ }).first();
	if (await ja2.count()) await ja2.click();
	await warte(3000);
	const fehlerBild = page.locator('[role="alertdialog"]');
	pruefe('der Fehlschlag bleibt stehen', (await fehlerBild.count()) > 0);
	if ((await fehlerBild.count()) > 0) {
		const text = (await fehlerBild.first().innerText()).trim();
		pruefe('er nennt den Grund der Box', /stammt nicht von Tonado/.test(text), text.replace(/\s+/g, ' ').slice(0, 70));
		const weg = fehlerBild.getByRole('button').first();
		pruefe('es gibt einen Weg heraus', (await weg.count()) > 0);
		if (await weg.count()) {
			await weg.click();
			await warte(800);
			pruefe('und der fuehrt zurueck auf die Seite', (await page.locator('[role="alertdialog"]').count()) === 0);
		}
	}
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
