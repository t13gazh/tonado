/**
 * Checks that the app honours "reduce motion" for every animation utility.
 *
 * Tailwind does not switch its own animate-* utilities off, so each one needs
 * a rule of its own. Opting out component by component left nine of about
 * thirty moving places covered; app.css now does it once, and this proves it.
 *
 * It injects a probe element per class rather than hunting for animations on
 * the live pages: most of them only run in transient states (a scan, a toast,
 * a spinner) that a page visit does not reach.
 *
 *   node tools/check-reduced-motion.mjs      (needs the vite dev server)
 *
 * Exits non-zero when something still moves.
 */
import { chromium } from 'file:///C:/Users/herrkraft/Repos/lightcraft/node_modules/playwright-core/index.mjs';
const EXE = 'C:/Users/herrkraft/AppData/Local/ms-playwright/chromium-1208/chrome-win64/chrome.exe';
const KLASSEN = ['animate-spin', 'animate-ping', 'animate-pulse', 'animate-bounce', 'animate-indeterminate', 'animate-fade-up', 'touch-active'];
const browser = await chromium.launch({ executablePath: EXE, headless: false });

async function messen(reduziert) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, reducedMotion: reduziert ? 'reduce' : 'no-preference' });
  const page = await ctx.newPage();
  await page.goto('http://localhost:5199/', { waitUntil: 'load' });
  await new Promise((r) => setTimeout(r, 1500));
  const werte = await page.evaluate((klassen) => {
    const out = {};
    for (const k of klassen) {
      const el = document.createElement('div');
      el.className = k;
      el.style.width = '20px'; el.style.height = '20px';
      document.body.appendChild(el);
      const cs = getComputedStyle(el);
      out[k] = { name: cs.animationName, dauer: cs.animationDuration };
      el.remove();
    }
    return out;
  }, KLASSEN);
  await ctx.close();
  return werte;
}

const normal = await messen(false);
const reduziert = await messen(true);
await browser.close();

let fehler = 0;
console.log('Klasse                   normal              bei "Bewegung reduzieren"');
for (const k of KLASSEN) {
  const n = `${normal[k].name} ${normal[k].dauer}`;
  const r = `${reduziert[k].name} ${reduziert[k].dauer}`;
  const bewegtNormal = normal[k].name !== 'none';
  const bewegtReduziert = reduziert[k].name !== 'none';
  let urteil = '';
  if (k === 'animate-pulse') {
    // Pulsieren darf bleiben, muss aber spuerbar langsamer werden -- sonst
    // meldet die Pruefung auch ohne Regel "ok" und misst gar nichts.
    const langsamer = parseFloat(reduziert[k].dauer) > parseFloat(normal[k].dauer);
    urteil = langsamer ? `  ok (verlangsamt auf ${reduziert[k].dauer})` : '  <-- UNVERAENDERT';
    if (!langsamer) fehler++;
  } else if (bewegtNormal && bewegtReduziert) { urteil = '  <-- BEWEGT SICH WEITER'; fehler++; }
  else if (bewegtNormal && !bewegtReduziert) urteil = '  ok';
  console.log(`${k.padEnd(24)} ${n.padEnd(20)} ${r.padEnd(20)}${urteil}`);
}
console.log(fehler === 0 ? '\nAlle geprueften Klassen halten sich an die Einstellung.' : `\n${fehler} Klasse(n) ignorieren die Einstellung.`);
process.exit(fehler === 0 ? 0 : 1);
