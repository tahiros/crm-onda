// Vérifie que les blocs chargés après coup s'affichent sans erreur sur une liste d'écrans.
// Usage : node blocs.mjs <url> ecran,ecran…
import { chromium } from 'playwright';
const [url, liste] = process.argv.slice(2); let ko = 0;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] }), p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
p.on('pageerror', e => { ko++; console.log('KO exception', e.message) });
await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${process.env.PROFIL || 'u6'}]`); await p.waitForSelector('.nav');
// Un écran peut être suivi de « =texte » : le texte doit alors figurer à l'écran.
for (const brut of liste.split(',')) {
  const [r, attendu] = brut.split('=');
  await p.goto(`${url}/#/${r}`); await p.waitForTimeout(900);
  const e = await p.evaluate(() => ({ err: [...document.querySelectorAll('main .note.r')].map(x => x.textContent.slice(0, 160)), attente: [...document.querySelectorAll('main .c')].filter(x => /^(Calcul|Recherche|Chargement)…?/.test(x.textContent.trim()) && x.textContent.trim().length < 40).length, undef: /undefined|NaN|\[object Object\]/.test(document.querySelector('main').innerText) }));
  if (e.err.length || e.attente || e.undef) { ko++; console.log('KO', r, JSON.stringify(e)) }
  if (attendu && !(await p.textContent('main')).includes(attendu)) { ko++; console.log('KO', r, 'texte attendu absent :', attendu) }
}
await b.close(); console.log('KO', ko); process.exit(ko ? 1 : 0);
