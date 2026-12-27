// Affiche le texte d'un écran, pour vérifier son contenu. Usage : node texte.mjs <url> <ecran> [profil] [bouton à cliquer avant lecture]
import { chromium } from 'playwright';
const [url, r, uid = 'u6', clic] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] }), p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${uid}]`); await p.waitForSelector('.nav'); await p.goto(`${url}/#/${r}`); await p.waitForTimeout(1200);
if (clic) { await p.click(`button:has-text("${clic}")`); await p.waitForTimeout(900) }
console.log((await p.evaluate(() => (document.querySelector('.dlg') || document.querySelector('main')).innerText)).replace(/\n{2,}/g, '\n')); await b.close();
