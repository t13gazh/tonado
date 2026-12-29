import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const out = [];
let failures = 0;
function check(name, ok, detail) {
  out.push((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
  if (!ok) failures++;
}

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
const page = await ctx.newPage();

// In der Oberflaeche anmelden (nie Token vorab setzen).
await page.goto(APP + '/settings', { waitUntil: 'load' });
await wait(1500);
const pinField = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pinField.count()) {
  await pinField.pressSequentially('4711');
  await page.getByRole('button', { name: /Anmelden/ }).last().click();
  await wait(2500);
}
const angemeldet = (await page.getByText('Lautst', { exact: false }).count()) > 0;
check('Anmeldung in der Oberflaeche', angemeldet);

// Regler finden und aktuellen Wert merken
const slider = page.locator('input[type="range"]').first();
check('Lautstaerke-Regler vorhanden', (await slider.count()) > 0);
const vorher = await slider.inputValue();

// Speichern serverseitig scheitern lassen
await page.route('**/api/config/**', (route) =>
  route.request().method() === 'PUT' || route.request().method() === 'POST'
    ? route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({ detail: 'Gerade nicht moeglich.' }) })
    : route.continue(),
);

const neu = String(Math.max(10, Math.min(95, Number(vorher) + 15)));
await slider.fill(neu);
await slider.dispatchEvent('change');
await wait(1800);

const nachher = await slider.inputValue();
check('Regler springt auf den Stand der Box zurueck', nachher === vorher, `vorher=${vorher} gesetzt=${neu} jetzt=${nachher}`);

const meldung = await page.getByText('Gerade nicht moeglich.', { exact: false }).count();
check('Meldung der Box steht am Bildschirm', meldung > 0);

// Sie darf nicht nach ein paar Sekunden verschwinden
await wait(7000);
const nochDa = await page.getByText('Gerade nicht moeglich.', { exact: false }).count();
check('Meldung verschwindet nicht von selbst', nochDa > 0);

// Bild nur, wenn ein Ordner genannt wird. Ohne Argument schrieb das hier
// einen Ordner "undefined" ins Repo -- und genau so steht der Aufruf in der README.
if (process.argv[2]) await page.screenshot({ path: process.argv[2] + '/savesetting-fehlschlag.png', fullPage: true });

await browser.close();
console.log(out.join('\n'));
console.log(failures === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${failures} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(failures === 0 ? 0 : 1);
