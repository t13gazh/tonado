/**
 * Der Lautstaerkeregler im Player schlaegt an der Hoechstlautstaerke an.
 *
 * Befund aus dem Geraetetest vom 2026-12-28: Der Regler lief immer bis 100, die
 * Box klemmte erst nach dem Loslassen auf die Hoechstlautstaerke -- der Daumen
 * sprang zurueck und die Anzeige zeigte kurz einen Wert, der nie galt.
 *
 * Entscheidung (PO + Design-Beratung): Die Skala bleibt 0-100, der Bereich ueber
 * der Grenze wird gesperrt gezeichnet (Schraffur, 2-px-Strich), der Daumen haelt
 * an der Grenze. Darunter steht "Hoechstlautstaerke N".
 *
 * Geprueft wird mit Tastatur und Zeiger, und die Darstellung wird fotografiert:
 * die Bilder muss jemand ansehen.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5199 \
 *   TONADO_SHOTS=<Ordner> node tools/journeys/volume-limit.mjs
 *
 * Braucht eine eingerichtete Box (eigene Wegwerf-DB) mit Eltern-PIN 4711.
 */
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const SHOTS = process.env.TONADO_SHOTS ?? join(process.cwd(), 'volume-limit-shots');
mkdirSync(SHOTS, { recursive: true });
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const login = await fetch(API + '/api/auth/login', {
	method: 'POST',
	headers: { 'Content-Type': 'application/json' },
	body: JSON.stringify({ pin: '4711' }),
});
const { token } = await login.json();
const setzeMax = (wert) =>
	fetch(API + '/api/config/', {
		method: 'PUT',
		headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
		body: JSON.stringify({ key: 'player.max_volume', value: wert }),
	});

await setzeMax(60);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();
const bild = async (name) => {
	const pfad = join(SHOTS, name + '.png');
	await page.screenshot({ path: pfad });
	console.log('     Bild: ' + pfad);
};

await page.goto(APP + '/', { waitUntil: 'load' });
const regler = page.getByRole('slider', { name: /^lautstärke$/i });
await regler.waitFor({ timeout: 15000 });
await warte(1500);

const lies = () =>
	page.evaluate(() => {
		const r = document.querySelector('input[aria-label="Lautstärke"]');
		const rect = r.getBoundingClientRect();
		return {
			wert: Number(r.value),
			begrenzt: r.classList.contains('tonado-slider--limited'),
			grenze: r.style.getPropertyValue('--limit'),
			links: rect.left,
			breite: rect.width,
			mitte: rect.top + rect.height / 2,
			hinweis: [...document.querySelectorAll('p')].map((p) => p.textContent.trim()).find((t) => /höchstlautstärke/i.test(t)) ?? null,
		};
	});

let z = await lies();
const reglerHoeheMitGrenze = z.mitte;
pruefe('Regler kennt die Grenze (live ueber den Zustandskanal)', z.begrenzt && Math.abs(Number(z.grenze) - 0.6) < 0.001, `--limit=${z.grenze}`);
const aria = await page.evaluate(() => {
	const r = document.querySelector('input[aria-label="Lautstärke"]');
	const id = r.getAttribute('aria-describedby');
	const ziel = id ? document.getElementById(id) : null;
	const stumm = document.querySelector('button[aria-label*="tumm"]').getBoundingClientRect();
	return { id, text: ziel?.textContent.trim() ?? null, stummH: Math.round(stumm.height), stummB: Math.round(stumm.width) };
});
pruefe('der Regler ist per aria-describedby mit dem Hinweis verbunden (Screenreader)', aria.text === 'Höchstlautstärke 60', JSON.stringify(aria));
pruefe('Stumm-Knopf hat ein 44-px-Klickziel', aria.stummH >= 44 && aria.stummB >= 44, `${aria.stummB}x${aria.stummH}`);
pruefe('Hinweis "Hoechstlautstaerke 60" steht unter dem Regler', z.hinweis === 'Höchstlautstärke 60', String(z.hinweis));
await bild('1-grenze-60');

// Tastatur: Ende darf nicht ueber die Grenze.
await regler.focus();
await page.keyboard.press('End');
await warte(300);
z = await lies();
pruefe('Taste "Ende" haelt an der Grenze', z.wert === 60, `Wert ${z.wert}`);
await page.keyboard.press('ArrowRight');
await warte(200);
z = await lies();
pruefe('Pfeil nach rechts an der Grenze bleibt auf der Grenze', z.wert === 60, `Wert ${z.wert}`);
const zahl = (await page.locator('span.tabular-nums').first().textContent())?.trim();
pruefe('die Zahl neben dem Regler zeigt nie mehr als die Grenze', Number(zahl) === 60, `Anzeige ${zahl}`);

// Zeiger: bis ganz rechts ziehen.
await page.mouse.move(z.links + z.breite * 0.3, z.mitte);
await page.mouse.down();
await page.mouse.move(z.links + z.breite * 0.99, z.mitte, { steps: 12 });
await warte(200);
z = await lies();
pruefe('Ziehen bis ganz rechts: der Daumen steht an der Grenze, nicht darueber', z.wert === 60, `Wert ${z.wert}`);
await bild('2-gezogen-am-anschlag');
await page.mouse.up();
await warte(400);
z = await lies();
// Die Wegwerf-Box hat keinen Musikserver und uebernimmt keine Lautstaerke: nach dem Loslassen
// meldet sie ihren alten Wert (50). Geprueft wird deshalb, was die Oberflaeche selbst entscheidet.
pruefe('nach dem Loslassen steht der Regler nie ueber der Grenze', z.wert <= 60, `Wert ${z.wert}`);

// Grenze live senken (zweiter Browser-Tab, anderes Handy): der Regler zieht nach.
await setzeMax(40);
await warte(2500);
z = await lies();
pruefe('Grenze live auf 40: Regler und Hinweis ziehen nach', z.wert <= 40 && z.hinweis === 'Höchstlautstärke 40', `Wert ${z.wert}, Hinweis ${z.hinweis}`);
await bild('3-grenze-live-40');

// Keine Grenze: Regler wie vorher, kein Hinweis.
await setzeMax(100);
await warte(2500);
z = await lies();
pruefe('der Hinweis verschiebt die Seite nicht: der Regler sitzt mit und ohne Grenze gleich hoch', Math.abs(z.mitte - reglerHoeheMitGrenze) < 1, `mit ${reglerHoeheMitGrenze}, ohne ${z.mitte}`);
pruefe('ohne Grenze: Regler unbegrenzt, kein Hinweis', !z.begrenzt && z.hinweis === null, `begrenzt=${z.begrenzt} Hinweis=${z.hinweis}`);
await bild('4-ohne-grenze');

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefungen gescheitert`);
process.exit(fehler === 0 ? 0 : 1);
