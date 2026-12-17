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

// Der Mock-Modus meldet ohnehin kein Lesefeld; zur Sicherheit erzwingen.
await page.route('**/api/system/health', async (route) => {
  const res = await route.fetch();
  const body = await res.json();
  body.rfid = { ...(body.rfid ?? {}), status: 'disconnected' };
  route.fulfill({ response: res, body: JSON.stringify(body) });
});

// Ueber die Oberflaeche hingehen, nicht per Adresse: ein Schritt, den man nur
// per URL erreicht, kann in der Oberflaeche unerreichbar sein.
await page.goto(APP + '/cards', { waitUntil: 'load' });
await wait(2000);
const addEnabled = await page.getByRole('link', { name: /Neue Figur/ }).count();
check('Ohne Lesefeld ist "Neue Figur" kein Link (richtig gesperrt)', addEnabled === 0);

await page.goto(APP + '/cards/wizard', { waitUntil: 'load' });
await wait(2500);
const text = await page.evaluate(() => document.body.innerText);

check('Sagt NICHT "Warte auf Figur"', !text.includes('Warte auf'), text.includes('Warte auf') ? 'wartet weiter' : '');
check('Erklaert, dass das Lesefeld fehlt', text.includes('Lesefeld'));
const back = await page.getByRole('link', { name: /Zur(ü|ue)ck zu den Figuren/ }).count();
check('Bietet einen Weg zurueck', back > 0);

// Keine Dauer-Animation mehr, die Arbeit vortaeuscht
const pulsing = await page.locator('.animate-pulse, .animate-ping').count();
check('Keine Animation, die Arbeit vortaeuscht', pulsing === 0, `${pulsing} animierte Elemente`);

// Bild nur, wenn ein Ordner genannt wird. Ohne Argument schrieb das hier
// einen Ordner "undefined" ins Repo -- und genau so steht der Aufruf in der README.
if (process.argv[2]) await page.screenshot({ path: process.argv[2] + '/wizard-ohne-lesefeld.png', fullPage: true });
await browser.close();
console.log(out.join('\n'));
console.log(failures === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${failures} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(failures === 0 ? 0 : 1);
