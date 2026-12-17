/**
 * The library's content tabs are one choice, bedienbar wie eine.
 *
 * They used to be a hand-built pill row: px-3 py-1.5, measured 26px tall, no
 * radiogroup semantics and no arrow keys -- twenty lines above the sort bar,
 * which did all three correctly with the shared component. Same interaction,
 * two levels of usability, one screen.
 *
 * This covers the migration: the group exists, every tab clears 44px, the row
 * does not overflow a 390px phone, arrows move the choice, a click really
 * switches, and the match count still shows during a search (it now rides in
 * the label, so a screen reader reads "Ordner (3)" as one name).
 *
 *   node tools/journeys/library-tabs.mjs
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';

const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (n, ok, d) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + n + (d ? '  -> ' + d : ''));
	if (!ok) fehler++;
};

const browser = await starteBrowser();
const page = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
await page.goto(APP + '/library', { waitUntil: 'load' });
await warte(2600);

const gruppe = page.locator('[role="radiogroup"]').first();
pruefe('Reiter sind eine Wahlgruppe', (await gruppe.count()) > 0);

const reiter = page.getByRole('radio', { name: /Ordner|Radio|Podcasts|Playlisten/ });
const anzahl = await reiter.count();
pruefe('vier Reiter da', anzahl === 4, `${anzahl} gefunden`);

const hoehen = [];
for (let i = 0; i < anzahl; i++) {
	const box = await reiter.nth(i).boundingBox();
	hoehen.push(Math.round(box.height));
}
pruefe('jeder Reiter ist mindestens 44 px hoch', hoehen.every((h) => h >= 44), hoehen.join(' / ') + ' px');

// Laeuft die Leiste ueber?
const ueberlauf = await page.evaluate(() => {
	const g = document.querySelector('[role="radiogroup"]');
	return { scroll: g.scrollWidth, sichtbar: g.clientWidth, seite: document.documentElement.scrollWidth <= window.innerWidth };
});
pruefe('Seite laeuft nicht seitlich ueber', ueberlauf.seite, `Leiste ${ueberlauf.scroll}/${ueberlauf.sichtbar} px`);

// Tastatur: Pfeiltaste wechselt
await reiter.first().focus();
await page.keyboard.press('ArrowRight');
await warte(500);
const zweiter = await reiter.nth(1).getAttribute('aria-checked');
pruefe('Pfeiltaste wechselt den Reiter', zweiter === 'true', `zweiter Reiter aria-checked=${zweiter}`);

// Klick schaltet wirklich den Inhalt um
await reiter.nth(3).click();
await warte(900);
const gewaehlt = await reiter.nth(3).getAttribute('aria-checked');
pruefe('Klick waehlt den vierten Reiter', gewaehlt === 'true');

// Trefferzahl bei Suche
const suche = page.locator('input[type="search"]').first();
if (await suche.count()) {
	await suche.fill('a');
	await warte(1200);
	const text = await gruppe.innerText();
	pruefe('Trefferzahl erscheint bei der Suche', /\(\d+\)/.test(text), text.replace(/\n/g, ' | '));
} else {
	pruefe('Suchfeld gefunden', false);
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
