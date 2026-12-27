// Capture quelques écrans pour les regarder. Usage : node apercu.mjs <url> <dossier> ecran,ecran… [largeur]
import { chromium } from 'playwright';
const [url, dossier, liste, largeur = '1440'] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] }), p = await (await b.newContext({ viewport: { width: +largeur, height: 900 } })).newPage();
await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${process.env.PROFIL || 'u6'}]`); await p.waitForSelector('.nav');
for (const r of liste.split(',')) { await p.goto(`${url}/#/${r}`); await p.waitForTimeout(1100); await p.screenshot({ path: `${dossier}/${r.replace(/\W+/g, '_')}_${largeur}.png`, fullPage: true }) }
await b.close();
