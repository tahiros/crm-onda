// Mode hors ligne : une trousse de données limitée, chiffrée sur le terminal par un code choisi par l'utilisateur,
// des saisies préparées sans réseau, et leur transmission au retour de la connexion.
const CT = 'crm-trousse', CF = 'crm-saisies';
let cle = null, trousse = null;      // clé et trousse déchiffrée : en mémoire seulement, perdues à la fermeture de la page
const e = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const lit = k => { try { return JSON.parse(localStorage.getItem(k) || 'null') } catch { return null } };
const pose = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch { throw new Error('La mémoire du navigateur est pleine.') } };
const b64 = b => { let s = ''; const u = new Uint8Array(b); for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(s) };
const d64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
const deriver = async (code, sel) => crypto.subtle.deriveKey({ name: 'PBKDF2', salt: sel, iterations: 150000, hash: 'SHA-256' }, await crypto.subtle.importKey('raw', new TextEncoder().encode(code), 'PBKDF2', false, ['deriveKey']), { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
const chiffrer = async (k, o) => { const iv = crypto.getRandomValues(new Uint8Array(12)); return { iv: b64(iv), c: b64(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, k, new TextEncoder().encode(JSON.stringify(o)))) } };
const dechiffrer = async (k, { iv, c }) => JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: d64(iv) }, k, d64(c))));
const maintenant = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 16) };
const dh = d => d ? `${d.slice(8, 10)}/${d.slice(5, 7)}/${d.slice(0, 4)}${d.length > 10 ? ' à ' + d.slice(11, 16) : ''}` : '';

export function etatTrousse() {
  const t = lit(CT), f = lit(CF); if (!t) return { presente: false, saisies: f?.n || 0, deverrouillee: false };
  return { presente: true, user: t.user, nom: t.nom, preparee: t.preparee, expire: t.expire, expiree: t.expire < maintenant(), deverrouillee: !!cle, saisies: f?.n || 0, volumes: t.volumes || {} }
}
export function oublierTrousse() { localStorage.removeItem(CT); localStorage.removeItem(CF); cle = null; trousse = null }
export async function preparerTrousse(code, donnees) {
  if (!crypto?.subtle) throw new Error('Ce navigateur ne sait pas chiffrer la trousse : le mode hors ligne demande une connexion sécurisée (https).');
  if (String(code).length < 6) throw new Error('Le code de déverrouillage compte au moins 6 caractères.');
  const av = lit(CF); let file = [];
  if (av?.n) { if (!cle) throw new Error('Des saisies préparées attendent encore : transmettez-les avant de refaire la trousse.'); file = await dechiffrer(cle, av.d) }
  const sel = crypto.getRandomValues(new Uint8Array(16)); cle = await deriver(String(code), sel); trousse = donnees;
  pose(CT, { user: donnees.user.id, nom: donnees.user.nom, preparee: donnees.preparee, expire: donnees.expire, volumes: donnees.volumes, sel: b64(sel), essais: 0, d: await chiffrer(cle, donnees) }); await ecrireFile(file)
}
export async function deverrouiller(code) {
  const t = lit(CT); if (!t) throw new Error('Aucune trousse sur ce terminal.');
  if (t.expire < maintenant()) { localStorage.removeItem(CT); throw new Error('La trousse a expiré : ses données ont été effacées du terminal. Reconnectez-vous pour en préparer une nouvelle.') }
  try { const k = await deriver(String(code), d64(t.sel)); trousse = await dechiffrer(k, t.d); cle = k; pose(CT, { ...t, essais: 0 }); return trousse }
  catch { t.essais = (t.essais || 0) + 1; if (t.essais >= 5) { oublierTrousse(); throw new Error('Cinq codes erronés : la trousse et les saisies en attente ont été effacées de ce terminal.') } pose(CT, t); throw new Error(`Code erroné. Encore ${5 - t.essais} essai(s) avant l’effacement de la trousse.`) }
}
async function ecrireFile(l) { if (!cle) throw new Error('Trousse verrouillée.'); pose(CF, { n: l.length, d: await chiffrer(cle, l) }) }
export async function fileLocale() { const f = lit(CF); if (!f?.n) return []; if (!cle) throw new Error('Saisissez votre code pour lire les saisies en attente.'); return dechiffrer(cle, f.d) }
export async function ajouterSaisie(type, donnees) {
  const l = await fileLocale(), a = new Uint8Array(9); crypto.getRandomValues(a);
  const op = { cle: `${trousse.user.id}-${Date.now().toString(36)}-${[...a].map(x => x.toString(16).padStart(2, '0')).join('')}`, type, prepare: maintenant(), donnees, etat: 'En attente', essais: 0 }; l.push(op); await ecrireFile(l); return op
}
export async function retirerSaisie(c) { await ecrireFile((await fileLocale()).filter(o => o.cle !== c)) }
// Envoie les saisies en attente. Le serveur répond saisie par saisie : les réussies et les rejetées quittent la file, les autres y restent avec leur motif.
export async function transmettre(forcer = false) {
  const l = await fileLocale(), envoi = l.filter(o => forcer || o.etat !== 'À corriger'); if (!envoi.length) return { reussies: 0, erreurs: 0, rejetees: 0, resultats: [] };
  const r = await fetch('/api/action/synchroniser', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ operations: envoi.map(({ cle, type, prepare, donnees }) => ({ cle, type, prepare, donnees })) }) });
  if (!r.ok) { const x = new Error((await r.json().catch(() => ({}))).erreur || 'Transmission impossible.'); x.code = r.status; throw x }
  const res = (await r.json()).res, par = Object.fromEntries(res.resultats.map(q => [q.cle, q]));
  await ecrireFile(l.filter(o => !par[o.cle] || !['Réussie', 'Rejetée', 'Abandonnée'].includes(par[o.cle].statut)).map(o => par[o.cle] ? { ...o, etat: par[o.cle].statut, message: par[o.cle].message, essais: par[o.cle].essais || o.essais + 1 } : o)); return res
}

// ---------- coque hors ligne : consultation de la trousse et préparation de saisies, sans serveur ----------
export function ouvrirHorsLigne(racine, { demo = false } = {}) {
  let vue = ['comptes'], msg = '';
  const T = () => trousse, cpt = i => T().comptes.find(c => c.id === i);
  const bandeau = () => `<div class="note a" role="status">${demo ? 'Démonstration du mode hors ligne : vous voyez ce que le terminal affiche sans réseau.' : 'Hors connexion. Vous consultez la trousse emportée sur ce terminal ; vos saisies partiront au retour du réseau.'} ${demo ? '<a class="b s" href="#/terrain/mobile">Revenir à l’application</a>' : '<button type="button" class="b s" data-h="recharger">Réessayer la connexion</button>'}</div>`;
  const cadre = h => `<div class="${demo ? '' : 'choix porte'}"><div style="max-width:760px;margin:0 auto;text-align:left">${demo ? '' : '<div class="marque"><i>C</i><div>CRM commercial<small>Mode hors ligne</small></div></div>'}${bandeau()}${msg ? `<p class="note v" role="status">${e(msg)}</p>` : ''}${h}</div></div>`;
  const verrou = () => { const s = etatTrousse(); return cadre(!s.presente ? `<h1>Aucune trousse sur ce terminal</h1><p>Le mode hors ligne se prépare avec une connexion : ouvrez « Mobile terrain », puis « Préparer le mode hors ligne ».</p>${s.saisies ? `<p>${s.saisies} saisie(s) préparée(s) attendent la reconnexion.</p>` : ''}` : `<h1>Trousse de ${e(s.nom)}</h1><p>Préparée le ${dh(s.preparee)}, lisible jusqu’au ${dh(s.expire)}. ${s.saisies} saisie(s) en attente de transmission.</p><form data-f="code" class="login" novalidate><label><span>Code de déverrouillage</span><input name="code" type="password" autocomplete="off" required autofocus></label><p class="erreur" role="alert" hidden></p><button type="submit" class="b p">Ouvrir la trousse</button></form>`) };
  const onglet = (k, l) => `<a href="#" data-h="aller" data-v="${k}" ${vue[0] === k ? 'aria-current="page"' : ''}>${l}</a>`;
  const tetiere = n => `<h1 style="margin:14px 0 4px">Trousse de ${e(T().user.nom)}</h1><p class="doux">Préparée le ${dh(T().preparee)}, lisible jusqu’au ${dh(T().expire)}.</p><nav class="onglets" aria-label="Sections">${onglet('comptes', `Comptes (${T().comptes.length})`)}${onglet('agenda', `Agenda (${T().agenda.length})`)}${onglet('demandes', `Demandes (${T().demandes.length})`)}${onglet('saisies', `Saisies préparées (${n})`)}</nav>`;
  const liste = (l, f, v) => l.length ? `<section class="c"><ul class="li">${l.map(f).join('')}</ul></section>` : `<section class="c"><div class="vide"><p>${v}</p></div></section>`;
  async function ecran() {
    if (!trousse) return verrou(); const file = await fileLocale(), [v, id] = vue;
    if (v === 'compte') { const c = cpt(id), ct = T().contacts.filter(p => p.compte === id), pv = T().pdvs.filter(p => p.compte === id), cv = T().conventions.filter(q => q.compte === id);
      return cadre(tetiere(file.length) + `<p style="margin:12px 0"><a href="#" data-h="aller" data-v="comptes">Tous les comptes</a></p><section class="c"><div class="ct"><h2>${e(c.nom)}</h2><div class="actions"><button type="button" class="b" data-h="aller" data-v="note" data-id="${e(id)}">Préparer une note de terrain</button><button type="button" class="b p" data-h="aller" data-v="echange" data-id="${e(id)}">Préparer un compte rendu</button></div></div><dl><dt>Activité</dt><dd>${e(c.secteur)}</dd><dt>Statut</dt><dd>${e(c.statut)}, ${e(c.categorie)}</dd><dt>Adresse</dt><dd>${e([c.adresse, c.ville].filter(Boolean).join(', ')) || 'Non renseignée'}</dd><dt>Téléphone</dt><dd>${c.tel ? `<a href="tel:${e(c.tel)}">${e(c.tel)}</a>` : 'Non renseigné'}</dd><dt>E-mail</dt><dd>${e(c.email) || 'Non renseigné'}</dd></dl></section><br>` +
        `<section class="c"><div class="ct"><h2>Contacts</h2></div>${ct.length ? `<ul class="li">${ct.map(p => `<li><div><strong>${e(p.nom)}</strong><small>${e(p.fonction)}</small></div><span>${p.tel ? `<a href="tel:${e(p.tel)}">${e(p.tel)}</a>` : ''}</span></li>`).join('')}</ul>` : '<p class="doux">Aucun contact emporté.</p>'}</section><br><section class="c"><div class="ct"><h2>Points de vente et conventions</h2></div><ul class="li">${pv.map(p => `<li><div><strong>${e(p.enseigne)}</strong><small>${e(p.aeroport)}, ${e(p.activite)}${p.horaires ? ', ' + e(p.horaires) : ''}</small></div></li>`).join('')}${cv.map(q => `<li><div><strong>${e(q.ref)}</strong><small>${e(q.objet)}</small></div><span>${e(q.statut)}, jusqu’au ${dh(q.fin)}</span></li>`).join('') || ''}</ul>${pv.length + cv.length ? '' : '<p class="doux">Rien à afficher.</p>'}</section>`) }
    if (v === 'echange' || v === 'note') { const c = cpt(id), ct = T().contacts.filter(p => p.compte === id);
      const champs = v === 'echange' ? `<label><span>Nature de l’échange</span><select name="type" required>${T().typesEchange.map(t => `<option>${e(t)}</option>`).join('')}</select></label><label><span>Contact</span><select name="contact"><option value="">Aucun contact précis</option>${ct.map(p => `<option value="${e(p.id)}">${e(p.nom)}</option>`).join('')}</select></label><label class="lg"><span>Objet</span><input name="objet" required maxlength="200"></label><label class="lg"><span>Résultat</span><input name="resultat" maxlength="300"></label><label class="lg"><span>Compte rendu</span><textarea name="compteRendu" rows="5"></textarea></label>`
        : `<label class="lg"><span>Constats</span><textarea name="constats" rows="3"></textarea></label><label class="lg"><span>Décisions</span><textarea name="decisions" rows="3"></textarea></label><label class="lg"><span>Besoins exprimés</span><textarea name="besoins" rows="3"></textarea></label><label class="lg"><span>Actions à mener, une par ligne</span><textarea name="actions" rows="3"></textarea></label>`;
      return cadre(tetiere(file.length) + `<p style="margin:12px 0"><a href="#" data-h="aller" data-v="compte" data-id="${e(id)}">Retour à ${e(c.nom)}</a></p><section class="c"><div class="ct"><h2>${v === 'echange' ? 'Compte rendu d’échange' : 'Note de terrain'} : ${e(c.nom)}</h2></div><form data-f="${v}" data-id="${e(id)}" novalidate><div class="ch">${champs}</div><p class="erreur" role="alert" hidden></p><p class="doux" style="margin:10px 0">La saisie garde l’heure du terminal et votre nom. Elle rejoindra l’historique du compte à la reconnexion.</p><button type="submit" class="b p">Mettre en attente de transmission</button></form></section>`) }
    if (v === 'agenda') return cadre(tetiere(file.length) + '<br>' + liste(T().agenda, a => `<li><div><strong>${e(a.objet)}</strong><small>${dh(a.date)}, ${e(a.type)}${cpt(a.compte) ? ', ' + e(cpt(a.compte).nom) : ''}</small></div></li>`, 'Rien de prévu dans les quatorze jours.'));
    if (v === 'demandes') return cadre(tetiere(file.length) + '<br>' + liste(T().demandes, r => `<li><div><strong>${e(r.ref)}</strong><small>${e(r.objet)}${cpt(r.compte) ? ', ' + e(cpt(r.compte).nom) : ''}</small></div><span>${e(r.priorite)}, ${e(r.statut)}</span></li>`, 'Aucune demande ouverte à votre nom.'));
    if (v === 'saisies') return cadre(tetiere(file.length) + '<br>' + liste(file, o => `<li><div><strong>${e(o.type === 'echange' ? o.donnees.objet : 'Note de terrain')}</strong><small>${e(cpt(o.donnees.compte)?.nom || o.donnees.compte)}, préparée le ${dh(o.prepare)}${o.message ? '. ' + e(o.message) : ''}</small></div><span>${e(o.etat)} <button type="button" class="b s" data-h="retirer" data-c="${e(o.cle)}">Retirer</button></span></li>`, 'Aucune saisie en attente.') + (file.length && (demo || navigator.onLine) ? '<p style="margin-top:12px"><button type="button" class="b p" data-h="envoyer">Transmettre maintenant</button></p>' : ''));
    return cadre(tetiere(file.length) + '<br>' + liste(T().comptes, c => `<li><div><a href="#" data-h="aller" data-v="compte" data-id="${e(c.id)}"><strong>${e(c.nom)}</strong></a><small>${e(c.secteur)}, ${e(c.ville)}</small></div><span>${e(c.statut)}</span></li>`, 'Aucun compte emporté.'))
  }
  const dessiner = async () => { try { racine.innerHTML = await ecran() } catch (x) { racine.innerHTML = cadre(`<p class="note r">${e(x.message)}</p>`) } msg = '' };
  const envoyer = async () => { try { const r = await transmettre(true); msg = `${r.reussies} saisie(s) transmise(s), ${r.erreurs} en erreur, ${r.rejetees} rejetée(s).` } catch (x) { msg = x.code === 401 ? 'Reconnectez-vous pour transmettre vos saisies.' : x.message } vue = ['saisies']; await dessiner() };
  racine.onclick = async ev => { const b = ev.target.closest('[data-h]'); if (!b) return; ev.preventDefault(); const h = b.dataset.h;
    if (h === 'recharger') return location.reload(); if (h === 'aller') vue = [b.dataset.v, b.dataset.id]; if (h === 'retirer') { await retirerSaisie(b.dataset.c); msg = 'Saisie retirée.' } if (h === 'envoyer') return envoyer(); dessiner() };
  racine.onsubmit = async ev => { ev.preventDefault(); const f = ev.target, er = f.querySelector('.erreur'), v = Object.fromEntries(new FormData(f)); er.hidden = true;
    try {
      if (f.dataset.f === 'code') await deverrouiller(v.code);
      else if (f.dataset.f === 'echange') { if (!v.objet.trim()) throw new Error('Renseignez « Objet ».'); await ajouterSaisie('echange', { ...v, compte: f.dataset.id }); msg = 'Compte rendu mis en attente : il partira au retour du réseau.'; vue = ['saisies'] }
      else { const actions = v.actions.split('\n').map(s => s.trim()).filter(Boolean); if (![v.constats, v.decisions, v.besoins].some(s => s.trim()) && !actions.length) throw new Error('La note est vide.'); await ajouterSaisie('note', { compte: f.dataset.id, constats: v.constats, decisions: v.decisions, besoins: v.besoins, actions }); msg = 'Note mise en attente : elle partira au retour du réseau.'; vue = ['saisies'] }
      dessiner()
    } catch (x) { er.textContent = x.message; er.hidden = false; if (!lit(CT)) dessiner() } };
  if (!demo) addEventListener('online', async () => { if (cle) { try { await transmettre() } catch { /* session fermée : la transmission se fera après reconnexion */ } } location.reload() });
  dessiner()
}
