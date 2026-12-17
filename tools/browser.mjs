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
					'Diese Pruefung braucht einen Browser. Entweder:',
					'  npm i -D playwright-core          (im Projekt)',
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
	if (process.env.TONADO_CHROMIUM) return process.env.TONADO_CHROMIUM;

	// Playwright legt seine Browser je nach Betriebssystem hier ab.
	const kandidaten = [
		join(homedir(), 'AppData', 'Local', 'ms-playwright'),
		join(homedir(), '.cache', 'ms-playwright'),
		join(homedir(), 'Library', 'Caches', 'ms-playwright'),
	].filter(existsSync);

	for (const wurzel of kandidaten) {
		// Nicht die hoechste Nummer nehmen: dort liegt gelegentlich ein leerer
		// Ordner neben der vollstaendigen Installation.
		for (const eintrag of readdirSync(wurzel)) {
			if (!eintrag.startsWith('chromium-')) continue;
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
