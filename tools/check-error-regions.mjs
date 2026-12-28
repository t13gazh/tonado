/**
 * Fehlermeldungen muessen angesagt werden und stehen bleiben.
 *
 * Zwei Befunde der UI-Pruefung vom 2026-12-19:
 *  - Das rote Band der Bibliothek war ein stilles <div> und loeschte sich nach
 *    5 s selbst. Wer in dem Moment nicht hinsah, erfuhr nie, dass die Aktion
 *    nicht stattgefunden hat.
 *  - Die Meldungszeile der Systemseite war immer blau, auch bei
 *    "fehlgeschlagen".
 *
 * Der Fehler wird hier echt erzeugt (die Box antwortet mit 500), nicht
 * gestellt: ein von Hand gesetzter Zustand beweist nichts ueber den Weg
 * dorthin.
 *
 * Aufruf (Vite auf 5199, Backend auf 8080). TONADO_PIN ist Pflicht: die
 * Systemseite ist nur angemeldet erreichbar, und ohne sie wird die Haelfte
 * der Proben nie ausgefuehrt.
 *   TONADO_PLAYWRIGHT=... TONADO_CHROMIUM=... TONADO_HEADLESS=1 \
 *     node tools/check-error-regions.mjs
 */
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

// Die Box antwortet auf die Ordnerliste mit einem Serverfehler.
await page.route('**/api/library/folders*', (route) =>
	route.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"kaputt"}' }),
);

await page.goto(APP + '/library', { waitUntil: 'load' });
await wait(2500);

// Nach dem Schliessen-Knopf gesucht, nicht einfach das erste role=alert: auf
// einer Box ohne Musikdienst steht darueber schon das Gesundheitsband, und der
// Lauf haette dessen Text geprueft statt den der fehlgeschlagenen Ladung.
const band = page
	.locator('[role="alert"]')
	.filter({ has: page.getByRole('button', { name: /Schlie(ß|ss)en/ }) })
	.first();
pruefe('Bibliothek: Fehlerband ist eine Live-Region (role=alert)', (await band.count()) > 0);
if (await band.count()) {
	const text = (await band.innerText()).trim();
	pruefe('Bibliothek: Fehlerband traegt Text', text.length > 0, text.slice(0, 60));
	// Das Band loeschte sich nach 5 s selbst.
	await wait(7000);
	pruefe('Bibliothek: Fehlerband steht nach 7 s noch', (await band.count()) > 0);
	// Und es laesst sich schliessen.
	const schliessen = band.getByRole('button').first();
	if (await schliessen.count()) {
		await schliessen.click();
		await wait(600);
		pruefe('Bibliothek: Fehlerband laesst sich schliessen', (await band.count()) === 0);
	} else {
		pruefe('Bibliothek: Fehlerband hat einen Schliessen-Knopf', false);
	}
}

// Systemseite: eine fehlgeschlagene Aktion darf nicht in derselben ruhigen
// blauen Zeile stehen wie "Sicherung erstellt". Probe: die Box weist das
// Zuruecksetzen des Assistenten ab.
const PIN = process.env.TONADO_PIN ?? '';
if (!PIN) {
	// Nicht stillschweigend ueberspringen: sonst endet der Lauf mit "ALLE
	// PRUEFUNGEN BESTANDEN", obwohl die Haelfte nie geprueft wurde.
	pruefe('System: TONADO_PIN gesetzt (sonst bleibt die Systemseite zu)', false);
} else {
	await page.unroute('**/api/library/folders*');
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
			await page.getByRole('button', { name: /^Anmelden/ }).last().click().catch(() => {});
			await wait(2000);
		}
	}
	await page.route('**/api/setup/reset*', (route) =>
		route.fulfill({ status: 403, contentType: 'application/json', body: '{"detail":"nein"}' }),
	);
	await page.goto(APP + '/settings/system', { waitUntil: 'load' });
	await wait(2500);
	const knopf = page.getByRole('button', { name: /Hardware neu einrichten/ }).first();
	if (await knopf.count()) {
		await knopf.click();
		await wait(1200);
		// Auf den Text der Meldung gefiltert, nicht auf "irgendein rotes Alarm-
		// Feld": die Systemseite zeigt darunter schon ein rotes Band, wenn der
		// Musikdienst fehlt — damit bestand die Probe auch ohne den Fix.
		const meldung = /Experten-PIN|zur(ü|ue)ckgesetzt werden/;
		// Zwei getrennte Fragen: steht die Meldung in einer Live-Region (damit
		// sie angesagt wird), und sieht man ihr an, dass es ein Fehlschlag war
		// (rote Flaeche statt des ruhigen Blaus der Erfolgsmeldung)?
		const region = page.locator('[role="status"], [role="alert"]').filter({ hasText: meldung });
		pruefe('System: abgewiesene Aktion steht in einer Live-Region', (await region.count()) > 0);
		const rot = page.locator('.text-red-400').filter({ hasText: meldung });
		const blau = page.locator('.text-blue-400').filter({ hasText: meldung });
		pruefe('System: sie ist rot gezeichnet', (await rot.count()) > 0);
		pruefe('System: und nicht mehr im ruhigen Blau', (await blau.count()) === 0);
	} else {
		// Auch das ist ein Fehlschlag, kein Hinweis: eine Probe, die nicht
		// laeuft, darf den Lauf nicht gruen lassen. TONADO_PIN muss die
		// Experten-PIN sein, sonst fehlt der Knopf.
		pruefe('System: "Hardware neu einrichten" sichtbar (Experten-PIN noetig)', false);
	}
}

await browser.close();
console.log(fehler === 0 ? '\nALLE PRUEFUNGEN BESTANDEN' : `\n${fehler} PRUEFUNG(EN) FEHLGESCHLAGEN`);
process.exit(fehler === 0 ? 0 : 1);
