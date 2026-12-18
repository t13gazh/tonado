/**
 * Eine leere Box sagt überall dasselbe, und sie sagt, was zu tun ist.
 *
 * Vorher standen dreizehn handgebaute „nichts da"-Blöcke in der App: vier
 * verschiedene vertikale Abstände (py-4/12/16/20), drei Varianten der
 * Überschrift, nur drei von dreizehn sagten, was man als Nächstes tun kann,
 * und keiner einzige meldete sich der Vorlesefunktion als Statusmeldung.
 *
 * Geprüft wird hier gegen eine wirklich leere Box: eine Wegwerf-Datenbank und
 * ein leeres Musikverzeichnis. Ohne das zeigt die Box ihre Beispielsender und
 * der Leerzustand erscheint gar nicht — der Weg wäre grün, ohne etwas gesehen
 * zu haben.
 *
 *   TONADO_API=http://127.0.0.1:8081 TONADO_APP=http://localhost:5203 \
 *     node tools/journeys/empty-state.mjs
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
		body: methode === 'DELETE' ? undefined : JSON.stringify(koerper ?? {}),
	});
	return { status: res.status, json: await res.json().catch(() => null) };
}
await api('/api/auth/pin', { tier: 'parent', pin: '4711' });
await api('/api/setup/complete', {});
token = (await api('/api/auth/login', { pin: '4711' })).json?.token ?? '';

// Die Box legt beim ersten Start fünf Beispielsender an (gemessen). Für einen
// Leerzustand müssen die weg — sonst zeigt der Radio-Reiter Inhalte und der
// Weg prüft dort gar nichts.
const holen = async (pfad) => (await (await fetch(API + pfad)).json().catch(() => [])) ?? [];
for (const s of await holen('/api/streams/radio')) {
	await api(`/api/streams/radio/${s.id}`, null, 'DELETE');
}
for (const p of await holen('/api/streams/podcasts')) {
	await api(`/api/streams/podcasts/${p.id}`, null, 'DELETE');
}

// Vorbedingung belegen, statt sie anzunehmen.
const sender = await holen('/api/streams/radio');
const podcasts = await holen('/api/streams/podcasts');
const ordner = await holen('/api/library/folders');
const playlisten = await holen('/api/playlists/');
console.log(
	`Vorbedingung: ${sender.length} Sender, ${podcasts.length} Podcasts, ` +
		`${ordner.length} Ordner, ${playlisten.length} Playlisten`,
);
pruefe(
	'die Box ist wirklich leer',
	sender.length === 0 && podcasts.length === 0 && ordner.length === 0 && playlisten.length === 0,
	'sonst misst der Weg nichts',
);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

await page.goto(APP + '/library', { waitUntil: 'load' });
const reiter = page.getByRole('radio', { name: /Ordner/ }).first();
await reiter.waitFor({ state: 'visible', timeout: 20000 });
await warte(1200);

const namen = ['Ordner', 'Radio', 'Podcasts', 'Playlisten'];
const gesehen = [];
for (const name of namen) {
	await page.getByRole('radio', { name: new RegExp(name) }).first().click();
	await warte(1000);
	const zustand = page.locator('[role="status"]').last();
	const da = (await zustand.count()) > 0;
	const text = da ? (await zustand.innerText()).trim() : '';
	gesehen.push({ name, da, zeilen: text.split('\n').filter(Boolean).length, text });
}

pruefe(
	'jeder Reiter meldet seinen Leerzustand als Statusmeldung',
	gesehen.every((g) => g.da),
	gesehen.map((g) => `${g.name}:${g.da ? 'ja' : 'nein'}`).join(' '),
);
pruefe(
	'jeder Leerzustand sagt auch, was zu tun ist',
	gesehen.every((g) => g.zeilen >= 2),
	gesehen.map((g) => `${g.name}:${g.zeilen} Zeile(n)`).join(' '),
);
for (const g of gesehen) {
	if (g.da) console.log(`     ${g.name}: ${JSON.stringify(g.text)}`);
}

// Alle vier benutzen denselben Baustein, also denselben Abstand. Vorher waren
// es vier verschiedene (py-4/12/16/20).
//
// Gemessen wird die Polsterung, nicht die Gesamthöhe: Die ist beim Podcast-
// Reiter 16 px größer, weil dessen Hinweis auf zwei Zeilen umbricht. Eine
// Prüfung auf gleiche Höhe meldete deshalb einen Fehler, wo keiner war.
const abstaende = [];
for (const name of namen) {
	await page.getByRole('radio', { name: new RegExp(name) }).first().click();
	await warte(900);
	abstaende.push(
		await page.locator('[role="status"]').last().evaluate((el) => {
			const s = getComputedStyle(el);
			return `${s.paddingTop}/${s.paddingBottom}`;
		}),
	);
}
pruefe(
	'alle vier Leerzustaende haben denselben Abstand',
	new Set(abstaende).size === 1,
	abstaende.join(' · '),
);

// Und die Figuren-Seite.
await page.goto(APP + '/cards', { waitUntil: 'load' });
await warte(2500);
const figuren = page.locator('[role="status"]').last();
const figurenDa = (await figuren.count()) > 0;
pruefe('die Figuren-Seite hat denselben Leerzustand', figurenDa);
if (figurenDa) {
	const text = (await figuren.innerText()).trim();
	pruefe('dort steht ebenfalls ein Hinweis', text.split('\n').filter(Boolean).length >= 2, JSON.stringify(text));
}

// Die Seite darf durch die Leerzustaende nicht seitlich ueberlaufen.
pruefe(
	'die Seite laeuft nicht seitlich ueber',
	await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
);

const ziel = process.argv[2];
if (ziel) await page.screenshot({ path: `${ziel}/empty-state.png` });

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefung(en) fehlgeschlagen`);
process.exit(fehler === 0 ? 0 : 1);
