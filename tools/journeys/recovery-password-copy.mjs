/**
 * Das Notfall-Passwort laesst sich im Assistenten kopieren.
 *
 * Es ist das Passwort, mit dem eine Familie wieder an ihre Box kommt, wenn
 * das WLAN weg ist. Die Einstellungen haben den Kopier-Knopf seit 0.5.0 --
 * dort, wo das Passwort zum ersten Mal auftaucht, fehlte er, und abtippen
 * ist genau der Weg, auf dem eine Ziffer verlorengeht.
 *
 * Zwei Laeufe, weil die Box ueber einfaches HTTP antwortet:
 *  1. In sicherem Kontext (localhost): der Knopf legt das Passwort wirklich
 *     in die Zwischenablage -- nachgelesen, nicht geglaubt.
 *  2. Ohne sicheren Kontext (auf der echten Box der Normalfall): es gibt
 *     kein navigator.clipboard. Der alte Weg ueber eine Auswahl muss
 *     einspringen, sonst meldet der Knopf dort jedes Mal einen Fehler.
 *
 *   TONADO_API=http://127.0.0.1:8080 TONADO_APP=http://localhost:5199 \
 *     node tools/journeys/recovery-password-copy.mjs
 *
 * Braucht eine Box, die noch NICHT eingerichtet ist (eigene Wegwerf-DB).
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

const status = await (await fetch(API + '/api/setup/status')).json();
pruefe('die Box ist noch nicht eingerichtet', status.is_complete === false, `Schritt "${status.current_step}"`);

const browser = await starteBrowser();

/** Klickt bis zum Notfall-WLAN-Schritt und gibt die Seite zurueck. */
async function bisZumSchritt(ctx) {
	const page = await ctx.newPage();
	await page.goto(APP + '/setup', { waitUntil: 'load' });
	for (let n = 0; n < 60; n++) {
		const da = await page.evaluate(() => [...document.querySelectorAll('button')].some((b) => b.getBoundingClientRect().top > window.innerHeight - 140));
		if (da) break;
		await warte(500);
	}
	for (let i = 0; i < 12; i++) {
		if ((await page.locator('#recovery-password').count()) > 0) return page;
		if (process.env.TONADO_LAUT) {
			const schritt = await page.evaluate(() => [...document.querySelectorAll('h2')].map((h) => h.textContent.trim()).join(' / '));
			const meldung = (await page.locator('[role="alert"]').allInnerTexts()).join(' | ');
			const werte = await page.evaluate(() =>
				[...document.querySelectorAll(String.raw`input[maxlength="1"]`)].map((e) => e.value).join(""),
			);
			console.log('     Schritt: ' + schritt.slice(0, 60) + (werte ? ` | PIN "${werte}"` : '') + (meldung ? ' | ' + meldung.slice(0, 70) : ''));
		}
		const knoepfe = await page.evaluate(() =>
			[...document.querySelectorAll('button')]
				.map((b) => {
					const r = b.getBoundingClientRect();
					return { text: (b.textContent ?? '').trim(), oben: Math.round(r.top), links: Math.round(r.left) };
				})
				.filter((k) => k.text && k.oben > window.innerHeight - 140),
		);
		if (knoepfe.length === 0) break;
		const unterste = Math.max(...knoepfe.map((k) => k.oben));
		const haupt = knoepfe.filter((k) => k.oben === unterste).sort((a, b) => b.links - a.links)[0];
		if (!haupt || /zurück|zuruck/i.test(haupt.text)) break;
		const knopf = page.getByRole('button', { name: haupt.text, exact: true }).last();
		// Die PIN wird ausgefuellt, sobald der Schritt da ist -- nicht erst,
		// wenn der Weiter-Knopf gesperrt waere. Er ist hier naemlich bedienbar
		// und meldet beim Druecken nur, dass die PIN fehlt; der Lauf blieb
		// dadurch in einer Schleife stehen. Beide Reihen werden angeklickt:
		// dieser Weg prueft das Kopieren, nicht die PIN-Eingabe.
		const ziffern = page.locator('input[maxlength="1"]');
		const anzahlZiffern = await ziffern.count();
		if (anzahlZiffern >= 8) {
			await ziffern.nth(0).click();
			await page.keyboard.type('4711', { delay: 80 });
			await warte(400);
			await ziffern.nth(4).click();
			await page.keyboard.type('4711', { delay: 80 });
			await warte(600);
			if (process.env.TONADO_LAUT) {
				const sofort = await page.evaluate(() =>
					[...document.querySelectorAll('input[maxlength="1"]')].map((e) => e.value || '_').join(''),
				);
				console.log('     nach dem Tippen: ' + sofort);
			}
		}
		if (!(await knopf.isEnabled())) {
			// Der Schritt will erst eine Auswahl.
			const ohne = page.getByRole('button', { name: /ohne internet/i }).first();
			if ((await ohne.count()) > 0 && (await ohne.isEnabled())) { await ohne.click(); await warte(1200); }
			const wahl = page.locator('div[class*="overflow-y-auto"] button').first();
			if (!(await knopf.isEnabled()) && (await wahl.count()) > 0 && (await wahl.isEnabled())) { await wahl.click(); await warte(1200); }
		}
		for (let n = 0; n < 16 && !(await knopf.isEnabled()); n++) await warte(500);
		if (!(await knopf.isEnabled())) break;
		await knopf.click();
		await warte(1500);
	}
	return (await page.locator('#recovery-password').count()) > 0 ? page : null;
}

// --- 1. Sicherer Kontext ----------------------------------------------------
const ctx1 = await browser.newContext({
	viewport: { width: 390, height: 844 },
	permissions: ['clipboard-read', 'clipboard-write'],
});
const page1 = await bisZumSchritt(ctx1);
pruefe('der Notfall-WLAN-Schritt ist durch Klicken erreichbar', !!page1);
if (!page1) await ctx1.close();

if (page1) {
	const passwort = await page1.locator('#recovery-password').inputValue();
	pruefe('ein Passwort steht im Feld', passwort.length >= 10, `${passwort.length} Zeichen`);
	const knopf = page1.getByRole('button', { name: /Passwort kopieren/i }).first();
	pruefe('es gibt einen Kopier-Knopf', (await knopf.count()) > 0);
	if (await knopf.count()) {
		const masse = await knopf.boundingBox();
		pruefe('der Kopier-Knopf ist mindestens 44 px hoch', (masse?.height ?? 0) >= 44, `${Math.round(masse?.height ?? 0)} px`);

		// Der Text darf nicht unter die beiden Symbole laufen: das Feld nimmt
		// bis zu 63 Zeichen, und der Innenabstand rechts muss beide Knoepfe
		// freihalten.
		const platz = await page1.evaluate(() => {
			const feld = document.querySelector('#recovery-password');
			if (!feld) return null;
			const r = feld.getBoundingClientRect();
			const pr = parseFloat(getComputedStyle(feld).paddingRight);
			const knoepfe = [...feld.parentElement.querySelectorAll('button')].map((b) => b.getBoundingClientRect().left);
			return { textEndet: r.right - pr, knopfBeginnt: Math.min(...knoepfe) };
		});
		pruefe(
			'der Text endet vor den Symbolen im Feld',
			!!platz && platz.textEndet <= platz.knopfBeginnt + 1,
			platz ? `Text bis ${Math.round(platz.textEndet)} px, Symbole ab ${Math.round(platz.knopfBeginnt)} px` : 'Feld nicht gefunden',
		);
		await knopf.click();
		await warte(600);
		const zwischenablage = await page1.evaluate(() => navigator.clipboard.readText());
		pruefe('das Passwort liegt in der Zwischenablage', zwischenablage === passwort, `"${zwischenablage.slice(0, 6)}..."`);
		const meldung = await page1.locator('[role="status"]').allInnerTexts();
		pruefe('es wird auch gesagt, nicht nur gezeigt', meldung.some((m) => /kopiert/i.test(m)), meldung.join(' / ').slice(0, 60));
	}
	await ctx1.close();
}

// --- 2. Ohne sicheren Kontext (wie auf der Box) -----------------------------
const ctx2 = await browser.newContext({ viewport: { width: 390, height: 844 } });
await ctx2.addInitScript(() => {
	// Genau die Lage auf der Box: kein navigator.clipboard, kein sicherer
	// Kontext. Der alte Weg ueber eine Auswahl muss trotzdem kopieren.
	Object.defineProperty(window, 'isSecureContext', { get: () => false });
	Object.defineProperty(navigator, 'clipboard', { get: () => undefined });
});
const page2 = await bisZumSchritt(ctx2);
if (!page2) {
	pruefe('der Schritt ist auch ohne sicheren Kontext erreichbar', false);
} else {
	const knopf = page2.getByRole('button', { name: /Passwort kopieren/i }).first();
	await knopf.click();
	await warte(800);
	const meldung = await page2.locator('[role="status"]').allInnerTexts();
	const gemeldet = meldung.some((m) => /kopiert/i.test(m));
	pruefe('auch ueber einfaches HTTP wird kopiert', gemeldet, meldung.join(' / ').slice(0, 60));
	const fehlertext = await page2.locator('[role="alert"]').allInnerTexts();
	pruefe('und es kommt keine Fehlermeldung', !fehlertext.some((m) => /nicht geklappt/i.test(m)));
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
