/**
 * Das eine modale Blatt: unten auf dem Handy, mittig ab Tablet.
 *
 * Vorher waren es vier handgebaute Overlays in drei Dateien, kein einziges
 * `showModal()`. Jedes baute Escape, Tipp daneben und Fokus selbst nach, und
 * jedes liess etwas anderes aus. Hier wird nachgemessen, was die Plattform
 * jetzt uebernimmt -- an der Anmeldung im Radio-Reiter und an der Hilfe im
 * Einrichtungs-Assistenten. Die Hilfe kommt zuerst: /setup schickt eine
 * fertig eingerichtete Box sofort auf die Startseite, der Knopf waere also
 * nach dem Abschliessen nicht mehr erreichbar.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5204 \
 *     node tools/journeys/sheet.mjs
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5204';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

// Eine PIN muss gesetzt sein, sonst faengt requireAuth den Klick gar nicht ab
// und das Blatt erscheint nie -- der Weg waere gruen, ohne etwas zu sehen.
const api = (pfad, koerper) =>
	fetch(API + pfad, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(koerper ?? {}),
	});
await api('/api/auth/pin', { tier: 'parent', pin: '4711' });

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Dasselbe Blatt traegt auch die Hilfe im Einrichtungs-Assistenten.
await page.goto(APP + '/setup', { waitUntil: 'load' });
await warte(2500);
const hilfe = page.getByRole('button', { name: /Hilfe/i }).first();
if ((await hilfe.count()) > 0) {
	await hilfe.click();
	await warte(700);
	const hd = page.locator('dialog[open]');
	pruefe('die Hilfe benutzt dasselbe Blatt', (await hd.count()) === 1);
	if ((await hd.count()) === 1) {
		pruefe(
			'und hat eine vorgelesene Ueberschrift',
			await hd.first().evaluate((el) => {
				const id = el.getAttribute('aria-labelledby');
				return !!id && !!document.getElementById(id)?.textContent?.trim();
			}),
		);
		await page.keyboard.press('Escape');
		await warte(400);
		pruefe('Escape schliesst auch die Hilfe', (await page.locator('dialog[open]').count()) === 0);
	}
} else {
	console.log('HINW die Hilfe war auf diesem Schritt nicht sichtbar, nicht geprueft');
}


// Ab hier gilt die Box als eingerichtet, sonst zeigt die Bibliothek nichts.
await api('/api/setup/complete', {});

await page.goto(APP + '/library', { waitUntil: 'load' });
await page.getByRole('radio', { name: /Radio/ }).first().waitFor({ state: 'visible', timeout: 20000 });
await page.getByRole('radio', { name: /Radio/ }).first().click();
await warte(1200);

const oeffner = page.getByRole('button', { name: /Sender/ }).first();
await oeffner.waitFor({ state: 'visible', timeout: 10000 });
// Den Oeffner merken, um spaeter zu pruefen, ob der Fokus zu ihm zurueckkehrt.
await oeffner.evaluate((el) => el.setAttribute('data-oeffner', 'ja'));
await oeffner.click();
await warte(800);

const dialog = page.locator('dialog[open]');
pruefe('die Anmeldung erscheint als echter Dialog', (await dialog.count()) === 1);
pruefe(
	'der Browser fuehrt ihn modal, nicht nur optisch',
	await dialog.first().evaluate((el) => el.matches(':modal')),
);

// Der Kern: Hinter dem Blatt ist die Seite wirklich tot. Vorher blieb alles
// dahinter anklickbar und mit Tab erreichbar.
const reiterHinten = page.getByRole('radio', { name: /Podcasts/ }).first();
pruefe(
	'die Seite dahinter nimmt keine Klicks mehr an',
	await reiterHinten.evaluate((el) => {
		// Kein synthetischer Klick: der kommt immer an und schaltet den Reiter
		// wirklich um -- damit verschwindet RadioTab samt Blatt, und die
		// naechsten Pruefungen messen eine leere Seite (genau so passiert).
		// Die echte Frage ist, was ein Finger an dieser Stelle trifft.
		const r = el.getBoundingClientRect();
		const oben = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
		return !el.contains(oben) && oben?.closest('dialog[open]') !== null;
	}),
);

// Durchgetabbt statt aus einer Elementliste geschlossen: Der Fokus darf nur im
// Dialog landen -- oder auf <body>, denn so laeuft in Chromium der Umlauf eines
// modalen Dialogs (gemessen: Eingabe, Knopf, body, wieder Eingabe). Nie auf
// einem bedienbaren Element dahinter.
const wo = [];
for (let i = 0; i < 12; i++) {
	await page.keyboard.press('Tab');
	wo.push(
		await page.evaluate(() => {
			const a = document.activeElement;
			if (!a || a === document.body) return 'body';
			return a.closest('dialog[open]') ? 'drin' : 'DAHINTER:' + a.tagName;
		}),
	);
}
pruefe(
	'der Fokus kommt mit Tab nicht hinter das Blatt',
	wo.every((x) => x === 'drin' || x === 'body'),
	`${wo.filter((x) => x === 'drin').length}x im Blatt, ${wo.filter((x) => x === 'body').length}x Umlauf ueber body`,
);

// Der alte Fehler: ein Tipp auf die dunkle Flaeche setzte den Fokus auf <body>,
// danach war Escape tot. Hier erst daneben tippen -- und zwar so, dass es die
// Flaeche trifft, nicht die Karte --, dann Escape.
const karte = await dialog.first().evaluate((el) => {
	const k = el.firstElementChild.getBoundingClientRect();
	return { top: k.top, left: k.left, breite: k.width };
});
// Fuenf Pixel innerhalb der sichtbaren Kante: das darf NICHT schliessen.
await page.mouse.click(karte.left + karte.breite / 2, karte.top + 5);
await warte(400);
pruefe('ein Tipp knapp innerhalb der Kante schliesst nicht', (await page.locator('dialog[open]').count()) === 1);

await page.mouse.click(195, Math.max(10, karte.top / 2));
await warte(400);
const nachTippDaneben = await page.locator('dialog[open]').count();
if (nachTippDaneben === 1) {
	await page.keyboard.press('Escape');
	await warte(500);
	pruefe('Escape wirkt auch nach einem Tipp auf die dunkle Flaeche', (await page.locator('dialog[open]').count()) === 0);
} else {
	pruefe('ein Tipp auf die dunkle Flaeche schliesst das Blatt', nachTippDaneben === 0);
}

pruefe(
	'der Fokus kehrt zum oeffnenden Knopf zurueck',
	await page.evaluate(() => document.activeElement?.getAttribute('data-oeffner') === 'ja'),
	await page.evaluate(() => document.activeElement?.tagName + ':' + (document.activeElement?.textContent ?? '').trim().slice(0, 20)),
);

const ziel = process.argv[2];
if (ziel) await page.screenshot({ path: `${ziel}/sheet.png` });

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefung(en) fehlgeschlagen`);
process.exit(fehler === 0 ? 0 : 1);
