import re,sys
P='/tmp/w/PREVU.pine'
L=open(P).read().split('\n')
a=next(i for i,l in enumerate(L) if l.startswith('// TopStep oblige')); b=next(i for i,l in enumerate(L) if l.startswith('// Le chemin du stop suiveur'))
eng='\n'.join(L[a:b])
def r(x,y,n=1):
    global eng
    assert eng.count(x)==n,(eng.count(x),x[:80]); eng=eng.replace(x,y)
# dessin des zones : sort du moteur
r('var box[] boites = array.new<box>()\n','')
r('''    if barstate.islast
        while array.size(boites) > 0
            box.delete(array.pop(boites))
''','')
i=eng.index('            if barstate.islast and voirZones and math.abs'); j=eng.index('            if high >= bas and low <= haut\n',i)
dess=eng[i:j]; eng=eng[:i]+eng[j:]
k=eng.index('if not bonneUT\n    verdict'); k2=eng.index('if estDollar',k); eng=eng[:k]+eng[k2:]
r('        while array.size(p) > 150\n','        // 60 jours au plus : toutes les unites de temps disposent alors des memes zones. Mesure or, memes trades.\n        while array.size(p) > 150 or (array.size(p) > 0 and array.get(j, 0) < int(time / 86400000) - 60)\n')
r('''        if not na(pW)
            array.concat(prix, pW)
            array.concat(jour, jW)
''','')
import re as _r
eng,_n=_r.subn(r'\[pW, jW\] .*\n','',eng); assert _n==1
eng,_n=_r.subn(r'dW  = request.*\n','',eng); assert _n==1
r(' or nz(dW) == -sensAvant)',')'); r(' + (nz(dW) == -sensAvant ? "semaine " : "")','')
assert 'bonneUT' not in eng
# fonctions hors du moteur, avec leurs donnees en parametres
def args(f,extra,first=False):
    global eng
    out='';p=0
    for m in list(re.finditer(r'(?<!\w)'+f+r'\(',eng)):
        s=m.end();d=1;q=s
        while d: d+= {'(':1,')':-1}.get(eng[q],0); q+=1
        inner=eng[s:q-1]; isdef=eng[q:q+3]==' =>' and (m.start()==0 or eng[m.start()-1]=='\n')
        out+=eng[p:q-1]+', '+(extra[0] if isdef else extra[1]); p=q-1
    # imbrications : aucune fonction ne s'appelle elle-meme en argument
    eng=out+eng[p:]
Z=('array<float> zb, array<float> zh','zb, zh'); A=('float atr15','atr15'); C=('array<float> closes1h','closes1h')
j2=lambda *x:(', '.join(y[0] for y in x),', '.join(y[1] for y in x))
S=['sigB','sigH','aB5','vH5','aB15','vH15','aB60','vH60']
args('f_dedansA',A);args('f_dedansV',A);args('f_couleur',j2(Z,A,C));args('f_bonneZone',j2(Z,A,C))
args('f_structure',j2((', '.join('float '+x for x in S),', '.join(S)),Z,A,C))
args('f_stopM1',j2((', '.join('float '+x for x in S),', '.join(S)),Z,A,C));args('f_objectifs',Z)
args('f_contreJour',('int dD','dD'));args('f_stopLarge',A);args('f_apres',Z)
args('f_conf',(', '.join('array<float> '+x for x in('o5','h5','l5','c5')),'o5, h5, l5, c5'))
E_=eng.split('\n'); fns=[];body=[];top=[];n=0
while n<len(E_):
    l=E_[n]
    if re.match(r'f_\w+\(.*=>',l):
        blk=[l];n+=1
        while n<len(E_) and E_[n].startswith(' '): blk.append(E_[n]);n+=1
        com=[]
        while body and body[-1].startswith('//') and not body[-1].startswith('// ───'): com.insert(0,body.pop())
        fns+=com+blk
        continue
    body.append(l);n+=1
fp=[k for k,l in enumerate(fns) if l.startswith('f_prixTop')][0]; prix=fns.pop(fp)
# constantes simples utilisees par les fonctions : restent globales
glob=[]
for nom in ('bool jourFiltre','float stopMini','bool zoneCouleur','bool slStructure','bool nouveau'):
    k=[q for q,l in enumerate(body) if l.startswith(nom)][0]; glob.append(body.pop(k))
rest='\n'.join(L[b:])
fns=[l.replace('timenow - 30 * 86400000','timenow - 5 * 86400000') for l in fns]
champs=[('bool','ferme','false'),('bool','reel','false'),('bool','aTop','false'),('float','ecartTop','na')]+[('int',x,'na') for x in('d5','d15','d60','d240','dD')]+[('int','sensFiltre','0'),('float','atr15','na'),('int','retSens','na'),('float','retNiv','na'),('bool','retNouveau','false'),('int','prepare','0'),('bool','prepareNeuf','false')]+[('int','m1Sens','0'),('int','m1T','na'),('int','preSens','0'),('float','preExt','na'),('int','preT','na'),('int','m1Pris','na'),('bool','m1Entre','false'),('bool','preBon','false')]+[('float',x,'na') for x in('pSens','pEnt','pStop','pObj1','pObj2','pObj3','zBas','zHaut')]+[('bool','dansZone','false'),('int','s1','0'),('int','s3','0'),('int','s5','0'),('bool','microOk','false'),('bool','plan','false'),('float','risque','na'),('float','gain1','na'),('bool','sensOk','false'),('string','verdict','""'),('color','fond','na'),('string','raison','""'),('int','vSens','0')]+[('float',x,'na') for x in('vEnt','vStop','vObj','vObj2','vObj3','vBE')]+[('bool',x,'false') for x in('vT1','vT2','vT3')]+[('float','vSui','na'),('int','vPousse2','0'),('int','vPousse3','0'),('float','stopEff','na'),('bool','reelPris','false'),('string','finPos','""'),('float','finPrix','na'),('int','finSens','0'),('int','gSens','0')]+[('float',x,'na') for x in('gEnt','gStop','gO1','gO2','gO3')]+[('string','refus','""'),('bool','refusNeuf','false'),('string','casse','""')]
extra=[('int','vHeure','na'),('array<float>','zb','na'),('array<float>','zh','na'),('array<int>','zt','na'),('array<int>','zr','na')]
o=['// ───────────────────────────── une seule source de verite ─────────────────────────────',
'// Adel, 24 decembre : " dans toutes les unites de temps, il me donnera toujours la meme position ". Tout le moteur',
'// tient dans f_moteur(), calculee UNE fois sur les bougies de 1 minute ; chaque unite de temps relit ce resultat.',
'type Etat']+[f'    {t} {n} = {d}' for t,n,d in champs+extra]+['']
o+=glob+fns+['','f_moteur() =>']
body='\n'.join(body)
body=body.replace('    vDepuis := bar_index\n','    vDepuis := bar_index\n    vHeure := time\n')
assert body.count('vHeure := time')==2
body=body.replace('var int   vDepuis = na\n','var int   vDepuis = na\nvar int   vHeure = na\n'); assert 'var int   vHeure' in body
o+=[('    '+l if l.strip() else '') for l in body.split('\n')]
o+=['    // Les zones ne voyagent que sur la derniere bougie : c\'est la seule ou elles sont dessinees.',
'    array<int> zr = na','    if barstate.islast','        zr := array.new<int>()','        if array.size(zb) > 0','            for x = 0 to array.size(zb) - 1',
'                array.push(zr, f_role(array.get(zb, x), array.get(zh, x), estOr ? seuilOr : atr15, closes1h))',
'    f_recent() ? Etat.new('+', '.join(('int('+n+')' if n in('d5','d15','d60','d240','dD','sensFiltre') else n) for t,n,d in champs)+', vHeure, barstate.islast ? array.copy(zb) : na, barstate.islast ? array.copy(zh) : na, barstate.islast ? array.copy(zt) : na, zr) : na','',
'Etat lu = request.security(syminfo.tickerid, "1", f_moteur())','Etat etat = na(lu) ? Etat.new() : lu']
o+=[f'{t} {n} = etat.{n}' for t,n,d in champs+extra]
o+=['// La semaine demande trop d\'historique pour le moteur : lue ici, elle sert a l\'affichage seulement.','int dW = request.security(syminfo.tickerid, "W", f_dir()[1], lookahead=barmerge.lookahead_on, calc_bars_count=300)','// La bougie d\'entree, reperee sur le graphique affiche.','var int vDepuis = na','if vSens != 0 and (vSens[1] == 0 or nz(vHeure[1]) != nz(vHeure))','    vDepuis := bar_index',prix,'']
d=dess.rstrip('\n').split('\n')
o+=['// Les zones, dessinees sur le graphique affiche.','var box[] boites = array.new<box>()','if barstate.islast','    while array.size(boites) > 0','        box.delete(array.pop(boites))',
'    if voirZones and not na(zb) and array.size(zb) > 0','        for x = 0 to array.size(zb) - 1','            float bas = array.get(zb, x)','            float haut = array.get(zh, x)','            int role = array.get(zr, x)',
'            if math.abs(close - (bas + haut) / 2) < 6 * atr15']+d[1:]
rest=rest.replace('int zR = f_role(zB, zH, estOr ? seuilOr : atr15, closes1h)','int zR = array.get(zr, zi)').replace('vSens == 0 and not ferme and array.size(zb) > 0','vSens == 0 and not ferme and not na(zb) and array.size(zb) > 0')
assert 'array.get(zr, zi)' in rest and 'closes1h' not in rest
tete='\n'.join(L[:a]).replace('bool moteurActif = bonneUT and not estDollar','bool moteurActif = not estDollar')
rest=rest.replace('bool preAlerte = moteurActif and','bool preAlerte = bonneUT and moteurActif and')
tete=tete.replace('''// Hors 1 minute : zones et tendances seulement, aucune position ni pre-alerte.
''','''// Il est donc toujours calcule sur la 1 minute (voir f_moteur), et chaque unite de temps relit la meme position.
// Les bips, eux, ne partent que d'un graphique en 1 minute.
''')
s=tete+'\n'+'\n'.join(o)+'\n'+rest

open('/tmp/w/UNIQUE.pine','w').write(s); print(len(s.split('\n')))
