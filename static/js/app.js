import { S, A, L, e, charger, get, post, toast, surRendu, by, peut, faire, dh, btn, mnt, form, creer, fermer } from './noyau.js';
import relation from './relation.js'; import dev from './developpement.js'; import expl from './exploitation.js'; import analyse from './analyse.js'; import plate from './plateforme.js'; import { PORTAIL, portail } from './portail.js';
const R = { ...relation, ...dev, ...expl, ...analyse, ...plate };
export const NAV = [['Pilotage', [['A1', 'accueil', 'Accueil'], ['A2', 'performance', 'Performance des ventes', 'performance'], ['A3', 'objectifs', 'Objectifs et prévisions', 'ventes'], ['A4', 'rapports', 'Rapports', 'activites']]],
['Relation', [['B1', 'comptes', 'Comptes', 'comptes'], ['B2', 'contacts', 'Contacts', 'comptes'], ['B3', 'activites', 'Agenda et tâches', 'activites'], ['B4', 'reclamations', 'Demandes et réclamations', 'reclamations']]],
['Développement', [['C1', 'leads', 'Leads', 'ventes'], ['C2', 'opps', 'Opportunités', 'ventes'], ['C3', 'offres', 'Offres et devis', 'ventes'], ['C4', 'espaces', 'Espaces et carte', 'espaces'], ['C5', 'consultations', 'Consultations', 'ventes']]],
['Exploitation', [['D1', 'conventions', 'Conventions', 'conventions'], ['D2', 'declarations', 'Déclarations de CA', 'declarations'], ['D3', 'controles', 'Contrôles', 'conventions'], ['D4', 'penalites', 'Pénalités', 'conventions']]],
['Marketing', [['E1', 'campagnes', 'Segments et campagnes', 'marketing'], ['E2', 'evenements', 'Événements', 'marketing']]],
['Plateforme', [['F1', 'portail-gestion', 'Accès au portail', 'declarations'], ['F2', 'terrain', 'Mobile terrain', 'conventions'], ['F3', 'interfaces', 'Interfaces', 'administration'], ['F4', 'administration', 'Administration', 'administration'], ['F5', 'couverture', 'Couverture du CPS']]]];
const app = document.getElementById('app'); let der = '', actuel = '';
const notes = () => L('notifications').filter(n => !n.lu).sort((a, b) => b.date.localeCompare(a.date));
function compte(r) { const m = S.moi.id; return ({ declarations: () => L('declarations', d => ['Reçue', 'Contrôlée'].includes(d.statut)).length, reclamations: () => L('reclamations', x => !['Résolue', 'Clôturée'].includes(x.statut)).length, activites: () => L('activites', a => a.resp === m && a.statut === 'Prévu' && a.date.slice(0, 10) <= mnt().slice(0, 10)).length, interfaces: () => L('flux', f => f.statut === 'Rejeté').length }[r] || (() => 0))() }
function coque(route) {
  const ext = S.moi.compte, nav = ext ? [['', PORTAIL]] : NAV; document.title = 'CRM, maquette fonctionnelle';
  app.innerHTML = `<div class="cadre"><aside class="panneau"><div class="marque"><i>C</i><div>${ext ? 'Espace concessionnaire' : 'CRM commercial'}<small>${ext ? e(S.moi.fonction) : 'Aéroports du Maroc'}</small></div></div><nav class="nav" aria-label="Menu principal">${nav.map(([t, l]) => { const v = l.filter(x => !x[3] || peut(x[3], 'l')); return v.length ? (t ? `<h2>${t}</h2>` : '') + v.map(([g, r, n]) => `<a href="#/${r}" ${r === route ? 'aria-current="page"' : ''}><b>${g}</b>${n}${!ext && compte(r) ? `<em>${compte(r)}</em>` : ''}</a>`).join('') : '' }).join('')}</nav></aside>
  <div class="zone"><div class="barre">${btn('Menu', 'menu', {}, 'menu-b')}${ext ? '<div style="flex:1"></div>' : `<div class="rech"><label class="sr" for="rg">Rechercher</label><input id="rg" type="search" placeholder="Rechercher un compte, une convention, une demande" autocomplete="off"><div class="res" hidden></div></div>`}<span class="maq">Maquette, données fictives</span><div style="flex:1"></div>
  <button class="b" data-a="notifs">Notifications${notes().length ? ` <span class="pill a">${notes().length}</span>` : ''}</button><button class="b" data-a="profil">${e(S.moi.nom)}</button></div><main id="ecran" tabindex="-1"></main></div></div>`
}
function dessiner() {
  const [r = 'accueil', ...p] = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent); const ext = S.moi.compte; const cle = location.hash;
  const y = cle === der ? scrollY : 0, ouvert = document.activeElement?.id; coque(ext ? 'portail/' + (p[0] || 'accueil') : r); const m = document.getElementById('ecran');
  let h; try { const f = ext ? () => portail(p) : R[r]; const acc = NAV.flatMap(x => x[1]).find(x => x[1] === r)?.[3]; h = !ext && acc && !peut(acc, 'l') ? '<div class="c"><p>Votre profil ne donne pas accès à cet écran.</p></div>' : f ? f(p) : '<div class="c"><p>Cet écran n’existe pas. Choisissez une rubrique dans le menu.</p></div>' } catch (x) { console.error(x); h = `<div class="note r">Cet écran n’a pas pu s’afficher : ${e(x.message)}</div>` }
  const apres = Array.isArray(h) ? h[1] : null; m.innerHTML = Array.isArray(h) ? h[0] : h; apres?.(m); scrollTo(0, y); if (cle !== der) { if (der) m.focus({ preventScroll: true }) } der = cle; actuel = r
}
surRendu(dessiner); addEventListener('hashchange', () => { fermer(); S.moi && dessiner() });
Object.assign(A, {
  menu: () => document.querySelector('.cadre').classList.toggle('ouvert'), profil: () => choix(),
  notifs: () => { const l = [...L('notifications')].sort((a, b) => b.date.localeCompare(a.date)); import('./noyau.js').then(n => n.dialogue('Notifications', l.length ? `<ul class="li">${l.slice(0, 40).map(x => `<li><div><a href="${x.lien || '#/'}">${e(x.texte)}</a><small>${dh(x.date)}</small></div>${x.lu ? '' : '<span class="pill a">Nouveau</span>'}</li>`).join('')}</ul>` : '<p>Aucune notification.</p>', notes().length ? btn('Tout marquer comme lu', 'lues', {}, 'p') : '')) },
  lues: async () => { await faire('lire_notifications'); fermer() },
  entrer: async d => { await post('/api/connexion', { id: d.id }); location.hash = d.ext ? '#/portail/accueil' : '#/accueil'; location.reload() }
});
document.addEventListener('input', ev => {
  if (ev.target.id !== 'rg') return; const q = ev.target.value.trim().toLowerCase(), b = ev.target.nextElementSibling; if (q.length < 2) return b.hidden = true; const o = [];
  const ch = (t, n, f, s) => L(t).forEach(x => { if (o.length < 40 && f(x).toLowerCase().includes(q)) o.push([`#/${t}/${x.id}`, s(x), n]) });
  ch('comptes', 'Compte', x => [x.nom, x.ice, x.numeroERP, ...(x.enseignes || [])].join(' '), x => x.nom); ch('contacts', 'Contact', x => x.nom + x.email, x => x.nom); ch('conventions', 'Convention', x => x.ref + x.objet, x => x.ref + ', ' + x.objet); ch('opps', 'Opportunité', x => x.nom, x => x.nom); ch('leads', 'Lead', x => x.nom + x.societe, x => x.societe); ch('offres', 'Offre', x => x.ref + x.objet, x => x.ref + ', ' + x.objet); ch('reclamations', 'Demande', x => x.ref + x.objet, x => x.ref + ', ' + x.objet); ch('espaces', 'Espace', x => x.ref, x => x.ref); ch('consultations', 'Consultation', x => x.ref + x.objet, x => x.objet);
  L('documents').forEach(x => x.nom.toLowerCase().includes(q) && o.push(['/fichier/' + x.id, x.nom, 'Document'])); b.hidden = false; b.innerHTML = o.length ? o.map(x => `<a href="${x[0]}"><strong>${e(x[1])}</strong><span>${x[2]}</span></a>`).join('') : '<p class="vide">Aucun résultat pour cette recherche.</p>'
});
document.addEventListener('focusout', ev => { if (ev.target.closest?.('.rech')) setTimeout(() => { const r = document.querySelector('.res'); if (r && !document.activeElement.closest('.rech')) r.hidden = true }, 180) });
async function choix() {
  fermer(); const P = await get('/api/profils'), roles = { admin: 'Paramétrage, habilitations, supervision des interfaces', directeur: 'Valide les offres, les conventions et les objectifs', expert: 'Gère les comptes, les affaires et les conventions', portail: 'Traite les déclarations de CA et les accès externes', marketing: 'Segments, campagnes et événements', consultation: 'Lecture seule', concessionnaire: 'Déclare son CA, consulte ses factures, dépose ses demandes' };
  const lig = (u, g) => `<button data-a="entrer" data-id="${u.id}" ${u.role === 'concessionnaire' ? 'data-ext="1"' : ''}><b>${g}</b><strong>${e(u.nom)}</strong><span>${e(u.fonction)}. ${roles[u.role]}.</span><span aria-hidden="true">Ouvrir</span></button>`;
  const i = P.filter(u => u.role !== 'concessionnaire'), x = P.filter(u => u.role === 'concessionnaire');
  app.innerHTML = `<div class="choix"><div><h1>Par quelle porte entrez-vous ?</h1><p>Chaque profil ouvre une vue différente du CRM, avec ses propres droits. Cette maquette ne demande pas de mot de passe : toutes les données sont fictives et restent sur cet ordinateur.</p><h2>Équipes internes</h2><div class="profils">${i.map((u, k) => lig(u, k + 1)).join('')}</div><h2>Portail concessionnaires</h2><div class="profils">${x.map((u, k) => lig(u, 'P' + (k + 1))).join('')}</div></div></div>`
}
(async () => { try { await charger(); if (S.moi.compte && !location.hash.startsWith('#/portail')) location.hash = '#/portail/accueil'; dessiner() } catch (x) { if (x.code === 401) choix(); else app.innerHTML = `<p class="charge">${e(x.message)}</p>` } })();
