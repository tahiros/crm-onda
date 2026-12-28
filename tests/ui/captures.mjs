// Parcourt les écrans dans un navigateur, relève les erreurs et enregistre des captures.
// Usage : node captures.mjs <url> <dossier> [ecran,ecran…]   (nécessite playwright et Chrome)
import { chromium } from 'playwright';
const [url = 'http://localhost:8090', out = '/tmp/shots', seul] = process.argv.slice(2);
const ECRANS = ['accueil', 'pilotage/echeances', 'pilotage/minimum', 'pilotage/reperes', 'pilotage/qualite', 'pilotage/audit', 'pilotage/previsions', 'pilotage/pratiques', 'performance', 'objectifs', 'rapports', 'comptes', 'contacts', 'activites', 'reclamations', 'leads', 'opps', 'offres', 'espaces', 'consultations', 'conventions', 'declarations', 'controles', 'penalites', 'campagnes', 'evenements', 'portail-gestion', 'terrain', 'interfaces', 'administration', 'administration/habilitations', 'couverture',
  // version 3
  'comptes/C001/organisation', 'comptes/C001/echanges', 'comptes/C001/engagement', 'comptes/C001/actualite', 'comptes/C015/organisation', 'contacts/P001', 'activites/A001', 'opps/O001', 'leads/L001', 'portefeuille', 'portefeuille/risques', 'portefeuille/engagement', 'portefeuille/affectation', 'portefeuille/strategiques', 'portefeuille/relances', 'messagerie', 'messagerie/ML-001', 'qualite', 'qualite/doublons', 'qualite/regles', 'parametrage', 'parametrage/champs', 'parametrage/regles', 'parametrage/automatismes', 'parametrage/automatismes/AU2', 'parametrage/changements', 'parametrage/changements/CH-001', 'parametrage/conservation', 'campagnes/ciblage', 'campagnes/relances', 'campagnes/parcours', 'campagnes/resultats', 'campagnes/envois', 'campagnes/K001', 'campagnes/K002', 'campagnes/K0H', 'comptes/C007/echanges', 'performance/produits', 'performance/saison', 'performance/classements', 'performance/revues', 'moncompte', 'moncompte/notifications', 'moncompte/delegations', 'moncompte/habilitations', 'conversations', 'documents', 'administration/import', 'etats/commercial', 'etats/leads', 'etats/opportunites', 'etats/demandes', 'etats/marketing', 'synthese', 'synthese/aeroport/RAK', 'synthese/portefeuille/u1', 'parametrage/circuits', 'administration/modeles', 'administration/habilitations', 'performance/habitudes', 'terrain/mobile', 'horsligne', 'reclamations/R001', 'leads/L001', 'offres/OF002', 'consultations/K-01', 'interfaces', 'evenements/EV1', 'comptes/C003', 'activites/A001', 'carte', 'carte/CMN', 'carte/CMN/C003'];
const liste = seul ? seul.split(',') : ECRANS;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
let ko = 0;
for (const [nom, vp] of [['bureau', { width: 1440, height: 900 }], ['mobile', { width: 390, height: 844 }]]) {
  const c = await b.newContext({ viewport: vp, deviceScaleFactor: nom === 'mobile' ? 2 : 1 }), p = await c.newPage(), err = [];
  p.on('pageerror', e => err.push('exception : ' + e.message)); p.on('console', m => m.type() === 'error' && !m.text().includes('401') && err.push('console : ' + m.text()));  // le 401 initial, avant le choix du profil, est attendu
  await p.goto(url); await p.waitForSelector('.profils'); if (nom === 'bureau') await p.screenshot({ path: `${out}/${nom}-00-profils.png` });
  await p.click('[data-id=u6]'); await p.waitForSelector('.nav');
  for (const [i, r] of liste.entries()) {
    await p.goto(`${url}/#/${r}`); await p.waitForTimeout(/^(pilotage|portefeuille|qualite|parametrage)/.test(r) ? 700 : 350);
    const pb = await p.evaluate(() => ({ note: document.querySelector('main .note.r')?.textContent || '', deborde: document.documentElement.scrollWidth - innerWidth, vide: !document.querySelector('main')?.textContent.trim(), serre: [...document.querySelectorAll('.onglets a, main .b, main th')].filter(a => a.offsetParent && a.scrollWidth > a.clientWidth + 2).map(a => a.textContent.trim().slice(0, 30))[0] || '' }));
    if (pb.note.includes('pas pu s’afficher') || pb.vide) { ko++; console.log(`KO ${nom} ${r} : ${pb.note || 'écran vide'}`) }
    if (pb.serre) { ko++; console.log(`KO ${nom} ${r} : libellé tronqué ou chevauché : « ${pb.serre} »`) }
    if (pb.deborde > 4) { ko++; console.log(`KO ${nom} ${r} : la page déborde de ${pb.deborde}px en largeur`) }
    await p.screenshot({ path: `${out}/${nom}-${String(i + 1).padStart(2, '0')}-${r.replace(/\//g, '_')}.png`, fullPage: nom === 'bureau' && r.startsWith('pilotage') });
  }
  for (const e of [...new Set(err)]) { ko++; console.log(`KO ${nom} : ${e}`) }
  await c.close();
}
await b.close(); console.log('KO', ko); process.exit(ko ? 1 : 0);
