// A5, Pilotage des concessions : pratiques des aéroports de référence appliquées aux données du réseau.
// Les calculs sont faits par le serveur (pilotage.py) ; cet écran les présente et déclenche les actions.
import { charger, S, A, L, by, e, peut, n0, n1, mad, madx, pct, dt, dh, mois, evo, plus, get, faire, creer, toast, pill, btn, kpis, carte, vide, onglets, lk, tab, form, fig, barres, courbes, tete, pdvN, rendre, MOIS } from './noyau.js';

let P = null, PV = -1, enCours = false;
function donnees() {
  if (P && PV === S.v) return P;
  if (!enCours) { enCours = true; const v = S.v; get('/api/pilotage').then(r => { P = r; PV = v === S.v ? v : -1 }).catch(x => { P = { erreur: x.message }; PV = S.v }).finally(() => { enCours = false; rendre() }) }
  return P;
}
const ONG = [['echeances', 'Échéances'], ['minimum', 'Minimum garanti'], ['reperes', 'Indicateurs de référence'], ['qualite', 'Qualité des ventes'], ['audit', 'Plan d’audit'], ['previsions', 'Prévisions'], ['pratiques', 'Bonnes pratiques']];
const jauge = (v, max = 100, c = '') => `<div class="jg ${c}" role="img" aria-label="${n0(v)} sur ${n0(max)}"><i style="width:${Math.max(2, Math.min(100, v / max * 100))}%"></i></div>`;
const m3 = m => MOIS[+m.slice(5, 7) - 1] + ' ' + m.slice(0, 4), m2 = m => MOIS[+m.slice(5, 7) - 1] + ' ' + m.slice(2, 4);
const Q = { 4: ['Quart supérieur', 'v'], 3: ['Au-dessus de la médiane', 'b_'], 2: ['Sous la médiane', 'a'], 1: ['Quart inférieur', 'r'] };
const quart = q => q ? pill(...Q[q]) : '';
const sansDroit = () => vide('Votre profil ne donne pas accès à ces données.');

function echeances(d) {
  const x = d.echeances; if (!x) return sansDroit(); const t = Object.fromEntries(x.tranches);
  return kpis([['Échues', n0(t['Échue']), 'encore en vigueur', t['Échue'] ? 'r' : ''], ['Moins de 6 mois', n0(t['Moins de 6 mois']), 'décision urgente', t['Moins de 6 mois'] ? 'r' : ''], ['6 à 12 mois', n0(t['6 à 12 mois']), 'consultation à lancer'], ['12 à 18 mois', n0(t['12 à 18 mois']), 'cahier des charges à préparer'], ['Sans consultation', n0(x.sans_consultation), 'échéance à moins d’un an', x.sans_consultation ? 'r' : '']])
    + `<p class="note">La remise en concurrence d’un espace se prépare 12 à 18 mois avant la fin de la convention : le temps de fixer un prix de réserve à partir des ventes réelles, de consulter et d’organiser la transition sans fermeture.</p>`
    + carte('Conventions qui se terminent dans les 18 mois', tab([
      ['Convention', o => `${lk('conventions', o.convention, o.ref)}<small>${e(o.objet)}</small>`], ['Concessionnaire', o => lk('comptes', o.compte, o.nom)], ['Espace', o => o.espace ? lk('espaces', o.espace, o.espace_ref || o.espace) : ''],
      ['Échéance', o => `${dt(o.fin)}<small>${o.jours < 0 ? 'échue depuis ' + n0(-o.jours) + ' j' : 'dans ' + n0(o.jours) + ' j'}</small>`], ['Horizon', o => pill(o.tranche, o.jours <= 183 ? 'r' : o.jours <= 365 ? 'a' : 'b_')],
      ['Action à engager', o => e(o.action) + (o.preavis_depasse ? '<br>' + pill('Préavis dépassé', 'r') : '')],
      ['', o => o.consultation ? `<a class="b s" href="#/consultations/${o.consultation}">Voir la consultation</a>` : peut('ventes', 'c') && o.espace ? btn('Préparer la consultation', 'pl-cons', { espace: o.espace, ref: o.ref, er: o.espace_ref || '' }, 's') : '']], x.conventions, 'Aucune convention ne se termine dans les 18 mois.'));
}

function minimum(d) {
  const x = d.minimum; if (!x) return sansDroit(); const s = x.synthese;
  const etat = o => o.au_minimum ? pill('Au minimum garanti', 'r') : o.couverture < 115 ? pill('Proche du minimum', 'a') : pill('Au-dessus', 'v');
  return kpis([['Conventions suivies', n0(s.suivies), 'en vigueur, avec ventes'], ['Au minimum garanti', n0(s.au_minimum), s.part != null ? pct(s.part) + ' des conventions' : '', s.au_minimum ? 'r' : ''], ['Écart à combler', mad(s.manque), 'part variable manquante sur 12 mois'], ['Redevance variable', mad(s.redevance_variable), 'retenue sur 12 mois']])
    + `<p class="note">La redevance variable retenue est le plus élevé de deux montants : le pourcentage du chiffre d’affaires ou le minimum garanti. Une convention qui reste au minimum signale un point de vente sous son potentiel, ou un minimum fixé trop haut. Ces montants sont des simulations : le calcul définitif relève de l’ERP.</p>`
    + carte('Couverture du minimum garanti, 12 derniers mois', tab([
      ['Convention', o => `${lk('conventions', o.convention, o.ref)}<small>${e(o.enseigne)}, ${e(o.aeroport)}</small>`], ['Concessionnaire', o => lk('comptes', o.compte, o.nom)], ['CA', o => mad(o.ca), 1], ['Part variable', o => mad(o.variable), 1], ['Minimum garanti', o => mad(o.minimum), 1],
      ['Couverture', o => `${pct(o.couverture)}${jauge(o.couverture, 200, o.au_minimum ? 'r' : o.couverture < 115 ? 'a' : '')}`], ['Mois au minimum', o => `${o.mois_au_minimum} sur ${o.mois}`, 1], ['Taux d’effort', o => pct(o.taux_effort), 1], ['Situation', etat]], x.conventions))
    + `<p class="doux" style="margin-top:10px">Couverture : part variable rapportée au minimum garanti ; en dessous de 100 %, c’est le minimum qui s’applique. Taux d’effort : redevance totale (variable retenue et loyer fixe) rapportée au chiffre d’affaires.</p>`;
}

function reperes(d) {
  const x = d.reperes, r = x.reseau, l = x.aeroports;
  return kpis([['Dépense par passager', r.depense_pax != null ? n1(r.depense_pax) + ' MAD' : 'n. d.', 'réseau, 12 mois'], ['Taux de pénétration', pct(r.penetration), 'tickets pour 100 passagers'], ['Panier moyen', r.panier != null ? n0(r.panier) + ' MAD' : 'n. d.', 'par ticket'], ['CA au m²', r.ca_m2 != null ? mad(r.ca_m2) : 'n. d.', 'surface ouverte']])
    + `<p class="note">Ces quatre indicateurs sont les repères usuels du secteur. Rapporter les ventes au trafic permet de comparer des aéroports de tailles différentes et de distinguer un problème d’offre (peu d’acheteurs) d’un problème de panier. La comparaison se fait ici entre les aéroports du réseau, de ${e(m3(x.mois[0]))} à ${e(m3(x.mois.at(-1)))}.</p>`
    + `<div class="g g2">${fig('Dépense par passager', barres(l.map(o => [o.nom, o.depense_pax || 0]), v => n1(v) + ' MAD'), null, null, 'CA des concessions rapporté au trafic')}${fig('Taux de pénétration', barres(l.map(o => [o.nom, o.penetration || 0]).sort((a, b) => b[1] - a[1]), v => n1(v) + ' %', 'var(--s3)'), null, null, 'Tickets pour 100 passagers')}</div>`
    + carte('Comparaison par aéroport', tab([['Aéroport', o => `<strong>${e(o.nom)}</strong><small>${n0(o.pdvs)} point(s) de vente</small>`], ['Passagers', o => n0(o.pax), 1], ['CA', o => mad(o.ca), 1],
      ['Dépense par passager', o => `${n1(o.depense_pax)} MAD<small>${pct(evo(o.depense_pax, o.depense_pax_n1), 1)} sur un an</small>`, 1], ['Pénétration', o => pct(o.penetration), 1], ['Panier', o => n0(o.panier) + ' MAD', 1], ['CA au m²', o => mad(o.ca_m2), 1],
      ['Trafic', o => pct(o.evo_pax, 1), 1], ['Ventes', o => pct(o.evo_ca, 1), 1], ['Position', o => quart(o.q_depense_pax)]], l))
    + `<p class="doux" style="margin-top:10px">Position : rang de la dépense par passager parmi les aéroports du réseau. Lorsque les ventes progressent moins vite que le trafic, la dépense par passager recule : c’est le premier signal à examiner.</p>`;
}

const STA = { Ouverte: 'r', Rejetée: 'a', Justifiée: 'b_', Corrigée: 'v' };
function qualite(d, vue = 'a-traiter') {
  const tous = [...L('anomalies')].sort((a, b) => b.mois.localeCompare(a.mois) || a.pdv.localeCompare(b.pdv)), att = tous.filter(a => ['Ouverte', 'Rejetée'].includes(a.statut)), v = peut('declarations', 'v');
  const l = vue === 'toutes' ? tous : att, pd = a => by('pdvs', a.pdv);
  return kpis([['À traiter', n0(tous.filter(a => a.statut === 'Ouverte').length), 'anomalies ouvertes', att.length ? 'r' : ''], ['Gravité haute', n0(att.filter(a => a.gravite === 'Haute').length), 'parmi celles à traiter'], ['Nouvel envoi attendu', n0(tous.filter(a => a.statut === 'Rejetée').length), 'remontées rejetées'], ['Traitées', n0(tous.length - att.length), 'justifiées ou corrigées']])
    + `<p class="note">Chaque remontée de ventes reçue de COSMOS est contrôlée avant de servir au rapprochement des déclarations. Un mois manquant ou des ventes qui décrochent du trafic sont les premiers signes d’une caisse en panne ou contournée.</p>`
    + `<div class="filtres"><a class="b s ${vue !== 'toutes' ? 'p' : ''}" href="#/pilotage/qualite">À traiter (${att.length})</a> <a class="b s ${vue === 'toutes' ? 'p' : ''}" href="#/pilotage/qualite/toutes">Toutes (${tous.length})</a></div>`
    + carte('Anomalies de remontée', tab([['Mois', a => e(m3(a.mois))], ['Point de vente', a => `<strong>${e(pd(a) ? pdvN(pd(a)) : a.pdv)}</strong><small>${lk('comptes', a.compte)}</small>`], ['Contrôle', a => `${e(a.libelle)}<br>${pill('Gravité ' + a.gravite.toLowerCase(), a.gravite === 'Haute' ? 'r' : 'a')}`],
      ['Constat', a => e(a.detail) + (a.decision ? `<small>${e({ justifier: 'Justifiée', corriger: 'Corrigée', rejeter: 'Rejetée' }[a.decision.type])} le ${dh(a.decision.date)} : ${e(a.decision.motif)}</small>` : '')], ['Statut', a => pill(a.statut, STA[a.statut]) + (a.isolee ? '<small>Donnée mise à l’écart</small>' : '')],
      ['', a => v && ['Ouverte', 'Rejetée'].includes(a.statut) ? btn(a.statut === 'Rejetée' ? 'Corriger' : 'Traiter', 'an-traiter', { id: a.id }, 's') : '']], l, vue === 'toutes' ? 'Aucune anomalie enregistrée.' : 'Aucune anomalie à traiter : toutes les remontées sont conformes.'))
    + '<br>' + carte('Contrôles appliqués à chaque remontée', tab([['Contrôle', r => `<strong>${e(r[0])}</strong>`], ['Ce qui est vérifié', r => e(r[1])], ['Gravité', r => pill(r[2], r[2] === 'Haute' ? 'r' : 'a')]], [
      ['Remontée manquante', 'Un point de vente ouvert n’a transmis aucune vente sur le mois.', 'Haute'], ['Chiffre d’affaires nul ou négatif', 'Le montant du mois est nul ou négatif alors que l’aéroport a du trafic.', 'Haute'],
      ['Baisse non expliquée par le trafic', `Les ventes reculent sur un an d’au moins ${n0(d.seuils.decrochage)} points de plus que le trafic.`, 'Haute ou moyenne'], ['Panier moyen atypique', `Le panier moyen s’écarte de plus de ${n0(d.seuils.panier * 100)} % de son niveau habituel.`, 'Moyenne'],
      ['Tickets ou détail incohérents', 'Des ventes sans ticket, ou un détail par produit qui ne retrouve pas le total.', 'Moyenne']]));
}

function audit(d) {
  const x = d.audit; if (!x) return sansDroit(); const s = x.synthese, N = { 'Élevé': 'r', 'Modéré': 'a', 'Faible': 'v' }, w = x.poids;
  return kpis([['Risque élevé', n0(s['Élevé']), 'audit sur site', s['Élevé'] ? 'r' : ''], ['Risque modéré', n0(s['Modéré']), 'audit sur pièces'], ['Risque faible', n0(s['Faible']), 'surveillance courante'], ['Concessionnaires', n0(x.concessionnaires.length), 'classés']])
    + `<p class="note">Le plan d’audit classe les concessionnaires selon le risque de sous-déclaration, pour engager d’abord les contrôles là où ils rapportent le plus. Le score additionne cinq signaux, sur 100 points.</p>`
    + carte('Classement par risque', tab([['Concessionnaire', o => `${lk('comptes', o.compte, o.nom)}<small>${n0(o.pdvs)} point(s) de vente</small>`], ['Score', o => `<strong>${o.score}</strong> / 100${jauge(o.score, 100, N[o.niveau] === 'v' ? '' : N[o.niveau])}`], ['Niveau', o => pill(o.niveau, N[o.niveau])],
      ['Signaux', o => o.motifs.length ? `<ul class="pts">${o.motifs.map(m => `<li>${e(m)}</li>`).join('')}</ul>` : '<span class="doux">Aucun signal</span>'], ['Dernier contrôle', o => o.dernier_controle ? dt(o.dernier_controle) : '<span class="doux">Jamais</span>'], ['Action recommandée', o => e(o.action)],
      ['', o => o.score >= 30 && peut('activites', 'c') ? btn('Programmer', 'au-prog', { compte: o.compte }, 's') : '']], x.concessionnaires))
    + '<br>' + carte('Méthode de calcul', tab([['Signal', r => `<strong>${e(r[0])}</strong>`], ['Points', r => r[1], 1], ['Maximum atteint lorsque', r => e(r[2])]], [
      ['Écarts avec COSMOS', w.ecarts, 'trois écarts ou plus entre le chiffre d’affaires déclaré et les ventes remontées'], ['Anomalies de remontée', w.anomalies, 'plusieurs anomalies non traitées, surtout de gravité haute'], ['Déclarations en retard', w.retards, 'un quart des déclarations déposées après l’échéance'],
      ['Ventes décrochées du trafic', w.decrochage, 'un écart de 50 points entre l’évolution des ventes et celle du trafic'], ['Ancienneté du dernier contrôle', w.controle, 'aucun contrôle depuis un an']]));
}

function previsions(d) {
  const x = d.previsions; if (!x.mois.length) return vide('L’historique est trop court pour établir une prévision.');
  const h = x.historique, labs = [...h.map(k => m2(k[0])), ...x.mois.map(m2)], vide_ = Array(h.length - 1).fill(null);
  const serie = k => [...vide_, h.at(-1)[1], ...x.reseau.map(r => r[k])];
  return kpis([...x.reseau.map(r => [m3(r.mois), mad(r.ca), `${pct(evo(r.ca, r.n1), 1)} sur un an`]), ['Erreur constatée', x.erreur != null ? pct(x.erreur) : 'n. d.', 'sur les 3 derniers mois connus']])
    + `<p class="note">La prévision multiplie le trafic attendu par la dépense par passager attendue, chacun repris du même mois de l’année précédente et corrigé de la tendance récente. La fourchette vient de l’erreur que la même méthode aurait commise sur les trois derniers mois connus. C’est une aide à la préparation des saisons, pas un engagement.</p>`
    + fig('Ventes du réseau : 12 mois réalisés, 3 mois prévus', courbes(labs, [{ n: 'Réalisé', v: [...h.map(k => k[1]), ...x.mois.map(() => null)] }, { n: 'Prévu', v: serie('ca'), c: 'var(--s2)' }, { n: 'Fourchette basse', v: serie('bas'), c: '#b9c2cb' }, { n: 'Fourchette haute', v: serie('haut'), c: '#b9c2cb' }], { h: 250, zero: false }))
    + carte('Prévision par aéroport', tab([['Aéroport', o => `<strong>${e(o.nom)}</strong>`], ...x.mois.map((m, i) => [m3(m), o => { const p = o.previsions[i]; return p ? `${mad(p.ca)}<small>${mad(p.bas)} à ${mad(p.haut)} · ${pct(evo(p.ca, p.n1), 1)}</small>` : '' }, 1]),
      ['Trafic attendu', o => n0(o.previsions[0].pax) + `<small>${e(m3(x.mois[0]))}</small>`, 1], ['Dépense par passager', o => n1(o.previsions[0].depense_pax) + ' MAD', 1], ['Erreur constatée', o => o.erreur != null ? pct(o.erreur) : 'n. d.', 1]], x.aeroports));
}

function pratiques(d) {
  const C = { 'En place': 'v', 'Nouveau': 'b_', 'À prévoir': 'a' }, themes = [...new Set(d.pratiques.map(p => p.theme))], n = k => d.pratiques.filter(p => p.statut === k).length;
  return kpis([['Pratiques recensées', n0(d.pratiques.length), 'périmètre CRM'], ['Déjà en place', n0(n('En place')), 'dans la maquette d’origine'], ['Ajoutées', n0(n('Nouveau')), 'dans cette version'], ['À prévoir', n0(n('À prévoir')), 'non couvertes', n('À prévoir') ? 'a' : '']])
    + `<p class="note">Ce référentiel rapproche la maquette des pratiques observées dans les aéroports de référence, limité au périmètre du CRM. Chaque ligne renvoie à l’écran qui la met en œuvre.</p>`
    + themes.map(t => carte(t, tab([['Pratique', p => `<strong>${e(p.pratique)}</strong><small>${e(p.pourquoi)}</small>`], ['Source', p => `<span class="doux">${e(p.source)}</span>${p.controle ? `<small>${e(p.controle)}</small>` : ''}`], ['Dans la maquette', p => pill(p.statut, C[p.statut])], ['', p => `<a class="b s" href="#/${p.ecran}">Ouvrir</a>`]], d.pratiques.filter(p => p.theme === t)))).join('<br>');
}

export function pilotage([o = 'echeances', p1]) {
  const T = tete('A5', 'Pilotage des concessions', 'Les pratiques des aéroports de référence, appliquées aux données du réseau.') + onglets(ONG, o, '#/pilotage'), d = donnees();
  if (!d) return T + '<div class="c"><p class="doux">Calcul en cours…</p></div>';
  if (d.erreur) return T + `<div class="note r">${e(d.erreur)}</div>`;
  return T + ({ echeances, minimum, reperes, qualite, audit, previsions, pratiques }[o] || echeances)(d, p1);
}

Object.assign(A, {
  'pl-cons': d => form({ titre: 'Préparer la consultation', intro: `<p>La consultation portera sur l’espace <strong>${e(d.er)}</strong>, occupé jusqu’à la fin de la convention ${e(d.ref)}.</p>`, val: { objet: `Attribution de l’espace ${d.er} à l’échéance de ${d.ref}`, limite: plus(45) + 'T12:00', ouverture: plus(46) + 'T10:00' },
    champs: [{ k: 'objet', l: 'Objet', req: 1, lg: 1 }, { k: 'limite', l: 'Limite de réception', type: 'datetime-local', req: 1 }, { k: 'ouverture', l: 'Ouverture autorisée', type: 'datetime-local', req: 1 }], bouton: 'Lancer la consultation',
    ok: async v => { const r = await creer('consultations', { ...v, espace: d.espace }); toast('Consultation lancée'); location.hash = '#/consultations/' + r.id } }),
  'an-traiter': d => { const a = by('anomalies', d.id), p = by('pdvs', a.pdv), rej = a.statut === 'Rejetée'; form({ titre: 'Traiter l’anomalie', large: 1,
    intro: `<p><strong>${e(p ? pdvN(p) : a.pdv)}</strong>, ${e(m3(a.mois))}. ${e(a.libelle)} : ${e(a.detail)}</p>${a.attendu != null ? `<p class="doux">Valeur attendue d’après l’historique et le trafic : ${n0(a.attendu)}${a.regle === 'panier' ? ' MAD par ticket' : ' MAD'}.</p>` : ''}`,
    val: { decision: rej ? 'corriger' : '' }, bouton: 'Enregistrer la décision',
    champs: [{ k: 'decision', l: 'Décision', req: 1, lg: 1, opts: [...(rej ? [] : [['justifier', 'Justifier : la donnée est exacte, l’écart s’explique'], ['rejeter', 'Rejeter la remontée et demander un nouvel envoi']]), ['corriger', 'Corriger la vente avec les montants confirmés']] },
      { k: 'ca', l: 'CA corrigé (MAD)', type: 'number', min: 0 }, { k: 'tickets', l: 'Tickets corrigés', type: 'number', min: 1, pas: 1 }, { k: 'motif', l: 'Motif ou pièce justificative', type: 'texte', req: 1, lg: 1 }],
    ok: async v => { const ca = v.ca === '' || v.ca == null ? NaN : +v.ca; if (v.decision === 'corriger' && (!(ca >= 0) || !(+v.tickets > 0))) throw new Error('Pour corriger, indiquez le chiffre d’affaires et le nombre de tickets confirmés.'); const r = await faire('traiter_anomalie', { id: a.id, decision: v.decision, motif: v.motif, ca: v.ca, tickets: v.tickets }); if (r.recharger) await charger(); toast('Anomalie : ' + r.statut.toLowerCase()) } }) },
  'au-prog': async d => { const c = by('comptes', d.compte); await creer('activites', { type: 'Tâche', objet: 'Audit du chiffre d’affaires : ' + c.nom, compte: c.id, date: plus(7) + 'T09:00', resp: S.moi.id, statut: 'Prévu', priorite: 'Haute', resultat: '', compteRendu: '', lien: '#/pilotage/audit', canal: 'Plan d’audit' }); toast('Audit programmé dans votre agenda') }
});
