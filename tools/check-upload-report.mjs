/**
 * Ein misslungener Upload sagt, welche Dateien angekommen sind.
 *
 * Befund der UI-Pruefung vom 2026-12-19: Scheiterte eine Datei, brach die
 * ganze Schleife ab und auf dem Bildschirm stand nur "Hochladen
 * fehlgeschlagen" -- bei zehn ausgewaehlten Dateien half das niemandem. Dazu
 * war der Balken ein eingefaerbtes <div> ohne Rolle und ohne Zahl.
 *
 * Der Fehlschlag wird echt erzeugt: die zweite Datei bekommt vom Server eine
 * 500, die erste geht normal durch.
 *
 * Aufruf (Vite auf 5199, Backend auf 8080, Eltern-PIN in TONADO_PIN):
 *   TONADO_PIN=... TONADO_PLAYWRIGHT=... TONADO_CHROMIUM=... TONADO_HEADLESS=1 \
 *     node tools/check-upload-report.mjs
 */
import { starteBrowser } from './browser.mjs';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
function pruefe(name, ok, detail) {
	console.log((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
	if (!ok) fehler++;
}

// Zwei Wegwerf-Dateien. Inhalt egal: die Box lehnt sie ohnehin ab oder legt
// sie in einen Wegwerf-Ordner, und die zweite wird unterwegs abgefangen.
const dir = mkdtempSync(join(tmpdir(), 'tonado-upload-'));
const dateiA = join(dir, 'erste.mp3');
const dateiB = join(dir, 'zweite.mp3');
writeFileSync(dateiA, Buffer.alloc(2048, 1));
writeFileSync(dateiB, Buffer.alloc(2048, 2));

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

const PIN = process.env.TONADO_PIN ?? '';
if (PIN) {
	await page.goto(APP + '/settings', { waitUntil: 'load' });
	await wait(1800);
	const anmelden = page.getByRole('button', { name: /^Anmelden/ }).first();
	if (await anmelden.count()) {
		await anmelden.click().catch(() => {});
		await wait(800);
		const feld = page.locator('input[type="password"], input[inputmode="numeric"]').first();
		if (await feld.count()) {
			await feld.pressSequentially(PIN);
			await wait(200);
			await page.getByRole('button', { name: /^Anmelden/ }).last().click().catch(() => {});
			await wait(2000);
		}
	}
}

// Die zweite Datei scheitert, die erste nicht. Der Zaehler haelt sie
// auseinander; am Mehrteil-Koerper laesst sich der Name nicht zuverlaessig
// ablesen.
let hochgeladen = 0;
// 'fehler' = zweite Datei bekommt 500, 'limit' = zweite Datei bekommt 429
// (die Box nimmt fuenf Uploads je Minute, bei einem Album ist das ab der
// sechsten Datei der Normalfall).
let modus = 'fehler';
await page.route('**/api/library/upload/**', async (route) => {
	hochgeladen++;
	if (hochgeladen === 2) {
		const status = modus === 'limit' ? 429 : 500;
		await route.fulfill({ status, contentType: 'application/json', body: '{"detail":"kaputt"}' });
	} else {
		// Kurz warten, damit der Balken ueberhaupt einmal zu sehen ist.
		await wait(1200);
		await route.continue();
	}
});

await page.goto(APP + '/library', { waitUntil: 'load' });
await wait(2000);

// Ordner anlegen, in den hochgeladen wird.
const neuerOrdner = page.getByRole('button', { name: /Neuer Ordner/ }).first();
if (await neuerOrdner.count()) {
	await neuerOrdner.click();
	await wait(600);
	const feld = page.locator('input[type="text"]').last();
	await feld.pressSequentially('Probe-' + Date.now().toString().slice(-5));
	await page.getByRole('button', { name: /^Speichern$/ }).first().click();
	await wait(1800);
}

// Ersten Ordner aufklappen und die beiden Dateien waehlen.
const chevron = page.locator('button[aria-expanded="false"]').first();
if (await chevron.count()) {
	await chevron.click();
	await wait(1000);
}
const dateifeld = page.locator('input[type="file"]').first();
if (!(await dateifeld.count())) {
	pruefe('Ordner laesst sich zum Hochladen oeffnen', false);
} else {
	await dateifeld.setInputFiles([dateiA, dateiB]);

	// Waehrend die erste Datei laeuft: der Balken muss eine Rolle und einen
	// Wert haben.
	await wait(700);
	const balken = page.locator('[role="progressbar"]').first();
	const sichtbar = (await balken.count()) > 0;
	pruefe('Balken ist ein progressbar', sichtbar);
	if (sichtbar) {
		const wert = await balken.getAttribute('aria-valuenow');
		pruefe('Balken nennt seinen Wert', wert !== null && wert !== '', 'aria-valuenow=' + wert);
		const prozent = await page.getByText(/\d+ %/).count();
		pruefe('Prozentzahl steht daneben', prozent > 0);
	}

	// Abgefragt statt abgewartet: das Band der Bibliothek loescht sich in
	// aelteren Staenden nach 5 s selbst, ein fester Schlaf wuerde es verpassen.
	// Nach dem Text gesucht, nicht nach role=alert: welcher Baustein die
	// Meldung traegt, ist Sache eines anderen Zweigs.
	const band = page.locator('div', { hasText: /zweite\.mp3/ }).last();
	let bandText = '';
	for (let i = 0; i < 40; i++) {
		if ((await band.count()) > 0) {
			bandText = (await band.first().innerText()).trim();
			break;
		}
		await wait(300);
	}
	pruefe('Meldung nennt die Datei, die nicht durchkam', bandText.length > 0);
	pruefe('Meldung nennt, wie viele angekommen sind', /1 von 2/.test(bandText), bandText.slice(0, 80));

	// --- Zweiter Durchgang: die Box nimmt nichts mehr an (429) --------------
	// Die fuenf Dateien nach dem Limit duerfen nicht als "hat nicht geklappt"
	// aufgelistet werden -- das gaebe den Dateien die Schuld.
	modus = 'limit';
	hochgeladen = 0;
	await page.reload({ waitUntil: 'load' });
	await wait(2000);
	const chevron2 = page.locator('button[aria-expanded="false"]').first();
	if (await chevron2.count()) { await chevron2.click(); await wait(1000); }
	const feld2 = page.locator('input[type="file"]').first();
	if (!(await feld2.count())) {
		pruefe('Ordner laesst sich fuer den zweiten Durchgang oeffnen', false);
	} else {
		await feld2.setInputFiles([dateiA, dateiB]);
		const limitBand = page.locator('div', { hasText: /einer Minute/ }).last();
		let limitText = '';
		for (let i = 0; i < 40; i++) {
			if ((await limitBand.count()) > 0) {
				limitText = (await limitBand.first().innerText()).trim();
				break;
			}
			await wait(300);
		}
		pruefe('Limit: die Meldung sagt, dass die Box pausiert', limitText.length > 0, limitText.slice(0, 70));
		pruefe('Limit: sie nennt trotzdem, was angekommen ist', /1 von 2/.test(limitText));
		pruefe('Limit: keine Datei wird beschuldigt', !/zweite\.mp3/.test(limitText), limitText.slice(0, 70));
	}
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
