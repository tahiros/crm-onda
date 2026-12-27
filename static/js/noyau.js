// Noyau : état, échanges avec le serveur, formats, composants d'interface.
export const S = { moi: null, role: null, d: {} };
// Points d'accroche de la version 3 : onglets de la fiche compte, blocs ajoutés aux fiches, écrans supplémentaires.
export const EXT = { ongletsCompte: l => l, compte: {}, apres: (r, p, h) => h, contactsDe: null };
export const cf = k => (S.d.config || []).find(c => c.id === k)?.v;
export const lst = (k, def = []) => cf('listes')?.[k] || def;
export const e = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const L = (t, f) => f ? (S.d[t] || []).filter(f) : (S.d[t] || []);
export const by = (t, i) => i ? L(t).find(r => r.id === i) : undefined;
export const nom = (t, i) => { const r = by(t, i); return r ? r.nom || r.enseigne || r.ref || r.objet || i : '' };
export const peut = (o, op) => (S.role?.perms[o] || '').includes(op);
const nf = (n, o) => new Intl.NumberFormat('fr-FR', o).format(n);
export const n0 = n => n == null ? '' : nf(n, { maximumFractionDigits: 0 });
export const n1 = n => n == null ? '' : nf(n, { maximumFractionDigits: 1, minimumFractionDigits: 1 });
export const mad = n => n == null ? '' : Math.abs(n) >= 1e9 ? nf(n / 1e9, { maximumFractionDigits: 2 }) + ' Md MAD' : Math.abs(n) >= 1e6 ? n1(n / 1e6) + ' M MAD' : Math.abs(n) >= 1e4 ? n0(n / 1e3) + ' k MAD' : n0(n) + ' MAD';
export const madx = n => n == null ? '' : n0(n) + ' MAD';
export const pct = (n, s) => n == null || !isFinite(n) ? 'n. d.' : (s && n > 0 ? '+' : '') + n1(n) + ' %';
export const evo = (a, b) => b ? (a / b - 1) * 100 : null;
export const dt = d => d ? d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4) : '';
export const dh = d => d ? dt(d) + (d.length > 10 ? ' à ' + d.slice(11, 16) : '') : '';
export const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
export const mois = m => m ? MOIS[+m.slice(5, 7) - 1] + ' ' + m.slice(0, 4) : '';
const loc = d => new Date(d - d.getTimezoneOffset() * 6e4).toISOString();
export const auj = () => loc(new Date()).slice(0, 10);
export const mnt = () => loc(new Date()).slice(0, 16);
export const plus = n => { const d = new Date(); d.setDate(d.getDate() + n); return loc(d).slice(0, 10) };
export const jours = d => Math.round((new Date(d.slice(0, 10)) - new Date(auj())) / 864e5);
export const som = (l, f) => l.reduce((a, x) => a + (f(x) || 0), 0);
export const grp = (l, f) => { const o = {}; for (const x of l) (o[f(x)] ??= []).push(x); return o };
export const uniq = l => [...new Set(l)].filter(x => x != null && x !== '').sort((a, b) => String(a).localeCompare(b, 'fr'));

// ---- serveur ----
async function req(m, u, c) {
  let r; try { r = await fetch(u, { method: m, headers: c ? { 'Content-Type': 'application/json' } : {}, body: c && JSON.stringify(c) }) } catch { const x = new Error('Le serveur ne répond pas. Vérifiez le réseau ou relancez le serveur, puis rechargez la page.'); x.reseau = true; throw x }
  const j = await r.json().catch(() => ({})); if (!r.ok) { if (r.status === 401 && S.moi && !u.startsWith('/api/connexion')) { S.moi = null; location.reload() } const x = new Error(j.erreur || 'Erreur du serveur'); x.code = r.status; throw x } return j
}
export const get = u => req('GET', u);
export const post = (u, c) => req('POST', u, c);
function fusion(r) { for (const [t, l] of Object.entries(r.change || {})) { const a = (S.d[t] ??= []); for (const x of l) { const i = a.findIndex(y => y.id === x.id); i < 0 ? a.push(x) : a[i] = x } } S.v = (S.v || 0) + 1; return r.res }
export const faire = async (a, c = {}) => { const r = fusion(await req('POST', '/api/action/' + a, c)); if (r?.avertissement) toast(r.avertissement, 'r'); return r };
// Appel d'une action de lecture ou de simulation : le résultat seul, sans redessiner l'écran.
export const lire = async (a, c = {}) => (await req('POST', '/api/action/' + a, c)).res;
export const creer = async (t, c) => fusion(await req('POST', '/api/rec/' + t, c));
// Chaque modification envoie la valeur que l'utilisateur avait sous les yeux : le serveur refuse d'écraser un champ changé entre-temps par un collègue.
export const modifier = async (t, i, c) => { const a = by(t, i), avant = a ? Object.fromEntries(Object.keys(c).filter(k => !k.startsWith('_')).map(k => [k, a[k] ?? null])) : undefined; try { return fusion(await req('PATCH', `/api/rec/${t}/${i}`, { ...c, _avant: avant })) } catch (x) { if (x.code === 409) { await charger(); dispatchEvent(new Event('hashchange')) } throw x } };
export async function charger() { const r = await get('/api/etat'); S.moi = r.moi; S.role = r.role; S.d = r.data; S.mode = r.mode; S.doitChanger = !!r.doitChanger; S.v = (S.v || 0) + 1 }

// ---- interface ----
export const toast = (t, c = '') => { const d = document.createElement('div'); d.className = 'toast ' + c; d.textContent = t; document.getElementById('toasts').append(d); setTimeout(() => d.remove(), c ? 7000 : 3800) };
const TON = { v: ['Actif', 'Gagnée', 'Validée', 'Acceptée', 'En vigueur', 'Facturée', 'Intégré', 'Repris', 'Fait', 'Clôturée', 'Résolue', 'Disponible', 'Levé', 'Payée', 'Publié', 'Terminée', 'Terminé', 'Approuvé', 'Constituée', 'Converti', 'Valide', 'Réalisé', 'Conforme', 'Attribuée', 'Recevable', 'Restitué', 'Fonctionnel', 'Clos', 'Contrôlée', 'Inscrit', 'Partagée', 'Réserves levées'], a: ['Attendue', 'En validation', 'Validation', 'À libérer', 'Reçue', 'Incomplète', 'En attente de réponse', 'À valider', 'Contestée', 'Bientôt expirée', 'En attente', 'Haute', 'Suspendue', 'Avec réserves', 'Justification demandée', 'Complément demandé', 'Simulé', 'À faire', 'À examiner'], r: ['Perdue', 'Refusée', 'Rejeté', 'Expirée', 'Résiliée', 'Impayée', 'Non conforme', 'En retard', 'Hors délai', 'Ouvert', 'Non retenu', 'Désactivé', 'Irrecevable', 'Non couvert', 'Refusé'], b_: ['Envoyée', 'En instruction', 'Instruction', 'Signature', 'Ouverte', 'Nouveau', 'Prospect', 'Active', 'En cours', 'Planifiée', 'Planifié', 'Réservé', 'Qualifié', 'En qualification', 'Loué', 'Stratégique', 'Analyse', 'Réception des plis', 'Échue bientôt', 'Partiel'] };
const T2 = {}; for (const k in TON) for (const s of TON[k]) T2[s] = k;
export const pill = (s, t) => s ? `<span class="pill ${t || T2[s] || ''}">${e(s)}</span>` : '';
export const btn = (l, a, d = {}, c = '') => { if ('a' in d) throw new Error(`Bouton « ${l} » : la donnée « a » masquerait l’action. Renommez-la.`); return `<button type="button" class="b ${c}" data-a="${a}" ${Object.entries(d).map(([k, v]) => `data-${k}="${e(v)}"`).join(' ')}>${e(l)}</button>` };
export const kpis = l => `<div class="kpis">${l.map(([a, b, c, k]) => `<div class="kpi"><span>${e(a)}</span><b>${b}</b><small class="${k || ''}">${c || ''}</small></div>`).join('')}</div>`;
export const dl = l => `<dl>${l.filter(x => x).map(([a, b]) => `<dt>${e(a)}</dt><dd>${b === '' || b == null ? '<span class="doux">Non renseigné</span>' : b}</dd>`).join('')}</dl>`;
export const carte = (t, c, a = '', k = '') => `<section class="c ${k}">${t ? `<div class="ct"><h2>${e(t)}</h2><div class="actions">${a}</div></div>` : ''}${c}</section>`;
export const vide = (t, a = '') => `<div class="vide"><p>${e(t)}</p>${a}</div>`;
export const onglets = (l, cur, base) => `<nav class="onglets" aria-label="Sections">${l.map(([k, n]) => `<a href="${base}/${k}" ${k === cur ? 'aria-current="page"' : ''}>${e(n)}</a>`).join('')}</nav>`;
export const lk = (t, i, l) => i && by(t, i) ? `<a href="#/${t}/${i}">${e(l || nom(t, i))}</a>` : e(l || nom(t, i));
export const tab = (cols, rows, v = 'Aucun élément.') => rows.length ? `<div class="tw"><table><thead><tr>${cols.map(c => `<th ${c[2] ? 'class="num"' : ''}>${e(c[0])}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${cols.map(c => `<td ${c[2] ? 'class="num"' : ''}>${c[1](r) ?? ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : vide(v);
export const fil = (l, v = 'Aucun événement.') => l.length ? `<ul class="fil">${l.map(x => `<li><small>${dh(x.date)}${x.par ? ', ' + e(nom('users', x.par) || x.par) : ''}</small>${x.html || `<p>${e(x.texte)}</p>`}</li>`).join('')}</ul>` : vide(v);

// ---- listes triables, filtrables, exportables ----
const LS = {}, DEF = {}; const texte = h => { const d = document.createElement('div'); d.innerHTML = String(h ?? '').replace(/<small>/g, ' <small>'); return d.textContent.trim() };
const lireVues = id => L('vues', v => v.liste === id).map(v => ({ nom: v.nom + (v.user !== S.moi.id ? ' (partagée par ' + nom('users', v.user) + ')' : v.partage ? ' (partagée)' : ''), s: v.etat }));
export function liste(def) {
  const s = LS[def.id] ??= { q: '', f: {}, tri: def.tri || null, p: 0 }; DEF[def.id] = def; const P = def.taille || 25; let r = def.rows;
  for (const f of def.filtres || []) if (s.f[f.k]) r = r.filter(x => String(f.v ? f.v(x) : x[f.k]) === s.f[f.k]);
  if (s.q) { const q = s.q.toLowerCase(); r = r.filter(x => (def.rech || (y => JSON.stringify(y)))(x).toLowerCase().includes(q)) }
  if (s.tri) { const c = def.cols.find(c => c.l === s.tri[0]); if (c) { const g = c.t || (x => texte(c.f(x))); r = [...r].sort((a, b) => { const u = g(a), v = g(b); return (typeof u === 'number' && typeof v === 'number' ? u - v : String(u ?? '').localeCompare(String(v ?? ''), 'fr', { numeric: true })) * s.tri[1] }) } }
  def.vue = r; const np = Math.max(1, Math.ceil(r.length / P)); s.p = Math.min(s.p, np - 1); const pg = r.slice(s.p * P, s.p * P + P), vues = lireVues(def.id);
  return `<div data-liste="${def.id}"><div class="filtres"><input type="search" data-lq="${def.id}" value="${e(s.q)}" placeholder="Filtrer la liste" aria-label="Filtrer la liste">${(def.filtres || []).map(f => `<select data-lf="${f.k}" data-id="${def.id}" aria-label="${e(f.l)}"><option value="">${e(f.l)} : tous</option>${uniq(def.rows.map(x => f.v ? f.v(x) : x[f.k])).map(o => `<option ${s.f[f.k] === String(o) ? 'selected' : ''} value="${e(o)}">${e(f.n ? f.n(o) : o)}</option>`).join('')}</select>`).join('')}
  <select data-lvue="${def.id}" aria-label="Vues enregistrées"><option value="">Vues enregistrées</option>${vues.map((v, i) => `<option value="${i}">${e(v.nom)}</option>`).join('')}<option value="+">Enregistrer cette vue…</option></select>${btn('Exporter en Excel', 'exp-liste', { id: def.id })}${btn('Exporter en PDF', 'exp-liste', { id: def.id, f: 'pdf' })}</div>
  <div class="c nu">${pg.length ? `<div class="tw"><table><thead><tr>${def.cols.map(c => `<th ${c.num ? 'class="num"' : ''} ${s.tri?.[0] === c.l ? `aria-sort="${s.tri[1] > 0 ? 'ascending' : 'descending'}"` : ''}>${c.l ? `<button data-ltri="${e(c.l)}" data-id="${def.id}">${e(c.l)}${s.tri?.[0] === c.l ? (s.tri[1] > 0 ? ' ↑' : ' ↓') : ''}</button>` : '<span class="sr">Actions</span>'}</th>`).join('')}</tr></thead><tbody>${pg.map(x => `<tr>${def.cols.map(c => `<td ${c.num ? 'class="num"' : ''}>${c.f(x) ?? ''}</td>`).join('')}</tr>`).join('')}</tbody></table></div>` : vide(def.vide || 'Aucun résultat. Modifiez les filtres.')}
  <div class="pied"><span>${n0(r.length)} élément${r.length > 1 ? 's' : ''}</span>${np > 1 ? `<span>${btn('Précédent', 'pg', { id: def.id, d: -1 }, 's')} Page ${s.p + 1} sur ${np} ${btn('Suivant', 'pg', { id: def.id, d: 1 }, 's')}</span>` : ''}</div></div></div>`;
}
function redess(id, foc) { const el = document.querySelector(`[data-liste="${id}"]`); if (!el) return; el.outerHTML = liste(DEF[id]); if (foc) { const i = document.querySelector(`[data-lq="${id}"]`); i.focus(); i.setSelectionRange(i.value.length, i.value.length) } }
document.addEventListener('input', ev => { const t = ev.target; if (t.dataset.lq) { LS[t.dataset.lq].q = t.value; LS[t.dataset.lq].p = 0; redess(t.dataset.lq, 1) } });
document.addEventListener('change', ev => {
  const t = ev.target; if (t.dataset.lf) { const s = LS[t.dataset.id]; s.f[t.dataset.lf] = t.value; s.p = 0; redess(t.dataset.id) }
  if (t.dataset.lvue) { const id = t.dataset.lvue, v = lireVues(id); if (t.value === '+') { t.value = ''; form({ titre: 'Enregistrer cette vue', champs: [{ k: 'nom', l: 'Nom de la vue', req: 1, lg: 1 }, ...(peut('activites', 'm') ? [{ k: 'partage', l: 'Partager cette vue avec les équipes internes', type: 'case' }] : [])], ok: async x => { await faire('enregistrer_vue', { liste: id, nom: x.nom, etat: LS[id], partage: !!x.partage }); toast('Vue enregistrée') } }) } else if (t.value !== '') { LS[id] = structuredClone(v[+t.value].s); redess(id) } }
});
// `opt.format: 'pdf'` produit un PDF ; `opt.sections` porte plusieurs tableaux (titre, colonnes, lignes, note) au lieu d'un seul.
export async function exporter(titre, lignes, objet = 'rapports', opt = {}) { const pdf = opt.format === 'pdf', r = await fetch('/api/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ titre, lignes, objet, ...opt }) }); if (!r.ok) return toast((await r.json()).erreur, 'r'); const a = document.createElement('a'); a.href = URL.createObjectURL(await r.blob()); a.download = titre.replace(/[^\p{L}\d ]/gu, ' ').trim() + (pdf ? '.pdf' : '.xlsx'); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5e3); toast(pdf ? 'Export PDF prêt' : 'Export Excel prêt'); return true }

// ---- actions déléguées ----
export const A = {
  'pg': d => { LS[d.id].p = Math.max(0, LS[d.id].p + +d.d); redess(d.id) },
  'exp-liste': d => { const f = DEF[d.id]; const g = c => x => c.t && typeof c.t(x) === 'number' ? c.t(x) : texte(c.f(x)); return exporter(f.titre || d.id, [f.cols.map(c => c.l), ...f.vue.map(x => f.cols.map(c => g(c)(x)))], f.objet || (Array.isArray(S.d[d.id]) ? d.id : 'rapports'), d.f === 'pdf' ? { format: 'pdf' } : {}) },
  'fermer': () => fermer(), 'imprimer': () => print(),
  'tableau': (d, el) => { const f = el.closest('.fig'); f.querySelector('.fg').hidden ^= 1; f.querySelector('.ft').hidden ^= 1; el.textContent = f.querySelector('.ft').hidden ? 'Voir les chiffres' : 'Voir le graphique' }
};
export let rendre = () => { }; export const surRendu = f => rendre = f;
document.addEventListener('click', async ev => {
  const h = ev.target.closest('[data-ltri]'); if (h) { const s = LS[h.dataset.id]; s.tri = s.tri?.[0] === h.dataset.ltri ? [s.tri[0], -s.tri[1]] : [h.dataset.ltri, 1]; return redess(h.dataset.id) }
  const b = ev.target.closest('[data-a]'); if (!b) return; ev.preventDefault(); const f = A[b.dataset.a]; if (!f) return; const v = S.v; if (b.tagName === 'BUTTON') b.disabled = true;
  try { await f(b.dataset, b) } catch (x) { x.code === 401 ? location.reload() : toast(x.message, 'r') } finally { b.disabled = false; if (S.v !== v) rendre() }
});
document.addEventListener('keydown', ev => { if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('g[data-a]')) { ev.preventDefault(); ev.target.dispatchEvent(new MouseEvent('click', { bubbles: true })) } });
const bulle = document.getElementById('bulle');
document.addEventListener('pointermove', ev => { const t = ev.target.closest?.('[data-tip]'); if (!t) return bulle.style.opacity = 0; bulle.textContent = t.dataset.tip; bulle.style.opacity = 1; const r = bulle.getBoundingClientRect(); bulle.style.left = Math.min(ev.clientX + 13, innerWidth - r.width - 8) + 'px'; bulle.style.top = Math.max(6, ev.clientY - r.height - 10) + 'px' });

// ---- modales et formulaires ----
let foyer; export const fermer = () => { document.getElementById('modale').innerHTML = ''; foyer?.focus?.() };
export function dialogue(titre, html, pied = '', cl = '') { foyer = document.activeElement; const m = document.getElementById('modale'); m.innerHTML = `<div class="dlg ${cl}" role="dialog" aria-modal="true" aria-label="${e(titre)}"><header><h2>${e(titre)}</h2>${btn('Fermer', 'fermer', {}, 's')}</header><div>${html}</div>${pied ? `<footer>${pied}</footer>` : ''}</div>`; (m.querySelector('.dlg>div input,.dlg>div select,.dlg>div textarea') || m.querySelector('button')).focus(); return m }
document.addEventListener('keydown', ev => { const m = document.getElementById('modale'); if (!m.firstChild) return; if (ev.key === 'Escape') fermer(); if (ev.key === 'Tab') { const f = [...m.querySelectorAll('button,input,select,textarea,a[href]')].filter(x => !x.disabled); const a = f[0], z = f.at(-1); if (ev.shiftKey && document.activeElement === a) { ev.preventDefault(); z.focus() } else if (!ev.shiftKey && document.activeElement === z) { ev.preventDefault(); a.focus() } } });
export const champ = (c, v) => { const n = `name="${c.k}" ${c.req ? 'required' : ''}`, val = v ?? c.def ?? ''; const i = c.type === 'texte' ? `<textarea ${n}>${e(val)}</textarea>` : c.opts ? `<select ${n}>${c.req && val !== '' ? '' : '<option value="">Choisir</option>'}${c.opts.map(o => Array.isArray(o) ? o : [o, o]).map(([a, b]) => `<option value="${e(a)}" ${String(a) === String(val) ? 'selected' : ''}>${e(b)}</option>`).join('')}</select>` : c.type === 'case' ? `<input type="checkbox" ${n} ${val ? 'checked' : ''}>` : `<input type="${c.type || 'text'}" ${n} value="${e(val)}" ${c.type === 'number' ? `step="${c.pas || 'any'}" ${c.min != null ? `min="${c.min}"` : ''} ${c.max != null ? `max="${c.max}"` : ''}` : ''} ${c.accept ? `accept="${c.accept}"` : ''}>`; return `<label class="${c.lg || c.type === 'texte' ? 'lg' : ''}"><span>${e(c.l)}${c.req ? '' : c.type === 'case' ? '' : ' <small>(facultatif)</small>'}</span>${i}${c.aide ? `<small>${e(c.aide)}</small>` : ''}</label>` };
export const lireForm = (f, champs) => { const o = {}; for (const c of champs) { const i = f.elements[c.k]; if (!i) continue; o[c.k] = c.type === 'case' ? i.checked : c.type === 'number' ? (i.value === '' ? null : +i.value) : c.type === 'file' ? i.files[0] : i.value } return o };
export function form({ titre, champs, val = {}, ok, bouton = 'Enregistrer', intro = '', large }) {
  const m = dialogue(titre, `${intro}<form novalidate><div class="ch">${champs.map(c => champ(c, val[c.k])).join('')}</div><p class="erreur" role="alert" hidden></p></form>`, `${btn('Annuler', 'fermer')}<button type="button" class="b p" id="fok">${e(bouton)}</button>`, large ? 'l' : '');
  const f = m.querySelector('form'), er = m.querySelector('.erreur'), b = m.querySelector('#fok');
  const go = async ev => { ev?.preventDefault(); if (b.disabled) return; const mq = champs.find(c => c.req && !f.elements[c.k].value.trim()); const inv = [...f.elements].find(x => x.willValidate && !x.validity.valid && x.value !== ''); if (mq || inv) { er.hidden = false; er.textContent = mq ? `Renseignez « ${mq.l} ».` : `Vérifiez « ${champs.find(c => c.k === inv.name)?.l} ».`; (mq ? f.elements[mq.k] : inv).focus(); return } b.disabled = true; const v = S.v, marq = m.firstChild; try { await ok(lireForm(f, champs)); if (m.firstChild === marq) fermer(); if (S.v !== v) rendre() } catch (x) { er.hidden = false; er.textContent = x.message } finally { b.disabled = false } };
  f.onsubmit = go; b.onclick = go; return f
}
export const confirmer = (titre, texte, ok, bouton = 'Confirmer', motif) => form({ titre, champs: motif ? [{ k: 'motif', l: motif, type: 'texte', req: 1 }] : [], intro: `<p>${e(texte)}</p>${motif ? '<br>' : ''}`, bouton, ok });
export const lire64 = f => new Promise((r, j) => { const l = new FileReader(); l.onload = () => r(l.result); l.onerror = j; l.readAsDataURL(f) });

// ---- graphiques ----
export const SER = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--s5)'];
export const fig = (titre, g, cols, rows, sous = '') => `<section class="c fig"><div class="ct"><div><h2>${e(titre)}</h2>${sous ? `<small class="doux">${e(sous)}</small>` : ''}</div>${cols ? btn('Voir les chiffres', 'tableau', {}, 's') : ''}</div><div class="fg">${g}</div>${cols ? `<div class="ft" hidden>${tab(cols, rows)}</div>` : ''}</section>`;
export const barres = (l, f = mad, coul) => { const m = Math.max(...l.map(x => x[1]), 1); return `<div class="hb">${l.map(x => `<div class="lab" title="${e(x[0])}">${x[2] ? `<a href="${x[2]}">${e(x[0])}</a>` : e(x[0])}</div><div class="bar" data-tip="${e(x[0])}\n${e(f(x[1]))}"><i style="width:${Math.max(0, x[1] / m * 68)}%;background:${coul || 'var(--s1)'}"></i><span>${f(x[1])}</span></div>`).join('')}</div>` };
export function courbes(labs, series, { f = mad, h = 230, zero = true } = {}) {
  const W = 760, g = 62, b = 26, all = series.flatMap(s => s.v).filter(x => x != null), mx = Math.max(...all) * 1.06, mn = zero ? 0 : Math.min(...all) * .94, x = i => g + i * (W - g - 14) / Math.max(1, labs.length - 1), y = v => 10 + (h - b - 10) * (1 - (v - mn) / (mx - mn || 1)), pas = Math.ceil(labs.length / (labs.length > 12 ? 8 : 12));
  return `${series.length > 1 ? `<div class="leg">${series.map((s, i) => `<span><i style="background:${s.c || SER[i]}"></i>${e(s.n)}</span>`).join('')}</div>` : ''}<svg viewBox="0 0 ${W} ${h}" role="img" aria-label="${e(series.map(s => s.n).join(', '))}">${[0, .25, .5, .75, 1].map(t => { const v = mn + (mx - mn) * t; return `<line x1="${g}" x2="${W - 14}" y1="${y(v)}" y2="${y(v)}" stroke="var(--trait2)"/><text x="${g - 8}" y="${y(v) + 4}" text-anchor="end">${e(f(v).replace(' MAD', ''))}</text>` }).join('')}${labs.map((l, i) => i % pas ? '' : `<text x="${x(i)}" y="${h - 6}" text-anchor="middle">${e(l)}</text>`).join('')}${series.map((s, i) => { let d = '', m = 1; s.v.forEach((v, j) => { if (v == null) return m = 1; d += (m ? 'M' : 'L') + x(j).toFixed(1) + ' ' + y(v).toFixed(1); m = 0 }); return `<path d="${d}" fill="none" stroke="${s.c || SER[i]}" stroke-width="2" ${s.t ? 'stroke-dasharray="5 4"' : ''} stroke-linejoin="round"/>` }).join('')}${labs.map((l, i) => `<g data-tip="${e(l + '\n' + series.filter(s => s.v[i] != null).map(s => s.n + ' : ' + f(s.v[i])).join('\n'))}"><rect x="${x(i) - (W - g) / labs.length / 2}" y="0" width="${(W - g) / labs.length}" height="${h}" fill="transparent"/>${series.map((s, k) => s.v[i] == null ? '' : `<circle cx="${x(i)}" cy="${y(s.v[i])}" r="${labs.length > 14 ? 2.5 : 4}" fill="${s.c || SER[k]}" stroke="#fff"/>`).join('')}</g>`).join('')}</svg>`
}

// ---- ventes ----
let IX, IV; export const ventes = () => { if (IV === L('ventes') && IX) return IX; IV = L('ventes'); IX = {}; for (const v of IV) (IX[v.pdv] ??= {})[v.mois] = v; return IX };
export const lesMois = () => uniq(L('ventes').map(v => v.mois));
let MM; export const M12 = () => { MM ??= lesMois(); return { n: MM.slice(-12), n1: MM.slice(-24, -12), tous: MM } };
export const ca = (pdvs, ms, k = 'ca') => { const X = ventes(); let t = 0; for (const p of pdvs) for (const m of ms) t += X[p.id]?.[m]?.[k] || 0; return t };
export const perf = pdvs => { const { n, n1 } = M12(), a = ca(pdvs, n), b = ca(pdvs, n1), s = som(pdvs, p => p.surface); return { n: a, n1: b, evo: evo(a, b), m2: s ? a / s : 0, surf: s, tk: ca(pdvs, n, 'tickets') } };
export const condition = (c, m) => { const l = c.conditions.filter(k => k.effet.slice(0, 7) <= m); return (l.length ? l : c.conditions.slice(0, 1)).at(-1) };
export const redevance = (c, m, v) => { const k = condition(c, m), va = v * k.taux / 100, mg = k.mg / 12; return { taux: k.taux, variable: va, minimum: mg, retenu: Math.max(va, mg), fixe: k.loyer / 12, total: Math.max(va, mg) + k.loyer / 12 } };
export function score(cid) { const P = by('params', 'general'), w = P.poids, ps = L('pdvs', p => p.compte === cid); if (!ps.length) return null; const f = perf(ps); const med = L('pdvs').filter(p => p.activite === ps[0].activite), mm = perf(med).m2; const ds = L('declarations', d => d.compte === cid), ret = ds.filter(d => d.statut === 'Attendue' && d.echeance < auj() || d.recueLe > d.echeance).length, ec = L('ecarts', x => x.compte === cid).length; const ct = L('controles', c => c.compte === cid), rc = L('reclamations', r => r.compte === cid).length; const bn = x => Math.max(0, Math.min(100, x));
  const d = { ca: bn(50 + (f.m2 / mm - 1) * 60), evolution: bn(50 + (f.evo || 0) * 2.2), declarations: bn(100 - (ret + ec) / Math.max(1, ds.length) * 400), controles: ct.length ? som(ct, c => c.note) / ct.length : 75, reclamations: bn(100 - rc * 14) }; const t = som(Object.values(w), x => +x); return { total: Math.round(som(Object.entries(d), ([k, v]) => v * w[k]) / t), detail: d, poids: w } }
export const LIB = { ca: 'Chiffre d’affaires par m²', evolution: 'Évolution sur un an', declarations: 'Déclarations à l’heure et sans écart', controles: 'Contrôles d’exploitation', reclamations: 'Réclamations' };
export const ACTIVITES = ['Duty free', 'Restauration', 'Presse et souvenirs', 'Artisanat et cosmétiques', 'Location de voitures', 'Change et services financiers', 'Télécom'];
export const oU = () => L('users', u => !u.compte && u.actif).map(u => [u.id, u.nom]); export const oC = f => L('comptes', c => !['Fusionné', 'Désactivé'].includes(c.statut) && (!f || f(c))).map(c => [c.id, c.nom]).sort((a, b) => a[1].localeCompare(b[1], 'fr')); export const oA = () => L('aeroports').map(a => [a.id, a.nom]);
export const pdvN = p => { const q = typeof p === 'string' ? by('pdvs', p) : p; return q ? `${q.enseigne}, ${q.aeroport}` : '' };
export const slaR = r => { const f = new Date(r.recue).getTime() + r.delais[1] * 36e5, fin = r.resolue ? new Date(r.resolue).getTime() : Date.now(), h = Math.round((f - fin) / 36e5); return { h, ok: h >= 0, clos: !!r.resolue } };
export const tete = (g, t, s, a = '') => `<header class="tete"><div><h1>${g ? `<span class="gate">${g}</span>` : ''}${e(t)}</h1>${s ? `<p>${s}</p>` : ''}</div><div class="actions">${a}</div></header>`;

// ---- accès : affichage unique d'un mot de passe provisoire ----
export const montrerMdp = r => setTimeout(() => dialogue('Mot de passe provisoire', `<p>Transmettez ces informations à la personne par un canal sûr. Le mot de passe ne sera plus affiché ; il devra être changé à la première connexion.</p>${dl([['Identifiant', `<code>${e(r.identifiant)}</code>`], ['Mot de passe provisoire', `<code class="mdp">${e(r.motDePasseProvisoire)}</code>`]])}`), 60);
