"""Oréa • construction des effets légers du port, à lancer dans l'éditeur, hors jeu.

    import astra_ambiance as a
    a.construire()   # mesure les toits, écrit les maillages, les importe et bâtit les matériaux
    a.poser()        # pose les acteurs, cachés ; relancer ne crée pas de doublon
    a.retirer()      # les enlève tous

La carte n'est jamais enregistrée ici. Tous les assets vont dans /Game/Orea/Astra/VFX et /Game/Orea/Astra/Mat.

Un effet est un maillage de petites cartes et un matériau qui les anime. Chaque carte porte un tirage dans son
second jeu d'UV ; le matériau en déduit sa trajectoire. Rien n'est calculé par le processeur pendant le jeu, et
une carte invisible est repliée en un point, donc ne remplit aucun pixel.
"""
from pathlib import Path
import json
import math
import random
import struct
import zlib

PROJETS=('AelyraOrea-Claude','AelyraOrea-Astra')
CARTES=('/Game/Orea/L_Quai','/Game/Orea/Astra/L_Astra_L_Quai')
RACINE='/Game/Orea/Astra/'
VFX,MAT=RACINE+'VFX',RACINE+'Mat'
PREFIXE='Ambiance_Astra'
DEMI=4.              # demi-côté en cm d'une carte telle qu'elle est écrite dans le maillage
SOL=7808.            # sol du quai, en cm
RESERVE=6
# Zones en cm, repère d'Unreal : x vers l'est, y vers le sud.
# Nappes basses : centre au sol et rayon, en cm. Le moteur donne 5 m de rayon à un volume d'échelle 1.
# Là où deux nappes se couvrent, leurs brouillards s'ajoutent : 23 m entre les centres limitent ce doublon.
NAPPES=((-17400.,200.,1600.),(-15100.,200.,1600.),(-12800.,200.,1600.))
RAYON_MOTEUR=500.
NAPPE_COEUR,NAPPE_CHUTE=4.,1000.   # fondu vers le bord ; à 1000, la nappe tombe au tiers à un dixième du rayon
NAPPE_DEBUT=1000.                  # cm devant la caméra où le moteur ne dessine aucun volume de brouillard
PORT=((-18450.,-820.),(-11750.,1730.))
ALLEE=((-17050.,-435.,7815.),(-14150.,-15.,8190.))
RAMBARDE=((-18420.,1816.),(-11780.,1850.))
# Ce que la pluie peut toucher : tout le quai et les toits de ses maisons, relevés tous les PAS_ABRI centimètres.
ZONE=((-18800.,-2400.,7208.),(-11400.,2100.,10208.))
PAS_ABRI=12.5
GARDE_ABRI=40.        # cm au-dessus d'un pavé : plus bas, ce que la pluie touche est une caisse, pas un toit
ARBRES=('Sylve_','Passage_Erable')  # la pluie passe à travers : le sol est mouillé dessous
PLAT=4.              # cm d'écart entre voisins au-delà desquels une gouttelette flotterait
# Repères des trois foyers, sous les blasons des cheminées. L'éditeur les remplace par la flamme mesurée.
FOYERS={'MaisonBrume':(-16726.,-1660.,7850.),'MaisonBraise':(-15546.,-1757.,7850.),
        'MaisonSauge':(-12759.,-1640.,7850.)}
# Bords de toit : est, sud, altitude du pied, demi-largeur, demi-profondeur, hauteur, cap. Repli sans mesure.
TOITS={'Vigie_Salines0':(-14756.,348.,7792.,285.,170.,439.,-4.),'Vigie_Salines1':(-15802.,493.,7790.,350.,220.,547.,8.),
       'Vigie_Salines2':(-16666.,379.,7792.,270.,172.,414.,0.),'Vigie_Salines3':(-17508.,530.,7792.,270.,170.,406.,6.),
       'Boutique_Herboriste':(-14003.,1220.,7785.,278.,170.,369.,180.),
       'Boutique_Boulanger':(-15481.,1281.,7785.,273.,169.,358.,180.),
       'JardinRive_Couverture':(-15702.,-862.,7801.,172.,86.,263.,4.)}


# Formules ----------------------------------------------------------------------------------------
# W position du sommet avant déplacement, C caméra, UV coin de la carte (v vers le bas), G tirage, T temps en s.
# « corps » calcule P (centre), demi et haut (demi-côtés), alpha, et D que le pixel relit dans E.yzw.
# Le hasard vient de suites additives : le même tirage donne le même résultat sur toutes les cartes graphiques,
# alors que le classique sin(x) * 43758 dépend de leur précision.
# « reel » vaut 0 pour les deux cartes qui ne servent qu'à borner le maillage.
TETE='''
float2 c=float2(UV.x*2.-1.,1.-UV.y*2.);
float3 A=W-float3(c.x,0.,c.y)*@DEMI;
float4 r=frac(G.x*float4(632.8669,772.9948,583.5165,838.8326)+float4(.13,.37,.59,.83));
float reel=step(G.x,1.5);
'''
# La carte fait face à la caméra. Le petit décalage évite une division par zéro à la verticale.
FACE='''
float3 F=V/max(dist,1.);
float3 R=normalize(float3(-F.y,F.x,0.)+float3(.0002,0.,0.));
float3 U=cross(F,R);
'''
POSE='''
float vif=step(.003,alpha*reel);
return lerp(A,P+R*(c.x*demi)+U*(c.y*haut),vif)-W;
'''
ETAT='return float4(alpha*reel,D.x,D.y,D.z);'

BRUME='''
float2 q=A.xy+float2(27.,-8.)*(T*(.7+.6*r.x));
float2 d=frac((q-C.xy)/4800.+.5)-.5;
float3 P=float3(C.xy+d*4800.,@SOL+14.+40.*r.y+9.*sin(T*.23+r.z*6.2832));
float3 V=P-C;
float dist=length(V);
float2 b=float2(3350.,1275.)-abs(P.xy-float2(-15100.,455.));
float bord=saturate(b.x/500.)*saturate(b.y/260.);
float alpha=Force*step(r.w,Densite)*bord*saturate((.5-length(d))*4.)*saturate((dist-170.)/430.);
float demi=(330.+250.*r.z)*(1.+.05*sin(T*.31+r.x*6.2832));
float haut=demi*(.13+.06*r.x);
float3 D=float3(r.x,r.y,0.);
'''
BRUME_ALPHA='''
float2 p=UV*2.-1.;
float m=saturate(1.-dot(p,p));
float a=p.x*2.7+E.y*6.2832+T*.13;
float b=p.y*2.1+E.z*6.2832-T*.09;
float n=.5+.25*sin(a+1.9*sin(b*1.3))+.25*sin(b*2.3+1.6*sin(a*1.1+2.1));
return saturate(.40*E.x*m*m*(.30+1.05*n)*saturate((Fond-Ici)/200.));
'''

# Une vague longe le quai de l'ouest vers l'est et frappe quinze pieux l'un après l'autre. G.y est le retard du pieu.
# Chaque gerbe mêle des nappes d'écume et des cartes qui portent chacune une poignée de gouttes.
EMBRUNS='''
float phase=T/7.2-G.y;
float n=floor(phase);
float4 h=frac(fmod(n,512.)*float4(.7548777,.5698403,.8191725,.6710436)+r.zwxy*float4(3.,5.,7.,11.));
float gerbe=step(.36,r.w);
float vague=frac(n*.618034+G.y*3.);
float elan=(.55+.45*vague)*(.60+.50*Vent);
float v0=lerp(200.+130.*h.x,400.+300.*h.x,gerbe)*elan;
float vie=lerp(2.7,.09+v0/460.,gerbe);
float t=clamp((phase-n)*7.2-.28*h.w,0.,vie);
float monte=lerp(.62*v0*(1.-exp(-1.6*t)),v0*t-490.*t*t,gerbe);
float3 P=A+float3((h.y-.5)*150.*t,-(20.+115.*h.z*Vent)*t,monte);
float3 V=P-C;
float dist=length(V);
float s=t/vie;
float demi=lerp(26.+95.*sqrt(s),10.+26.*s,gerbe);
float haut=demi*lerp(.85,1.+.0011*abs(v0-980.*t),gerbe);
float loin=saturate((4600.-dist)/1300.)*saturate((dist-60.)/160.);
float bosse=lerp(saturate(t*6.)*(1.-s)*(1.-s),saturate(t*14.)*saturate(4.*(1.-s)),gerbe);
float alpha=Force*step(r.y,Densite)*loin*bosse*lerp(.50,.95,gerbe);
float3 D=float3(gerbe,h.w,dist*.0075/demi);
'''
EMBRUNS_ALPHA='''
float2 p=UV*2.-1.;
float m=saturate(1.-dot(p,p));
float n=.62+.38*sin(p.x*4.3+E.z*19.+1.7*sin(p.y*3.9+E.z*31.));
float2 g=UV*7.+E.z*float2(13.,29.);
float2 i=floor(g);
float3 h=frac(i.x*float3(.7548777,.5698403,.8191725)+i.y*float3(.6710436,.3247179,.2451223)+E.z*float3(5.,9.,3.));
float ray=.06+.18*h.z*h.z;
float flou=.05+E.w;
float grain=saturate((ray-length(frac(g)-.5-(h.xy-.5)*.5))/flou+.5)*saturate(1.4*ray/flou);
return saturate(E.x*lerp(m*m*n,grain*saturate(2.5*m),E.y)*saturate((Fond-Ici)/45.));
'''

# Les braises tournent en montant, refroidissent et meurent. Un craquement en jette une poignée toutes les 7 s.
BRAISES='''
float vie=.9+1.2*r.y;
float phase=T/vie+r.x;
float n=floor(phase);
float t=phase-n;
float4 h=frac(fmod(n,512.)*float4(.7548777,.5698403,.8191725,.6710436)+r.zwxy*float4(3.,5.,7.,11.));
float claque=smoothstep(.86,1.,sin(T*.8976+G.y*.9));
float tour=6.2832*(h.x+.9*t);
float large=4.+13.*t;
float3 P=A+float3((h.y-.5)*26.+large*cos(tour),(h.z-.5)*12.+.45*large*sin(tour),(38.+52.*h.w+26.*claque)*t*(1.25-.25*t));
float3 V=P-C;
float dist=length(V);
float grain=.30+.34*r.z;
float demi=max(grain,dist*.0008);
float haut=demi*(1.5+.8*claque);
float scintille=.72+.28*sin(T*(17.+9.*r.w)+r.x*40.);
float alpha=Force*step(r.w,Densite)*step(h.y*.9,.55+.45*claque)*saturate(t*9.)*(1.-t)*scintille*saturate((1500.-dist)/400.)*saturate(grain/demi);
float3 D=float3(1.-t,0.,0.);
'''
BRAISES_ALPHA='''
float2 p=UV*2.-1.;
float m=saturate(1.-dot(p,p));
return saturate(E.x*m*m*1.4);
'''

# Un nuage de grains suit la caméra et n'apparaît que dans les colonnes de soleil de l'allée.
POUSSIERE='''
float3 boite=float3(620.,620.,330.);
float3 q=A+float3(7.,-3.,-1.4)*T+float3(17.*sin(T*.31+r.x*6.2832),15.*sin(T*.27+r.y*6.2832),9.*sin(T*.37+r.z*6.2832));
float3 d=frac((q-C)/boite+.5)-.5;
float3 P=C+d*boite;
float3 V=P-C;
float dist=length(V);
float3 b=float3(1450.,210.,187.)-abs(P-float3(-15600.,-225.,8002.));
float zone=saturate(b.x/200.)*saturate(b.y/70.)*saturate(b.z/50.);
float2 k=(P.xy-Soleil.xy*((P.z-@SOL)/min(Soleil.z,-.12)))/115.;
float colonne=smoothstep(.10,.62,sin(k.x+1.3*sin(k.y*.83))*cos(k.y*.91-.9*sin(k.x*.57)));
float eclair=saturate(.5+.5*sin(T*(.55+1.1*r.w)+r.z*6.2832));
float grain=.20+.30*r.x;
float demi=max(grain,dist*.0010);
float haut=demi;
float3 m=.5-abs(d);
float alpha=Force*step(r.y,Densite)*zone*colonne*(.16+.84*eclair*eclair*eclair)*saturate(min(m.x,min(m.y,m.z))*8.)*saturate((dist-28.)/45.)*saturate(1.6*grain/demi);
float3 D=float3(0.,0.,0.);
'''
POUSSIERE_ALPHA='''
float2 p=UV*2.-1.;
float m=saturate(1.-dot(p,p));
return saturate(E.x*m*.80);
'''

# G.y porte la hauteur de chute en mètres. La goutte enfle au bord, tombe, puis devient un anneau au sol.
GOUTTES='''
float chute=sqrt(G.y*100./490.);
float tour=chute+.95+1.8*r.x;
float phase=T/tour+r.y;
float n=floor(phase);
float t=(phase-n)*tour;
float pend=step(tour-.5,t);
float enfle=saturate((t-tour+.5)*2.);
float sol=step(chute,t)*(1.-pend);
float eclat=saturate((t-chute)/.34);
float tombe=min(t,chute)*(1.-pend);
float actif=step(frac(r.z+(n+pend)*.618034),Densite);
float3 P=A-float3(0.,0.,490.*tombe*tombe-sol*.8);
float3 V=P-C;
float dist=length(V);
float fin=max(.34,dist*.0013);
float demi=lerp(lerp(fin,.18+.18*enfle,pend),1.4+7.*sqrt(eclat),sol);
float haut=lerp(lerp(fin*(1.6+7.*tombe),.20+.25*enfle,pend),demi,sol);
float alpha=.95*Force*actif*lerp(1.,(1.-eclat)*(1.-eclat),sol)*saturate((2600.-dist)/900.);
float3 D=float3(sol,0.,0.);
'''
GOUTTES_POSE='''
R=lerp(R,float3(1.,0.,0.),sol);
U=lerp(U,float3(0.,1.,0.),sol);
'''
GOUTTES_ALPHA='''
float2 p=UV*2.-1.;
float d=length(p);
float anneau=smoothstep(.52,.80,d)*(1.-smoothstep(.84,1.,d));
return saturate(E.x*lerp(saturate(1.6*(1.-d*d)),.75*anneau,E.y));
'''

# Une seule trace par acteur. G.y nul désigne l'anneau à plat ; sur les autres cartes, gouttes ou poussière,
# il donne la direction, pour que le nuage s'ouvre tout autour du pied.
PAS='''
float t=max(Age,0.);
float s=saturate(t/@DUREE);
float rond=1.-step(.001,G.y);
float tour=12.5664*G.y+.45*r.x;
float2 dir=float2(cos(tour),sin(tour));
float vz=(75.+120.*r.y)*(.45+.55*Force);
float haut_eau=vz*t-490.*t*t;
float part_eau=(35.+85.*r.z)*(.5+.5*Force)*t;
float loin=(15.+17.*r.z)*(1.-exp(-5.5*t))*(.6+.4*Force);
float3 P=A+(1.-rond)*lerp(float3(dir*(3.+loin),3.+26.*r.y*s),float3(dir*(4.+part_eau),1.+haut_eau),Eau);
float3 V=P-C;
float dist=length(V);
float fin=max(.28+.30*r.w,dist*.0008);
float demi=lerp(lerp(4.5+15.*sqrt(s),fin,Eau),3.+16.*sqrt(s),rond);
float haut=lerp(lerp(demi*.72,fin*(1.+.007*abs(vz-980.*t)),Eau),demi,rond);
float brin=lerp(.30*(1.-s)*(1.-s)*saturate(t*22.),.85*step(-.5,haut_eau)*saturate(1.3-s),Eau);
float alpha=Force*lerp(brin,.55*(1.-s)*(1.-s)*Eau,rond)*step(t,@DUREE)*saturate((2400.-dist)/700.);
float3 D=float3(rond,Eau,r.w);
'''
PAS_POSE='''
R=lerp(R,float3(1.,0.,0.),rond);
U=lerp(U,float3(0.,1.,0.),rond);
'''
PAS_ALPHA='''
float2 p=UV*2.-1.;
float d=length(p);
float m=saturate(1.-d*d);
float anneau=smoothstep(.55,.80,d)*(1.-smoothstep(.84,1.,d));
float flou=lerp(m*m*(.75+.25*sin(p.x*4.+E.w*31.+1.4*sin(p.y*3.6+E.w*17.))),saturate(1.8*m),E.z);
return saturate(E.x*lerp(flou,anneau,E.y));
'''
UNI='return Teinte.rgb;'

# Hauteur de la première surface que la pluie touche : toit, auvent, étal ou pavé. Les tracés de mesurer_abri()
# la rangent sur deux canaux. Le troisième dit si la surface est assez plate pour une éclaboussure.
ABRI='''
float2 lu=(@POINT-float2(@X0,@Y0))/float2(@DX,@DY);
float mesure=step(abs(lu.x-.5),.5)*step(abs(lu.y-.5),.5);
float4 toit=Texture2DSampleLevel(Abri,AbriSampler,lu,0.);
float touche=@Z0+(toit.r*65280.+toit.g*255.)*(@DZ/65535.);
'''

# Part de ciel au-dessus d'un pavé, pour le matériau que maree.py construit : 1 dehors, 0 sous un toit ou un auvent.
# Les quatre mesures voisines se mêlent, sinon le bord sec suivrait les carreaux du relevé.
A_DECOUVERT='''
float2 p=(W.xy-float2(@X0,@Y0))/@PAS-.5;
float2 q=floor(p);
float2 f=p-q;
float ouvert=0.;
'''+''.join('''
float2 lu#=(q+float2(@COIN))*@PAS/float2(@DX,@DY);
float4 toit#=Texture2DSampleLevel(Abri,AbriSampler,lu#,0.);
float haut#=@Z0+(toit#.r*65280.+toit#.g*255.)*(@DZ/65535.);
float mesure#=step(abs(lu#.x-.5),.5)*step(abs(lu#.y-.5),.5);
ouvert=ouvert+@PART*(1.-mesure#*step(W.z+@GARDE,haut#));
'''.replace('#',str(i)).replace('@COIN',coin).replace('@PART',part) for i,(coin,part) in enumerate((
    ('.5,.5','(1.-f.x)*(1.-f.y)'),('1.5,.5','f.x*(1.-f.y)'),('.5,1.5','(1.-f.x)*f.y'),('1.5,1.5','f.x*f.y'))))+'return ouvert;'

# L'eau d'un pavé, pour le même matériau : x ce qui brille encore, y ce qui reste foncé. « Mouille » baisse en deux
# minutes après l'averse. Le dessus des dalles sèche le premier ; les cuvettes, les creux du grain et l'arrondi qui
# descend vers un joint gardent leur eau jusqu'au bout. Un mur n'en retient pas. La pierre bue reste sombre un
# moment après avoir cessé de briller.
PELLICULE='''
float2 v=W.xy*.014;
float r=sin(v.x+sin(2.53*v.y))*cos(v.y-.3*cos(v.x*1.13));
float cuve=smoothstep(-.30,.42,r+.16*cos(v.x*3.+v.y*7.)+.32*(.5-Carte.g));
float joint=saturate((.985-N.z)*9.)*saturate((N.z-.35)*4.);
float creux=saturate(.55*cuve+.70*joint+.60*(1.-Carte.r));
float reste=saturate((Mouille-.19)/.81);
float seuil=lerp(.68,.10,creux);
float brille=smoothstep(max(0.,seuil-.16),seuil+.16,reste);
float fonce=smoothstep(max(0.,seuil-.34),seuil+.02,reste);
float h=.16+.72*cuve+.2*(1.-Carte.r);
return saturate((.19+.81*lerp(.25,1.,Ouvert)*float2(brille,fonce))*h);
'''

# La pluie suit la caméra et ne se répète jamais : chaque chute change de place. G.y vaut 0 pour un filet seul et
# proche, 1 pour une nappe de quatorze filets, à plus de quatre mètres. Un filet mesure ce qu'une goutte parcourt en
# un trente-cinquième de seconde. Il ne descend jamais sous un pixel de large : il pâlit à la place.
PLUIE='''
float large=lerp(900.,2600.,G.y);
float ciel=lerp(700.,1500.,G.y);
float vite=760.+240.*r.x;
float chute=(A.z-vite*T-C.z)/ciel+.5;
float n=floor(chute);
float z=C.z+(chute-n-.5)*ciel;
float2 pente=float2(.35,-.94)*(.05+.24*Vent);
float2 q=A.xy+large*frac(fmod(n,512.)*float2(.7548777,.5698403))-pente*(z-@SOL);
float2 d=frac((q-C.xy)/large+.5)-.5;
float3 P=float3(C.xy+d*large,z);
float3 V=P-C;
float dist=length(V);
'''+ABRI.replace('@POINT','P.xy')+'''
float libre=max(step(touche,z),1.-mesure);
float grain=.075+.055*r.y;
float fin=max(grain,dist*.00062);
float demi=lerp(fin,30.+14.*r.z,G.y);
float haut=lerp(vite*.014,46.+12.*r.z,G.y);
float2 m=.5-abs(d);
float bord=saturate(8.*min(min(m.x,m.y),.5-abs(chute-n-.5)));
float pres=saturate((dist-lerp(45.,400.,G.y))/lerp(60.,250.,G.y));
float alpha=.62*Force*step(r.w,Densite)*libre*bord*pres*saturate(2.*grain/fin);
float3 D=float3(G.y,r.w,3.5*fin/demi);
'''
PLUIE_POSE='''
float3 axe=normalize(float3(pente,-1.));
R=cross(axe,F);
R=R/max(length(R),.05);
U=axe*-1.;
'''
PLUIE_ALPHA='''
float2 p=UV*2.-1.;
float seul=saturate(1.6*(1.-p.x*p.x))*saturate(1.-p.y*p.y);
float rang=UV.x*7.;
float4 h=frac((floor(rang)+1.)*float4(.7548777,.5698403,.8191725,.6710436)+E.z*float4(13.,29.,7.,19.));
float2 x=(frac(rang)-.5-(h.xz-.5)*(1.-2.*E.w))/E.w;
float2 y=(UV.y-float2(.11,.53)-.36*h.yw)/.11;
float2 nappe=saturate(1.6*(1.-x*x))*saturate(1.-y*y)*(.15+.85*h.wy);
return saturate(E.x*lerp(seul,max(nappe.x,nappe.y)*saturate(1.8*(1.-p.x*p.x)),E.y));
'''

# Là où la goutte touche : un anneau à plat, ou une gerbe de cinq gouttelettes. G.y vaut 0 ou 1 tout près de la
# caméra, .5 ou 1.5 plus loin. Rien sous les toits, ni au bord d'une marche ou d'un étal, où l'éclat flotterait.
ECLATS='''
float gerbe=step(1.,G.y);
float large=lerp(560.,1900.,2.*(G.y-gerbe));
float tour=.42+.35*r.x;
float phase=T/tour+r.y;
float n=floor(phase);
float t=(phase-n)*tour;
float4 h=frac(fmod(n,512.)*float4(.7548777,.5698403,.8191725,.6710436)+r.zwxy*float4(3.,5.,7.,11.));
float2 d=frac((A.xy+h.xy*large-C.xy)/large+.5)-.5;
float2 ici=C.xy+d*large;
'''+ABRI.replace('@POINT','ici')+'''
float s=saturate(t/lerp(.34,.24,gerbe));
float dist=length(float3(ici,touche)-C);
float gros=max(1.,dist*.0011);
float demi=lerp(1.+5.*sqrt(s),2.+2.5*s,gerbe)*gros;
float haut=lerp(demi,(2.2+2.6*r.w)*gros,gerbe);
float3 P=float3(ici,touche+lerp(1.2,haut,gerbe));
float3 V=P-C;
float alpha=Force*step(h.z,Densite)*step(.5,toit.b)*mesure*lerp(.55*(1.-s)*(1.-s),.85*saturate(5.*(1.-s)),gerbe)*saturate((.5-length(d))*6.)*saturate((dist-40.)/40.);
float3 D=float3(gerbe,r.w,s);
'''
ECLATS_POSE='''
R=lerp(float3(1.,0.,0.),R,gerbe);
U=float3(0.,1.-gerbe,gerbe);
'''
ECLATS_ALPHA='''
float2 p=UV*2.-1.;
float d=length(p);
float anneau=smoothstep(.50,.78,d)*(1.-smoothstep(.82,1.,d));
float rang=UV.x*5.;
float3 h=frac((floor(rang)+1.)*float3(.7548777,.5698403,.8191725)+E.z*float3(13.,29.,7.));
float vol=(.30+.65*h.y)*4.*E.w*(1.-E.w);
float ray=.05+.07*h.z;
float2 e=float2((frac(rang)-.5-(h.x-.5)*.3)*.4,(1.-UV.y-.06-.88*vol)*2.);
float gouttelettes=saturate(2.2*(1.-length(e)/ray));
float2 b=float2(p.x*1.05,(1.-UV.y)*3.-1.05);
float pied=.45*saturate(1.-dot(b,b))*saturate(1.-3.*E.w);
return saturate(E.x*lerp(anneau,max(gouttelettes,pied),E.y));
'''

# profondeur : le pixel lit la distance du décor, pour se fondre contre lui. vif : petite carte rapide.
EFFETS={
    'Brume':    dict(corps=BRUME,pose='',alpha=BRUME_ALPHA,couleur=UNI,mode='TRANSLUCENT',profondeur=True,vif=False,
                     nombres=dict(Force=0.,Densite=1.),couleurs=dict(Teinte=(.48,.60,.73))),
    'Embruns':  dict(corps=EMBRUNS,pose='',alpha=EMBRUNS_ALPHA,couleur=UNI,mode='TRANSLUCENT',profondeur=True,vif=True,
                     nombres=dict(Force=0.,Densite=1.,Vent=.4),couleurs=dict(Teinte=(.55,.69,.84))),
    'Braises':  dict(corps=BRAISES,pose='',alpha=BRAISES_ALPHA,mode='ADDITIVE',profondeur=False,vif=True,
                     couleur='return lerp(float3(1.,.09,.010),float3(1.,.58,.20),E.y*E.y)*(3.+9.*E.y);',
                     nombres=dict(Force=0.,Densite=1.),couleurs={}),
    'Poussiere':dict(corps=POUSSIERE,pose='',alpha=POUSSIERE_ALPHA,couleur=UNI,mode='TRANSLUCENT',profondeur=False,
                     vif=False,nombres=dict(Force=0.,Densite=1.),
                     couleurs=dict(Teinte=(1.80,2.03,2.26),Soleil=(.5,.4,-.77))),
    'Gouttes':  dict(corps=GOUTTES,pose=GOUTTES_POSE,alpha=GOUTTES_ALPHA,couleur=UNI,mode='TRANSLUCENT',
                     profondeur=False,vif=True,nombres=dict(Force=0.,Densite=1.),couleurs=dict(Teinte=(.60,.75,.91))),
    'Pluie':    dict(corps=PLUIE,pose=PLUIE_POSE,alpha=PLUIE_ALPHA,couleur=UNI,mode='TRANSLUCENT',profondeur=False,
                     vif=True,nombres=dict(Force=0.,Densite=1.,Vent=.4),couleurs=dict(Teinte=(.17,.20,.25))),
    'Eclats':   dict(corps=ECLATS,pose=ECLATS_POSE,alpha=ECLATS_ALPHA,couleur=UNI,mode='TRANSLUCENT',profondeur=False,
                     vif=True,nombres=dict(Force=0.,Densite=1.),couleurs=dict(Teinte=(.19,.22,.27))),
    'Pas':      dict(corps=PAS,pose=PAS_POSE,alpha=PAS_ALPHA,couleur=UNI,mode='TRANSLUCENT',profondeur=False,vif=True,
                     nombres=dict(Force=0.,Eau=0.,Age=9.),couleurs=dict(Teinte=(.6,.6,.6))),
}
DUREE=.70            # la même que dans orea_ambiance.py


def remplir(texte):
    """Met les mesures du quai à la place des repères « @ » d'une formule."""
    (x0,y0,z0),(x1,y1,z1)=ZONE
    for cle,v in (('@DEMI',DEMI),('@SOL',SOL),('@DUREE',DUREE),('@X0',x0),('@Y0',y0),('@Z0',z0),('@DX',x1-x0),
                  ('@DY',y1-y0),('@DZ',z1-z0),('@PAS',PAS_ABRI),('@GARDE',GARDE_ABRI)):texte=texte.replace(cle,repr(float(v)))
    if '@' in texte:raise ValueError('Repère non remplacé : '+texte[texte.index('@'):][:12])
    return texte.strip()


def formule(nom,sortie):
    """Texte HLSL complet d'un effet : 'mouvement', 'etat', 'alpha' ou 'couleur'."""
    e=EFFETS[nom]
    texte={'mouvement':TETE+e['corps']+FACE+e['pose']+POSE,'etat':TETE+e['corps']+ETAT,
           'alpha':e['alpha'],'couleur':e['couleur']}[sortie]
    return remplir(texte)


def entrees(nom,sortie):
    """Entrées qu'une formule lit vraiment. Un nœud branché pour rien coûterait quand même."""
    import re
    e=EFFETS[nom]
    connues=['W','C','UV','G','T','E','Fond','Ici','Abri',*e['nombres'],*e['couleurs']]
    mots=set(re.findall(r'(?<![.\w])[A-Za-z_]\w*',formule(nom,sortie)))
    return [k for k in connues if k in mots]


# Cartes ------------------------------------------------------------------------------------------
def tirages(h,n):
    """Tirages tous différents, que la carte graphique relit exactement même en demi-précision."""
    finesse=1024 if n<=1024 else 2048
    return [i/finesse for i in h.sample(range(finesse),n)]


def cartes(nom,toits=None):
    """(pivot, [(x, y, z, tirage, second)]) en cm : ancres relatives au pivot, puis deux cartes qui bornent le tout.

    Ces deux dernières ont un tirage de 2. Leur force est toujours nulle, mais elles tiennent l'effet entier
    dans les bornes du maillage, sans quoi Unreal le cacherait en croyant le maillage hors champ.
    """
    h=random.Random('astra '+nom)
    if nom=='Brume':
        (x0,y0),(x1,y1)=PORT
        pivot=((x0+x1)/2,(y0+y1)/2,SOL)
        pts=[(h.uniform(-2400.,2400.),h.uniform(-1200.,1200.),40.) for _ in range(60)]
        coins=((-3960.,-1890.,-190.),(3960.,1890.,260.))
    elif nom=='Embruns':
        (x0,y0),(x1,y1)=RAMBARDE
        pivot=((x0+x1)/2,(y0+y1)/2,7770.)
        pieux=[-3140.+6280.*i/14.+h.uniform(-90.,90.) for i in range(15)]
        pts=[(x+h.uniform(-45.,45.),h.uniform(-17.,17.),h.uniform(-25.,25.)) for x in pieux for _ in range(13)]
        coins=((-3570.,-560.,-190.),(3570.,170.,400.))
    elif nom=='Braises':
        pivot=(0.,0.,0.)
        pts=[(h.uniform(-14.,14.),h.uniform(-6.,6.),h.uniform(-3.,5.)) for _ in range(18)]
        coins=((-60.,-45.,-12.),(60.,45.,160.))
    elif nom=='Poussiere':
        (x0,y0,z0),(x1,y1,z1)=ALLEE
        pivot=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2)
        pts=[(h.uniform(-310.,310.),h.uniform(-205.,205.),h.uniform(-165.,165.)) for _ in range(190)]
        coins=((-1460.,-220.,-200.),(1460.,220.,200.))
    elif nom=='Gouttes':
        pivot=(-15600.,300.,SOL)
        toits=toits or bords_de_repli()
        pts=[(x-pivot[0],y-pivot[1],z-pivot[2]) for x,y,z,_ in toits]
        hauts=[z for *_,z in pts]
        coins=((min(p[0] for p in pts)-20.,min(p[1] for p in pts)-20.,min(p[2]-100.*t[3] for p,t in zip(pts,toits))-20.),
               (max(p[0] for p in pts)+20.,max(p[1] for p in pts)+20.,max(hauts)+20.))
    elif nom in ('Pluie','Eclats'):
        (x0,y0,_),(x1,y1,_)=ZONE
        pivot=((x0+x1)/2,(y0+y1)/2,SOL)
        pts=[(h.uniform(-1300.,1300.),h.uniform(-1300.,1300.),h.uniform(0.,900.))
             for _ in range(2000 if nom=='Pluie' else 1200)]
        x,y=(x1-x0)/2+1350.,(y1-y0)/2+1350.
        coins=((-x,-y,-900.),(x,y,2400.))
    elif nom=='Pas':
        pivot=(0.,0.,0.)
        pts=[(0.,0.,0.)]*12
        coins=((-115.,-115.,-22.),(115.,115.,75.))
    else:raise ValueError(nom)
    seconds=tirages(h,len(pts))
    if nom=='Gouttes':seconds=[round(t[3]*64.)/64. for t in toits]
    if nom=='Embruns':seconds=[round((x+3400.)/2600.%1.*1023.)/1024. for x in pieux for _ in range(13)]
    if nom=='Pas':seconds=[0.]+[.5+round(i*1024/22.)/1024. for i in range(11)]
    if nom=='Braises':seconds=[0.]*len(pts)
    if nom=='Pluie':seconds=[float(i%2) for i in range(len(pts))]
    # Une gerbe pour un anneau. Un éclat sur trois naît dans le carré de six mètres autour de la caméra.
    if nom=='Eclats':seconds=[(0.,1.,.5,1.5,.5,1.5)[i%6] for i in range(len(pts))]
    liste=[(*p,g,k) for p,g,k in zip(pts,tirages(h,len(pts)),seconds)]
    return pivot,liste+[(*p,2.,2.) for p in coins]



def bords_de_repli():
    """Gouttes au bord des toits d'après les seules dimensions connues des modèles."""
    pts=[]
    for nom,(x,y,z,dx,dy,h,cap) in TOITS.items():
        for cote in (-1.,1.):
            pts+=ligne(nom+str(cote),x,y,cap,dx,cote*dy*.96,z+.62*h,.62*h/100.)
    return pts


def ligne(graine,x,y,cap,dx,dy,z,chute):
    h=random.Random(graine)
    a=math.radians(cap)
    n=max(3,round(2.*dx/40.))
    pts=[]
    for i in range(n):
        u=(-.94+1.88*(i+.15+.7*h.random())/n)*dx
        pts.append((x+u*math.cos(a)-dy*math.sin(a),y+u*math.sin(a)+dy*math.cos(a),z,chute))
    return pts


def sommets(nom,toits=None):
    """Sommets relatifs au pivot, coins (u, v vers le bas) et tirages. Quatre par carte, dans le plan est-haut."""
    _,liste=cartes(nom,toits)
    pos,uv0,uv1=[],[],[]
    for x,y,z,g,k in liste:
        for u,v in ((0.,0.),(1.,0.),(1.,1.),(0.,1.)):
            pos.append((x+(u*2.-1.)*DEMI,y,z+(1.-v*2.)*DEMI))
            uv0.append((u,v))
            uv1.append((g,k))
    return pos,uv0,uv1


def glb(nom,pos,uv0,uv1):
    """Fichier glTF binaire. Unreal lit (x, z, y) et passe des mètres aux centimètres."""
    points=[(x/100.,z/100.,y/100.) for x,y,z in pos]
    n=len(points)
    indices=[i+k for i in range(0,n,4) for k in (0,1,2,0,2,3)]
    blocs=[(b''.join(struct.pack('<3f',*p) for p in points),'VEC3',5126,n),
           (struct.pack('<3f',0.,0.,1.)*n,'VEC3',5126,n),
           (b''.join(struct.pack('<2f',*p) for p in uv0),'VEC2',5126,n),
           (b''.join(struct.pack('<2f',*p) for p in uv1),'VEC2',5126,n),
           (struct.pack('<%dH'%len(indices),*indices),'SCALAR',5123,len(indices))]
    vues,acces,donnees=[],[],b''
    for i,(octets,forme,genre,compte) in enumerate(blocs):
        vues.append(dict(buffer=0,byteOffset=len(donnees),byteLength=len(octets),target=34963 if i==4 else 34962))
        acces.append(dict(bufferView=i,componentType=genre,count=compte,type=forme))
        donnees+=octets+b'\0'*(-len(octets)%4)
    # Les bornes sont relues en simple précision, comme les sommets.
    simple=[struct.unpack('<3f',struct.pack('<3f',*p)) for p in points]
    acces[0].update(min=[min(p[i] for p in simple) for i in range(3)],max=[max(p[i] for p in simple) for i in range(3)])
    doc=dict(asset=dict(version='2.0',generator='AELYRA'),scene=0,scenes=[dict(nodes=[0])],
             nodes=[dict(mesh=0,name=nom)],buffers=[dict(byteLength=len(donnees))],bufferViews=vues,accessors=acces,
             meshes=[dict(name=nom,primitives=[dict(attributes=dict(POSITION=0,NORMAL=1,TEXCOORD_0=2,TEXCOORD_1=3),
                                                    indices=4,mode=4)])])
    texte=json.dumps(doc,separators=(',',':')).encode()
    texte+=b' '*(-len(texte)%4)
    corps=struct.pack('<II',len(texte),0x4E4F534A)+texte+struct.pack('<II',len(donnees),0x004E4942)+donnees
    return struct.pack('<III',0x46546C67,2,12+len(corps))+corps


def png(large,haut,octets):
    """Image PNG de quatre canaux sur huit bits, sans perte : Unreal en relit exactement les octets."""
    def bloc(nom,d):return struct.pack('>I',len(d))+nom+d+struct.pack('>I',zlib.crc32(nom+d))
    pas=4*large
    lignes=b''.join(b'\0'+octets[i*pas:(i+1)*pas] for i in range(haut))
    return (b'\x89PNG\r\n\x1a\n'+bloc(b'IHDR',struct.pack('>2I5B',large,haut,8,6,0,0,0))+
            bloc(b'IDAT',zlib.compress(lignes,6))+bloc(b'IEND',b''))


def trame():
    """Colonnes et lignes du relevé de la pluie."""
    (x0,y0,_),(x1,y1,_)=ZONE
    return round((x1-x0)/PAS_ABRI),round((y1-y0)/PAS_ABRI)


def abri(hauteurs):
    """Octets du relevé : la hauteur sur deux canaux, puis si la surface est plate. None : rien à toucher."""
    large,haut=trame()
    z0,dz=ZONE[0][2],ZONE[1][2]-ZONE[0][2]
    def lire(i,j):return hauteurs[j*large+i] if 0<=i<large and 0<=j<haut else None
    octets=bytearray()
    for j in range(haut):
        for i in range(large):
            z=lire(i,j)
            if z is None:
                octets+=b'\0\0\0\xff'
                continue
            n=min(65535,max(0,round((z-z0)/dz*65535.)))
            voisins=[lire(i+a,j+b) for a,b in ((-1,0),(1,0),(0,-1),(0,1))]
            plat=all(v is not None and abs(v-z)<PLAT for v in voisins)
            octets+=bytes((n>>8,n&255,255 if plat else 0,255))
    return bytes(octets)


def bornes(pos):
    return tuple(min(p[i] for p in pos) for i in range(3)),tuple(max(p[i] for p in pos) for i in range(3))


def plan(foyers=None):
    """Acteurs à poser : (étiquette, effet, position en cm)."""
    foyers={**FOYERS,**(foyers or {})}
    acteurs=[(PREFIXE+nom,nom,cartes(nom)[0]) for nom in ('Brume','Embruns','Poussiere','Gouttes','Pluie','Eclats')]
    acteurs+=[(PREFIXE+'Braises_'+k,'Braises',p) for k,p in foyers.items()]
    acteurs+=[(PREFIXE+'Nappe_'+str(i),'Nappe',(x,y,SOL)) for i,(x,y,_) in enumerate(NAPPES)]
    acteurs+=[(PREFIXE+'Pas_'+str(i),'Pas',(-15600.,-222.,SOL)) for i in range(RESERVE)]
    return acteurs


# Éditeur -----------------------------------------------------------------------------------------
def garde(u):
    """Refuse tout autre projet, toute autre carte et une partie en cours."""
    rep=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    if rep not in [(Path.home()/'projects'/p).resolve() for p in PROJETS] or not (rep/'AelyraOrea.uproject').is_file():
        raise RuntimeError('Projet inattendu : '+str(rep))
    monde=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor() or not monde:
        raise RuntimeError('Terminer la partie avant de construire')
    if monde.get_path_name().split('.')[0] not in CARTES:
        raise RuntimeError('Ouvrir le quai avant de construire')
    return rep,monde


def mettre(o,**valeurs):
    for k,v in valeurs.items():o.set_editor_property(k,v)
    return o


def essayer(o,manques,**valeurs):
    """Réglage de confort : son absence se note, elle n'arrête rien."""
    for k,v in valeurs.items():
        try:o.set_editor_property(k,v)
        except Exception as exc:manques.append(k+' : '+str(exc)[:60])


def enregistrer(u,asset):
    if not asset.get_path_name().startswith(RACINE):raise RuntimeError('Hors du dossier Astra : '+asset.get_path_name())
    if not u.EditorAssetLibrary.save_loaded_asset(asset,False):raise RuntimeError('Écriture impossible '+asset.get_name())


def toucher(u,monde,debut,fin,seul=None,ecartes=()):
    """Premier contact du segment, en ignorant les autres acteurs quand « seul » en désigne un."""
    ignores=list(ecartes)
    for _ in range(9):
        hit=u.SystemLibrary.line_trace_single(monde,u.Vector(*debut),u.Vector(*fin),u.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                              True,ignores,u.DrawDebugTrace.NONE,True)
        if not hit:return None
        champs=hit.to_tuple()
        if seul is None or champs[9]==seul:return champs
        if champs[9] is None:return None
        ignores.append(champs[9])
    return None


def mesurer_toits(u,monde):
    """Bord et hauteur de chute de chaque toit, par des tracés verticaux. Rend aussi ce qui a dû être estimé."""
    acteurs={a.get_actor_label():a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()}
    pts,estimes=[],[]
    for nom,(x,y,z,dx,dy,h,cap) in TOITS.items():
        a=acteurs.get(nom)
        trouves=[]
        if a:
            angle=math.radians(cap)
            for cote in (-1.,1.):
                for px,py,_,_ in ligne(nom+str(cote),x,y,cap,dx,0.,0.,0.):
                    for recul in range(0,int(dy),4):
                        d=cote*(dy+24.-recul)
                        qx,qy=px-d*math.sin(angle),py+d*math.cos(angle)
                        haut=toucher(u,monde,(qx,qy,z+h+40.),(qx,qy,z+120.),a)
                        if not haut:continue
                        bord=haut[5].z-3.
                        bas=toucher(u,monde,(qx,qy,bord-9.),(qx,qy,bord-700.))
                        chute=(bord-bas[5].z)/100. if bas else 0.
                        if chute>.5:trouves.append((qx+cote*math.sin(-angle)*1.5,qy+cote*math.cos(angle)*1.5,bord,chute))
                        break
        if len(trouves)>=4:pts+=trouves
        else:
            estimes.append(nom)
            for cote in (-1.,1.):pts+=ligne(nom+str(cote),x,y,cap,dx,cote*dy*.96,z+.62*h,.62*h/100.)
    return pts[:260],estimes


def mesurer_abri(u,monde):
    """Première surface qui arrête la pluie, en chaque point du quai. Ni les corps, ni ce qui vole ou se cache.

    Une vue de dessus, à plat, rend la distance de chaque pixel : elle voit aussi les toits sans collision. Les
    arbres n'y sont pas : l'eau traverse un feuillage. Quelques tracés contrôlent la vue là où le décor en a une.
    """
    (x0,y0,z0),(x1,y1,z1)=ZONE
    large,haut=trame()
    act=u.get_editor_subsystem(u.EditorActorSubsystem)
    ignores=[]
    for a in act.get_all_level_actors():
        mobile=any(str(t).startswith(('Averse_','Vol_','Reserve_','Butin_',PREFIXE)) for t in a.tags)
        arbre=a.get_actor_label().startswith(ARBRES)
        if mobile or arbre or isinstance(a,(u.Pawn,u.Volume)) or a.get_editor_property('hidden'):ignores.append(a)
    oeil=act.spawn_actor_from_class(u.SceneCapture2D,u.Vector((x0+x1)/2.,(y0+y1)/2.,z1),u.Rotator(pitch=-90.,yaw=-90.,roll=0.))
    try:
        vue=oeil.capture_component2d
        image=u.RenderingLibrary.create_render_target2d(monde,large,haut,u.TextureRenderTargetFormat.RTF_RGBA32F,
                                                        u.LinearColor(0.,0.,0.,0.),False)
        mettre(vue,texture_target=image,projection_type=u.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=x1-x0,
               capture_source=u.SceneCaptureSource.SCS_SCENE_DEPTH,capture_every_frame=False,capture_on_movement=False,
               auto_calculate_ortho_planes=False,always_persist_rendering_state=True)
        for a in ignores:vue.hide_actor_components(a,True)
        # Les premières vues chargent encore le détail des maillages.
        for _ in range(4):vue.capture_scene()
        points=u.RenderingLibrary.read_render_target_raw_pixel_area(monde,image,0,0,large,haut,False)
    finally:
        act.destroy_actor(oeil)
    if len(points)!=large*haut:raise RuntimeError(f'Vue de dessus : {len(points)} points, attendu {large*haut}')
    hauteurs=[z1-p.r if 0.<p.r<z1-z0 else None for p in points]
    egaux=dessous=suivis=0
    for k in range(0,large*haut,997):
        x,y=x0+(k%large+.5)*PAS_ABRI,y0+(k//large+.5)*PAS_ABRI
        touche=toucher(u,monde,(x,y,z1),(x,y,z0),ecartes=ignores)
        if not touche:continue
        ecart=(z0 if hauteurs[k] is None else hauteurs[k])-touche[5].z
        suivis+=1
        egaux+=abs(ecart)<3.
        dessous+=ecart<-20.
    if suivis and (egaux<.3*suivis or dessous>.1*suivis):
        raise RuntimeError(f'Vue de dessus fausse : {egaux} points justes et {dessous} trop bas sur {suivis} tracés')
    return hauteurs


def mesurer_foyers(u,monde):
    """Milieu bas de la flamme de chaque cheminée, reconnue à son matériau."""
    acteurs={str(t):a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() for t in a.tags}
    trouves,estimes={},[]
    for nom,(x,y,z) in FOYERS.items():
        maison=acteurs.get('Maison_'+nom)
        flammes=[]
        if maison:
            for i in range(-8,9):
                for j in range(0,14):
                    debut=(x+7.*i,y+170.,z-35.+9.*j)
                    champs=toucher(u,monde,debut,(debut[0],y-90.,debut[2]),maison)
                    if not champs or champs[15]<0 or not champs[10]:continue
                    m=champs[10].get_material_from_collision_face_index(champs[15])
                    if isinstance(m,tuple):m=m[0]
                    if m and m.get_name().startswith('M_Braise'):flammes.append(champs[5])
        if len(flammes)>=3:
            trouves[nom]=(sum(p.x for p in flammes)/len(flammes),sum(p.y for p in flammes)/len(flammes),
                          min(p.z for p in flammes)+6.)
        else:estimes.append(nom)
    return trouves,estimes


def charger(u,asset,fichier,classe):
    """Importe un fichier sous le nom voulu, où que l'import l'ait rangé."""
    tache=mettre(u.AssetImportTask(),filename=str(fichier),destination_path=VFX,destination_name=asset,automated=True,
                 save=False,replace_existing=True)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([tache])
    ed=u.EditorAssetLibrary
    m=u.load_asset(VFX+'/'+asset) if ed.does_asset_exist(VFX+'/'+asset) else None
    if not isinstance(m,classe):
        # Selon ses réglages, l'import range l'asset dans un sous-dossier ou lui donne le nom du nœud.
        lus=[str(p) for p in tache.get_editor_property('imported_object_paths')]
        trouves=[p for p in lus if p.startswith(VFX+'/') and isinstance(u.load_asset(p),classe)]
        if m or len(trouves)!=1:raise RuntimeError('Import absent '+asset+' ; importés : '+', '.join(lus))
        if not ed.rename_asset(trouves[0].partition('.')[0],VFX+'/'+asset):
            raise RuntimeError('Renommage refusé : '+trouves[0])
        m=u.load_asset(VFX+'/'+asset)
    return m


def importer_abri(u,fichier,manques):
    """La carte des hauteurs, lue octet pour octet : ni couleur corrigée, ni compression, ni moyenne entre voisins."""
    t=charger(u,'T_Astra_Abri',fichier,u.Texture2D)
    mettre(t,srgb=False,compression_settings=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP,
           mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,filter=u.TextureFilter.TF_NEAREST,
           address_x=u.TextureAddress.TA_CLAMP,address_y=u.TextureAddress.TA_CLAMP)
    essayer(t,manques,never_stream=True)
    taille=(t.blueprint_get_size_x(),t.blueprint_get_size_y())
    if taille!=trame():raise RuntimeError(f'Relevé de la pluie : image de {taille}, attendu {trame()}')
    enregistrer(u,t)
    return t


def importer(u,nom,fichier,manques):
    """Importe un maillage et vérifie que rien n'a bougé en route : triangles, bornes et les deux jeux d'UV."""
    m=charger(u,'SM_Astra_'+nom,fichier,u.StaticMesh)
    sms=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    # Des UV de lumière générés écraseraient le second jeu d'UV, qui porte les tirages.
    b=sms.get_lod_build_settings(m,0)
    mettre(b,generate_lightmap_u_vs=False)
    essayer(b,manques,remove_degenerates=False,use_full_precision_u_vs=True,recompute_normals=False,
            recompute_tangents=False)
    sms.set_lod_build_settings(m,0,b)
    # Nanite n'affiche pas un matériau translucide.
    nanite=sms.get_nanite_settings(m)
    nanite.set_editor_property('enabled',False)
    sms.set_nanite_settings(m,nanite,True)
    essayer(m,manques,allow_cpu_access=False)
    return m


def controler(u,nom,m,pos,uv0,uv1,manques):
    sms=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    triangles=m.get_num_triangles(0)
    if triangles!=len(pos)//2:raise RuntimeError(f'{nom} : {triangles} triangles au lieu de {len(pos)//2}')
    if sms.get_num_uv_channels(m,0)<2:raise RuntimeError(nom+' : le second jeu d’UV est perdu')
    b=m.get_bounds()
    bas,haut=bornes(pos)
    for axe,o,e,x0,x1 in zip('xyz',b.origin.to_tuple(),b.box_extent.to_tuple(),bas,haut):
        if abs(o-(x0+x1)/2)>1. or abs(e-(x1-x0)/2)>1.:
            raise RuntimeError(f'{nom} : bornes {axe} {o:.1f} ± {e:.1f}, attendu {x0:.1f} à {x1:.1f}')
    # Relecture des coins : un axe v retourné ferait tourner les cartes autour d'une fausse ancre.
    try:
        d=m.get_static_mesh_description(0)
        attendus={(*(round(c*2.) for c in p),round(g[0]*1024.)):a for p,a,g in zip(pos,uv0,uv1)}
        lus=0
        for i in range(min(d.get_vertex_instance_count(),240)):
            k=mettre(u.VertexInstanceID(),id_value=i)
            p=d.get_vertex_position(d.get_vertex_instance_vertex(k))
            a,g=d.get_vertex_instance_uv(k,0),d.get_vertex_instance_uv(k,1)
            voulu=attendus.get((*(round(c*2.) for c in (p.x,p.y,p.z)),round(g.x*1024.)))
            if voulu is None or abs(voulu[0]-a.x)>.01 or abs(voulu[1]-a.y)>.01:
                raise RuntimeError(f'{nom} : UV inattendus au sommet {i}')
            lus+=1
    except RuntimeError:raise
    except Exception as exc:
        manques.append(nom+' : UV non relus, '+str(exc)[:80])
        lus=0
    return dict(triangles=triangles,sommets_relus=lus)


def materiau(u,nom,manques):
    """Construit ou reconstruit le matériau d'un effet."""
    e=EFFETS[nom]
    ed,mp=u.MaterialEditingLibrary,u.MaterialProperty
    asset='M_Astra_'+nom
    chemin=MAT+'/'+asset
    m=(u.load_asset(chemin) if u.EditorAssetLibrary.does_asset_exist(chemin) else
       u.AssetToolsHelpers.get_asset_tools().create_asset(asset,MAT,u.Material,u.MaterialFactoryNew()))
    m.modify()
    ed.delete_all_material_expressions(m)
    mettre(m,blend_mode=getattr(u.BlendMode,'BLEND_'+e['mode']),shading_model=u.MaterialShadingModel.MSM_UNLIT,
           two_sided=True)
    if e['vif']:essayer(m,manques,enable_responsive_aa=True)

    def noeud(classe,x,y,**valeurs):
        return mettre(ed.create_material_expression(m,classe,x,y),**valeurs)
    def relier(a,b,entree):
        if not ed.connect_material_expressions(a,'',b,entree):raise RuntimeError(nom+' : entrée '+(entree or '1'))
    sources={'W':noeud(u.MaterialExpressionWorldPosition,-1900,-500),
             'UV':noeud(u.MaterialExpressionTextureCoordinate,-1900,-260,coordinate_index=0),
             'G':noeud(u.MaterialExpressionTextureCoordinate,-1900,-140,coordinate_index=1)}
    lues={k for sortie in ('mouvement','etat','alpha','couleur') for k in entrees(nom,sortie)}
    if 'C' in lues:sources['C']=noeud(u.MaterialExpressionCameraPositionWS,-1900,-380)
    if 'T' in lues:sources['T']=noeud(u.MaterialExpressionTime,-1900,-20)
    if 'Fond' in lues:
        sources['Fond']=noeud(u.MaterialExpressionSceneDepth,-900,700)
        sources['Ici']=noeud(u.MaterialExpressionPixelDepth,-900,820)
    if 'Abri' in lues:
        sources['Abri']=noeud(u.MaterialExpressionTextureObject,-1900,-640,texture=u.load_asset(VFX+'/T_Astra_Abri'),
                              sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    for i,(k,v) in enumerate(e['nombres'].items()):
        sources[k]=noeud(u.MaterialExpressionScalarParameter,-1900,120+110*i,parameter_name=k,default_value=v)
    for i,(k,v) in enumerate(e['couleurs'].items()):
        sources[k]=noeud(u.MaterialExpressionVectorParameter,-1900,560+200*i,parameter_name=k,
                         default_value=u.LinearColor(*v,1.))
    def calcul(sortie,genre,x,y):
        noms=entrees(nom,sortie)
        # Un nœud sans entrée garde une broche vide, qui empêche la compilation.
        f=noeud(u.MaterialExpressionCustom,x,y,inputs=[mettre(u.CustomInput(),input_name=k) for k in noms],
                code=formule(nom,sortie),description='Astra '+nom+' '+sortie,
                output_type=getattr(u.CustomMaterialOutputType,'CMOT_'+genre))
        for k in noms:relier(sources[k],f,k)
        return f
    def sortir(f,propriete):
        if not ed.connect_material_property(f,'',propriete):raise RuntimeError(nom+' : sortie refusée')
    sortir(calcul('mouvement','FLOAT3',-1300,-400),mp.MP_WORLD_POSITION_OFFSET)
    # L'état de la carte se calcule une fois par sommet, puis passe au pixel.
    passage=noeud(u.MaterialExpressionVertexInterpolator,-900,100)
    relier(calcul('etat','FLOAT4',-1300,100),passage,'')
    sources['E']=passage
    sortir(calcul('couleur','FLOAT3',-500,0),mp.MP_EMISSIVE_COLOR)
    sortir(calcul('alpha','FLOAT1',-500,300),mp.MP_OPACITY)
    ed.recompile_material(m)
    s=ed.get_statistics(m)
    cout={k:s.get_editor_property('num_'+k+'_shader_instructions') for k in ('vertex','pixel')}
    if not cout['pixel']:raise RuntimeError(nom+' : le matériau ne compile pas, lire le journal')
    enregistrer(u,m)
    return m,cout


def dossier(rep):
    d=rep/'Saved'/'Astra'/'Ambiance'
    d.mkdir(parents=True,exist_ok=True)
    return d


def construire():
    """Mesure, écrit, importe et contrôle. N'écrit que dans le dossier Astra, et rend le relevé."""
    import unreal as u
    rep,monde=garde(u)
    ici=dossier(rep)
    toits,toits_estimes=mesurer_toits(u,monde)
    foyers,foyers_estimes=mesurer_foyers(u,monde)
    hauteurs=mesurer_abri(u,monde)
    releve=dict(toits_estimes=toits_estimes,foyers_estimes=foyers_estimes,foyers=foyers,gouttes=len(toits),effets={},
                manques=[],pluie=dict(trame=list(trame()),touches=sum(z is not None for z in hauteurs)))
    # Un relevé vide ferait tomber la pluie à travers les toits sans rien signaler.
    if releve['pluie']['touches']<.3*len(hauteurs):raise RuntimeError('Relevé de la pluie presque vide : '+str(releve['pluie']))
    fichier=ici/'T_Astra_Abri.png'
    fichier.write_bytes(png(*trame(),abri(hauteurs)))
    importer_abri(u,fichier,releve['manques'])
    for nom in EFFETS:
        pos,uv0,uv1=sommets(nom,toits)
        fichier=ici/('SM_Astra_'+nom+'.glb')
        fichier.write_bytes(glb('SM_Astra_'+nom,pos,uv0,uv1))
        maillage=importer(u,nom,fichier,releve['manques'])
        fiche=controler(u,nom,maillage,pos,uv0,uv1,releve['manques'])
        m,fiche['instructions']=materiau(u,nom,releve['manques'])
        maillage.set_material(0,m)
        enregistrer(u,maillage)
        releve['effets'][nom]=fiche
        u.log('Astra • '+nom+' • '+str(fiche))
    # Écrit en dernier : poser() ne part que d'une construction arrivée au bout.
    (ici/'releve.json').write_text(json.dumps(releve,ensure_ascii=False,indent=1),encoding='utf-8')
    for manque in releve['manques']:u.log_warning('Astra • '+manque)
    return releve


def nos_acteurs(u):
    trouves={}
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        for t in map(str,a.tags):
            if t.startswith(PREFIXE):trouves.setdefault(t,[]).append(a)
    return trouves


def epaisseur(oeil,point,force,pas=50.):
    """Épaisseur de brouillard entre deux points : le décor garde exp(-épaisseur) de sa lumière.

    Refait par le calcul ce que le moteur dessine, pour choisir la force sans deviner et la comparer à une capture.
    Dans une nappe, longueurs comptées en rayons : un cœur plein qui s'éclaircit vers le bord, et une couche qui
    s'amincit avec la hauteur. Le moteur multiplie leurs opacités, puis compte le résultat par mètre.
    """
    long=math.dist(oeil,point)
    d=[(b-a)/long for a,b in zip(oeil,point)]
    total=0.
    for x,y,rayon in NAPPES:
        o=[a-c for a,c in zip(oeil,(x,y,SOL))]
        b=sum(p*q for p,q in zip(o,d))
        h=b*b-sum(p*p for p in o)+rayon*rayon
        if h<=0.:continue
        debut,fin=max(NAPPE_DEBUT,-b-math.sqrt(h)),min(long,-b+math.sqrt(h))
        if fin<=debut:continue
        n=max(8,math.ceil((fin-debut)/pas))
        part=(fin-debut)/n
        coeur=couche=0.
        for i in range(n):
            q=[(p+v*(debut+(i+.5)*part))/rayon for p,v in zip(o,d)]
            coeur+=.75*NAPPE_COEUR*max(0.,1.-sum(p*p for p in q))*part/rayon
            couche+=force*math.exp(-NAPPE_CHUTE*.01*q[2])*part/rayon
        total-=math.log(1.-(1.-math.exp(-coeur))*(1.-math.exp(-couche)))*rayon*.01
    return total


def nappe(u,a,lieu,rayon,manques):
    """Règle un volume de brouillard : plein au cœur, fondu au bord, épais d'un mètre cinquante au sol."""
    c=a.get_component_by_class(u.LocalFogVolumeComponent)
    c.modify()
    a.set_actor_location_and_rotation(lieu,u.Rotator(),False,True)
    a.set_actor_scale3d(u.Vector(*(rayon/RAYON_MOTEUR,)*3))
    essayer(c,manques,radial_fog_extinction=NAPPE_COEUR,height_fog_extinction=0.,height_fog_falloff=NAPPE_CHUTE,
            height_fog_offset=0.,fog_phase_g=.35,fog_albedo=u.LinearColor(.86,.92,1.,1.))
    a.set_actor_hidden_in_game(True)


def poser():
    """Pose les acteurs, ou remet ceux qui existent à leur place. Ils restent cachés jusqu'au jeu."""
    import unreal as u
    rep,_=garde(u)
    releve=json.loads((dossier(rep)/'releve.json').read_text(encoding='utf-8'))
    act=u.get_editor_subsystem(u.EditorActorSubsystem)
    deja=nos_acteurs(u)
    if any(len(l)>1 for l in deja.values()):raise RuntimeError('Acteur Astra en double, lancer retirer()')
    voulus=plan({k:tuple(v) for k,v in releve['foyers'].items()})
    maillages={nom:u.load_asset(VFX+'/SM_Astra_'+nom) for nom in EFFETS}
    if not all(maillages.values()):raise RuntimeError('Lancer construire() avant poser()')
    manques=[]
    with u.ScopedEditorTransaction('Oréa • Effets du port'):
        for etiquette,nom,p in voulus:
            lieu=u.Vector(*p)
            genre=u.LocalFogVolume if nom=='Nappe' else u.StaticMeshActor
            a=(deja.get(etiquette) or [None])[0] or act.spawn_actor_from_class(genre,lieu,u.Rotator())
            a.modify()
            a.set_actor_label(etiquette.replace(PREFIXE,'Astra_'))
            a.set_folder_path('Oréa/Astra')
            if nom=='Nappe':
                nappe(u,a,lieu,NAPPES[int(etiquette.rsplit('_',1)[1])][2],manques)
                mettre(a,tags=[etiquette])
                continue
            c=a.static_mesh_component
            c.modify()
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_static_mesh(maillages[nom])
            c.set_collision_profile_name('NoCollision')
            a.set_actor_enable_collision(False)
            c.set_cast_shadow(False)
            essayer(c,manques,affect_distance_field_lighting=False,affect_dynamic_indirect_lighting=False,
                    receives_decals=False,can_ever_affect_navigation=False,visible_in_ray_tracing=False)
            # Les formules supposent un acteur droit et à l'échelle 1.
            a.set_actor_location_and_rotation(lieu,u.Rotator(),False,True)
            a.set_actor_scale3d(u.Vector(1.,1.,1.))
            a.set_actor_hidden_in_game(True)
            mettre(a,tags=[etiquette])
    noms=set(e for e,*_ in voulus)
    for t in set(deja)-noms:u.log_warning('Astra • acteur inconnu laissé en place • '+t)
    for manque in sorted(set(manques)):u.log_warning('Astra • '+manque)
    u.log(f'Astra • {len(voulus)} effets posés, carte non enregistrée')
    return sorted(noms)


def retirer():
    """Enlève de la carte ouverte tous les effets d'Astra. Les assets restent."""
    import unreal as u
    garde(u)
    act=u.get_editor_subsystem(u.EditorActorSubsystem)
    acteurs=[a for l in nos_acteurs(u).values() for a in l]
    with u.ScopedEditorTransaction('Oréa • Retrait des effets du port'):
        for a in acteurs:act.destroy_actor(a)
    u.log(f'Astra • {len(acteurs)} effets retirés, carte non enregistrée')
    return len(acteurs)
