/**
 * Clicks the migrated settings controls and checks the box really stored it.
 *
 * The inventory proves a control still exists and is the right size. It cannot
 * prove it still does anything: a switch that no longer saves looks identical
 * to one that does. After moving the toggles and choice rows onto shared
 * components, that is exactly the risk worth covering.
 *
 *   node tools/check-settings-controls.mjs
 *
 * Needs the dev servers, a throwaway database and a parent PIN of 4711.
 */
import { starteBrowser } from './browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const PIN = '4711';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

let fehler = 0;
function pruefe(name, ok, detail) {
	console.log((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
	if (!ok) fehler++;
}

/** Reads a value straight from the box, bypassing the page. */
async function ausDerBox(key, token) {
	const res = await fetch(`${API}/api/config/${encodeURIComponent(key)}`, {
		headers: token ? { Authorization: `Bearer ${token}` } : {},
	});
	if (!res.ok) return undefined;
	const body = await res.json().catch(() => null);
	return body?.value;
}

const anmeldung = await fetch(`${API}/api/auth/login`, {
	method: 'POST',
	headers: { 'Content-Type': 'application/json' },
	body: JSON.stringify({ pin: PIN }),
});
const token = (await anmeldung.json().catch(() => null))?.token;
pruefe('Anmeldung für die Gegenprobe', !!token);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Ohne Bewegungssensor zeigt die Seite den ganzen Abschnitt nicht. Im
// Mock-Modus gibt es keinen, also wird einer gemeldet.
await page.route('**/api/system/health', async (route) => {
	const res = await route.fetch();
	const body = await res.json().catch(() => null);
	if (!body) return route.fulfill({ response: res });
	body.gyro = { ...(body.gyro ?? {}), status: 'connected' };
	route.fulfill({ response: res, body: JSON.stringify(body) });
});

await page.goto(APP + '/settings', { waitUntil: 'load' });
await wait(1600);
const pinFeld = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pinFeld.count()) {
	await pinFeld.pressSequentially(PIN);
	await page.getByRole('button', { name: /Anmelden/ }).first().click().catch(() => {});
	await wait(2600);
}

// --- Schalter: schaltet er, und kommt es an? ---
const schalter = page.getByRole('switch', { name: /Bewegungssteuerung/ }).first();
pruefe('Schalter "Bewegungssteuerung" vorhanden', (await schalter.count()) > 0);
if (await schalter.count()) {
	const vorher = await ausDerBox('gyro.enabled', token);
	const angezeigtVorher = (await schalter.getAttribute('aria-checked')) === 'true';
	pruefe('Schalter zeigt den Stand der Box', angezeigtVorher === !!vorher, `Box=${vorher} Anzeige=${angezeigtVorher}`);

	await schalter.click();
	await wait(1400);
	const nachher = await ausDerBox('gyro.enabled', token);
	const angezeigtNachher = (await schalter.getAttribute('aria-checked')) === 'true';
	pruefe('Klick ändert den Wert in der Box', nachher !== vorher, `${vorher} -> ${nachher}`);
	pruefe('Anzeige folgt dem neuen Wert', angezeigtNachher === !!nachher);

	// Zuruecksetzen, damit der Lauf wiederholbar bleibt
	await schalter.click();
	await wait(1200);
}

// --- Wahlreihe: ändert sie den Wert? ---
const wild = page.getByRole('radio', { name: /Wild/ }).first();
pruefe('Wahlreihe "Empfindlichkeit" vorhanden', (await wild.count()) > 0);
if (await wild.count()) {
	await wild.click();
	await wait(1400);
	const wert = await ausDerBox('gyro.sensitivity', token);
	pruefe('Auswahl kommt in der Box an', wert === 'wild', `gespeichert: ${wert}`);
	pruefe('Gewählter Eintrag ist markiert', (await wild.getAttribute('aria-checked')) === 'true');

	const normal = page.getByRole('radio', { name: /Normal/ }).first();
	await normal.click();
	await wait(1200);
}

// --- Tastatur: erreicht man die Wahlreihe und wechselt mit Pfeiltasten? ---
if (await wild.count()) {
	const sanft = page.getByRole('radio', { name: /Sanft/ }).first();
	await page.getByRole('radio', { name: /Normal/ }).first().focus();
	await page.keyboard.press('ArrowLeft');
	await wait(1200);
	pruefe('Pfeiltaste wechselt die Auswahl', (await sanft.getAttribute('aria-checked')) === 'true');
	await page.getByRole('radio', { name: /Normal/ }).first().click();
	await wait(1000);
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
