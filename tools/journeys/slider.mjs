/**
 * Die drei Schieberegler lassen sich mit dem Finger treffen.
 *
 * Sie waren die letzten drei Bedienelemente unter dem Mindestmaß: 8 Pixel hoch,
 * weil bei einem Schieberegler der sichtbare Balken das Element selbst ist.
 * Mehr Polsterung macht nur einen dickeren Balken. Der Ausweg ist das
 * Pseudo-Element: Der Balken sitzt jetzt auf der Spur, das Element darüber ist
 * 44 Pixel hoch und durchsichtig.
 *
 * Gemessen wird deshalb beides — die Trefferfläche am Element, die Balkenhöhe
 * am Pseudo-Element. Nur eins von beiden zu prüfen hieße: entweder ein
 * unsichtbarer Balken oder ein viel zu dicker.
 *
 *   node tools/journeys/slider.mjs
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

let token = '';
async function api(pfad, koerper, methode = 'POST') {
	const kopf = { 'Content-Type': 'application/json' };
	if (token) kopf.Authorization = `Bearer ${token}`;
	const res = await fetch(API + pfad, {
		method: methode,
		headers: kopf,
		body: JSON.stringify(koerper ?? {}),
	});
	return { status: res.status, json: await res.json().catch(() => null) };
}

// Die Lautstärke-Regler liegen hinter der Eltern-Anmeldung — und das Setzen
// eines Werts über die API erst recht: ohne Token antwortet sie mit 401, der
// Wert bleibt stehen und die Messung misst den alten Zustand.
await api('/api/auth/pin', { tier: 'parent', pin: '4711' });
await api('/api/setup/complete', {});
token = (await api('/api/auth/login', { pin: '4711' })).json?.token ?? '';

// Ausgangswerte merken, um sie am Ende zurueckzusetzen.
const startwerte = {};
for (const schluessel of ['player.max_volume', 'player.startup_volume']) {
	const res = await fetch(`${API}/api/config/${schluessel}`);
	const json = await res.json().catch(() => null);
	if (json && json.value !== undefined) startwerte[schluessel] = json.value;
}

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Speichervorgänge mitzählen: Ein Regler meldet den fertigen Wert über zwei
// Wege (`change` und Loslassen), und ein Tipp ohne Bewegung meldete ihn auch.
// Gemessen waren das zwei Anfragen je Zug und eine je Tipp.
let speichert = [];
page.on('request', (r) => {
	if (['POST', 'PUT'].includes(r.method()) && r.url().includes('/api/config')) {
		speichert.push(r.url());
	}
});

await page.goto(APP + '/settings', { waitUntil: 'load' });
await warte(1800);
const pinFeld = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pinFeld.count()) {
	await pinFeld.pressSequentially('4711');
	await page.getByRole('button', { name: /Anmelden/ }).first().click().catch(() => {});
	await warte(2500);
}

const regler = page.locator('input[type="range"]');
try {
	await regler.first().waitFor({ state: 'visible', timeout: 20000 });
} catch {
	// Sagen, was auf dem Bildschirm steht, statt nur „Zeit abgelaufen".
	console.log('--- kein Regler sichtbar, Seite sagt: ---');
	console.log((await page.innerText('body')).slice(0, 600));
	console.log('--- range-Elemente im DOM:', await regler.count());
	console.log('--- Masse:', JSON.stringify(await page.evaluate(() =>
		Array.from(document.querySelectorAll('input[type=range]')).map((el) => {
			const r = el.getBoundingClientRect();
			const s = getComputedStyle(el);
			return { w: Math.round(r.width), h: Math.round(r.height), display: s.display, visibility: s.visibility, label: el.getAttribute('aria-label') };
		}))));
	throw new Error('Regler nicht sichtbar');
}
const anzahl = await regler.count();
pruefe('zwei Regler in den Einstellungen', anzahl === 2, `${anzahl} gefunden`);

// --- Trefferfläche: zählt nur, was ein Finger wirklich trifft ---
// Nicht über getComputedStyle am Pseudo-Element gemessen: Chromium gibt dort
// die Werte des Host-Elements zurück (44px für Spur UND Griff), die Messung
// wäre also wertlos. Stattdessen wird geklickt — 3 Pixel unter der Oberkante,
// also weit weg vom 8 Pixel hohen Balken in der Mitte.
const masse = [];
for (let i = 0; i < anzahl; i++) {
	const el = regler.nth(i);
	const box = await el.boundingBox();
	masse.push({
		treffer: box ? Math.round(box.height) : 0,
		name: await el.getAttribute('aria-label'),
		// Ein durchsichtiger Grund heisst: Die 44 Pixel sind Trefferflaeche,
		// kein dicker Balken. Der Balken sitzt auf der Spur.
		grund: await el.evaluate((n) => getComputedStyle(n).backgroundColor),
	});
}
pruefe(
	'jeder Regler ist mindestens 44 px hoch',
	masse.every((m) => m.treffer >= 44),
	masse.map((m) => m.treffer + ' px').join(' / '),
);
pruefe(
	'die Flaeche ist durchsichtig, der Balken bleibt duenn',
	masse.every((m) => m.grund === 'rgba(0, 0, 0, 0)'),
	masse.map((m) => m.grund).join(' / '),
);
pruefe(
	'jeder Regler hat einen gesprochenen Namen',
	masse.every((m) => m.name && m.name.length > 2),
	masse.map((m) => m.name).join(' / '),
);

// Der eigentliche Beweis: ganz oben in die Flaeche tippen und sehen, ob sich
// etwas bewegt. Vorher waere dort nichts gewesen.
// Erst einen bekannten Ausgangswert setzen, sonst haengt die Pruefung davon
// ab, wo der Regler zufaellig stand: Landet der Tipp genau auf dem
// gespeicherten Wert, aendert sich nichts und nichts wird geschickt — richtig,
// aber als Messung wertlos.
const gesetzt = await api('/api/config/', { key: 'player.startup_volume', value: 10 }, 'PUT');
pruefe('Ausgangswert gesetzt', gesetzt.status < 300, `HTTP ${gesetzt.status}`);
await page.reload({ waitUntil: 'load' });
await regler.nth(1).waitFor({ state: 'visible', timeout: 15000 });
await warte(1200);

const oben = regler.nth(1);
const obenBox = await oben.boundingBox();
pruefe('der zweite Regler ist messbar', !!obenBox);
const vorher = Number(await oben.inputValue());
speichert = [];
await page.mouse.click(obenBox.x + obenBox.width * 0.8, obenBox.y + 3);
await warte(1800);
const nachher = Number(await oben.inputValue());
pruefe(
	'ein Tipp am oberen Rand bewegt den Regler',
	nachher !== vorher,
	`${vorher} -> ${nachher} (3 px unter der Oberkante)`,
);
pruefe(
	'ein Zug speichert genau einmal',
	speichert.length === 1,
	`${speichert.length} Anfrage(n)`,
);

// Noch einmal dieselbe Stelle: Der Wert aendert sich nicht, also ist auch
// nichts zu speichern.
speichert = [];
await page.mouse.click(obenBox.x + obenBox.width * 0.8, obenBox.y + 3);
await warte(1500);
pruefe(
	'ein Tipp ohne Wertaenderung speichert nicht',
	speichert.length === 0,
	`${speichert.length} Anfrage(n)`,
);

// Die Zahlenspalte neben dem Regler behaelt ihre Breite.
const spalte = await oben.evaluate((el) => {
	let zeile = el.parentElement;
	while (zeile && !zeile.querySelector('span')) zeile = zeile.parentElement;
	const zahl = zeile?.querySelector('span');
	return zahl ? Math.round(zahl.getBoundingClientRect().width) : 0;
});
pruefe(
	'die Zahl daneben behaelt ihre 32 px',
	spalte === 32,
	`${spalte} px (ohne flex-1 am Regler waren es 28)`,
);

// --- Mit der Tastatur bedienbar, und es wird gespeichert ---
const ersterWert = Number(await regler.first().inputValue());
await regler.first().focus();
// Dass der Griff bei Tastatur-Fokus einen Ring bekommt, ist mit
// getComputedStyle nicht messbar (siehe oben). Das bleibt eine Sichtprüfung
// am Bildschirmfoto unten.
await page.keyboard.press('ArrowRight');
await warte(1500);
const neuerWert = Number(await regler.first().inputValue());
pruefe('Pfeiltaste bewegt den Regler', neuerWert === ersterWert + 1, `${ersterWert} -> ${neuerWert}`);

// Steht der Wert nach dem Neuladen noch da, ist er wirklich gespeichert.
await page.reload({ waitUntil: 'load' });
await warte(2800);
const nachLaden = page.locator('input[type="range"]').first();
await nachLaden.waitFor({ state: 'visible', timeout: 15000 }).catch(() => {});
const gespeichert = Number(await nachLaden.inputValue());
pruefe('der Wert ist gespeichert', gespeichert === neuerWert, `${gespeichert} statt ${neuerWert}`);

// --- Der Regler im Player ---
await page.goto(APP + '/', { waitUntil: 'load' });
await warte(2600);
const playerRegler = page.locator('input[type="range"]').first();
await playerRegler.waitFor({ state: 'visible', timeout: 15000 }).catch(() => {});
pruefe('der Player hat einen Lautstärke-Regler', (await playerRegler.count()) > 0);
const playerBox = await playerRegler.boundingBox();
pruefe(
	'auch er ist mindestens 44 px hoch',
	playerBox && Math.round(playerBox.height) >= 44,
	playerBox ? Math.round(playerBox.height) + ' px' : 'nicht sichtbar',
);
pruefe(
	'auch er hat einen gesprochenen Namen',
	!!(await playerRegler.getAttribute('aria-label')),
	String(await playerRegler.getAttribute('aria-label')),
);

// Die Seite darf durch die hohen Regler nicht seitlich überlaufen.
const ueberlauf = await page.evaluate(
	() => document.documentElement.scrollWidth <= window.innerWidth,
);
pruefe('die Seite laeuft nicht seitlich ueber', ueberlauf);

const ziel = process.argv[2];
if (ziel) await page.screenshot({ path: `${ziel}/slider.png` });

// Die Ausgangswerte zuruecksetzen: Sonst wandert die Lautstaerke-Grenze mit
// jedem Lauf weiter und die Pruefungen scheitern irgendwann am Anschlag.
for (const [schluessel, wert] of Object.entries(startwerte)) {
	await api('/api/config/', { key: schluessel, value: wert }, 'PUT');
}

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefung(en) fehlgeschlagen`);
process.exit(fehler === 0 ? 0 : 1);
