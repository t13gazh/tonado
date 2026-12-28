import { starteBrowser } from './browser.mjs';

const APP = process.env.TONADO_APP ?? 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let fehler = 0;
function pruefe(name, ok, detail) {
  console.log((ok ? 'OK   ' : 'FEHL ') + name + (detail ? '  -> ' + detail : ''));
  if (!ok) fehler++;
}

const browser = await starteBrowser();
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

// Anmelden, falls eine Eltern-PIN gesetzt ist: sonst faengt das Anmelde-Blatt
// jeden Klick auf "Neuer Ordner" ab und die Formulare gehen nie auf.
// PIN aus TONADO_PIN, sonst wird der Schritt uebersprungen.
const PIN = process.env.TONADO_PIN ?? '';
if (PIN) {
  await page.goto(APP + '/settings', { waitUntil: 'load' });
  await wait(1800);
  const anmelden = page.getByRole('button', { name: /^Anmelden/ }).first();
  if (await anmelden.count()) {
    await anmelden.click().catch(() => {});
    await wait(800);
    const feld = page.locator('input[type="password"], input[inputmode="numeric"]').first();
    if (await feld.count()) {
      await feld.pressSequentially(PIN);
      await wait(200);
      const absenden = page.getByRole('button', { name: /^Anmelden/ }).last();
      await absenden.click().catch(() => {});
      await wait(2000);
    }
  }
}

// Bibliothek: jeder Reiter, jedes Anlegen-Formular geoeffnet. Die vier Reiter
// trugen ihre Feldnamen frueher nur im Platzhalter -- der verschwindet beim
// ersten Tastendruck und ist kein zugaenglicher Name. Ein Reiter, der sich
// nicht auswaehlen laesst, beendet den Lauf: sonst pruefte das Netz viermal
// denselben Reiter und meldete trotzdem "bestanden"
// (gleiche Falle wie in tools/ui-inventory.mjs).
const REITER = [
  ['Ordner', /Neuer Ordner/],
  ['Radio', /Sender hinzuf(ü|ue)gen/],
  ['Podcasts', /Podcast hinzuf(ü|ue)gen/],
  ['Playlisten', /Neue Playlist/],
];
for (const [reiter, anlegen] of REITER) {
  await page.goto(APP + '/library', { waitUntil: 'load' });
  await wait(1500);
  let strip = page.getByRole('radio', { name: new RegExp('^' + reiter) }).first();
  if (!(await strip.count())) {
    strip = page.getByRole('button', { name: new RegExp('^' + reiter) }).first();
  }
  if (!(await strip.count())) {
    console.log(`FEHL Reiter "${reiter}" nicht gefunden`);
    fehler++;
    continue;
  }
  await strip.click();
  await wait(1000);
  const gewaehlt =
    (await strip.getAttribute('aria-checked')) === 'true' ||
    (await strip.getAttribute('aria-selected')) === 'true';
  if (!gewaehlt) {
    console.log(`FEHL Reiter "${reiter}" liess sich nicht auswaehlen`);
    fehler++;
    continue;
  }
  const knopf = page.getByRole('button', { name: anlegen }).first();
  if (!(await knopf.count())) {
    console.log(`FEHL Reiter "${reiter}": Anlegen-Knopf nicht gefunden`);
    fehler++;
    continue;
  }
  await knopf.click();
  await wait(900);
  const n = await felderPruefen(`Bibliothek ${reiter}`);
  pruefe(`Bibliothek ${reiter}: Formular zeigt Felder`, n > 0);
}

// Blockierende Formularfehler gehoeren ans Feld, nicht nur in das Hinweisband
// der Seite (das sich nach 5 s selbst loescht). Probe: Sender-Formular leer
// abschicken -- danach muss das Namensfeld als fehlerhaft markiert sein und
// eine Meldung daneben stehen.
await page.goto(APP + '/library', { waitUntil: 'load' });
await wait(1500);
// Jeder Schritt meldet sich, wenn er nicht geht: ein stilles "nicht gefunden"
// haette den Lauf mit "ALLE PRUEFUNGEN BESTANDEN" enden lassen, ohne dass
// irgendetwas geprueft wurde.
const radioReiter = page.getByRole('radio', { name: /^Radio/ }).first();
if (!(await radioReiter.count())) {
  pruefe('Radio-Reiter fuer die Fehlerprobe gefunden', false);
} else {
  await radioReiter.click();
  await wait(900);
  const anlegenKnopf = page.getByRole('button', { name: /Sender hinzuf(ü|ue)gen/ }).first();
  if (!(await anlegenKnopf.count())) {
    pruefe('Anlegen-Knopf fuer die Fehlerprobe gefunden', false, 'Anmelde-Blatt im Weg? TONADO_PIN setzen');
  } else {
    await anlegenKnopf.click();
    await wait(800);
    await page.getByRole('button', { name: /^Speichern$/ }).first().click().catch(() => {});
    await wait(700);
    const feld = page.locator('#radio-name');
    // Erst auf Vorhandensein pruefen: getAttribute auf einem fehlenden Feld
    // laeuft 30 s in den Timeout und beendet das Skript ohne Ergebniszeile.
    if ((await feld.count()) === 0) {
      pruefe('Radio: das Namensfeld ist da', false, 'Formular hat sich nicht geoeffnet');
    } else {
      const markiert = (await feld.getAttribute('aria-invalid')) === 'true';
      const beschrieben = (await feld.getAttribute('aria-describedby')) ?? '';
      // aria-describedby darf mehrere Kennungen tragen (Hinweis + Fehler);
      // gesucht wird die, hinter der wirklich ein Element steht.
      let meldung = 0;
      for (const kennung of beschrieben.split(/\s+/).filter(Boolean)) {
        meldung += await page.locator(`[id="${kennung}"]`).count();
      }
      pruefe('Radio: leeres Formular markiert das Namensfeld', markiert);
      pruefe('Radio: Fehlermeldung steht am Feld', meldung > 0, beschrieben || 'kein aria-describedby');
    }
  }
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
