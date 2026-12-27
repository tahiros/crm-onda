// Parcours d'interface de la version 2 : connexion sécurisée, changement de mot de passe, sessions, traitement d'une anomalie.
// Usage : node parcours_v2.mjs <url démo> <url sécurisé> <mot de passe initial> [dossier de captures]
import { chromium } from 'playwright';
const [demo = 'http://localhost:8090', sec = 'http://localhost:8091', initial = 'Provisoire-Test-2026', out = ''] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
let ko = 0; const T = (n, c) => { if (!c) ko++; console.log(c ? 'ok ' : 'KO ', n) }, shot = async (p, n) => out && p.screenshot({ path: `${out}/${n}.png` });
const err = []; const page = async vp => { const c = await b.newContext({ viewport: vp || { width: 1440, height: 900 } }), p = await c.newPage(); p.on('pageerror', e => err.push(e.message)); return p };

// --- mode sécurisé
let p = await page(); await p.goto(sec); await p.waitForSelector('form.login'); await shot(p, 'v2-connexion');
T('écran de connexion sans liste de profils', !(await p.$('.profils')) && (await p.textContent('h1')) === 'Connexion');
await p.fill('[name=email]', 'meryem.saadi@onda.example'); await p.fill('[name=motdepasse]', 'mauvais'); await p.click('button[type=submit]'); await p.waitForSelector('.erreur:not([hidden])');
T('message d’erreur à la connexion', (await p.textContent('.erreur')).includes('incorrect'));
await p.fill('[name=motdepasse]', initial); await p.click('button[type=submit]'); await p.waitForSelector('[name=nouveau]'); await shot(p, 'v2-premier-mot-de-passe');
T('changement imposé à la première connexion', (await p.textContent('h1')).includes('Choisissez votre mot de passe'));
await p.fill('[name=ancien]', initial); await p.fill('[name=nouveau]', 'court'); await p.fill('[name=confirme]', 'court'); await p.click('button[type=submit]'); await p.waitForSelector('.erreur:not([hidden])');
T('mot de passe trop court refusé', (await p.textContent('.erreur')).includes('12 caractères'));
await p.fill('[name=nouveau]', 'Aeroport-Casa-2027!'); await p.fill('[name=confirme]', 'Aeroport-Casa-2027!'); await p.click('button[type=submit]'); await p.waitForSelector('.nav');
T('entrée dans l’application après le changement', !!(await p.$('a[href="#/pilotage"]')));
await p.click('[data-a=profil]'); await p.waitForSelector('.dlg'); await shot(p, 'v2-mon-acces');
T('« Mon accès » liste la session courante', (await p.textContent('.dlg')).includes('Cette session') && (await p.textContent('.dlg')).includes('Changer mon mot de passe'));
await p.click('.dlg [data-a=fermer]'); await p.goto(sec + '/#/administration/habilitations'); await p.waitForSelector('[data-a=u-mdp]');
await p.click('[data-a=u-mdp]'); await p.waitForSelector('#fok'); await p.click('#fok'); await p.waitForSelector('code.mdp');
T('mot de passe provisoire affiché une fois à l’administrateur', (await p.textContent('code.mdp')).length >= 12);
await p.click('.dlg [data-a=fermer]'); await p.click('[data-a=profil]'); await p.waitForSelector('.dlg'); await p.click('[data-a=deconnexion]'); await p.waitForSelector('form.login');
T('déconnexion', true); await p.context().close();

// --- mode démonstration : traitement d'une anomalie
p = await page(); await p.goto(demo); await p.waitForSelector('.profils'); await p.click('[data-id=u3]'); await p.waitForSelector('.nav'); await p.goto(demo + '/#/pilotage/qualite'); await p.waitForSelector('[data-a=an-traiter]');
const n0 = (await p.$$('[data-a=an-traiter]')).length; await p.click('[data-a=an-traiter]'); await p.waitForSelector('.dlg select[name=decision]'); await shot(p, 'v2-traiter-anomalie');
await p.click('#fok'); await p.waitForSelector('.dlg .erreur:not([hidden])'); T('décision obligatoire', (await p.textContent('.dlg .erreur')).includes('Décision'));
await p.selectOption('[name=decision]', 'justifier'); await p.fill('[name=motif]', 'Travaux constatés sur site'); await p.click('#fok'); await p.waitForSelector('.dlg', { state: 'detached' }); await p.waitForTimeout(900);
T('anomalie justifiée, liste mise à jour', (await p.$$('[data-a=an-traiter]')).length === n0 - 1);
await p.click('[data-a=an-traiter]'); await p.waitForSelector('.dlg'); await p.selectOption('[name=decision]', 'rejeter'); await p.fill('[name=motif]', 'Caisse en panne, relevé demandé'); await p.click('#fok'); await p.waitForSelector('.dlg', { state: 'detached' }); await p.waitForTimeout(900);
T('remontée rejetée : reste à corriger', (await p.textContent('main')).includes('Donnée mise à l’écart') && !!(await p.$('text=Corriger')));
await p.goto(demo + '/#/pilotage/echeances'); await p.waitForSelector('main table'); T('le gestionnaire du portail ne lance pas de consultation', !(await p.$('[data-a=pl-cons]'))); await p.click('[data-a=profil]'); await p.waitForSelector('.dlg'); T('« Mon accès » en mode démonstration', (await p.textContent('.dlg')).includes('Changer de profil')); await p.click('.dlg [data-a=fermer]');
await p.context().close(); p = await page(); await p.goto(demo); await p.waitForSelector('.profils'); await p.click('[data-id=u2]'); await p.waitForSelector('.nav'); await p.goto(demo + '/#/pilotage/echeances'); await p.waitForSelector('[data-a=pl-cons]');
await p.click('[data-a=pl-cons]'); await p.waitForSelector('#fok'); await p.click('#fok'); await p.waitForFunction(() => location.hash.startsWith('#/consultations/')); T('consultation lancée depuis l’échéancier', true);
await p.goto(demo + '/#/pilotage/echeances'); await p.waitForTimeout(900); T('l’échéancier renvoie vers la consultation', (await p.textContent('main')).includes('Voir la consultation'));
await p.goto(demo + '/#/pilotage/audit'); await p.waitForSelector('[data-a=au-prog]'); await p.click('[data-a=au-prog]'); T('audit programmé', await p.waitForSelector('.toast:has-text("Audit programmé")', { timeout: 8000 }).then(() => true, () => false));
// --- mobile
p = await page({ width: 390, height: 844 }); await p.goto(sec); await p.waitForSelector('form.login'); await shot(p, 'v2-connexion-mobile'); T('connexion lisible sur téléphone', await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2));
for (const e of [...new Set(err)]) { ko++; console.log('KO  exception : ' + e) }
await b.close(); console.log('KO', ko); process.exit(ko ? 1 : 0);
