// Parcours d'écran de la carte du réseau (A9) : du réseau à l'aéroport, puis au concessionnaire.
// Chaque valeur lue à l'écran est comparée à ce que le serveur calcule.
// Usage : node parcours_carte.mjs <url d'un serveur en mode démonstration, base neuve>
import { chromium } from 'playwright';
const url = process.argv[2] || 'http://localhost:8090'; let ko = 0;
const ok = (c, t) => { if (!c) { ko++; console.log('KO', t) } else console.log('ok', t) };
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
async function session(uid, vp = { width: 1440, height: 900 }) {
  const c = await b.newContext({ viewport: vp, acceptDownloads: true }), p = await c.newPage();
  p.on('pageerror', e => { ko++; console.log('KO exception', e.message) });
  await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${uid}]`); await p.waitForSelector('main'); return p;
}
const va = async (p, r) => { await p.goto(`${url}/#/${r}`); await p.waitForTimeout(800) };
const lire = (p, action, corps = {}) => p.evaluate(async ([a, c]) => { const r = await fetch('/api/action/' + a, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(c) }); return { code: r.status, res: (await r.json()).res } }, [action, corps]);
const texte = async (p, sel = 'main') => (await p.innerText(sel)).replace(/\s+/g, ' ');     // espaces insécables compris
const svg = async p => (await p.textContent('svg.carte-r')).replace(/\s+/g, ' ');                    // un SVG n'a pas d'innerText
const fr1 = v => v.toLocaleString('fr-FR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).replace(/\s+/g, ' ');
const pct = v => fr1(v) + ' %', signe = v => (v > 0 ? '+' : '') + pct(v);
const mad = n => (Math.abs(n) >= 1e9 ? (n / 1e9).toLocaleString('fr-FR', { maximumFractionDigits: 2 }) + ' Md MAD' : Math.abs(n) >= 1e6 ? fr1(n / 1e6) + ' M MAD' : Math.round(n / 1e3).toLocaleString('fr-FR') + ' k MAD').replace(/\s+/g, ' ');

// 1. Le réseau : la carte, les indicateurs et le tableau reprennent les calculs du serveur
const d = await session('u2'); await d.click('.nav a[href="#/carte"]'); await d.waitForSelector('svg.carte-r');
const R = (await lire(d, 'carte_reseau')).res; let t = await texte(d);
ok((await d.textContent('h1')).includes('Carte du réseau'), 'l’écran s’ouvre depuis le menu Pilotage');
ok(await d.locator('svg.carte-r a.pt').count() === R.aeroports.length && R.aeroports.length === 10, 'un point par aéroport sur la carte');
ok(t.includes(pct(R.reseau.occupation)) && t.includes(mad(R.reseau.ca_mois)) && t.includes(mad(R.reseau.ca_annee)), 'occupation, CA du mois et CA de l’année du réseau');
ok(t.includes(signe(R.reseau.evo_mois)) && t.includes(signe(R.reseau.evo_annee)), 'chacun comparé à l’an passé');
ok(R.aeroports.every(a => t.includes(a.nom) && t.includes(pct(a.occupation)) && t.includes(mad(a.ca_mois)) && t.includes(mad(a.ca_annee)) && t.includes(signe(a.evo_annee))), 'le tableau donne ces indicateurs pour chaque aéroport');
const cmn = R.aeroports.find(a => a.id === 'CMN'); let bulle = await d.locator('svg.carte-r a.pt[href="#/carte/CMN"]').getAttribute('aria-label');
ok(bulle.replace(/\s+/g, ' ').includes(pct(cmn.occupation)) && bulle.replace(/\s+/g, ' ').includes(mad(cmn.ca_mois)) && bulle.replace(/\s+/g, ' ').includes(mad(cmn.ca_annee)), 'chaque point porte occupation, CA du mois et CA de l’année');
ok((await svg(d)).includes('CMN' + pct(cmn.occupation)), 'la valeur est écrite à côté du point');

// 2. Indicateur affiché et filtres
await d.selectOption('[data-cf=ind]', 'annee'); await d.waitForTimeout(400); t = await texte(d);
ok(t.includes('Baisse de plus de 5 %') && (await svg(d)).includes(signe(cmn.evo_annee)), 'la carte passe au CA de l’année face à l’an passé');
await d.selectOption('[data-cf=ind]', 'mois'); await d.waitForTimeout(400); ok((await svg(d)).includes(signe(cmn.evo_mois)), 'puis au CA du mois');
await d.selectOption('[data-cf=ind]', 'pax'); await d.waitForTimeout(400); ok((await texte(d)).includes('Au-dessus de la moyenne'), 'puis à la dépense par passager');
await d.selectOption('[data-cf=ind]', 'occupation'); await d.selectOption('[data-cf=region]', cmn.region); await d.waitForTimeout(900);
const Rr = (await lire(d, 'carte_reseau', { region: cmn.region })).res;
ok(await d.locator('svg.carte-r a.pt').count() === Rr.aeroports.length && Rr.aeroports.length < 10 && (await texte(d)).includes(mad(Rr.reseau.ca_annee)), 'le filtre par région restreint la carte et les totaux');
await d.selectOption('[data-cf=region]', ''); await d.selectOption('[data-cf=activite]', 'Restauration'); await d.waitForTimeout(900);
const Ra = (await lire(d, 'carte_reseau', { activite: 'Restauration' })).res;
ok(Ra.reseau.ca_mois < R.reseau.ca_mois && (await texte(d)).includes(mad(Ra.reseau.ca_mois)), 'le filtre par activité recalcule le chiffre d’affaires');
await d.selectOption('[data-cf=activite]', ''); await d.waitForTimeout(700);

// 3. Export de la couche pour le SIG
const [dl] = await Promise.all([d.waitForEvent('download'), d.click('button:has-text("Exporter pour le SIG")')]);
const fs = await import('node:fs'), g = JSON.parse(fs.readFileSync(await dl.path(), 'utf8'));
ok(dl.suggestedFilename().endsWith('.geojson') && g.type === 'FeatureCollection' && g.features.length === 10 && g.features.every(f => f.geometry.type === 'Point' && f.properties.occupation != null), 'la couche GeoJSON se télécharge avec un point par aéroport');

// 4. Un clic sur la carte ouvre l'aéroport : concessions et concessionnaires
await d.click('svg.carte-r a.pt[href="#/carte/CMN"]'); await d.waitForSelector('h1:has-text("Casablanca")'); await d.waitForTimeout(500);
const Fa = (await lire(d, 'carte_aeroport', { aeroport: 'CMN' })).res; t = await texte(d);
ok(d.url().endsWith('#/carte/CMN') && t.includes(pct(Fa.synthese.occupation)) && t.includes(mad(Fa.synthese.ca_mois)) && t.includes(mad(Fa.synthese.ca_annee)), 'la fiche de l’aéroport reprend ses indicateurs');
const lignes = s => d.locator(`section:has(h2:has-text("${s}")) tbody tr`).count();
ok(await lignes('Concessionnaires : performance') === Fa.concessionnaires.length && Fa.concessionnaires.every(c => t.includes(c.nom) && t.includes(mad(c.ca_annee))), 'un concessionnaire par ligne, avec son chiffre d’affaires');
ok(await lignes('Concessions : une ligne par espace') === Fa.concessions.length && t.includes('Sans exploitant') && Fa.concessions.filter(c => c.pdv).every(c => t.includes(c.ref) && t.includes(c.enseigne)), 'une concession par espace, espaces libres compris');
ok(t.includes('Dernier échange') && t.includes('Demandes ouvertes') && t.includes('Déclarations en retard') && t.includes('Dernier contrôle'), 'l’activité de chaque concessionnaire est résumée');
await d.click('section:has(h2:has-text("Chiffre d’affaires mensuel")) button:has-text("Voir les chiffres")'); await d.waitForTimeout(200);
ok(await d.locator('section:has(h2:has-text("Chiffre d’affaires mensuel")) .ft tbody tr').count() === 12, 'la courbe mensuelle donne ses douze mois en chiffres');
await d.click('a:has-text("Plan des espaces")'); await d.waitForTimeout(600); ok(d.url().endsWith('#/espaces/CMN'), 'le plan des espaces de l’aéroport reste à un clic');
await d.click('a:has-text("Concessions et concessionnaires")'); await d.waitForTimeout(600); ok(d.url().endsWith('#/carte/CMN'), 'et le plan renvoie à la fiche de performance');

// 5. Un concessionnaire dans l'aéroport : performance, concessions, journal d'activité
const c0 = Fa.concessionnaires.find(c => c.concessions > 1) || Fa.concessionnaires[0];
await d.click(`section:has(h2:has-text("Concessionnaires : performance")) a[href="#/carte/CMN/${c0.compte}"]`); await d.waitForSelector(`h1:has-text("${c0.nom}")`); await d.waitForTimeout(500);
const Fc = (await lire(d, 'carte_concessionnaire', { aeroport: 'CMN', compte: c0.compte })).res; t = await texte(d);
ok(t.includes(mad(Fc.performance.ca_mois)) && t.includes(mad(Fc.performance.ca_annee)) && t.includes(signe(Fc.performance.evo_annee)) && t.includes(pct(Fc.performance.part)), 'sa performance dans l’aéroport, face à l’an passé, et sa part');
ok(await lignes('Ses concessions dans cet aéroport') === Fc.concessions.length && Fc.concessions.length === c0.concessions, 'ses concessions dans cet aéroport');
ok(await d.locator('section:has(h2:has-text("Journal d’activité")) li').count() === Fc.journal.length && Fc.journal.length > 0, 'le journal de son activité');
if (Fc.ailleurs.length) { await d.click(`a[href="#/carte/${Fc.ailleurs[0].aeroport}/${c0.compte}"]`); await d.waitForTimeout(900); ok((await texte(d)).includes(Fc.ailleurs[0].nom) && d.url().endsWith(`#/carte/${Fc.ailleurs[0].aeroport}/${c0.compte}`), 'on passe au même concessionnaire dans un autre aéroport'); await d.goBack(); await d.waitForTimeout(700) }
const j0 = Fc.journal[0]; await d.click(`section:has(h2:has-text("Journal d’activité")) a[href="${j0.lien}"] >> nth=0`); await d.waitForTimeout(700); ok(d.url().endsWith(j0.lien) && !(await texte(d)).includes('n’existe pas'), 'une ligne du journal ouvre la fiche correspondante'); await d.goBack(); await d.waitForTimeout(700);
await d.click('a:has-text("Fiche du compte")'); await d.waitForTimeout(700); ok(d.url().endsWith('#/comptes/' + c0.compte) && (await d.textContent('h1')).includes(c0.nom), 'et la fiche complète du compte est à un clic');

// 6. La carte suit les données : un espace ajouté change l'occupation sans recharger la page
await va(d, 'espaces/CMN'); await d.click('button:has-text("Ajouter un espace")'); await d.fill('.dlg input[name=ref]', 'CMN-HP-99'); await d.selectOption('.dlg select[name=terminal]', 'T1'); await d.selectOption('.dlg select[name=zone]', 'Hall public');
await d.fill('.dlg input[name=surface]', '200'); await d.selectOption('.dlg select[name=activite]', 'Restauration'); await d.selectOption('.dlg select[name=potentiel]', 'Fort'); await d.click('#fok'); await d.waitForTimeout(900);
await d.click('a:has-text("Concessions et concessionnaires")'); await d.waitForTimeout(1200); const Fb = (await lire(d, 'carte_aeroport', { aeroport: 'CMN' })).res; t = await texte(d);
ok(Fb.synthese.espaces === Fa.synthese.espaces + 1 && Fb.synthese.occupation < Fa.synthese.occupation && t.includes(pct(Fb.synthese.occupation)) && t.includes('CMN-HP-99'), 'un espace créé apparaît et fait baisser le taux d’occupation');

// 7. Depuis l'écran des espaces
await va(d, 'espaces'); await d.click('a:has-text("Carte des performances")'); await d.waitForTimeout(700); ok(d.url().endsWith('#/carte'), 'l’écran des espaces renvoie à la carte du réseau');

// 8. Téléphone : les trois niveaux tiennent dans 390 px
const m = await session('u1', { width: 390, height: 844 });
for (const r of ['carte', 'carte/CMN', 'carte/CMN/' + c0.compte]) { await va(m, r); const deb = await m.evaluate(() => document.documentElement.scrollWidth - innerWidth); ok(deb <= 4 && !(await texte(m)).includes('pas pu s’afficher'), `sur téléphone, « ${r} » ne déborde pas`) }

// 9. Droits : le profil de consultation lit sans exporter, le portail n'accède à rien
const k = await session('u5'); await va(k, 'carte'); ok(await k.locator('svg.carte-r a.pt').count() === 10 && await k.locator('button:has-text("Exporter pour le SIG")').count() === 0, 'le profil de consultation voit la carte, sans bouton d’export');
ok((await lire(k, 'couche_carte')).code === 403, 'et le serveur lui refuse l’export');
const x = await session('x1'); await va(x, 'carte'); ok(await x.locator('svg.carte-r').count() === 0, 'le concessionnaire ne voit pas la carte du réseau');
ok((await lire(x, 'carte_reseau')).code === 403 && (await lire(x, 'carte_aeroport', { aeroport: 'CMN' })).code === 403 && (await lire(x, 'carte_concessionnaire', { aeroport: 'CMN', compte: 'C003' })).code === 403, 'et le serveur lui refuse les trois niveaux');
await b.close(); console.log('KO', ko); process.exit(ko ? 1 : 0);
