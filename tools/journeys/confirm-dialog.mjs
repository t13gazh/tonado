/**
 * Deleting something asks first, in the app's own voice.
 *
 * Five places used the browser's `confirm()`: the four library tabs and
 * restoring a backup. That box shows the page address, uses the browser's
 * buttons in the browser's language, and says "OK" whatever the question was.
 * Worse, Playwright auto-dismisses it, so no click path could ever see it —
 * which is why this journey exists at all.
 *
 * Checked here, on a real station in a real browser: the question names the
 * station, the confirming button names the action, both buttons clear 44 px,
 * Escape and "Abbrechen" leave the station alone, and only the red button
 * actually deletes it.
 *
 *   node tools/journeys/confirm-dialog.mjs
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

async function api(pfad, koerper, token, methode = 'POST') {
	const kopf = { 'Content-Type': 'application/json' };
	if (token) kopf.Authorization = `Bearer ${token}`;
	const res = await fetch(API + pfad, {
		method: methode,
		headers: kopf,
		body: methode === 'GET' ? undefined : JSON.stringify(koerper ?? {}),
	});
	return { status: res.status, json: await res.json().catch(() => null) };
}

// Vorbedingungen selbst herstellen: Ein Sender laesst sich nur angemeldet
// anlegen, und ohne Sender gibt es nichts zu loeschen.
await api('/api/auth/pin', { tier: 'parent', pin: '4711' });
await api('/api/setup/complete', {});
const anmeldung = await api('/api/auth/login', { pin: '4711' });
const token = anmeldung.json?.token;
const NAME = 'Pruefsender Nacht';

async function senderListe() {
	const res = await fetch(API + '/api/streams/radio');
	const liste = await res.json().catch(() => []);
	return Array.isArray(liste) ? liste : [];
}

// Ein Rest aus einem abgebrochenen Lauf zuerst weg: ein zweiter Sender mit
// demselben Namen lässt das Anlegen scheitern, und der Weg sähe kaputt aus.
for (const alt of (await senderListe()).filter((s) => s.name === NAME)) {
	await api(`/api/streams/radio/${alt.id}`, null, token, 'DELETE');
}

const angelegt = await api(
	'/api/streams/radio',
	{ name: NAME, url: 'http://example.com/stream.mp3' },
	token,
);
pruefe('Pruefsender angelegt', angelegt.status === 201, `HTTP ${angelegt.status}`);

async function senderDa() {
	return (await senderListe()).some((s) => s.name === NAME);
}

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Haette die Seite noch ein window.confirm, wuerde Playwright es automatisch
// wegklicken und der Weg saehe gruen aus, waehrend geloescht wird. Also
// mitzaehlen statt ignorieren.
let browserBox = 0;
page.on('dialog', async (d) => {
	browserBox++;
	await d.dismiss();
});

// Erst anmelden, sonst faengt `requireAuth` den Klick auf „Löschen" ab und
// oeffnet das Anmeldeblatt — dann erscheint nie eine Frage, und der Weg sieht
// aus, als fehle der Dialog. Genau so ist es beim ersten Lauf passiert.
await page.goto(APP + '/settings', { waitUntil: 'load' });
await warte(1800);
const pinFeld = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pinFeld.count()) {
	await pinFeld.pressSequentially('4711');
	await page.getByRole('button', { name: /Anmelden/ }).first().click().catch(() => {});
	await warte(2500);
}

await page.goto(APP + '/library', { waitUntil: 'load' });

// Auf das Element warten, nicht auf die Uhr: mit festen 2,6 s war der Weg auf
// dieser Maschine mal schneller als die Seite und meldete einen fehlenden
// Reiter, obwohl nur noch nichts da war.
const radioReiter = page.getByRole('radio', { name: /Radio/ }).first();
await radioReiter.waitFor({ state: 'visible', timeout: 20000 });
await radioReiter.click();
await warte(1200);
const zeile = page.getByText(NAME, { exact: false }).first();
await zeile.waitFor({ state: 'visible', timeout: 15000 }).catch(() => {});
pruefe('Sender steht in der Liste', (await zeile.count()) > 0);
await zeile.click();
await warte(800);

const loeschen = page.getByRole('button', { name: /Sender löschen|löschen/i }).first();
pruefe('Loeschen ist erreichbar', (await loeschen.count()) > 0);

// --- Erster Versuch: mit Escape abbrechen ---
await loeschen.click();
const dialog = page.locator('[role="alertdialog"]').first();
await dialog.waitFor({ state: 'visible', timeout: 10000 }).catch(() => {});
pruefe('ein eigener Dialog erscheint', (await dialog.count()) > 0);
pruefe('kein browsereigenes Fenster mehr', browserBox === 0, `${browserBox} gesehen`);

const frage = (await dialog.innerText().catch(() => '')) || '';
pruefe('die Frage nennt den Sender', frage.includes(NAME), frage.split('\n')[0]);
pruefe('die Frage sagt nicht nur „Wirklich löschen?“', !/^Wirklich löschen\?$/.test(frage.trim()));

const knoepfe = dialog.getByRole('button');
const anzahl = await knoepfe.count();
pruefe('genau zwei Antworten', anzahl === 2, `${anzahl} Knöpfe`);
const beschriftungen = [];
const hoehen = [];
for (let i = 0; i < anzahl; i++) {
	beschriftungen.push((await knoepfe.nth(i).innerText()).trim());
	// Kein boundingBox ohne Pruefung: scheiterte ein Schritt davor, soll hier
	// eine lesbare Zeile stehen und kein Absturz.
	const box = await knoepfe.nth(i).boundingBox();
	hoehen.push(box ? Math.round(box.height) : 0);
}
pruefe('der bestaetigende Knopf nennt die Aktion', beschriftungen.includes('Löschen'), beschriftungen.join(' / '));
pruefe('kein „OK“', !beschriftungen.includes('OK'), beschriftungen.join(' / '));
pruefe('beide Knoepfe sind mindestens 44 px hoch', hoehen.every((h) => h >= 44), hoehen.join(' / ') + ' px');

// Bei etwas Unumkehrbarem liegt der Fokus auf der sicheren Antwort.
const fokus = await page.evaluate(() => document.activeElement?.textContent?.trim() ?? '');
pruefe('der Fokus liegt auf „Abbrechen“', fokus === 'Abbrechen', `auf „${fokus}“`);

// Ein Tipp knapp INNERHALB der Kartenkante darf die Frage nicht schliessen.
// Mit der Polsterung am <dialog> selbst tat er genau das (gemessen): Wer am
// Rand danebentippt, haette die Frage weggewischt.
const karte = await dialog.boundingBox();
if (karte) {
	await page.mouse.click(karte.x + 5, karte.y + 5);
	await warte(600);
	pruefe(
		'ein Tipp auf den Innenrand schliesst nicht',
		(await page.locator('[role="alertdialog"]').count()) > 0,
		'5 px innerhalb der Kartenkante',
	);
}

await page.keyboard.press('Escape');
await warte(700);
pruefe('Escape schliesst den Dialog', (await page.locator('[role="alertdialog"]').count()) === 0);
pruefe('Escape loescht nichts', await senderDa());

// Der Browser gibt den Fokus an das zurueck, was den Dialog geoeffnet hat —
// genau das tat `confirm()` auch, und die handgebauten Blaetter taten es nicht.
const fokusDanach = await page.evaluate(() => document.activeElement?.textContent?.trim() ?? '');
pruefe('der Fokus kehrt zum Loesch-Knopf zurueck', /löschen/i.test(fokusDanach), `auf „${fokusDanach}“`);

// --- Zweiter Versuch: abbrechen per Knopf ---
await loeschen.click();
await warte(600);
await page.locator('[role="alertdialog"]').getByRole('button', { name: 'Abbrechen' }).click();
await warte(900);
pruefe('„Abbrechen“ loescht nichts', await senderDa());

// --- Dritter Versuch: wirklich loeschen ---
await loeschen.click();
await warte(600);
await page.locator('[role="alertdialog"]').getByRole('button', { name: 'Löschen' }).click();
await warte(1600);
pruefe('„Löschen“ loescht wirklich', !(await senderDa()));
pruefe('der Dialog ist weg', (await page.locator('[role="alertdialog"]').count()) === 0);
pruefe('insgesamt kein browsereigenes Fenster', browserBox === 0, `${browserBox} gesehen`);

const ziel = process.argv[2];
if (ziel) await page.screenshot({ path: `${ziel}/confirm-dialog.png` });

// Aufraeumen, falls ein Zwischenschritt scheiterte.
for (const rest of (await senderListe()).filter((s) => s.name === NAME)) {
	await api(`/api/streams/radio/${rest.id}`, null, token, 'DELETE');
}

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefung(en) fehlgeschlagen`);
process.exit(fehler === 0 ? 0 : 1);
