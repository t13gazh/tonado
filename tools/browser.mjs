/**
 * Finds a Playwright browser for the checking tools.
 *
 * These tools drive a real browser, which the project does not ship: the
 * frontend has no test setup and adding one for five scripts would be a bigger
 * dependency than the scripts are worth. So they look for an installation that
 * already exists and say clearly what is missing when none does.
 *
 * Earlier versions imported playwright-core from one developer's absolute path
 * and launched a pinned Chromium build by file name. That works on exactly one
 * machine, and the path was written into a public repository.
 *
 * Order of resolution:
 *   1. TONADO_PLAYWRIGHT   path to a playwright-core (or playwright) module
 *   2. a normal import     when it is installed somewhere node can find it
 *
 * The browser binary:
 *   1. TONADO_CHROMIUM     path to a chrome/chromium executable
 *   2. whatever Playwright picks by itself
 */
import { existsSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { homedir } from 'node:os';
import { pathToFileURL } from 'node:url';

async function ladeChromium() {
	const explizit = process.env.TONADO_PLAYWRIGHT;
	if (explizit) {
		if (!existsSync(explizit)) {
			console.error(`TONADO_PLAYWRIGHT zeigt auf nichts: ${explizit}`);
			process.exit(2);
		}
		const url = explizit.startsWith('file:') ? explizit : pathToFileURL(explizit).href;
		return (await import(url)).chromium;
	}
	try {
		return (await import('playwright-core')).chromium;
	} catch {
		try {
			return (await import('playwright')).chromium;
		} catch {
			console.error(
				[
					'Playwright nicht gefunden.',
					'',
					'Diese Pruefung braucht einen Browser.',
					'',
					'Das Repo hat keine package.json im Wurzelverzeichnis, ein npm-Install',
					'hier wuerde also nichts aufloesen. Entweder in web/ installieren:',
					'  cd web && npm i -D playwright-core',
					'oder auf eine vorhandene Installation zeigen:',
					'  TONADO_PLAYWRIGHT=/pfad/zu/playwright-core/index.mjs node tools/<skript>.mjs',
				].join('\n'),
			);
			process.exit(2);
		}
	}
}

/** Sucht eine installierte Chromium-Binaerdatei, ohne eine Version festzuschreiben. */
function findeChromium() {
	if (process.env.TONADO_CHROMIUM) {
		if (!existsSync(process.env.TONADO_CHROMIUM)) {
			console.error(`TONADO_CHROMIUM zeigt auf nichts: ${process.env.TONADO_CHROMIUM}`);
			process.exit(2);
		}
		return process.env.TONADO_CHROMIUM;
	}

	// Playwright legt seine Browser je nach Betriebssystem hier ab.
	const kandidaten = [
		join(homedir(), 'AppData', 'Local', 'ms-playwright'),
		join(homedir(), '.cache', 'ms-playwright'),
		join(homedir(), 'Library', 'Caches', 'ms-playwright'),
	].filter(existsSync);

	for (const wurzel of kandidaten) {
		// Absteigend nach Versionsnummer, nicht in Verzeichnisreihenfolge: die
		// ist lexikografisch, dort gewinnt chromium-1091 gegen chromium-1208.
		// Dass eine Nummer existiert, heisst aber nicht, dass die Binaerdatei da
		// ist -- es liegen leere Ordner herum. Also absteigend suchen und den
		// ersten nehmen, der wirklich eine Datei hat.
		const nummer = (name) => Number(name.replace(/[^0-9]/g, '')) || 0;
		const eintraege = readdirSync(wurzel)
			.filter((e) => e.startsWith('chromium-'))
			.sort((a, b) => nummer(b) - nummer(a));
		for (const eintrag of eintraege) {
			for (const rel of [
				join('chrome-win64', 'chrome.exe'),
				join('chrome-win', 'chrome.exe'),
				join('chrome-linux', 'chrome'),
				join('chrome-mac', 'Chromium.app', 'Contents', 'MacOS', 'Chromium'),
			]) {
				const pfad = join(wurzel, eintrag, rel);
				if (existsSync(pfad)) return pfad;
			}
		}
	}
	return undefined; // Playwright entscheidet selbst.
}

/**
 * Startet einen Browser.
 *
 * Standardmaessig sichtbar: auf dieser Entwicklungsmaschine wurde gemessen,
 * dass synthetische Klicks im unsichtbaren Modus unzuverlaessig ankommen, was
 * zu falschen Befunden fuehrt. TONADO_HEADLESS=1 schaltet um.
 */
export async function starteBrowser(optionen = {}) {
	const chromium = await ladeChromium();
	const executablePath = findeChromium();
	return chromium.launch({
		headless: process.env.TONADO_HEADLESS === '1',
		...(executablePath ? { executablePath } : {}),
		...optionen,
	});
}
