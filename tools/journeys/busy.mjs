import { starteBrowser } from '../browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
function pruefe(name, ok, detail) {
  console.log((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
  if (!ok) fehler++;
}

// Vorbedingungen selbst herstellen: Der Expertenbereich braucht eine
// Experten-PIN, und die laesst sich nach abgeschlossener Einrichtung nur mit
// einer gueltigen Anmeldung setzen. Ohne das bricht der Weg ab, obwohl nichts
// kaputt ist.
const API = process.env.TONADO_API ?? 'http://127.0.0.1:8080';
async function api(pfad, koerper, token) {
  const kopf = { 'Content-Type': 'application/json' };
  if (token) kopf.Authorization = `Bearer ${token}`;
  const res = await fetch(API + pfad, { method: 'POST', headers: kopf, body: JSON.stringify(koerper ?? {}) });
  return { status: res.status, json: await res.json().catch(() => null) };
}
await api('/api/auth/pin', { tier: 'parent', pin: '4711' });
await api('/api/setup/complete', {});
const anmeldung = await api('/api/auth/login', { pin: '4711' });
const elternToken = anmeldung.json?.token;
if (elternToken) await api('/api/auth/pin', { tier: 'expert', pin: '9999' }, elternToken);

const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Expertenbereich erreichbar machen und den Neustart abfangen, damit die echte
// Box nicht gebraucht wird. Der Neustart antwortet, kommt aber nie zurueck.
let boxZurueck = false;
let gestartet = false;
await page.route('**/api/system/reboot', (route) =>
  route.fulfill({ status: 200, contentType: 'application/json', body: '{"status":"ok"}' }));
// waitForServer() fragt /api/system/info -- genau das muss schweigen, sonst
// ist die Box sofort "zurueck", die Seite laedt neu und der Wartebildschirm
// ist weg, bevor ihn jemand sehen konnte.
for (const pfad of ['**/api/system/health', '**/api/system/info']) {
  await page.route(pfad, async (route) => {
    if (!boxZurueck && gestartet) return route.abort('connectionrefused');
    const res = await route.fetch();
    route.fulfill({ response: res });
  });
}


await page.goto(APP + '/settings', { waitUntil: 'load' });
await wait(1500);
const pin = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pin.count()) {
  await pin.fill('9999');
  await page.getByRole('button', { name: /Anmelden/ }).first().click().catch(() => {});
  await wait(2800);
}
await page.goto(APP + '/settings/system', { waitUntil: 'load' });
await wait(2000);

const neustart = page.getByRole('button', { name: /neustarten|neu starten/i }).first();
pruefe('Neustart-Knopf erreichbar', (await neustart.count()) > 0);
if ((await neustart.count()) === 0) {
  console.log('Hinweis: Expertenbereich nicht erreichbar, Pruefung bricht ab.');
  await browser.close();
  process.exit(2);
}

await neustart.click();
// Wie die echte Box: Sie bestaetigt und antwortet noch ein paar Sekunden weiter,
// bevor sie ausgeht. Die Seite darf das nicht als "wieder da" lesen.
await wait(4000);
const nochDa = await page.evaluate(() => !!document.querySelector('[role="alertdialog"]'));
pruefe('Vollbild bleibt, solange die Box noch antwortet', nochDa);
gestartet = true;
await wait(1500);

const text = await page.evaluate(() => document.body.innerText);
pruefe('Vollbild sagt, dass die Box neu startet', text.includes('startet neu'));
pruefe('erklaert den Verbindungsabbruch', text.includes('Verbindung bricht'));

// Die Seite dahinter darf nicht mehr bedienbar sein
const gesperrt = await page.evaluate(() => {
  const dialog = document.querySelector('[role="alertdialog"]');
  if (!dialog) return null;
  const inerte = [...document.querySelectorAll('[inert]')].length;
  return { inerte, dialogDa: true };
});
pruefe('Seite dahinter ist gesperrt', !!gesperrt && gesperrt.inerte > 0, gesperrt ? `${gesperrt.inerte} gesperrte Bereiche` : 'kein Dialog');

// Bild nur, wenn ein Ordner genannt wird. Ohne Argument schrieb das hier
// einen Ordner "undefined" ins Repo -- und genau so steht der Aufruf in der README.
if (process.argv[2]) await page.screenshot({ path: process.argv[2] + '/busy-neustart.png', fullPage: true });

// Kommt die Box zurueck, muss die Seite frisch laden.
boxZurueck = true;
let neuGeladen = false;
page.once('load', () => { neuGeladen = true; });
await wait(6000);
pruefe('Rueckkehr der Box laedt die Seite neu', neuGeladen);
await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
