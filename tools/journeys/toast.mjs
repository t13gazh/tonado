import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const out = [];
let fehler = 0;
function pruefe(name, ok, detail) {
  console.log((ok ? "OK   " : "FEHL ") + name + (detail ? "  -> " + detail : ""));
  out.push((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
  if (!ok) fehler++;
}

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();
await page.goto(APP + '/settings', { waitUntil: 'load' });
await wait(1600);

// Anmelden, damit Einstellungen speicherbar sind.
const pin = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pin.count()) {
  await pin.pressSequentially('4711');
  await page.getByRole('button', { name: /Anmelden/ }).first().click().catch(() => {});
  await wait(2600);
}

const regler = page.locator('input[type="range"]').first();
let wert = Number(await regler.inputValue());

// Ein erfolgreiches Speichern erzeugt den Toast "Gespeichert" -- der echte Weg.
async function toastAusloesen() {
  wert = wert >= 90 ? wert - 5 : wert + 5;
  await regler.fill(String(wert));
  await regler.dispatchEvent('change');
  await wait(700);
}
const toast = () => page.getByRole('button', { name: /Meldung schlie/ });
const sichtbar = async () => (await toast().count()) > 0;

await toastAusloesen();
pruefe('Toast erscheint beim Speichern', await sichtbar());
pruefe('Toast ist ein Knopf (Tastatur erreichbar)', await sichtbar());

await wait(4600);
pruefe('Toast verschwindet von selbst', !(await sichtbar()));

// Zeiger darauf haelt ihn an
await toastAusloesen();
if (await sichtbar()) {
  await toast().first().hover();
  await wait(5500);
  pruefe('Zeiger auf dem Toast haelt ihn', await sichtbar(), 'nach 5,5 s noch da');
  await page.mouse.move(5, 700);
  await wait(4500);
  pruefe('nach dem Wegziehen laeuft er ab', !(await sichtbar()));
} else {
  pruefe('Zeiger-Pruefung moeglich', false, 'kein Toast erschienen');
}

// Versteckter Tab haelt ihn an.
// Grenze des Aufbaus: In diesem Chromium meldet ein Tab im Hintergrund NICHT
// document.hidden (gemessen: kein visibilitychange, hidden bleibt false). Hier
// wird deshalb der Zustand selbst gesetzt und das Ereignis ausgeloest -- das
// belegt, dass der Speicher richtig reagiert, nicht dass der Browser es meldet.
await toastAusloesen();
if (await sichtbar()) {
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await wait(6000);
  pruefe('versteckte Seite haelt den Toast (Ereignis gestellt)', await sichtbar(), 'nach 6 s noch da');
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await wait(4500);
  pruefe('nach der Rueckkehr laeuft er ab', !(await sichtbar()));
} else {
  pruefe('Sichtbarkeits-Pruefung moeglich', false, 'kein Toast erschienen');
}

await browser.close();
console.log(out.join('\n'));
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
