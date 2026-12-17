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

// Box unerreichbar machen: jede API-Anfrage scheitert wie bei einem Neustart.
let boxWeg = true;
await page.route('**/api/**', (route) => (boxWeg ? route.abort('connectionrefused') : route.continue()));

for (const [name, path] of [['Bibliothek', '/library'], ['Figuren', '/cards']]) {
  await page.goto(APP + path, { waitUntil: 'load' });
  await wait(3000);
  const text = await page.evaluate(() => document.body.innerText);

  check(`${name}: sagt, die Box antwortet nicht`, text.includes('antwortet gerade nicht'));
  check(`${name}: behauptet NICHT, es sei nichts da`,
    !text.includes('Noch keine Inhalte') && !text.includes('Noch keine Figuren'),
    text.includes('Noch keine') ? 'Leerzustand sichtbar' : '');
  check(`${name}: beruhigt ausdruecklich`, text.includes('nicht verloren'));
  const retry = await page.getByRole('button', { name: /Erneut versuchen/ }).count();
  check(`${name}: bietet "Erneut versuchen"`, retry > 0, `${retry} Knopf/Knoepfe`);
  // Bild nur, wenn ein Ordner genannt wird. Ohne Argument schrieb das hier
  // einen Ordner "undefined" ins Repo -- und genau so steht der Aufruf in der README.
  if (process.argv[2]) await page.screenshot({ path: process.argv[2] + `/offline-${name.toLowerCase()}.png`, fullPage: true });
}

// Box kommt zurueck: der Hinweis muss schnell verschwinden, nicht erst nach 30 s.
await page.goto(APP + '/cards', { waitUntil: 'load' });
await wait(2500);
boxWeg = false;
const start = Date.now();
let zurueck = false;
for (let i = 0; i < 20; i++) {
  await wait(1000);
  const text = await page.evaluate(() => document.body.innerText);
  if (!text.includes('antwortet gerade nicht')) { zurueck = true; break; }
}
const dauer = Math.round((Date.now() - start) / 1000);
check('Hinweis verschwindet binnen 10 s, wenn die Box zurueck ist', zurueck && dauer <= 10, `${dauer} s`);

await browser.close();
console.log(out.join('\n'));
console.log(failures === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${failures} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(failures === 0 ? 0 : 1);
