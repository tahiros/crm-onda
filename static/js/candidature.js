// Formulaire web de candidature : crée un lead sans compte utilisateur.
const $ = i => document.getElementById(i), f = $('f'), er = $('er');
const opt = (s, l) => { for (const [v, t] of l) s.append(Object.assign(document.createElement('option'), { value: v, textContent: t })) };
try { const r = await (await fetch('/api/public/referentiel')).json(); opt(f.elements.activite, r.activites.map(a => [a, a])); opt(f.elements.aeroport, r.aeroports.map(a => [a.id, a.nom])) } catch { er.hidden = false; er.textContent = 'Le service est momentanément indisponible.' }
f.onsubmit = async ev => {
  ev.preventDefault(); const mq = [...f.elements].find(x => x.required && !x.value.trim()), b = f.querySelector('button');
  if (mq) { er.hidden = false; er.textContent = 'Renseignez « ' + mq.closest('label').firstChild.textContent.trim() + ' ».'; mq.focus(); return }
  b.disabled = true; er.hidden = true;
  try { const q = await fetch('/api/public/lead', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.fromEntries(new FormData(f))) }), j = await q.json(); if (!q.ok) throw new Error(j.erreur);
    f.replaceChildren(Object.assign(document.createElement('h2'), { textContent: 'Votre candidature est enregistrée.' }), Object.assign(document.createElement('p'), { textContent: 'Un chargé de clientèle vous recontactera à l’adresse indiquée.' })) }
  catch (x) { er.hidden = false; er.textContent = x.message; b.disabled = false }
};
