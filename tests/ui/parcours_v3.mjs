// Parcours d'écran de la version 3 : éditeur de lignes, commentaires, circuit de paramétrage, messagerie, report d'activité.
// Usage : node parcours_v3.mjs <url d'un serveur en mode démonstration, base vide>
import { chromium } from 'playwright';
const url = process.argv[2] || 'http://localhost:8090'; let ko = 0;
const ok = (c, t) => { if (!c) { ko++; console.log('KO', t) } else console.log('ok', t) };
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
async function session(uid) { const c = await b.newContext({ viewport: { width: 1440, height: 900 } }), p = await c.newPage(); p.on('pageerror', e => { ko++; console.log('KO exception', e.message) }); await p.goto(url); await p.waitForSelector('.profils'); await p.click(`[data-id=${uid}]`); await p.waitForSelector('.nav'); return p }
const va = async (p, r) => { await p.goto(`${url}/#/${r}`); await p.waitForTimeout(500) };
const toast = async (p, t) => { await p.waitForSelector(`.toast:has-text("${t}")`, { timeout: 5000 }).catch(() => { }); return p.locator(`.toast:has-text("${t}")`).count() };

// 1. Expert : rôles datés par l'éditeur de lignes
let p = await session('u1'); await va(p, 'comptes/C005/organisation');
await p.click('button:has-text("Modifier") >> nth=0'); await p.waitForSelector('table.saisie'); const n0 = await p.locator('table.saisie tbody tr').count();
await p.click('[data-ajout]'); await p.locator('table.saisie tbody tr').last().locator('select').selectOption('Partenaire'); await p.click('#el-ok');
ok(await toast(p, 'Rôles mis à jour'), 'un rôle s’ajoute par l’éditeur de lignes'); await p.waitForTimeout(300); ok((await p.textContent('main')).includes('Partenaire'), 'le rôle apparaît sur la fiche');
// ligne incomplète refusée
await p.click('button:has-text("Liens transverses")'); await p.click('[data-ajout]'); await p.locator('table.saisie tbody tr').last().locator('select').first().selectOption({ index: 1 }); await p.click('#el-ok');
ok(await p.locator('.dlg .erreur:visible').count(), 'une ligne incomplète est refusée avec un message'); await p.click('.dlg header button');
// 2. Commentaire avec citation
await va(p, 'comptes/C005/echanges'); await p.click('button:has-text("Commenter")'); await p.fill('.dlg textarea', '@Rachid merci de regarder ce dossier'); await p.click('#fok'); ok(await toast(p, 'Commentaire publié'), 'le commentaire est publié'); await p.waitForTimeout(300);
ok(await p.locator('main .fil strong:has-text("@Rachid")').count(), 'la citation est mise en évidence');
// 3. Messagerie : relève, puis transformation en lead
await va(p, 'messagerie'); await p.click('button:has-text("Relever la boîte")'); ok(await toast(p, 'nouveau'), 'la relève fait arriver des messages');
await va(p, 'messagerie/ML-003'); await p.click('button:has-text("Transformer")'); await p.selectOption('.dlg select[name=en]', 'lead'); await p.selectOption('.dlg select[name=aeroport]', 'RBA').catch(() => p.selectOption('.dlg select[name=aeroport]', { index: 1 })); await p.click('#fok'); await p.waitForTimeout(700);
ok(p.url().includes('#/leads/'), 'le message devient un lead, que l’on ouvre aussitôt');
// 4. Activité : report avec motif
await va(p, 'activites'); const act = await p.evaluate(async () => { const r = await (await fetch('/api/etat')).json(); return r.data.activites.find(a => a.statut === 'Prévu' && a.resp === 'u1').id });
await va(p, 'activites/' + act); await p.click('button:has-text("Reporter")'); const d = new Date(Date.now() + 9 * 864e5).toISOString().slice(0, 10) + 'T10:00'; await p.fill('.dlg input[name=date]', d); await p.selectOption('.dlg select[name=motif]', { index: 1 }); await p.click('#fok');
ok(await toast(p, 'Activité reportée'), 'l’activité se reporte avec un motif'); await p.waitForTimeout(300); ok(await p.locator('main td:has-text("Indisponibilité")').count(), 'le report figure sur la fiche');
ok(!(await p.locator('.nav a[href="#/parametrage"]').count()), 'l’expert ne voit pas le paramétrage'); await p.context().close();
// 5. Administratrice : proposer un changement de liste, l'essayer ; elle ne peut pas le valider
p = await session('u6'); await va(p, 'parametrage'); await p.click('section:has(h2:has-text("Motifs de report")) button'); const t = await p.inputValue('.dlg textarea'); await p.fill('.dlg textarea', t + '\nGrève'); await p.fill('.dlg input[name=motif]', 'Nouveau motif fréquent'); await p.click('#fok'); await p.waitForTimeout(700);
ok(p.url().includes('parametrage/changements'), 'la proposition mène à la liste des changements'); await p.click('main table a >> nth=0'); await p.waitForTimeout(400); const ch = p.url().split('/').pop();
await p.click('button:has-text("Lancer l’essai")'); ok(await toast(p, 'Essai réussi'), 'l’essai à blanc réussit'); await p.waitForTimeout(300);
ok(!(await p.locator('main button:has-text("Valider")').count()), 'l’auteur ne voit pas le bouton Valider'); ok(await p.locator('main .note.a:has-text("auteur")').count(), 'un message explique pourquoi');
await va(p, 'parametrage'); ok(!(await p.textContent('main')).includes('Grève'), 'la liste en service n’a pas encore changé'); await p.context().close();
// 6. Directeur : valide ; l'administratrice déploie
p = await session('u2'); await va(p, 'parametrage/changements/' + ch); await p.click('main button:has-text("Valider")'); await p.click('#fok'); ok(await toast(p, 'Avis enregistré'), 'le directeur valide'); await p.waitForTimeout(300);
ok(!(await p.locator('main button:has-text("Déployer")').count()), 'le directeur ne déploie pas'); await p.context().close();
p = await session('u6'); await va(p, 'parametrage/changements/' + ch); await p.click('main button:has-text("Déployer")'); await p.click('#fok'); ok(await toast(p, 'Changement déployé'), 'l’administratrice déploie'); await va(p, 'parametrage');
ok((await p.textContent('main')).includes('Grève'), 'la liste en service contient la nouvelle valeur');
await va(p, 'parametrage/conservation'); await p.click('button:has-text("Vérifier le journal")'); await p.waitForSelector('#jr-int .note'); ok((await p.textContent('#jr-int')).includes('Journal intact'), 'le journal est vérifié intact');
await p.context().close(); await b.close(); console.log('KO', ko); process.exit(ko ? 1 : 0);
