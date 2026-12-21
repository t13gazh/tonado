/**
 * Walks the app through many states and records every control it finds.
 *
 * Why: the app has no component tests, so a refactor of shared building blocks
 * has nothing to catch it. Screenshots alone do not help -- measured, the four
 * main views show only 45 of 183 controls; the rest live in expanded rows,
 * modals and signed-in sections. This walks into those states, writes one
 * screenshot per state and an inventory of every control (label, kind,
 * disabled, size).
 *
 * The inventory is the actual safety net: compare two runs and a vanished or
 * newly disabled control shows up, while a deliberate change of colour or
 * spacing does not create noise.
 *
 *   node tools/ui-inventory.mjs <out-dir> --seed      app with data
 *   node tools/ui-inventory.mjs <out-dir> --wizard    setup wizard, fresh db
 *
 * Needs the dev servers (backend on 8080, vite on 5199) and a throwaway
 * database -- it creates folders, stations, podcasts, playlists and figures.
 * The wizard pass needs a box that has not been set up yet, so run it against
 * its own fresh database.
 *
 * Measured coverage of both passes together: see tools/inventory-baseline/
 * README.md, which carries the figure of the run that produced the baseline
 * beside it. Never reached by either pass: GyroCalibration (9), LoginSheet
 * (2), UpdateOverlay (2), HardwareDoneStep (2), the session dialog (1).
 * Those have no net -- change them by hand and check them by hand.
 *
 * The earlier figure of 91 % was measured while the library tab strip was
 * looked for as a button, which it is not: three of the four tabs were never
 * opened and the folder tab was recorded four times under four names. Fixed
 * on 2026-12-18; a tab that cannot be selected now ends the run.
 */
import { starteBrowser } from './browser.mjs';
import { mkdirSync, writeFileSync } from 'node:fs';

const APP = 'http://localhost:5199';
const API = 'http://127.0.0.1:8080';
const OUT = process.argv[2];
const SEED = process.argv.includes('--seed');
// Der Einrichtungs-Assistent braucht eine Box, die noch nicht eingerichtet ist,
// also einen eigenen Lauf gegen eine frische Datenbank.
const WIZARD = process.argv.includes('--wizard');
const PARENT_PIN = '4711';
const EXPERT_PIN = '9999';

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const log = [];
if (!OUT) { console.error('Zielordner fehlt'); process.exit(2); }
mkdirSync(OUT, { recursive: true });

// --- Testdaten anlegen -----------------------------------------------------
async function api(path, { method = 'POST', body, token } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(API + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  return { status: res.status, json: await res.json().catch(() => null) };
}

let token = null;
if (SEED && !WIZARD) {
  await api('/api/auth/pin', { body: { tier: 'parent', pin: PARENT_PIN } });
  await api('/api/setup/complete', { body: {} });
  const login = await api('/api/auth/login', { body: { pin: PARENT_PIN } });
  token = login.json?.token ?? null;
  log.push('Anmeldung fuer Saat: ' + (token ? 'ok' : 'fehlgeschlagen'));
  // Nach abgeschlossener Einrichtung verlangt das Setzen einer PIN eine
  // Anmeldung. Ohne Token laeuft der Aufruf ins Leere, und der Expertenbereich
  // (Kalibrierung) bleibt dem Netz verschlossen.
  const expert = await api('/api/auth/pin', { body: { tier: 'expert', pin: EXPERT_PIN }, token });
  log.push('Experten-PIN gesetzt -> ' + expert.status);

  // Ordner nimmt der Endpunkt als Formularfeld, nicht als JSON.
  for (const name of ['Hoerspiele', 'Kinderlieder']) {
    const form = new FormData();
    form.append('name', name);
    const res = await fetch(API + '/api/library/folders', {
      method: 'POST', body: form,
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    log.push(`Saat Ordner ${name} -> ${res.status}`);
  }

  const seeds = [
    ['/api/streams/radio', { name: 'Kinderradio', url: 'https://example.invalid/stream.mp3' }],
    ['/api/streams/podcasts', { name: 'Gute Nacht', feed_url: 'https://example.invalid/feed.xml' }],
    ['/api/playlists/', { name: 'Einschlafen' }],
    ['/api/cards/', { card_id: 'TESTCARD01', name: 'Baer', content_type: 'folder', content_path: 'Hoerspiele' }],
    ['/api/cards/', { card_id: 'TESTCARD02', name: 'Hase', content_type: 'folder', content_path: 'Kinderlieder' }],
  ];
  for (const [path, body] of seeds) {
    const r = await api(path, { body, token });
    log.push(`Saat ${path} ${JSON.stringify(body).slice(0, 40)} -> ${r.status}`);
  }
}

// --- Browser ---------------------------------------------------------------
const browser = await starteBrowser();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
let page = await ctx.newPage();

// Ein Lesefeld vortaeuschen, damit auch die Figuren-Wege erreichbar sind.
await page.route('**/api/system/health', async (route) => {
  const res = await route.fetch();
  const body = await res.json().catch(() => null);
  if (!body) return route.fulfill({ response: res });
  body.rfid = { ...(body.rfid ?? {}), status: 'connected' };
  body.gyro = { ...(body.gyro ?? {}), status: 'connected' };
  route.fulfill({ response: res, body: JSON.stringify(body) });
});

const inventory = {};

async function record(stateName) {
  await wait(900);
  const controls = await page.evaluate(() => {
    const nodes = [...document.querySelectorAll('button, a[href], input, select, [role="button"], [role="switch"], [role="radio"]')];
    return nodes
      .filter((el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
      })
      .map((el) => {
        const r = el.getBoundingClientRect();
        // A linked <label> counts first: giving a field a real label instead
        // of leaning on its placeholder is an improvement, and must not read
        // as "the old control vanished".
        const linked = el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : null;
        const label = (el.innerText || linked?.textContent || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 40);
        return {
          kind: el.tagName.toLowerCase() + (el.getAttribute('type') ? ':' + el.getAttribute('type') : ''),
          label,
          role: el.getAttribute('role') || '',
          disabled: el.hasAttribute('disabled') || el.getAttribute('aria-disabled') === 'true',
          w: Math.round(r.width),
          h: Math.round(r.height),
        };
      });
  });
  inventory[stateName] = controls;
  await page.screenshot({ path: `${OUT}/${stateName}.png`, fullPage: true });
  log.push(`${stateName.padEnd(34)} ${String(controls.length).padStart(3)} Bedienelemente`);
}

async function go(path) {
  await page.goto(APP + path, { waitUntil: 'load' });
  await wait(1400);
}

async function clickText(pattern, { nth = 0 } = {}) {
  const loc = page.getByRole('button', { name: pattern }).nth(nth);
  if (await loc.count()) { await loc.click().catch(() => {}); return true; }
  return false;
}

if (WIZARD) {
  // Einrichtungs-Assistent Schritt fuer Schritt. Die Beschriftung des
  // Weiter-Knopfes wechselt je Schritt ("Ohne Tasten fortfahren",
  // "Uebernehmen", "Speichern"), darum eine Rangfolge statt eines festen
  // Namens. Die Schritt-Chips der Kopfzeile sind ausgenommen, sonst klickt
  // der Lauf auf einen deaktivierten Chip und wartet ewig.
  const CHIPS = ['Hardware', 'WLAN', 'Audio', 'Tasten', 'Figur', 'PIN', 'Notfall-WLAN', 'Fertig', ''];
  const WEITER = [/^Weiter$/, /^Speichern$/, /^Übernehmen$/, /fortfahren$/, /^Überspringen$/];

  async function aktionsknoepfe() {
    const alle = page.getByRole('button');
    const n = await alle.count();
    const raus = [];
    for (let i = 0; i < n; i++) {
      const el = alle.nth(i);
      const txt = (await el.innerText().catch(() => '')).trim();
      if (CHIPS.includes(txt)) continue;
      raus.push({ el, txt, enabled: await el.isEnabled().catch(() => false), visible: await el.isVisible().catch(() => false) });
    }
    return raus;
  }

  await go('/setup');
  for (let schritt = 0; schritt < 9; schritt++) {
    await record(`w${String(schritt).padStart(2, '0')}-assistent`);

    // Eingabefelder fuellen, damit der Schritt abschliessbar wird
    const felder = page.locator('input:visible');
    const anzahl = await felder.count();
    for (let i = 0; i < anzahl; i++) {
      const typ = await felder.nth(i).getAttribute('type').catch(() => '');
      if (typ === 'password' || typ === 'tel' || typ === 'number') {
        await felder.nth(i).fill(anzahl > 4 ? PARENT_PIN[i % 4] : 'TonadoTest2026').catch(() => {});
        await wait(120);
      }
    }

    let knoepfe = await aktionsknoepfe();
    const weiter = knoepfe.find((b) => /^Weiter$/.test(b.txt));
    if (weiter && !weiter.enabled) {
      const wahl = knoepfe.filter((b) => b.enabled && b.visible && !/^Zurück$/.test(b.txt) && !/^Weiter$/.test(b.txt));
      const ohne = wahl.find((b) => /[Oo]hne /.test(b.txt)) || wahl[0];
      if (ohne) { await ohne.el.click().catch(() => {}); await wait(1200); await record(`w${String(schritt).padStart(2, '0')}-assistent-wahl`); knoepfe = await aktionsknoepfe(); }
    }
    let geklickt = false;
    for (const muster of WEITER) {
      const treffer = knoepfe.find((b) => muster.test(b.txt) && b.enabled && b.visible);
      if (treffer) { await treffer.el.click().catch(() => {}); log.push(`Assistent: "${treffer.txt}"`); geklickt = true; break; }
    }
    if (!geklickt) { log.push('Assistent: kein Weiter mehr, Ende'); break; }
    await wait(1800);
  }
} else {

// 1 Player
await go('/'); await record('01-player');

// 2-9 Bibliothek: jeder Reiter zu, dann erster Eintrag aufgeklappt
for (const [tab, key] of [['Ordner', 'ordner'], ['Radio', 'radio'], ['Podcasts', 'podcasts'], ['Playlisten', 'playlisten']]) {
  await go('/library');
  // role 'radio', not 'button': the tab strip is a radiogroup (Segmented).
  // While this looked for a button it silently found none, never switched
  // tabs, and recorded the folder tab four times under four names -- so three
  // of the four library tabs had no net at all while the diff reported "no
  // regression". Hence the assertion below: a tab that does not switch has to
  // end the run, not quietly shrink what is being watched.
  let strip = page.getByRole('radio', { name: new RegExp('^' + tab) }).first();
  if (!(await strip.count())) {
    // A plain button, should the tab strip ever go back to being one.
    strip = page.getByRole('button', { name: new RegExp('^' + tab) }).first();
  }
  if (!(await strip.count())) {
    throw new Error(`Reiter "${tab}" nicht gefunden -- das Netz wuerde ihn nicht sehen.`);
  }
  await strip.click();
  await wait(1200);
  // Checked on whichever element was clicked, not only on the radio: the
  // whole point of this guard is that a tab which does not switch must end
  // the run instead of quietly recording the previous tab under a new name.
  const gewaehlt =
    (await strip.getAttribute('aria-checked')) === 'true' ||
    (await strip.getAttribute('aria-selected')) === 'true';
  if (!gewaehlt) {
    throw new Error(`Reiter "${tab}" liess sich nicht auswaehlen.`);
  }
  await record(`02-bibliothek-${key}-zu`);
  // Ersten Eintrag aufklappen (Chevron-Zeile)
  const row = page.locator('button[aria-expanded], [aria-label*="aufklappen"], .cursor-pointer').first();
  const chev = page.getByRole('button').filter({ hasNotText: /^(Ordner|Radio|Podcasts|Playlisten|A–Z|Neu zuerst|Spieldauer)$/ });
  const count = await chev.count();
  if (count > 2) { await chev.nth(count - 1).click().catch(() => {}); await wait(1200); }
  else if (await row.count()) { await row.click().catch(() => {}); await wait(1200); }
  await record(`03-bibliothek-${key}-auf`);
}

// 10-12 Figuren inkl. Modals
await go('/cards'); await record('04-figuren');
await page.getByRole('button', { name: /Bearbeiten|edit/i }).first().click().catch(() => {});
await record('05-figuren-bearbeiten');
await page.keyboard.press('Escape'); await wait(600);
await page.getByRole('button', { name: /L(ö|oe)schen/i }).first().click().catch(() => {});
await record('06-figuren-loeschen');
await page.keyboard.press('Escape'); await wait(600);

// 13 Assistent mit Lesefeld
await go('/cards/wizard'); await record('07-figuren-assistent');

// 14 Einstellungen abgemeldet
await go('/settings'); await record('08-einstellungen-abgemeldet');

// 15 Hilfe-Blatt
const help = page.getByRole('button', { name: /Hilfe|\?/ }).first();
if (await help.count()) { await help.click().catch(() => {}); await record('09-hilfe'); await page.keyboard.press('Escape'); await wait(500); }

// 16 Einstellungen angemeldet (in der Oberflaeche anmelden)
await go('/settings');
const pinField = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await pinField.count()) {
  await pinField.pressSequentially(PARENT_PIN);
  await clickText(/Anmelden/, { nth: 0 });
  await wait(2600);
}
await record('10-einstellungen-eltern');

// 17 Systemseite
await go('/settings/system'); await record('11-system');

// 18 Fehlerseite
await go('/gibtesnicht');
await record('14-fehlerseite');

// 19-20 Expertenbereich: frischer Kontext, sonst ist die Eltern-Anmeldung noch
// aktiv und das Anmeldefeld gar nicht da.
const expertCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
const expertPage = await expertCtx.newPage();
await expertPage.route('**/api/system/health', async (route) => {
  const res = await route.fetch();
  const body = await res.json().catch(() => null);
  if (!body) return route.fulfill({ response: res });
  body.rfid = { ...(body.rfid ?? {}), status: 'connected' };
  body.gyro = { ...(body.gyro ?? {}), status: 'connected' };
  route.fulfill({ response: res, body: JSON.stringify(body) });
});
const vorher = page;
page = expertPage;
await go('/settings');
const expertField = page.locator('input[type="password"], input[inputmode="numeric"]').first();
if (await expertField.count()) {
  await expertField.pressSequentially(EXPERT_PIN);
  await page.getByRole('button', { name: /Anmelden/ }).first().click().catch(() => {});
  await wait(2800);
}
await go('/settings/system');
await record('12-system-experte');

const kalib = page.getByRole('button', { name: /Kalibrierung starten|Gesten kalibrieren/i }).first();
if (await kalib.count()) { await kalib.click().catch(() => {}); await record('13-kalibrierung'); }
else log.push('Kalibrierung: Einstiegsknopf nicht gefunden');
page = vorher;

}

await browser.close();

// --- Auswertung ------------------------------------------------------------
const alle = Object.values(inventory).flat();
const eindeutig = new Set(alle.map((c) => `${c.kind}|${c.label}`));
writeFileSync(`${OUT}/inventory.json`, JSON.stringify(inventory, null, '\t'), 'utf8');

log.push('');
log.push(`Zustaende: ${Object.keys(inventory).length}`);
log.push(`Bedienelemente insgesamt gesehen: ${alle.length}`);
log.push(`davon unterscheidbar: ${eindeutig.size}`);
const zuKlein = alle.filter((c) => Math.min(c.w, c.h) > 0 && Math.min(c.w, c.h) < 24);
log.push(`unter 24 px Klickziel: ${zuKlein.length}`);
console.log(log.join('\n'));
