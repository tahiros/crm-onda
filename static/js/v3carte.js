// A9, Carte du réseau : occupation et chiffre d'affaires des concessions par aéroport,
// puis détail d'un aéroport (concessions, concessionnaires) et d'un concessionnaire dans cet aéroport.
// Les calculs sont faits par le serveur (cartographie.py) ; cet écran les présente.
import { S, A, cf, lire, e, peut, n0, n1, mad, madx, pct, dt, mois, MOIS, toast, pill, btn, kpis, dl, carte, vide, tab, fig, barres, courbes, tete, rendre } from './noyau.js';
import { CONTOUR, proj } from './carte.js';

// ---------- données : une lecture par écran, refaite quand l'état de l'application change ----------
const C = {};
function donnees(action, params) {
  const k = action + JSON.stringify(params);
  let c = C[k];
  if (c && c.v === S.v && !c.attente) return c.d;
  if (!c?.attente) {
    const v = S.v;
    c = C[k] = { v, attente: true, d: c?.d };
    lire(action, params).then(r => { c.d = r }, x => { c.d = { erreur: x.message } }).finally(() => { c.attente = false; c.v = v === S.v ? v : -1; rendre() });
  }
  return c.d && !c.d.erreur ? c.d : null;   // pendant un recalcul, l'affichage précédent reste en place
}

// ---------- mise en forme ----------
const GRIS = '#c3cbd3';
const evoC = v => v == null ? GRIS : v < -5 ? '#b3261e' : v < 0 ? '#d98a83' : v < 6 ? '#8a96a2' : v < 12 ? '#5a8fd8' : '#1f63c4';
const occC = v => v == null ? GRIS : v < 50 ? '#b3261e' : v < 70 ? '#d9820a' : v < 85 ? '#5a8fd8' : '#1f63c4';
const ev = (v, apres = '') => v == null ? '<span class="doux">n. d.</span>' : `<span class="${v < 0 ? 'moins' : 'plus'}">${pct(v, 1)}</span>${apres}`;
const mt = v => v == null ? '' : mad(v);
const reserve = '<span class="doux">Réservé</span>';
const jauge = (v, c) => `<div class="jg" role="img" aria-label="${n0(v)} sur 100"><i style="width:${Math.max(2, Math.min(100, v))}%;background:${c}"></i></div>`;
const an = P => P.mois.slice(0, 4);
const finMois = P => MOIS[+P.mois.slice(5, 7) - 1];
const libAnnee = P => P.annee.length === 12 ? `Année ${an(P)}` : `${an(P)}, de janvier à ${finMois(P)}`;
const pl = (n, mot) => `${n0(n)} ${mot}${n > 1 ? 's' : ''}`;
const sousOcc = r => `${n0(r.occupes)} espace${r.occupes > 1 ? 's' : ''} occupé${r.occupes > 1 ? 's' : ''} sur ${n0(r.espaces)}`;
const peutExporter = () => { const l = cf('exports')?.[S.moi.role]; return !l || l.includes('*') || l.includes('espaces') };
const attente = T => T + '<div class="c"><p class="doux">Calcul en cours…</p></div>';
const erreur = (T, d) => T + `<div class="note r">${e(d.erreur)}</div>`;

// Les indicateurs que la carte peut afficher : valeur, libellé posé près du point, couleur, taille du cercle et légende.
const IND = {
  occupation: { l: 'Taux d’occupation', v: a => a.occupation, t: a => a.occupation == null ? '' : pct(a.occupation), c: a => occC(a.occupation), r: a => a.surface,
    leg: [['#b3261e', 'Moins de 50 %'], ['#d9820a', '50 à 70 %'], ['#5a8fd8', '70 à 85 %'], ['#1f63c4', '85 % et plus']], taille: 'la surface commerciale' },
  mois: { l: 'CA du mois, face à l’an passé', v: a => a.evo_mois, t: a => a.evo_mois == null ? '' : pct(a.evo_mois, 1), c: a => evoC(a.evo_mois), r: a => a.ca_mois, taille: 'le chiffre d’affaires du mois' },
  annee: { l: 'CA de l’année, face à l’an passé', v: a => a.evo_annee, t: a => a.evo_annee == null ? '' : pct(a.evo_annee, 1), c: a => evoC(a.evo_annee), r: a => a.ca_annee, taille: 'le chiffre d’affaires de l’année' },
  pax: { l: 'Dépense par passager', v: a => a.depense_pax, t: a => a.depense_pax == null ? '' : n0(a.depense_pax) + ' MAD', c: (a, R) => a.depense_pax == null ? GRIS : a.depense_pax < R.depense_pax / 2 ? '#d9820a' : a.depense_pax < R.depense_pax ? '#5a8fd8' : '#1f63c4', r: a => a.ca_annee,
    leg: [['#d9820a', 'Moins de la moitié de la moyenne du réseau'], ['#5a8fd8', 'Sous la moyenne'], ['#1f63c4', 'Au-dessus de la moyenne']], taille: 'le chiffre d’affaires de l’année' }
};
const LEG_EVO = [['#b3261e', 'Baisse de plus de 5 %'], ['#d98a83', 'Baisse'], ['#8a96a2', 'Hausse de moins de 6 %'], ['#5a8fd8', 'De 6 à 12 %'], ['#1f63c4', '12 % et plus']];
let F = { ind: 'occupation', region: '', activite: '' };

const bulleAero = (a, P) => [a.nom, `Occupation : ${pct(a.occupation)} des surfaces, ${sousOcc(a)}`,
  `CA de ${mois(P.mois)} : ${mad(a.ca_mois)}${a.evo_mois == null ? '' : ` (${pct(a.evo_mois, 1)} face à ${mois(P.mois_n1)})`}`,
  `${libAnnee(P)} : ${mad(a.ca_annee)}${a.evo_annee == null ? '' : ` (${pct(a.evo_annee, 1)} face à ${an(P) - 1})`}`,
  a.depense_pax == null ? '' : `Dépense par passager : ${n1(a.depense_pax)} MAD`, `${pl(a.concessionnaires, 'concessionnaire')}, ${pl(a.concessions, 'concession')}`].filter(Boolean).join('\n');

// Côté où poser le libellé de chaque point, pour que les aéroports proches ne se recouvrent pas.
const COTE = { CMN: 'g', RAK: 'g', AGA: 'g', RBA: 'g', TNG: 'g', NDR: 'g', OUD: 'hd', FEZ: 'b', EUN: 'd', VIL: 'd' };
function carteSvg(d) {
  const I = IND[F.ind], pts = d.aeroports.filter(a => a.lat != null && a.lon != null), mx = Math.max(...pts.map(a => I.r(a) || 0), 1);
  return `<svg class="carte-m carte-r" viewBox="-6 -6 462 485" role="group" aria-label="Carte des aéroports : ${e(I.l)}"><path class="terre" d="${CONTOUR}"/>${pts.map(a => {
    const [x, y] = proj(a.lat, a.lon), r = 7 + 14 * Math.sqrt((I.r(a) || 0) / mx), c = COTE[a.id] || (x < 190 ? 'g' : 'd'), tip = bulleAero(a, d.periodes);
    const tx = c === 'g' ? x - r - 5 : c === 'd' ? x + r + 5 : c === 'hd' ? x + r : x, ty = c[0] === 'h' ? y - r - 6 : c === 'b' ? y + r + 15 : y + 4, anc = c === 'g' || c === 'hd' ? 'end' : c === 'd' ? 'start' : 'middle';   // « hd » : au-dessus du point, calé à droite, pour l'aéroport le plus à l'est
    return `<a class="pt" href="#/carte/${a.id}" data-tip="${e(tip)}" aria-label="${e(tip)}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}" fill="${I.c(a, d.reseau)}" fill-opacity=".9"/><text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="${anc}">${a.id}<tspan class="val" dx="5">${e(I.t(a))}</tspan></text></a>`
  }).join('')}</svg>`;
}

// ---------- niveau 1 : le réseau ----------
function reseau() {
  const T = tete('A9', 'Carte du réseau', 'Occupation et chiffre d’affaires des concessions, aéroport par aéroport. Cliquez sur un aéroport pour voir ses concessions et ses concessionnaires.',
    '<a class="b" href="#/espaces">Espaces et plans</a>' + (peutExporter() ? btn('Exporter pour le SIG', 'ct-geo') : ''));
  const d = donnees('carte_reseau', { region: F.region, activite: F.activite });
  if (!d) return attente(T);
  if (d.erreur) return erreur(T, d);
  const P = d.periodes, R = d.reseau, I = IND[F.ind];
  const sel = (k, l, op, tous) => `<select data-cf="${k}" aria-label="${e(l)}">${tous ? `<option value="">${e(tous)}</option>` : ''}${op.map(([v, t]) => `<option value="${e(v)}" ${F[k] === v ? 'selected' : ''}>${e(t)}</option>`).join('')}</select>`;
  const filtres = `<div class="filtres">${sel('ind', 'Indicateur affiché sur la carte', Object.entries(IND).map(([k, i]) => [k, 'Carte : ' + i.l]))}${sel('region', 'Région', d.regions.map(r => [r, r]), 'Toutes les régions')}${sel('activite', 'Activité', d.activites.map(r => [r, r]), 'Toutes les activités')}</div>`;
  const brancher = z => z.querySelectorAll('[data-cf]').forEach(s => s.onchange = () => { F[s.dataset.cf] = s.value; rendre() });
  if (!P.mois) return [T + filtres + carte('', vide('Aucune vente reçue : la carte se remplira avec les premières remontées de COSMOS.')), brancher];
  const K = kpis([
    ['Taux d’occupation', pct(R.occupation), `${n0(R.surface_occupee)} m² sur ${n0(R.surface)}, ${sousOcc(R)}`],
    [`CA de ${mois(P.mois)}`, mad(R.ca_mois), R.evo_mois == null ? '' : `${pct(R.evo_mois, 1)} face à ${mois(P.mois_n1)}`, R.evo_mois < 0 ? 'moins' : 'plus'],
    [`CA ${libAnnee(P).replace(/^Année /, '')}`, mad(R.ca_annee), R.evo_annee == null ? '' : `${pct(R.evo_annee, 1)} face à la même période de ${an(P) - 1}`, R.evo_annee < 0 ? 'moins' : 'plus'],
    ['Dépense par passager', R.depense_pax == null ? 'n. d.' : n1(R.depense_pax) + ' MAD', R.depense_pax_n1 == null ? '' : `${n1(R.depense_pax_n1)} MAD un an plus tôt`],
    ['Concessionnaires', n0(R.concessionnaires), `${pl(R.concessions, 'concession')} en exploitation`]]);
  const leg = `<div class="leg">${(I.leg || LEG_EVO).map(([c, t]) => `<span><i style="background:${c}"></i>${t}</span>`).join('')}</div>`;
  const rang = [...d.aeroports].filter(a => I.v(a) != null).sort((a, b) => I.v(b) - I.v(a));
  const classement = `<div class="hb">${rang.map(a => { const v = I.v(a), m = Math.max(...rang.map(q => Math.abs(I.v(q))), 1); return `<div class="lab"><a href="#/carte/${a.id}">${e(a.nom)}</a></div><div class="bar" data-tip="${e(bulleAero(a, P))}"><i style="width:${Math.max(1, Math.abs(v) / m * 62)}%;background:${I.c(a, R)}"></i><span>${e(I.t(a))}</span></div>` }).join('')}</div>`;
  const alertes = d.aeroports.map(a => [a, [
    a.occupation != null && a.occupation < 50 && ['Occupation', 'a', `${pct(a.occupation)} des surfaces occupées, ${pl(a.disponibles, 'espace')} ${a.disponibles > 1 ? 'disponibles' : 'disponible'}`],
    a.evo_mois != null && a.evo_mois < 0 && ['Ventes', 'r', `${mad(a.ca_mois)} en ${mois(P.mois)}, ${pct(a.evo_mois, 1)} face à ${mois(P.mois_n1)}`],
    a.evo_annee != null && a.evo_annee < 0 && ['Ventes', 'r', `${mad(a.ca_annee)} depuis janvier, ${pct(a.evo_annee, 1)} face à ${an(P) - 1}`]].filter(Boolean)]).filter(([, l]) => l.length);
  const attention = alertes.length ? `<ul class="li">${alertes.map(([a, l]) => `<li><div><a href="#/carte/${a.id}">${e(a.nom)}</a>${l.map(x => `<small>${e(x[2])}</small>`).join('')}</div><div class="nb">${[...new Map(l.map(x => [x[0], x])).values()].map(x => pill(x[0], x[1])).join(' ')}</div></li>`).join('')}</ul>` : vide('Aucun aéroport sous 50 % d’occupation ni en baisse sur un an.');
  const table = tab([
    ['Aéroport', a => `<a class="nb" href="#/carte/${a.id}">${e(a.nom)}</a><small>${e(a.region || '')}</small>`],
    ['Occupation', a => a.occupation == null ? '' : `${pct(a.occupation)}${jauge(a.occupation, occC(a.occupation))}`, 1],
    ['Espaces occupés', a => `${n0(a.occupes)} sur ${n0(a.espaces)}`, 1],
    [`CA de ${mois(P.mois)}`, a => mt(a.ca_mois), 1], [`Face à ${mois(P.mois_n1)}`, a => ev(a.evo_mois), 1],
    [`CA ${an(P)}`, a => mt(a.ca_annee), 1], [`Face à ${an(P) - 1}`, a => ev(a.evo_annee), 1],
    ['Par passager', a => a.depense_pax == null ? '' : n1(a.depense_pax) + ' MAD', 1],
    ['Concessionnaires', a => n0(a.concessionnaires), 1]], d.aeroports, 'Aucun aéroport pour ces filtres.');
  return [T + filtres + K
    + `<div class="g g2">${carte('Réseau', leg + carteSvg(d) + `<p class="doux">La couleur suit l’indicateur choisi, la taille du cercle ${I.taille}. Contour schématique : les plans géoréférencés se chargeront dans le SIG du projet.</p>`)}<div>${carte('Classement : ' + (I.l.startsWith('CA') ? I.l : I.l[0].toLowerCase() + I.l.slice(1)), rang.length ? `<div class="lib-l">${classement}</div>` : vide('Aucune donnée pour cet indicateur.'))}<br>${carte('Points d’attention', attention)}</div></div>`
    + `<div class="g">${carte('Tous les indicateurs, par aéroport', table)}</div>`
    + `<p class="note">Chiffre d’affaires : ventes des concessionnaires remontées par COSMOS, jusqu’à ${mois(P.mois)}, dernier mois reçu. Chaque période est comparée à la même période un an plus tôt. Le taux d’occupation rapporte la surface des espaces loués à la surface commercialisable ; le nombre d’espaces est donné à côté. <a href="#/pilotage/pratiques">Pratiques du secteur retenues pour cet écran</a></p>`, brancher];
}

// ---------- tableaux partagés par les niveaux 2 et 3 ----------
// Montant et, dessous, son évolution sur un an : deux colonnes de moins, et le tableau tient à l'écran.
const avecEvo = (v, evo) => v == null ? '' : mt(v) + `<small class="nb">${evo == null ? 'sans vente un an plus tôt' : ev(evo) + ' sur un an'}</small>`;
const colonnesCA = P => [[`CA de ${mois(P.mois)}`, q => avecEvo(q.ca_mois, q.evo_mois), 1], [`CA ${an(P)}`, q => avecEvo(q.ca_annee, q.evo_annee), 1]];
const tableConcessions = (l, P, D, id, avecConc) => tab([
  ['Espace', q => (q.espace ? `<a class="nb" href="#/espaces/${q.espace}">${e(q.ref)}</a>` : e(q.ref)) + `<small class="nb">${e([q.zone, q.surface ? n0(q.surface) + ' m²' : ''].filter(Boolean).join(', '))}</small>`],
  ['Enseigne', q => q.pdv ? `<span class="nb">${e(q.enseigne)}</span>` + (avecConc && q.compte ? `<small><a class="nb" href="#/carte/${id}/${q.compte}">${e(q.concessionnaire || q.compte)}</a></small>` : '') : '<span class="doux nb">Sans exploitant</span>'],
  ['Activité', q => e(q.activite)], ...colonnesCA(P),
  ['CA par m²', q => q.ca_m2 == null ? '' : madx(q.ca_m2), 1], ...(avecConc ? [] : [['Part de l’aéroport', q => q.part == null ? '' : pct(q.part), 1]]),
  ['Fin de convention', q => !D.acces.conventions ? reserve : q.fin ? (q.convention ? `<a href="#/conventions/${q.convention}">${dt(q.fin)}</a>` : dt(q.fin)) : ''],
  ['Statut', q => pill(q.statut === 'Occupé' ? 'Loué' : q.statut)]], l, 'Aucun espace dans cet aéroport.');
const courbeCA = serie => courbes(serie.map(s => MOIS[+s.mois.slice(5, 7) - 1]), [{ n: 'Douze derniers mois', v: serie.map(s => s.ca) }, { n: 'Un an plus tôt', v: serie.map(s => s.ca_n1 || null), c: '#8a96a2', t: 1 }]);
const kpiCA = (r, P) => [[`CA de ${mois(P.mois)}`, mad(r.ca_mois), r.evo_mois == null ? 'pas de vente un an plus tôt' : `${pct(r.evo_mois, 1)} face à ${mois(P.mois_n1)}`, r.evo_mois == null ? '' : r.evo_mois < 0 ? 'moins' : 'plus'],
  [`CA ${libAnnee(P).replace(/^Année /, '')}`, mad(r.ca_annee), r.evo_annee == null ? 'pas de vente un an plus tôt' : `${pct(r.evo_annee, 1)} face à la même période de ${an(P) - 1}`, r.evo_annee == null ? '' : r.evo_annee < 0 ? 'moins' : 'plus']];

// ---------- niveau 2 : un aéroport ----------
function aeroport(id) {
  const d = donnees('carte_aeroport', { aeroport: id }), T0 = tete('A9', 'Carte du réseau', '<a href="#/carte">Réseau</a>');
  if (!d) return attente(T0);
  if (d.erreur) return erreur(T0, d);
  const a = d.aeroport, P = d.periodes, R = d.synthese, X = d.acces;
  const T = tete('A9', a.nom, `<a href="#/carte">Réseau</a>, ${e(a.region || '')}`, `<a class="b" href="#/espaces/${a.id}">Plan des espaces</a>`);
  if (!P.mois) return T + carte('', vide('Aucune vente reçue pour le moment.'));
  const K = kpis([['Taux d’occupation', pct(R.occupation), `${n0(R.surface_occupee)} m² sur ${n0(R.surface)}, ${sousOcc(R)}`], ...kpiCA(R, P),
    ['Dépense par passager', R.depense_pax == null ? 'n. d.' : n1(R.depense_pax) + ' MAD', R.evo_pax == null ? '' : `trafic ${pct(R.evo_pax, 1)} sur un an`],
    ['CA par m²', R.ca_m2 == null ? 'n. d.' : madx(R.ca_m2), 'douze mois, surface occupée'],
    ['Concessionnaires', n0(R.concessionnaires), `${pl(R.concessions, 'concession')}, ${pl(R.disponibles, 'espace')} ${R.disponibles > 1 ? 'disponibles' : 'disponible'}`]]);
  const conc = tab([
    ['Concessionnaire', q => `<a class="nb" href="#/carte/${a.id}/${q.compte}">${e(q.nom)}</a><small>${e(q.enseignes.join(', '))}</small>`],
    ['Concessions', q => `${n0(q.concessions)}<small>${n0(q.surface)} m²</small>`, 1], ...colonnesCA(P),
    ['Part de l’aéroport', q => q.part == null ? '' : pct(q.part), 1],
    ['Dernier échange', q => !X.activites ? reserve : q.suivi.derniere_interaction ? `${dt(q.suivi.derniere_interaction)}<small>${n0(q.suivi.interactions)} en 90 jours</small>` : '<span class="doux">Aucun</span>'],
    ['Demandes ouvertes', q => !X.reclamations ? reserve : q.suivi.demandes_ouvertes ? pill(n0(q.suivi.demandes_ouvertes), 'a') : '0', 1],
    ['Déclarations en retard', q => !X.declarations ? reserve : q.suivi.declarations_retard ? pill(n0(q.suivi.declarations_retard), 'r') : '0', 1],
    ['Dernier contrôle', q => !X.controles ? reserve : q.suivi.dernier_controle ? `${n0(q.suivi.dernier_controle.note)} / 100<small>${dt(q.suivi.dernier_controle.date)}</small>` : '<span class="doux">Aucun</span>', 1]],
    d.concessionnaires, 'Aucun concessionnaire dans cet aéroport.');
  const rep = (t, l) => carte(t, l.some(q => q.ca_annee) ? `<div class="lib-l">${barres(l.filter(q => q.ca_annee).map(q => [q.cle, q.ca_annee]))}</div>` : vide('Aucune vente.'));
  return T + K
    + `<div class="g g21">${fig('Chiffre d’affaires mensuel', courbeCA(d.serie), [['Mois', s => mois(s.mois)], ['Chiffre d’affaires', s => madx(s.ca), 1], ['Un an plus tôt', s => madx(s.ca_n1), 1], ['Passagers', s => s.pax == null ? '' : n0(s.pax), 1]], d.serie)}<div>${rep(`Par zone, ${an(P)}`, d.zones)}<br>${rep(`Par activité, ${an(P)}`, d.activites)}</div></div>`
    + `<div class="g">${carte('Concessionnaires : performance et activité', conc)}${carte('Concessions : une ligne par espace', tableConcessions(d.concessions, P, d, a.id, true))}</div>`
    + `<p class="note">Ouvrez un concessionnaire pour voir sa performance dans cet aéroport, ses concessions et le journal de son activité. Les échanges (visites, appels, réunions) sont tenus par compte : ils valent pour tous ses aéroports.</p>`;
}

// ---------- niveau 3 : un concessionnaire dans un aéroport ----------
function concessionnaire(id, cid) {
  const d = donnees('carte_concessionnaire', { aeroport: id, compte: cid }), T0 = tete('A9', 'Carte du réseau', `<a href="#/carte">Réseau</a>, <a href="#/carte/${e(id)}">${e(id)}</a>`);
  if (!d) return attente(T0);
  if (d.erreur) return erreur(T0, d);
  const a = d.aeroport, c = d.compte, P = d.periodes, R = d.performance, X = d.acces, s = d.suivi;
  const T = tete('A9', c.nom, `<a href="#/carte">Réseau</a>, <a href="#/carte/${a.id}">${e(a.nom)}</a>`, peut('comptes', 'l') ? `<a class="b p" href="#/comptes/${c.id}">Fiche du compte</a>` : '');
  if (!P.mois) return T + carte('', vide('Aucune vente reçue pour le moment.'));
  const K = kpis([...kpiCA(R, P), ['CA par m²', R.ca_m2 == null ? 'n. d.' : madx(R.ca_m2), `douze mois, ${n0(R.surface_occupee)} m² exploités`],
    ['Part de l’aéroport', R.part == null ? 'n. d.' : pct(R.part), `du chiffre d’affaires ${an(P)} de ${a.nom}`], ['Concessions', n0(R.concessions), 'dans cet aéroport']]);
  const act = dl([
    ['Dernier échange', !X.activites ? reserve : s.derniere_interaction ? dt(s.derniere_interaction) : 'Aucun échange enregistré'],
    ['Échanges sur 90 jours', !X.activites ? reserve : n0(s.interactions)],
    ['Prochain rendez-vous', !X.activites ? reserve : s.prochaine ? dt(s.prochaine) : 'Aucun rendez-vous prévu'],
    ['Demandes ouvertes', !X.reclamations ? reserve : s.demandes_ouvertes ? pill(n0(s.demandes_ouvertes), 'a') : '0'],
    ['Déclarations en retard', !X.declarations ? reserve : s.declarations_retard ? pill(n0(s.declarations_retard), 'r') : '0'],
    ['Dernier contrôle', !X.controles ? reserve : s.dernier_controle ? `${n0(s.dernier_controle.note)} / 100, le ${dt(s.dernier_controle.date)}` : 'Aucun contrôle']]);
  const journal = d.journal.length ? `<ul class="li">${d.journal.map(j => `<li><div><a href="${e(j.lien)}">${e(j.nature)} : ${e(j.libelle)}</a><small>${dt(j.date)}${j.site ? '' : ', tous aéroports'}</small></div>${pill(j.statut, j.statut === 'En retard' ? 'r' : '')}</li>`).join('')}</ul>` : vide('Aucun événement récent.');
  const ailleurs = tab([['Aéroport', q => `<a href="#/carte/${q.aeroport}/${c.id}">${e(q.nom)}</a>`], ['Concessions', q => n0(q.concessions), 1], [`CA ${an(P)}`, q => mad(q.ca_annee), 1], ['Sur un an', q => ev(q.evo_annee), 1]], d.ailleurs, 'Ce concessionnaire n’est présent que dans cet aéroport.');
  return T + `<p>${pill(c.statut)} ${pill(c.categorie, 'b_')} <span class="doux">${e(c.secteur || '')}</span></p>` + K
    + `<div class="g g21">${fig(`Chiffre d’affaires mensuel à ${a.nom}`, courbeCA(d.serie), [['Mois', q => mois(q.mois)], ['Chiffre d’affaires', q => madx(q.ca), 1], ['Un an plus tôt', q => madx(q.ca_n1), 1]], d.serie)}${carte('Activité', act)}</div>`
    + `<div class="g">${carte('Ses concessions dans cet aéroport', tableConcessions(d.concessions, P, d, a.id, false))}</div>`
    + `<div class="g g2">${carte('Journal d’activité', journal)}${carte('Dans les autres aéroports', ailleurs)}</div>`;
}

export function carteReseau([id, cid]) { return id && cid ? concessionnaire(id, cid) : id ? aeroport(id) : reseau() }
export default { carte: carteReseau };

Object.assign(A, {
  'ct-geo': async () => {
    try {
      const g = await lire('couche_carte', { region: F.region, activite: F.activite }), u = URL.createObjectURL(new Blob([JSON.stringify(g, null, 1)], { type: 'application/geo+json' })), l = document.createElement('a');
      l.href = u; l.download = 'carte-du-reseau.geojson'; l.click(); setTimeout(() => URL.revokeObjectURL(u), 5e3); toast('Couche prête : ' + g.features.length + ' aéroports');
    } catch (x) { toast(x.message, 'r') }
  }
});
