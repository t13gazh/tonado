/**
 * Die eine Fusszeile des Einrichtungs-Assistenten.
 *
 * Vorher (gemessen in setup/+page.svelte): 8 Schritte, 15 Fusszeilen-Varianten
 * mit 28 Knoepfen, ausgeschrieben in 13 verschiedenen Klassenketten -- py-3
 * neben py-2.5, opacity-40 neben opacity-50, ein sekundaerer Knopf in
 * Kleinschrift neben einem primaeren in Normalgroesse, und ein Zweig, der die
 * Aktion des Schritts UNTER die Navigation setzte statt darueber.
 *
 * Hier wird durchgeklickt, nicht per Adresse gesprungen: Jeder Schritt muss
 * aus dem vorigen erreichbar sein, sonst misst der Weg eine Seite, die ein
 * Elternteil nie zu sehen bekommt.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5205 \
 *     node tools/journeys/wizard-footer.mjs
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5205';
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const status = await (await fetch(API + '/api/setup/status')).json();
console.log(`Vorbedingung: Schritt "${status.current_step}", abgeschlossen: ${status.is_complete}`);
pruefe('die Box ist noch nicht eingerichtet', status.is_complete === false, 'sonst zeigt /setup nur die Startseite');

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();
await page.goto(APP + '/setup', { waitUntil: 'load' });
/** Die Fusszeile: der Kasten mit der oberen Trennlinie am unteren Rand. */
const vermessen = () =>
	page.evaluate(() => {
		const fuss = [...document.querySelectorAll('div')].find(
			(d) =>
				getComputedStyle(d).borderTopWidth !== '0px' &&
				d.querySelector('button') &&
				d.getBoundingClientRect().bottom > window.innerHeight - 4,
		);
		if (!fuss) return null;
		const knoepfe = [...fuss.querySelectorAll('button')].map((b) => {
			const r = b.getBoundingClientRect();
			return {
				text: (b.textContent ?? '').trim(),
				hoehe: Math.round(r.height),
				links: Math.round(r.left),
				oben: Math.round(r.top),
				schrift: getComputedStyle(b).fontSize,
				polster: getComputedStyle(b).paddingTop + '/' + getComputedStyle(b).paddingBottom,
			};
		});
		return {
			ueberschrift: (document.querySelector('h2')?.textContent ?? document.querySelector('h1')?.textContent ?? '').trim().slice(0, 40),
			unten: Math.round(fuss.getBoundingClientRect().bottom),
			sichthoehe: window.innerHeight,
			knoepfe,
		};
	});

// Auf die Fusszeile selbst warten, nicht auf irgendeinen Knopf und schon gar
// nicht auf eine feste Zeit: Beim ersten Aufruf uebersetzt Vite noch (gemessen:
// bis zu 6 s), und ein frueher Knopf der Schrittanzeige reicht nicht aus. Ohne
// das meldete der Weg dreimal null Schritte, obwohl die Seite in Ordnung war.
for (let n = 0; n < 60 && !(await vermessen()); n++) await warte(500);

const aktiverSchritt = () =>
	page.evaluate(
		() =>
			[...document.querySelectorAll('span')]
				.find((s) => s.className.includes('text-primary') && (s.className.includes('text-2xs') || s.className.includes('text-[10px]')))
				?.textContent?.trim() ?? '?',
	);

const schritte = [];
for (let i = 0; i < 10; i++) {
	const m = await vermessen();
	if (!m || m.knoepfe.length === 0) break;
	// Welcher Schritt gerade dran ist, steht in der Schrittanzeige oben: die
	// hervorgehobene Beschriftung. Die Seitenueberschrift ist die feste
	// Kopfzeile "Tonado einrichten" -- ein Vergleich darueber meldete jeden
	// Wechsel als "nichts passiert". Der Schrittname des Backends taugt auch
	// nicht: der bleibt beim Weiterklicken stehen (gemessen).
	m.ueberschrift = await aktiverSchritt();
	schritte.push(m);
	// Weiter: der Knopf ganz rechts in der untersten Reihe -- also der, den die
	// Fusszeile als Hauptaktion rechts setzt. Ist keiner da, ist Schluss.
	const unterste = Math.max(...m.knoepfe.map((k) => k.oben));
	const reihe = m.knoepfe.filter((k) => k.oben === unterste);
	const haupt = reihe.sort((a, b) => b.links - a.links)[0];
	if (!haupt || /zurück|zuruck/i.test(haupt.text)) break;
	const vorher = m.ueberschrift;
	const knopf = page.getByRole('button', { name: haupt.text, exact: true }).last();
	// Manche Schritte verlangen erst eine Entscheidung -- der Netz-Schritt etwa
	// haelt "Weiter" gesperrt, bis ein WLAN oder "Ohne Internet nutzen" gewaehlt
	// ist. Dann im Inhalt oben waehlen und erneut versuchen.
	if (!(await knopf.isEnabled())) {
		// Der Netz-Schritt will eine Entscheidung: "Mit WLAN verbinden" fuehrt in
		// eine Passwort-Eingabe, die ohne echtes Netz nirgendwo hingeht -- also
		// den Weg ohne Internet nehmen. Sonst die erste Wahl im Inhalt.
		const ohne = page.getByRole('button', { name: /ohne internet/i }).first();
		const wahl =
			(await ohne.count()) > 0
				? ohne
				: page.locator('div[class*="overflow-y-auto"] button').first();
		if ((await wahl.count()) > 0 && (await wahl.isEnabled())) {
			await wahl.click();
			await warte(1400);
		}
	}
	// Der Hardware-Schritt sucht erst und zeigt seinen Knopf danach -- bis zu
	// acht Sekunden warten, bevor der Weg aufgibt.
	for (let n = 0; n < 16 && !(await knopf.isEnabled()); n++) await warte(500);
	if (!(await knopf.isEnabled())) {
		console.log(`HINW Schritt "${vorher}": die Hauptaktion blieb gesperrt, hier endet der Weg`);
		break;
	}
	await knopf.click();
	await warte(1600);
	if ((await aktiverSchritt()) === vorher) break;
}

console.log(`Durchgeklickt: ${schritte.length} Schritt(e)`);
for (const s of schritte) {
	console.log(`     "${s.ueberschrift}": ` + s.knoepfe.map((k) => `${k.text}[${k.hoehe}px]`).join(' '));
}
pruefe('mehr als ein Schritt wurde wirklich durchlaufen', schritte.length >= 2, `${schritte.length} Schritt(e)`);

const alle = schritte.flatMap((s) => s.knoepfe);
pruefe(
	'ueberhaupt Knoepfe vermessen',
	alle.length > 0,
	`${alle.length} Knopf/Knoepfe`,
);
pruefe(
	'jeder Knopf in der Fusszeile ist mindestens 44 px hoch',
	alle.length > 0 && alle.every((k) => k.hoehe >= 44),
	[...new Set(alle.map((k) => k.hoehe))].sort((a, b) => a - b).join('px, ') + 'px',
);
pruefe(
	'alle Knoepfe haben dieselbe Schriftgroesse',
	alle.length > 0 && new Set(alle.map((k) => k.schrift)).size === 1,
	[...new Set(alle.map((k) => k.schrift))].join(' / '),
);
pruefe(
	'alle Knoepfe haben dasselbe Polster',
	alle.length > 0 && new Set(alle.map((k) => k.polster)).size === 1,
	[...new Set(alle.map((k) => k.polster))].join(' / '),
);
pruefe(
	'die Fusszeile steht ueberall am unteren Rand',
	schritte.length > 0 && schritte.every((s) => Math.abs(s.unten - s.sichthoehe) <= 2),
	schritte.map((s) => `${s.unten}/${s.sichthoehe}`).join(' · '),
);
// Der Zweig, der die eigene Aktion unter die Navigation setzte: ueberall, wo
// drei Knoepfe stehen, muss die Aktion die oberste Reihe sein.
const mitAktion = schritte.filter((s) => new Set(s.knoepfe.map((k) => k.oben)).size > 1);
pruefe(
	'wo es eine eigene Aktion gibt, steht sie ueber der Navigation',
	mitAktion.every((s) => {
		const reihen = [...new Set(s.knoepfe.map((k) => k.oben))].sort((a, b) => a - b);
		return s.knoepfe.filter((k) => k.oben === reihen[0]).length === 1;
	}),
	mitAktion.length === 0 ? 'auf diesem Weg kam keine vor' : `${mitAktion.length} Schritt(e) mit zwei Reihen`,
);
// Zurueck links, Hauptaktion rechts -- ueberall gleich.
const mitZurueck = schritte.filter((s) => s.knoepfe.some((k) => /zurück/i.test(k.text)) && s.knoepfe.length >= 2);
pruefe(
	'Zurueck sitzt ueberall links von der Hauptaktion',
	mitZurueck.every((s) => {
		const z = s.knoepfe.find((k) => /zurück/i.test(k.text));
		return s.knoepfe.filter((k) => k.oben === z.oben && k !== z).every((k) => k.links > z.links);
	}),
	`${mitZurueck.length} Schritt(e) mit Zurueck`,
);

const ziel = process.argv[2];
if (ziel) await page.screenshot({ path: `${ziel}/wizard-footer.png` });

await browser.close();
console.log(fehler === 0 ? '\nalles gruen' : `\n${fehler} Pruefung(en) fehlgeschlagen`);
process.exit(fehler === 0 ? 0 : 1);
