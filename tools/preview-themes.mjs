import { chromium } from 'file:///C:/Users/herrkraft/Repos/lightcraft/node_modules/playwright-core/index.mjs';

const EXE = 'C:/Users/herrkraft/AppData/Local/ms-playwright/chromium-1208/chrome-win64/chrome.exe';
const SHOTS = process.argv[2];
const APP = 'http://localhost:5199';
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const log = [];

const THEMES = {
  heute: null,
  'a-lagerfeuer': {
    '--color-primary': '#b4571d', '--color-primary-light': '#d1762f', '--color-primary-dark': '#8f4414',
    '--color-surface': '#1a1512', '--color-surface-light': '#261f19', '--color-surface-lighter': '#3a3025',
    '--color-text': '#f2e9df', '--color-text-muted': '#b3a496', '--color-accent': '#e8b04b',
  },
  'b-daemmerung': {
    '--color-primary': '#b54a3c', '--color-primary-light': '#d06552', '--color-primary-dark': '#8f3a2e',
    '--color-surface': '#1d1619', '--color-surface-light': '#2b2126', '--color-surface-lighter': '#3e3036',
    '--color-text': '#f3e8ea', '--color-text-muted': '#b5a1a7', '--color-accent': '#e0a054',
  },
  'c-waldnacht': {
    '--color-primary': '#8a6a1f', '--color-primary-light': '#a8842f', '--color-primary-dark': '#6b5116',
    '--color-surface': '#171a14', '--color-surface-light': '#222619', '--color-surface-lighter': '#333a28',
    '--color-text': '#ece9df', '--color-text-muted': '#a3a894', '--color-accent': '#9fc45f',
  },
};

function cssFor(theme) {
  const body = Object.entries(theme).map(([k, v]) => '  ' + k + ': ' + v + ' !important;').join('\n');
  return ':root, html, body {\n' + body + '\n}';
}

const browser = await chromium.launch({ executablePath: EXE, headless: false });
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
const page = await ctx.newPage();

const VIEWS = [['player', '/'], ['bibliothek', '/library'], ['figuren', '/cards'], ['einstellungen', '/settings']];

// Einmal pruefen, ob die Utilities ueberhaupt ueber Variablen laufen.
await page.goto(APP + '/', { waitUntil: 'load' });
await wait(1500);
const probe = await page.evaluate(() => {
  const root = getComputedStyle(document.documentElement);
  return { tokenDefiniert: root.getPropertyValue('--color-primary').trim(), bodyBg: getComputedStyle(document.body).backgroundColor };
});
log.push('PROBE token=' + (probe.tokenDefiniert || '(keins)') + '  body-bg=' + probe.bodyBg);

for (const [name, theme] of Object.entries(THEMES)) {
  for (const [viewName, path] of VIEWS) {
    await page.goto(APP + path, { waitUntil: 'load' });
    await wait(1400);
    if (theme) await page.addStyleTag({ content: cssFor(theme) });
    await wait(500);
    const bg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    await page.screenshot({ path: SHOTS + '/' + name + '--' + viewName + '.png', fullPage: true });
    log.push('SHOT ' + name + '--' + viewName + '  body-bg=' + bg);
  }
}

await browser.close();
console.log(log.join('\n'));
