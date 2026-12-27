// Exploration : sur chaque écran, déclenche une fois chaque commande visible (bouton d'action), puis vérifie qu'aucune erreur de script,
// aucune erreur inattendue du serveur ni aucune valeur vide (« undefined », « NaN ») n'apparaît à l'écran ou dans le dialogue ouvert.
// Usage : node exploration.mjs <url d'un serveur lancé avec CRM_DEBUG=1 sur une base jetable> <profil> ecran,ecran…
import { chromium } from 'playwright';
const [url, profil = 'u6', liste] = process.argv.slice(2); let ko = 0, n = 0; const vus = new Set(), rouges = new Map();
const SAUF = /deconnexion|profil|reset|reinit|restaur|purg|imprimer|^entrer$|ses-fermer|^fermer$|tableau/;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] }), ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true }), p = await ctx.newPage();
let exc = []; p.on('pageerror', e => exc.push(e.message)); p.on('dialog', d => d.dismiss().catch(() => { }));
await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${profil}]`); await p.waitForSelector('.nav');
const base = profil.startsWith('x') ? 'portail/' : '';
for (const r of liste.split(',')) {
  await p.goto(`${url}/#/${r}`); await p.waitForTimeout(900);
  const actions = await p.evaluate(() => [...new Set([...document.querySelectorAll('main [data-a]')].filter(e => e.offsetParent && !e.disabled).map(e => e.dataset.a))]);
  for (const a of actions) {
    if (SAUF.test(a) || vus.has((base ? r : r.split('/')[0]) + '|' + a)) continue; vus.add((base ? r : r.split('/')[0]) + '|' + a); n++;
    await p.goto(`${url}/#/${r}`); await p.waitForTimeout(500); exc = [];
    const bt = p.locator(`main [data-a="${a}"]`).first(); if (!(await bt.count()) || !(await bt.isVisible().catch(() => false))) continue;
    const nom = ((await bt.textContent()) || '').trim().slice(0, 40); await bt.click({ timeout: 3000 }).catch(() => { }); await p.waitForTimeout(650);
    const e = await p.evaluate(() => ({ dlg: document.querySelector('#modale .dlg')?.innerText || '', rouge: [...document.querySelectorAll('.toast.r,.toast.erreur')].map(t => t.textContent).join(' | '), casse: document.querySelector('main .note.r')?.textContent.includes('pas pu s’afficher') ? document.querySelector('main .note.r').textContent : '', vide: /undefined|NaN|\[object Object\]/.test(document.querySelector('main')?.innerText || '') }));
    const pb = [exc.length && 'exception : ' + exc.join(' ; '), /undefined|NaN|\[object Object\]/.test(e.dlg) && 'valeur vide dans le dialogue : ' + e.dlg.match(/.{0,40}(undefined|NaN|\[object Object\]).{0,30}/)[0].replace(/\n/g, ' '), e.casse && 'écran cassé : ' + e.casse, e.vide && 'valeur vide à l’écran', /Données incomplètes|Erreur du serveur|introuvable|Cannot read|is not a function|is not defined/.test(e.rouge) && 'erreur du serveur : ' + e.rouge].filter(Boolean);
    if (process.env.TITRES) console.log(`TITRE [${r}] « ${nom} » → ${e.dlg ? '« ' + e.dlg.split('\n')[0].slice(0, 60) + ' »' : (await p.locator('.toast').allTextContents()).join(' | ').slice(0, 60) || (p.url().includes('#/' + r) ? 'sans dialogue' : 'ouvre ' + p.url().split('#/')[1])}`);
    if (pb.length) { ko++; console.log(`KO [${r}] « ${nom} » (${a}) : ${pb.join(' ; ').slice(0, 260)}`) } else if (e.rouge) rouges.set(a, `[${r}] « ${nom} » : ${e.rouge.slice(0, 120)}`);
    await p.keyboard.press('Escape'); await p.evaluate(() => document.querySelectorAll('.toast').forEach(t => t.remove())); if (!p.url().includes('#/' + base)) await p.goto(`${url}/#/${r}`)
  }
}
for (const v of rouges.values()) console.log('REFUS', v);
await b.close(); console.log(`${n} commandes déclenchées, KO ${ko}`); process.exit(ko ? 1 : 0);
