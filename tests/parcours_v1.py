import json,urllib.request,urllib.error,datetime
import os
B=os.environ.get('CRM_URL','http://localhost:8090')
class U:
    def __init__(s,i):
        r=urllib.request.urlopen(urllib.request.Request(B+'/api/connexion',json.dumps({'id':i}).encode(),{'Content-Type':'application/json'}));s.c=r.headers['Set-Cookie'].split(';')[0]
    def q(s,m,p,d=None):
        try:
            r=urllib.request.urlopen(urllib.request.Request(B+p,json.dumps(d).encode() if d is not None else None,{'Content-Type':'application/json','Cookie':s.c},method=m));b=r.read();return json.loads(b) if 'json' in r.headers['Content-Type'] else b
        except urllib.error.HTTPError as e: return {'ERR':e.code,**json.loads(e.read())}
    def a(s,n,**d): return s.q('POST','/api/action/'+n,d)
    def d(s): return s.q('GET','/api/etat')['data']
ok=ko=0
def T(n,c,x=''):
    global ok,ko
    if c: ok+=1
    else: ko+=1; print('ÉCHEC',n,str(x)[:300])
ad,di,ex,po,ma,co,x1=[U(i) for i in('u6','u2','u1','u3','u4','u5','x1')]; F=lambda l,**k:next(r for r in l if all(r.get(a)==b for a,b in k.items()))
# droits
T('consult ne crée pas',co.q('POST','/api/rec/comptes',{'nom':'a','secteur':'b','statut':'c'}).get('ERR')==403)
D=x1.d(); T('portail isolé',all(r['compte']=='C003' for t in('conventions','declarations','factures','pdvs','reclamations') for r in D[t]) and not D.get('leads') and not D.get('flux') and not D.get('opps') and len(D['comptes'])==1,{t:len(v) for t,v in D.items()}); T('cosmos masqué','cosmos' not in json.dumps(D['declarations']) and 'COSMOS' not in json.dumps(D['declarations']))
T('repères',D['reperes'],D['reperes'])
T('portail interdit interne',x1.a('valider_declaration',id='D-V001-2026-11').get('ERR')==403); T('portail rec',x1.q('PATCH','/api/rec/comptes/C003',{'nom':'z'}).get('ERR')==403); T('portail audit',x1.q('GET','/api/journal').get('ERR')==403); T('portail export',x1.q('POST','/api/export',{'titre':'a','lignes':[['a']]}).get('ERR')==403)
A=ad.d(); T('marketing sans finances',not ma.d().get('factures'))
k=F(A['consultations'],id='K-02'); T('plis scellés',k['candidats'][0].get('scelle') and k['candidats'][0]['montant'] is None and k['candidats'][0]['nom'].startswith('Pli'))
r=di.a('ouvrir_plis',id='K-02'); T('ouverture refusée',r.get('ERR')==403,r); J=ad.q('GET','/api/journal'); T('tentative tracée',any(j['op']=='Ouverture refusée' for j in J)); T('patch ouverture interdit',ad.q('PATCH','/api/rec/consultations/K-02',{'ouverture':'2020-01-01T00:00'}).get('ERR')==403)
r=ex.a('candidater',id='K-02',compte='C009',montant=777123); T('pli déposé',r.get('ok'),r); T('pli secret','777123' not in json.dumps(r)+json.dumps(ad.d()['consultations'])+json.dumps(ad.q('GET','/api/journal')))
# attribution -> convention -> ERP
T('non recevable',di.a('attribuer',id='K-01',index=2,reference='D1').get('ERR')); T('expert ne peut attribuer',ex.a('attribuer',id='K-01',index=0,reference='D1').get('ERR')==403)
r=di.a('attribuer',id='K-01',index=1,reference='DEC-12'); T('attribution',r.get('ok') and len(r['change']['activites'])==3,r)
r=ex.a('contractualiser',type='consultations',id='K-01'); T('convention',r.get('ok'),r); v=r['res']['id']; T('doublon conv',ex.a('contractualiser',type='consultations',id='K-01').get('ERR'))
T('instr',ex.a('statut_convention',id=v,statut='Instruction').get('ok')); r=ex.a('statut_convention',id=v,statut='Validation'); T('pièces manquantes','garantie' in r.get('erreur',''),r)
for l,q in(('garanties',{'nature':'Caution bancaire','organisme':'X','montant':1,'fin':'2030-01-01','statut':'Constituée'}),('assurances',{'nature':'RC','assureur':'X','montant':1,'minimum':1,'fin':'2030-01-01'})): T(l,ex.a('element_convention',id=v,liste=l,index=None,valeur=q).get('ok'))
T('avenant prépa',ex.a('avenant',id=v,loyer=900000,taux=15,mg=300000,indexation=2).get('ok')); T('soumise',ex.a('statut_convention',id=v,statut='Validation').get('ok')); T('expert ne valide pas',ex.a('statut_convention',id=v,statut='Signature').get('ERR')==403); T('patch statut interdit',ex.q('PATCH','/api/rec/conventions/'+v,{'statut':'En vigueur'}).get('ERR')==403); T('approuvée',di.a('statut_convention',id=v,statut='Signature').get('ok'))
r=ex.a('statut_convention',id=v,statut='En vigueur'); T('ERP rejette sans ICE','avertissement' in (r.get('res') or {}),r); T('toujours signature',F(ex.d()['conventions'],id=v)['statut']=='Signature')
ex.q('PATCH','/api/rec/comptes/C017',{'ice':'001234567891234'}); r=ad.a('rejouer_flux',id='FX001'); T('rejeu F01',r.get('ok') and not (r['res'] or {}).get('avertissement'),r); r=ex.a('statut_convention',id=v,statut='En vigueur'); T('en vigueur',r.get('ok') and 'pdvs' in r['change'],r)
E=ex.d(); V=F(E['conventions'],id=v); T('espace loué',F(E['espaces'],id=V['espace'])['statut']=='Loué' and V['contratERP'],V)
r=ex.a('avenant',id=v,motif='Extension',effet='2027-06-01',loyer=1e6,taux=15,mg=3e5,indexation=2); T('avenant',r.get('ok'),r); T('avenant expert',ex.a('valider_avenant',id=v,ok=True).get('ERR')==403); T('avenant validé',di.a('valider_avenant',id=v,ok=True).get('ok'))
# lead
r=ex.a('convertir_lead',id='L003',montant=700000); T('lead converti',r.get('ok') and r['res']['opp'],r); o=r['res']['opp']; T('non qualifié',ex.a('convertir_lead',id='L001').get('ERR')); T('étape',ex.a('etape_opp',id=o,etape='Qualification').get('ok')); T('perte sans motif',ex.a('etape_opp',id=o,etape='Perdue').get('ERR')); T('gagnée',ex.a('etape_opp',id=o,etape='Gagnée').get('ok')); T('contrat opp',ex.a('contractualiser',type='opps',id=o).get('ok'))
# offre
T('auteur≠valideur',di.a('statut_offre',id='OF002',statut='Validée').get('ok')); r=ex.a('reviser_offre',id='OF005',lignes=[{'produit':'PR3','qte':3,'prix':6500}],remise=20); T('révision brouillon',r.get('ok'),r); T('remise à justifier','justification' in ex.a('statut_offre',id='OF005',statut='En validation').get('erreur','')); ex.a('reviser_offre',id='OF005',lignes=[{'produit':'PR3','qte':3,'prix':6500}],remise=5); r=ex.a('statut_offre',id='OF005',statut='En validation'); T('validée dans seuil',r['change']['offres'][0]['statut']=='Validée',r); T('envoi',ex.a('statut_offre',id='OF005',statut='Envoyée').get('ok'))
di.a('reviser_offre',id='OF002',lignes=[{'produit':'PR1','qte':9,'prix':6500}],remise=20,motif='x'); di.a('statut_offre',id='OF002',statut='En validation'); T('auto-validation interdite',di.a('statut_offre',id='OF002',statut='Validée').get('ERR')==403)
# déclarations
at=[d for d in x1.d()['declarations'] if d['statut']=='Attendue']; T('à déclarer',at); q=at[0]['id']; cos=F(po.d()['declarations'],id=q)['cosmos']
r=x1.a('declarer',id=q,montant=cos*.8); T('déclaré avec écart',r.get('ok') and r['res']['ecart'] is None and 'COSMOS' not in json.dumps(r),r); T('dossier écart',[e for e in po.d()['ecarts'] if e['declaration']==q and e['statut']=='Ouvert']); T('valider sans justif',po.a('valider_declaration',id=q).get('ERR')); T('correction',po.a('demander_correction',id=q,message='Vérifiez les ventes du 15').get('ok')); r=x1.a('declarer',id=q,montant=cos); T('corrigé',r.get('ok'),r); T('écart clos',not [e for e in po.d()['ecarts'] if e['declaration']==q and e['statut']!='Clos']); r=po.a('valider_declaration',id=q); T('facturé',r.get('ok') and r['res']['facture'],r)
f=r['change']['factures'][0]; cv=F(po.d()['conventions'],id=f['convention']); c=cv['conditions'][-1]; att=round(max(round(cos)*c['taux']/100,c['mg']/12))+round(c['loyer']/12); T('redevance exacte',f['ht']==att,(f['ht'],att)); T('redéclaration bloquée',x1.a('declarer',id=q,montant=1).get('ERR')); T('autre concess.',x1.a('declarer',id='D-V001-2026-11',montant=1).get('ERR')==403)
# réclamations, pénalité
r=x1.a('deposer_reclamation',objet='Fuite',categorie='Exploitation',priorite='Haute',description='eau',pdv=D['pdvs'][0]['id']); T('récla',r.get('ok'),r); i=r['res']['id']; ex.a('repondre',id=i,texte='note secrète',public=False); T('note interne masquée','note secrète' not in json.dumps(x1.d())); ex.a('repondre',id=i,texte='ok',public=True); T('clôture directe refusée',ex.a('statut_reclamation',id=i,statut='Clôturée').get('ERR')); ex.a('statut_reclamation',id=i,statut='Résolue'); T('clôture',ex.a('statut_reclamation',id=i,statut='Clôturée').get('ok')); T('avis',x1.a('evaluer',id=i,note=5).get('ok'))
pe=x1.d()['penalites']; print('pénalités x1',len(pe)); pid='PE001'; r=ex.a('deposer_reclamation',penalite=pid,objet='Contest',categorie='Facturation',description='x'); T('contestation',r.get('ok'),r); T('décision',di.a('decider_penalite',id=pid,decision='Réduction',montant=5000).get('ok'))
b=urllib.request.urlopen(urllib.request.Request(B+'/api/public/reclamation',json.dumps({'pdv':'V003','objet':'Prix <script>','description':'x','email':'a@b.example'}).encode(),{'Content-Type':'application/json'})); T('QR',json.loads(b.read())['ref'])
# contrôle, marketing, règles, import, export, fichier
g=F(A['grilles'],id='G1'); rep={c['nom']:'Conforme' for c in g['criteres']}; rep[g['criteres'][0]['nom']]='Non conforme'; r=ex.a('controle',cle='CT-abc',pdv='V003',grille='G1',reponses=rep,signataire='x'); T('contrôle',r['res']['note']==100-g['criteres'][0]['poids'],r); n=len(ex.d()['controles']); ex.a('controle',cle='CT-abc',pdv='V003',grille='G1',reponses=rep); T('sync sans doublon',len(ex.d()['controles'])==n)
r=ma.a('lancer_campagne',id='K002'); T('campagne',r.get('ok') and r['res']['envoyes'],r); T('règles idempotentes',ad.a('lancer_regles')['res']['declenchements'] is not None and ad.a('lancer_regles')['res']['declenchements']==0)
L=[{'nom':'Nouveau Un','secteur':'Télécom'},{'nom':'Rif Change','secteur':'x'},{'nom':''}]; T('import blanc',ad.a('importer',type='comptes',lignes=L,blanc=True)['res']['acceptes']==1 and not [c for c in ad.d()['comptes'] if c['nom']=='Nouveau Un']); T('import',len(ad.a('importer',type='comptes',lignes=L)['res']['rejets'])==2)
x=ad.q('POST','/api/export',{'titre':'Essai & test','lignes':[['A','B'],[1,'é<&']]}); open('/tmp/e.xlsx','wb').write(x); import openpyxl; w=openpyxl.load_workbook('/tmp/e.xlsx').active; T('xlsx',[c.value for c in w[2]]==[1,'é<&'],w.title)
r=x1.a('fichier',nom='../../a.html',mime='text/html',contenu='data:;base64,PGI+',lien=''); T('fichier',r.get('ok') and r['change']['documents'][0]['nom']=='a.html',r)
T('majs',x1.a('proposer_maj',champs={'ville':'Fès'}).get('ok')); m=po.d()['majs'][0]; T('maj ok',po.a('traiter_maj',id=m['id'],ok=True).get('ok') and x1.d()['comptes'][0]['ville']=='Fès')
T('fusion',ad.a('fusionner',garder='C016',absorber='C018').get('ok')); T('role',ad.a('role_utilisateur',id='u7',role='consultation').get('ok')); T('objectif',ex.a('reviser_objectif',id='OB1',cible=2e9,motif='m').get('ok') and di.a('publier_objectif',id='OB1').get('ok'))
T('suspendre accès',po.a('acces_externe',id='x1',actif=False).get('ok') and x1.q('GET','/api/etat').get('ERR')==401)
T('traversée',U('u6').q('GET','/../serveur.py').get('ERR')==404); 
try: urllib.request.urlopen(urllib.request.Request(B+'/api/profils',headers={'Host':'evil.com'})); T('host',0)
except urllib.error.HTTPError as e: T('host',e.code==403)
T('raz',ad.a('reinitialiser').get('ok'))
print('ok',ok,'ko',ko)
