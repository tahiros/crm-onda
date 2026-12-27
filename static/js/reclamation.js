// Formulaire public de réclamation, ouvert par le QR code d'un point de vente (/r/<point de vente>) ou d'un terminal (/r/T-<aéroport>).
const id = decodeURIComponent(location.pathname.split('/').pop()), $ = i => document.getElementById(i), f = $('f'), er = $('er'), terminal = id.startsWith('T-');
const lire = file => new Promise((ok, ko) => { const l = new FileReader(); l.onload = () => ok(l.result); l.onerror = ko; l.readAsDataURL(file) });
if (terminal) { const r = await (await fetch('/api/public/referentiel')).json().catch(() => ({ aeroports: [] })), a = r.aeroports.find(x => x.id === id.slice(2)); if (a) $('pv').textContent = 'Terminal de ' + a.nom; else { $('pv').textContent = 'Ce QR code ne correspond à aucun terminal.'; f.hidden = true } }
else { const r = await fetch('/api/public/pdv/' + encodeURIComponent(id)); if (r.ok) { const p = await r.json(); $('pv').textContent = p.enseigne + ', ' + p.aeroport } else { $('pv').textContent = 'Ce QR code ne correspond à aucun point de vente.'; f.hidden = true } }
f.elements.date.max = new Date().toISOString().slice(0, 10);
f.onsubmit = async ev => {
  ev.preventDefault(); const b = f.querySelector('button'), v = Object.fromEntries(new FormData(f)), piece = f.elements.piece.files[0], mq = [...f.elements].find(x => x.required && !x.value.trim());
  if (mq) { er.hidden = false; er.textContent = 'Renseignez « ' + mq.closest('label').firstChild.textContent.trim() + ' ».'; mq.focus(); return }
  if (piece && piece.size > 3e6) { er.hidden = false; er.textContent = 'La pièce jointe dépasse 3 Mo.'; return }
  b.disabled = true; er.hidden = true; delete v.piece;
  try {
    const q = await fetch('/api/public/reclamation2', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...v, ...(terminal ? { aeroport: id.slice(2), terminal: 'Terminal' } : { pdv: id }) }) }), j = await q.json(); if (!q.ok) throw new Error(j.erreur);
    let note = '';
    if (piece) { const p = await fetch('/api/public/piece', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ref: j.ref, jeton: j.jeton, contenu: await lire(piece) }) }); note = p.ok ? 'Votre pièce jointe est bien reçue.' : 'Votre réclamation est enregistrée, mais la pièce jointe n’a pas pu être déposée : ' + ((await p.json()).erreur || '') }
    f.replaceChildren(Object.assign(document.createElement('h2'), { textContent: 'Votre réclamation est enregistrée.' }), Object.assign(document.createElement('p'), { textContent: 'Référence de suivi : ' + j.ref }), Object.assign(document.createElement('p'), { textContent: note }))
  } catch (x) { er.hidden = false; er.textContent = x.message; b.disabled = false }
};
