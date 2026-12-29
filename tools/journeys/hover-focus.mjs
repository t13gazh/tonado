/**
 * Keyboard focus and pointer hover must not deform or mislead.
 *
 * Two defects lived here and no other check could see them, because both only
 * appear in a state the inventory never enters:
 *
 *   - The global :focus-visible rule carried border-radius: 4px. It sits after
 *     @import 'tailwindcss' and is therefore unlayered, which beats every
 *     layered utility no matter the specificity. Measured: a rounded-full play
 *     button went from an effectively infinite radius to 4px the moment it took
 *     keyboard focus -- a circle turning into a box under the finger of anyone
 *     navigating by keyboard.
 *   - A disabled button reacted to the mouse. First it lost its fill entirely
 *     (disabled:hover:bg-inherit, specificity 0,3,0, beating the fill itself),
 *     then, once that was removed, it brightened to primary-light and read as
 *     clickable. Only not-disabled:hover gets both right.
 *
 * Neither shows on a phone, which is why the device test never caught them.
 *
 *   node tools/journeys/hover-focus.mjs
 */
import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const warte = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
const pruefe = (name, ok, detail) => {
	console.log((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
	if (!ok) fehler++;
};

const browser = await starteBrowser();
// Breit und mit Zeiger: beide Fehler brauchen eine Maus.
const page = await (await browser.newContext({ viewport: { width: 1000, height: 800 } })).newPage();

// --- 1. Tastaturfokus darf die Form nicht verändern ---
await page.goto(APP + '/library', { waitUntil: 'load' });
await warte(2500);

const rund = page.locator('button.rounded-full').first();
if (await rund.count()) {
	const vorher = await rund.evaluate((el) => getComputedStyle(el).borderRadius);
	await rund.evaluate((el) => el.setAttribute('data-mess', '1'));
	await page.keyboard.press('Tab'); // schaltet die :focus-visible-Heuristik scharf
	const nachher = await page.evaluate(() => {
		const el = document.querySelector('[data-mess="1"]');
		el.focus();
		return { radius: getComputedStyle(el).borderRadius, trifft: el.matches(':focus-visible') };
	});
	pruefe('runde Fläche ist wirklich fokussiert', nachher.trifft);
	pruefe('runde Fläche bleibt rund im Fokus', vorher === nachher.radius, `${vorher} -> ${nachher.radius}`);
} else {
	pruefe('runde Fläche gefunden', false, 'keine auf /library');
}

// --- 2. Der Zeiger darf gesperrte Knöpfe nicht anfassen ---
async function hoverFarbe(ziel) {
	const ohne = await ziel.evaluate((el) => getComputedStyle(el).backgroundColor);
	await ziel.hover({ force: true });
	await warte(350);
	const mit = await ziel.evaluate((el) => getComputedStyle(el).backgroundColor);
	await page.mouse.move(5, 5);
	await warte(200);
	return { ohne, mit };
}

await page.goto(APP + '/cards', { waitUntil: 'load' });
await warte(2500);

const gesperrt = page.locator('button[disabled]').first();
if (await gesperrt.count()) {
	const f = await hoverFarbe(gesperrt);
	pruefe('gesperrter Knopf reagiert nicht auf den Zeiger', f.ohne === f.mit, `${f.ohne} -> ${f.mit}`);
} else {
	pruefe('gesperrter Knopf gefunden', false, 'keiner auf /cards -- liegt ein Lesefeld an?');
}

// Gegenprobe: ein bedienbarer Knopf muss weiterhin antworten, sonst hätte die
// Regel die Rückmeldung für alle abgeschaltet.
await page.goto(APP + '/settings', { waitUntil: 'load' });
await warte(2200);
const offen = page
	.locator('button:not([disabled])')
	.filter({ hasText: /Anmelden|Speichern|Abmelden|Starten/ })
	.first();
if (await offen.count()) {
	const f = await hoverFarbe(offen);
	pruefe('bedienbarer Knopf reagiert weiterhin', f.ohne !== f.mit, `${f.ohne} -> ${f.mit}`);
} else {
	pruefe('bedienbarer Knopf gefunden', false, 'keiner auf /settings');
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
