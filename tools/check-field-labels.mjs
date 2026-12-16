import { chromium } from 'file:///C:/Users/herrkraft/Repos/lightcraft/node_modules/playwright-core/index.mjs';

const EXE = 'C:/Users/herrkraft/AppData/Local/ms-playwright/chromium-1208/chrome-win64/chrome.exe';
const APP = 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
function pruefe(name, ok, detail) {
  console.log((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
  if (!ok) fehler++;
}

const browser = await chromium.launch({ executablePath: EXE, headless: false });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();

// Jedes sichtbare Eingabefeld muss einen zugaenglichen Namen haben, der nicht
// nur aus dem Platzhalter stammt.
async function felderPruefen(wo) {
  const befunde = await page.evaluate(() => {
    const felder = [...document.querySelectorAll('input:not([type=hidden]), select, textarea')];
    return felder
      .filter((el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
      })
      .map((el) => {
        const id = el.id;
        const label = id ? document.querySelector(`label[for="${CSS.escape(id)}"]`) : null;
        const ariaLabel = el.getAttribute('aria-label');
        const ariaLabelledby = el.getAttribute('aria-labelledby');
        const typ = el.getAttribute('type') || el.tagName.toLowerCase();
        return {
          typ,
          platzhalter: el.getAttribute('placeholder') || '',
          hatLabel: !!label,
          labelText: label ? label.textContent.trim() : '',
          hatAria: !!(ariaLabel || ariaLabelledby),
        };
      });
  });
  for (const f of befunde) {
    const benannt = f.hatLabel || f.hatAria;
    const nurPlatzhalter = !benannt && !!f.platzhalter;
    pruefe(
      `${wo}: Feld "${f.labelText || f.platzhalter || f.typ}" hat eine Beschriftung`,
      benannt,
      nurPlatzhalter ? 'nur Platzhalter' : f.labelText ? `Label "${f.labelText}"` : '',
    );
  }
  return befunde.length;
}

await page.goto(APP + '/settings', { waitUntil: 'load' });
await wait(1800);
const n1 = await felderPruefen('Einstellungen abgemeldet');
pruefe('Einstellungen zeigen Felder', n1 > 0);

// Anmelde-Blatt oeffnen (eigener Baustein, vom Netz nicht abgedeckt)
await page.goto(APP + '/library', { waitUntil: 'load' });
await wait(1500);
const geschuetzt = page.getByRole('button', { name: /Neuer Ordner|hinzuf(ü|ue)gen/i }).first();
if (await geschuetzt.count()) {
  await geschuetzt.click().catch(() => {});
  await wait(1200);
}
const blatt = await page.getByText(/PIN/i).count();
if (blatt > 0) await felderPruefen('Anmelde-Blatt');

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
