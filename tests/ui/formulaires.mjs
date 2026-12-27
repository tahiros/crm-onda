// Formulaires : sur chaque écran atteignable, ouvre chaque formulaire, le remplit, le valide et vérifie que l'enregistrement aboutit.
// Un formulaire « aboutit » s'il se ferme sans message d'erreur après un appel accepté par le serveur.
// Un refus n'est admis que s'il figure dans refus_attendus.txt (règle de gestion que des valeurs d'essai ne peuvent pas satisfaire).
// Usage : node formulaires.mjs <url d'un serveur lancé avec CRM_DEBUG=1 sur une base jetable> <profil> [recenser | debut:nombre] [fichier de la liste des écrans]
import { chromium } from 'playwright';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
const ici = dirname(fileURLToPath(import.meta.url)), [url, profil = 'u6', mode = 'recenser', fichier = join(ici, `ecrans_formulaires_${profil}.txt`)] = process.argv.slice(2);
const ATTENDUS = readFileSync(join(ici, 'refus_attendus.txt'), 'utf8').split('\n').map(l => l.trim()).filter(l => l && !l.startsWith('#')).map(l => { const [a, m] = l.split(' :: '); return [new RegExp('^(' + a + ')$'), new RegExp(m)] });
const SAUF = /deconnexion|^profil$|changer-profil|reset|reinit|purg|imprimer|^entrer$|ses-fermer|^fermer$|^tableau$|^menu$|^notifs$|u-rev|hl-oubli|df-reinit|sec-perte/;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox', '--disable-background-networking', '--disable-component-update', '--disable-sync'] }), ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true }), p = await ctx.newPage();
let exc = [], appels = []; p.on('pageerror', e => exc.push(e.message)); p.on('dialog', d => d.dismiss().catch(() => { }));
p.on('response', r => { const q = r.request(); if (['POST', 'PATCH'].includes(q.method()) && r.url().includes('/api/')) appels.push([r.status(), r.url().split('/api/')[1]]) });
await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${profil}]`); await p.waitForSelector('.nav');
const ext = profil.startsWith('x'), va = async r => { await p.goto(`${url}/#/${r}`); await p.waitForTimeout(650) };

// ---------- 1. recensement des écrans : on suit les liens du menu et des pages, deux fiches au plus par type d'écran ----------
if (mode === 'recenser') {
  const motif = r => r.split('/').map((s, i) => i && /\d|^[A-Z]{1,3}-/.test(s) ? '*' : s).join('/'), vus = new Set(), parMotif = {}, file = ext ? ['portail/accueil'] : ['accueil'], out = [];
  while (file.length && out.length < 400) {
    const r = file.shift(); if (vus.has(r)) continue; vus.add(r); const m = motif(r); if ((parMotif[m] = (parMotif[m] || 0) + 1) > 2) continue;
    await va(r); out.push(r);
    const liens = await p.evaluate(() => [...document.querySelectorAll('.nav a[href^="#/"], main a[href^="#/"]')].map(a => decodeURIComponent(a.getAttribute('href').slice(2)).replace(/\/$/, '')));
    for (const l of liens) if (l && !vus.has(l) && !/^horsligne|^couverture/.test(l)) file.push(l)
  }
  writeFileSync(fichier, out.join('\n')); console.log(`${out.length} écrans recensés dans ${fichier}`); await b.close(); process.exit(0)
}

// ---------- 2. remplissage et validation de chaque formulaire ----------
const remplir = () => p.evaluate(() => {
  const dlg = document.querySelector('#modale .dlg'); if (!dlg) return []; const fichiers = [], alea = Math.random().toString(36).slice(2, 7);
  const jour = n => { const x = new Date(); x.setDate(x.getDate() + n); return new Date(x - x.getTimezoneOffset() * 6e4).toISOString() };
  const pose = (el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })) };
  const libelle = el => (el.closest('label')?.innerText || el.getAttribute('aria-label') || '').toLowerCase();
  for (const el of dlg.querySelectorAll('input, select, textarea')) {
    if (el.disabled || el.readOnly || el.type === 'hidden' || !el.offsetParent) continue; const n = (el.name || el.dataset.k || el.id || '').toLowerCase(), l = libelle(el), oblig = el.required || !!el.dataset.k || el.id === 'el-motif';
    if (el.tagName === 'SELECT') { if (el.value === '' && oblig) { const o = [...el.options].find(o => o.value !== ''); if (o) pose(el, o.value) } continue }
    if (el.type === 'checkbox') { if (!el.checked && /certifi|accept|confirm|j’ai lu|j'ai lu|atteste/.test(l)) el.click(); continue }   // une case d'engagement se coche ; les autres restent comme elles sont
    if (el.type === 'radio') { if (!dlg.querySelector(`input[type=radio][name="${el.name}"]:checked`)) el.click(); continue }
    if (el.type === 'file') { fichiers.push([el.name || el.id, el.accept || '']); continue }
    if (el.value !== '') continue;
    if (el.type === 'date') pose(el, jour(/fin|echeance|échéance|validit|limite|jusqu|expir|^au$/.test(n + l) ? 400 : /ouverture/.test(n + l) ? 430 : /debut|début|effet|depuis|^du$/.test(n + l) ? 5 : 10).slice(0, 10));
    else if (el.type === 'datetime-local') pose(el, jour(2).slice(0, 11) + '10:00');
    else if (el.type === 'number') { const mn = el.min !== '' ? +el.min : null, mx = el.max !== '' ? +el.max : null; let v = /taux|remise|proba|part|poids|pourcent|%/.test(n + l) ? 5 : /montant|loyer|prix|cible|mg|budget|minimum|surface|capacit|chiffre/.test(n + l) ? 100000 : /jour/.test(n + l) ? 1 : /note/.test(n + l) ? 4 : 3; if (mn != null && v < mn) v = mn; if (mx != null && v > mx) v = mx; pose(el, v) }
    else if (el.type === 'email' || /e-mail|courriel|email/.test(n + l)) { if (oblig) pose(el, `essai.${alea}@exemple.example`) }
    else if (el.type === 'tel') { if (oblig) pose(el, '0522000000') }
    else if (el.type === 'password') pose(el, 'Essai-Code-2026!');
    else if (el.tagName === 'TEXTAREA') { if (oblig || /texte|compte rendu|message|description|comment|bilan|motif/.test(n + l)) pose(el, 'Texte d’essai saisi par le contrôle automatique.') }
    else if (oblig || /motif|comment|objet|justif/.test(n + l)) pose(el, /ice/.test(n) ? '00' + String(Date.now()).slice(0, 13) : /^code$|^id$|^cle$|référence|reference/.test(n + l) ? 'ESSAI-' + alea.toUpperCase() : 'Essai automatique ' + alea)
  }
  if (/Proposer|brouillon/.test(dlg.querySelector('#fok, #el-ok')?.textContent || '')) {
    const champs = [...dlg.querySelectorAll('input:not([type=checkbox]):not([type=file]):not(#el-motif), textarea')].filter(el => el.offsetParent && !el.disabled && el.name !== '__motif' && el.name !== 'motif'), nb = champs.find(el => el.type === 'number' && el.value !== ''), tx = champs.find(el => (el.type === 'text' || el.tagName === 'TEXTAREA') && el.value !== '' && !/^[a-z0-9_.,: -]+$/.test(el.value)) || champs.find(el => el.type === 'text' && el.value !== '');
    if (nb) pose(nb, +nb.value + 1); else if (tx) pose(tx, tx.value + ' essai')
  }
  return fichiers
});
const etatDlg = () => p.evaluate(() => { const d = document.querySelector('#modale .dlg'); if (!d) return null; const er = [...d.querySelectorAll('.erreur')].find(e => !e.hidden && e.textContent.trim()); return { titre: d.querySelector('header h2')?.textContent || '', form: !!d.querySelector('#fok, #el-ok'), erreur: er ? er.textContent.trim() : '', texte: d.innerText } });
const PDF = Buffer.from('%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Count 0/Kids[]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF'), PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==', 'base64');
const ecrans = readFileSync(fichier, 'utf8').split('\n').filter(Boolean), [debut, nombre] = mode.split(':').map(Number), lot = ecrans.slice(debut, debut + nombre), memo = join(ici, `.formulaires_vus_${profil}.json`), vus = new Set(existsSync(memo) && debut ? JSON.parse(readFileSync(memo, 'utf8')) : []);
let n = 0, okN = 0, ko = 0; const refus = [], locaux = [];
for (const r of lot) {
  await va(r);
  const boutons = await p.evaluate(() => [...document.querySelectorAll('main [data-a]')].filter(e => e.offsetParent && !e.disabled).map(e => ({ a: e.dataset.a, l: e.textContent.trim().slice(0, 40), v: Object.entries(e.dataset).filter(([k, x]) => !['a', 'id', 'i', 'index', 'lien', 'libelle', 'compte', 'c', 'v', 'l'].includes(k) && !/\d/.test(x) && x.length < 25).map(([k, x]) => k + '=' + x).sort().join('~') })));
  const ecranType = r.split('/').map((s, i) => i && /\d|^[A-Z]{1,3}-/.test(s) ? '*' : s).join('/');
  for (const bt of boutons) {
    // Chaque fiche recensée est essayée : un bouton peut dépendre de l'état de la fiche. PAR_TYPE=1 : une seule fiche par type d'écran, plus rapide.
    const cle = `${process.env.PAR_TYPE ? ecranType : r}|${bt.a}|${bt.v}`; if (SAUF.test(bt.a) || vus.has(cle)) continue; vus.add(cle);
    await va(r); exc = []; appels = [];
    const el = await p.evaluateHandle(({ a, v }) => [...document.querySelectorAll('main [data-a]')].find(e => e.offsetParent && !e.disabled && e.dataset.a === a && Object.entries(e.dataset).filter(([k, x]) => !['a', 'id', 'i', 'index', 'lien', 'libelle', 'compte', 'c', 'v', 'l'].includes(k) && !/\d/.test(x) && x.length < 25).map(([k, x]) => k + '=' + x).sort().join('~') === v) || null, bt); if (!el.asElement()) continue;
    await el.asElement().click({ timeout: 3000 }).catch(() => { }); await p.waitForTimeout(500);
    let d = await etatDlg(); if (!d?.form) { await p.keyboard.press('Escape'); await p.evaluate(() => { document.getElementById('modale').innerHTML = ''; document.querySelectorAll('.toast').forEach(t => t.remove()) }); continue }
    n++; let issue = '', titre = d.titre, varie = 0;
    for (let tour = 0; tour < 6 && d?.form; tour++) {
      const fichiers = await remplir();
      for (const [nom, accept] of fichiers) await p.setInputFiles(`#modale .dlg input[type=file][name="${nom}"], #modale .dlg input[type=file]#${nom || 'x'}`, /csv/.test(accept) ? { name: 'essai.csv', mimeType: 'text/csv', buffer: Buffer.from('nom;secteur\nEssai;Restauration') } : /image/.test(accept) && !/pdf/.test(accept) ? { name: 'essai.png', mimeType: 'image/png', buffer: PNG } : { name: 'essai.pdf', mimeType: 'application/pdf', buffer: PDF }).catch(() => { });
      const marque = await p.evaluate(() => { const d = document.querySelector('#modale .dlg'); d.dataset.essai = '1'; return true });
      await p.click('#modale #fok, #modale #el-ok', { timeout: 4000 }).catch(() => { }); await p.waitForTimeout(900);
      d = await etatDlg(); const meme = d && await p.evaluate(() => document.querySelector('#modale .dlg')?.dataset.essai === '1');
      if (d?.erreur && varie < 2) {   // deux autres essais avec d'autres choix : le premier peut buter sur une fiche déjà liée, ou sur deux listes réglées sur la même valeur
        varie++; await p.evaluate(tour => { [...document.querySelectorAll('#modale .dlg select')].filter(el => el.offsetParent && !el.disabled && [...el.options].filter(o => o.value !== '').length > 2).forEach((el, i) => { const o = [...el.options].filter(o => o.value !== ''); el.value = (tour === 2 && i === 0 ? o[0] : o.at(-1)).value; el.dispatchEvent(new Event('change', { bubbles: true })) }) }, varie); continue
      }
      if (d?.erreur) { issue = d.erreur; break }
      if (meme) { issue = 'le formulaire reste ouvert sans message'; break }
    }
    const rouge = (await p.locator('.toast.r').allTextContents()).join(' | '), err5 = appels.filter(x => x[0] >= 500), ok2 = appels.filter(x => x[0] < 300), refuse = appels.filter(x => x[0] >= 400 && x[0] < 500);
    if (!issue && refuse.length && !ok2.length) issue = rouge || 'refus du serveur : ' + refuse.map(x => x.join(' ')).join(', ');
    const ligne = `[${r}] « ${bt.l} » (${bt.a}) → « ${titre.slice(0, 50)} »`;
    if (exc.length || err5.length) { ko++; console.log(`KO ${ligne} : ${exc.join(' ; ') || 'erreur du serveur ' + err5.map(x => x.join(' ')).join(', ')}`) }
    else if (issue) { const admis = ATTENDUS.some(([a, m]) => a.test(bt.a) && m.test(issue)); if (admis) refus.push(`${ligne} : ${issue.slice(0, 140)}`); else { ko++; console.log(`KO ${ligne} : ${issue.slice(0, 200)}`) } }
    else if (!ok2.length) locaux.push(ligne)
    else okN++;
    if (process.env.DETAIL && !issue) console.log(`ok ${ligne} : ${ok2.map(x => x[1]).join(', ').slice(0, 80)}`);
    await p.keyboard.press('Escape'); await p.evaluate(() => { document.getElementById('modale').innerHTML = ''; document.querySelectorAll('.toast').forEach(t => t.remove()) })
  }
}
writeFileSync(memo, JSON.stringify([...vus]));
for (const v of refus) console.log('REFUS ADMIS', v); for (const v of locaux) console.log('SANS APPEL', v);
await b.close(); console.log(`écrans ${debut} à ${debut + lot.length - 1} sur ${ecrans.length} : ${n} formulaires validés, ${okN} enregistrés, ${refus.length} refus admis, ${locaux.length} sans appel au serveur, KO ${ko}`); process.exit(ko ? 1 : 0);
