// Contrôle d'accessibilité automatisé (WCAG 2.1 AA, partie vérifiable par programme) : noms accessibles, contrastes, cibles tactiles, titres, langue.
// Usage : node accessibilite.mjs <url> <profil> <largeur> ecran,ecran…
import { chromium } from 'playwright';
const [url, profil = 'u6', larg = '1440', liste] = process.argv.slice(2); let ko = 0; const vus = new Set();
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] }), p = await (await b.newContext({ viewport: { width: +larg, height: 900 } })).newPage();
await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${profil}]`); await p.waitForSelector('.nav');
const audit = mobile => {
  const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4 }); return .2126 * r + .7152 * g + .0722 * b }, rgba = s => { const m = s.match(/[\d.]+/g).map(Number); return m.length > 3 ? m : [...m, 1] };
  const fond = el => { let c = [255, 255, 255]; const pile = []; for (let e = el; e; e = e.parentElement) { const g = getComputedStyle(e); if (g.backgroundImage !== 'none') return null; const q = rgba(g.backgroundColor); if (q[3] > 0) { pile.push(q); if (q[3] === 1) break } } for (const q of pile.reverse()) c = c.map((v, i) => q[i] * q[3] + v * (1 - q[3])); return c };
  const visible = e => { const r = e.getBoundingClientRect(), g = getComputedStyle(e); return r.width > 0 && r.height > 0 && g.visibility !== 'hidden' && g.display !== 'none' && !e.closest('[hidden]') };
  const out = [], zone = document.querySelector('#modale .dlg') || document.body;
  for (const e of zone.querySelectorAll('input:not([type=hidden]),select,textarea')) { if (!visible(e)) continue; const n = e.getAttribute('aria-label') || e.getAttribute('title') || (e.id && document.querySelector(`label[for="${CSS.escape(e.id)}"]`)?.textContent) || e.closest('label')?.textContent || (e.getAttribute('aria-labelledby') && document.getElementById(e.getAttribute('aria-labelledby'))?.textContent); if (!n || !n.trim()) out.push(['nom', `champ sans libellé : ${e.tagName.toLowerCase()}${e.id ? '#' + e.id : ''}[${e.name || e.dataset.k || ''}]`]) }
  for (const e of zone.querySelectorAll('button,a[href],[role=button]')) { if (!visible(e)) continue; const n = (e.getAttribute('aria-label') || e.textContent || e.getAttribute('title') || '').trim(); if (!n) out.push(['nom', `commande sans nom : ${e.outerHTML.slice(0, 90)}`]); if (mobile) { const r = e.getBoundingClientRect(); if ((r.height < 24 || r.width < 24) && !e.closest('p,li small,td small,small,svg'))   /* liens dans une phrase et points de la carte : exception d'espacement du critère 2.5.8, la liste sous la carte offre la même navigation */ out.push(['cible', `cible de ${Math.round(r.width)}×${Math.round(r.height)} px : ${n.slice(0, 40)}`]) } }
  for (const e of zone.querySelectorAll('svg')) { if (!visible(e) || e.closest('button,a,[aria-hidden=true]') || e.getAttribute('aria-hidden') === 'true') continue; if (!(e.getAttribute('aria-label') || e.querySelector('title') || e.getAttribute('role') === 'presentation')) out.push(['nom', `graphique sans description : svg.${e.getAttribute('class') || ''}`]) }
  const w = document.createTreeWalker(zone, NodeFilter.SHOW_TEXT); let t;
  while ((t = w.nextNode())) { const e = t.parentElement; if (!t.textContent.trim() || !e || !visible(e) || e.closest('svg,option,[aria-hidden=true]')) continue; const g = getComputedStyle(e), f = rgba(g.color), bg = fond(e); if (!bg || f[3] === 0) continue; const fg = f.slice(0, 3).map((v, i) => v * f[3] + bg[i] * (1 - f[3])), a = lum(fg), c = lum(bg), r = (Math.max(a, c) + .05) / (Math.min(a, c) + .05), px = parseFloat(g.fontSize), gros = px >= 24 || (px >= 18.66 && +g.fontWeight >= 700); if (r < (gros ? 3 : 4.5) && !e.closest('[disabled]')) out.push(['contraste', `${r.toFixed(2)}:1 ${g.color} sur rgb(${bg.map(Math.round).join(',')}) : ${e.tagName.toLowerCase()}.${(e.className || '').toString().slice(0, 30)} « ${t.textContent.trim().slice(0, 30)} »`]) }
  if (!document.documentElement.lang) out.push(['langue', 'attribut lang absent']);
  if (!document.querySelector('h1')) out.push(['titres', 'aucun titre de niveau 1']);
  return out
};
for (const brut of liste.split(',')) {
  const [r, bouton] = brut.split('>'); await p.goto(`${url}/#/${r}`); await p.waitForTimeout(1100);
  if (process.env.AUTOTEST) await p.evaluate(() => document.querySelector('main').insertAdjacentHTML('beforeend', '<input id="sans-nom"><p style="color:#bbb;background:#fff">Texte pâle</p><button type="button" style="width:12px;height:12px;padding:0;min-height:0">x</button>'));
  if (bouton) { await p.locator(`main button:has-text("${bouton}")`).first().click().catch(() => { }); await p.waitForTimeout(500) }
  for (const [k, m] of await p.evaluate(audit, +larg < 600)) { const cle = k + '|' + m.replace(/« .* »/, '').replace(/\d+×\d+/, ''); if (vus.has(cle)) continue; vus.add(cle); ko++; console.log(`${k.toUpperCase()} [${brut}] ${m}`) }
  if (bouton) await p.keyboard.press('Escape')
}
await b.close(); console.log('KO', ko); process.exit(ko ? 1 : 0);
