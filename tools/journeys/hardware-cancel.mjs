/**
 * Der kurze Hardware-Assistent laesst sich auf jedem Schritt abbrechen.
 *
 * Befund aus dem Geraetetest vom 2026-12-28: Wer "Hardware neu einrichten"
 * oeffnet und doch nichts aendern will, kam nicht mehr heraus. Die erste
 * Fassung des Auswegs sass als blasser Text frei oben links ueber der
 * Titelzeile -- nicht zu erkennen und ausser Reichweite des Daumens. Jetzt ist
 * es die letzte Zeile der gemeinsamen Fusszeile.
 *
 * Geprueft wird, was ein Elternteil sieht und tut: Er meldet sich an, oeffnet
 * den Assistenten ueber die Einstellungen, geht Schritt fuer Schritt weiter und
 * bricht ab. Dabei wird die Darstellung vermessen (Hoehe, Kontrast, Lage) und
 * fotografiert; die Bilder muss jemand ansehen -- Zahlen allein haben den
 * unsichtbaren Knopf nicht gefunden.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5199 \
 *   TONADO_SHOTS=<Ordner fuer die Bilder> node tools/journeys/hardware-cancel.mjs
 *
 * Braucht eine eingerichtete Box mit Eltern-PIN 4711 und Experten-PIN 9999
 * (eigene Wegwerf-DB).
 */
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const SHOTS = process.env.TONADO_SHOTS ?? join(process.cwd(), 'hardware-cancel-shots');
mkdirSync(SHOTS, { recursive: true });
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const vorher = await (await fetch(API + '/api/setup/status')).json();
pruefe('die Box ist eingerichtet', vorher.is_complete === true, `Schritt "${vorher.current_step}"`);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();
const bild = async (name) => {
	const pfad = join(SHOTS, name + '.png');
	await page.screenshot({ path: pfad });
	console.log('     Bild: ' + pfad);
	return pfad;
};

// Anmelden wie ein Mensch: Einstellungen -> vier Kaestchen -> Anmelden (Experten-PIN).
await page.goto(APP + '/settings', { waitUntil: 'load' });
const felder = page.locator('input[type="password"]');
await felder.first().waitFor();
for (let i = 0; i < 4; i++) await felder.nth(i).fill('9999'[i]);
await page.getByRole('button', { name: /^anmelden$/i }).click();
await warte(2000);

await page.goto(APP + '/settings/system', { waitUntil: 'load' });
await page.getByRole('button', { name: /hardware neu einrichten/i }).first().click({ timeout: 15000 });
await warte(1500);
// Eine Rueckfrage kann dazwischen liegen.
const ja = page.getByRole('button', { name: /^(ja|neu einrichten|einrichten|weiter|ok)/i });
if ((await page.getByRole('dialog').count()) > 0 && (await ja.count()) > 0) await ja.last().click();
await page.waitForURL('**/setup**', { timeout: 15000 });
await warte(2500);

const mitten = await (await fetch(API + '/api/setup/status')).json();
pruefe('der Assistent laeuft im Hardware-Modus', mitten.mode === 'hardware', `mode=${mitten.mode}`);

/** Vermisst die Abbrechen-Zeile in der Fusszeile. */
async function vermiss() {
	return page.evaluate(() => {
		const k = [...document.querySelectorAll('button')].find((b) => /einrichtung abbrechen/i.test(b.textContent ?? ''));
		if (!k) return null;
		const r = k.getBoundingClientRect();
		const cs = getComputedStyle(k);
		const rgb = (s) => (s.match(/[\d.]+/g) ?? []).slice(0, 3).map(Number);
		const lum = ([r, g, b]) => {
			const f = (c) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
			return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
		};
		let el = k, bg = [0, 0, 0];
		while (el) {
			const c = getComputedStyle(el).backgroundColor;
			const v = (c.match(/[\d.]+/g) ?? []).map(Number);
			if (v.length >= 3 && (v.length === 3 || v[3] > 0.95)) { bg = v.slice(0, 3); break; }
			el = el.parentElement;
		}
		const a = lum(rgb(cs.color)), b = lum(bg);
		const alleKnoepfe = [...document.querySelectorAll('button')]
			.filter((x) => x.getBoundingClientRect().top > r.top - 200 && (x.textContent ?? '').trim())
			.map((x) => ({ t: x.textContent.trim(), oben: Math.round(x.getBoundingClientRect().top) }));
		return {
			hoehe: Math.round(r.height), breite: Math.round(r.width), oben: Math.round(r.top), unten: Math.round(r.bottom),
			fenster: window.innerHeight,
			kontrast: ((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)).toFixed(2),
			farbe: cs.color, knoepfe: alleKnoepfe,
		};
	});
}

const schritte = [];
for (let i = 0; i < 6; i++) {
	const m = await vermiss();
	const titel = (await page.locator('h2').first().textContent().catch(() => '')) ?? '';
	schritte.push(titel.trim());
	await bild(`schritt-${i + 1}`);
	if (m) {
		pruefe(`Schritt ${i + 1} "${titel.trim()}": Abbrechen sichtbar, mind. 44 px hoch`, m.hoehe >= 44, `${m.breite}x${m.hoehe}`);
		pruefe(`Schritt ${i + 1}: unterste Zeile, im Daumenbereich`, m.unten > m.fenster - 40 && m.unten <= m.fenster, `unten ${m.unten} von ${m.fenster}`);
		pruefe(`Schritt ${i + 1}: Kontrast mind. 4.5:1`, Number(m.kontrast) >= 4.5, `${m.kontrast}:1 (${m.farbe})`);
		const unterAnderen = m.knoepfe.filter((k) => !/abbrechen/i.test(k.t)).every((k) => k.oben < m.oben);
		pruefe(`Schritt ${i + 1}: liegt unter allen anderen Knoepfen`, unterAnderen);
	} else {
		console.log(`     Schritt ${i + 1} "${titel.trim()}": keine Abbrechen-Zeile (Teilzustand?)`);
	}
	// Weiter, soweit der Hauptknopf frei ist; sonst Schluss der Erkundung.
	const weiter = page.getByRole('button', { name: /^(weiter|überspringen|später|fertig|ohne)/i }).last();
	if ((await weiter.count()) === 0 || !(await weiter.isEnabled())) break;
	await weiter.click();
	await warte(1500);
}
console.log('     Schritte gesehen: ' + schritte.join(' | '));

// Abbrechen auf dem letzten gesehenen Schritt -- zuerst mit einem Fehler der Box: die Meldung muss
// auf dem Schirm stehen (auf dem Abschluss-Schritt fehlte sie), die Zeile danach wieder nutzbar sein.
const zeile = page.getByRole('button', { name: /einrichtung abbrechen/i });
if ((await zeile.count()) > 0) {
	await page.route('**/api/setup/cancel-hardware', (route) => route.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"x"}' }));
	await zeile.click();
	await warte(1200);
	pruefe('Abbruch scheitert: eine Meldung steht auf dem Schirm', (await page.getByRole('alert').count()) > 0);
	await bild('abbruch-fehler');
	await page.unroute('**/api/setup/cancel-hardware');
	pruefe('Abbruch scheitert: die Zeile ist wieder bedienbar', await zeile.isEnabled());
	await zeile.click();
	await page.waitForURL('**/settings**', { timeout: 15000 }).catch(() => {});
	await warte(1500);
	const nach = await (await fetch(API + '/api/setup/status')).json();
	pruefe('nach dem Abbrechen: Einstellungen offen', new URL(page.url()).pathname.startsWith('/settings'), page.url());
	pruefe('nach dem Abbrechen: Box gilt als eingerichtet, Modus normal', nach.is_complete === true && nach.mode === 'full', `${nach.current_step}/${nach.mode}`);
	await bild('nach-abbrechen');
} else {
	pruefe('Abbrechen-Zeile gefunden', false);
}

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefungen gescheitert`);
process.exit(fehler === 0 ? 0 : 1);
