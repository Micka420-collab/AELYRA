"""Oréa • dessins des pièces de l'interface.

Chaque planche déclare son cadre (x, y, largeur, hauteur en points de maquette), la
définition de sortie, les fonds laqués et l'orfèvrerie. Les coordonnées suivent les
images de référence de Micka ; les tracés sont originaux.
"""
from math import cos,sin
from pathlib import Path
from traces import arrondi,cercle,chemin,decaler,miroir,pinceau,spirale

POLICES=Path(__file__).with_name('polices')

PLANCHES={}


def planche(nom,cadre,sortie,fonds=(),trous=(),ombre=.6,lueurs=(),estompe=(3.,3.,3.)):
    def poser(f):
        PLANCHES[nom]=dict(nom=nom,cadre=cadre,sortie=sortie,fonds=fonds,trous=trous,ombre=ombre,
                           lueurs=lueurs,estompe=estompe,dessin=f)
        return f
    return poser


# ---------------------------------------------------------------- Personnage
JOUEUR='M112 36 L 283 36 C 300 36 309 43 316 53 C 320 60 326 66 338 67 L 352 70 C 366 71 374 77 373 85 C 372 93 366 96 356 96 L 112 96 Z'
FENTE=arrondi(119,74,359,89,7.5)

@planche('Joueur',(6,4,427,213.5),(1024,512),
         fonds=(dict(contour=chemin(JOUEUR),laque='nuit',alpha=.90),
                dict(contour=cercle(69,64,45),laque='nuit',alpha=.96)),
         trous=(cercle(69,64,41.2),FENTE))
def joueur(a):
    # Anneau du portrait et croissant qui l'enlace.
    a.anneau(69,64,45.6,2.5)
    a.anneau(69,64,49.3,1.15,a.bronze,z=-.8)
    a.anneau(69,64,41.6,.85,a.or_pale,z=.4)
    a.tube(chemin('M26 34 C 12 52 12 84 28 102 C 42 118 62 121 76 117'),((0,.25),(.35,2.2),(.7,2.6),(1.,.5)),z=1.)
    a.tube(chemin('M20 56 C 8 80 20 104 42 112 C 58 118 74 116 86 110'),((0,.2),(.4,1.4),(.8,1.7),(1.,.3)),a.bronze,z=-.4)
    a.tube(chemin('M50 113 C 66 128 94 129 112 113 C 124 102 142 97 172 96.4'),((0,.3),(.3,2.1),(.65,1.7),(1.,.4)),z=1.)
    a.tube(chemin('M76 125 C 94 126 112 113 124 105 C 134 99 146 96.6 160 96.4'),((0,.2),(.45,1.2),(1.,.3)),a.or_pale,z=.2)
    # Liserés de la plaque.
    a.tube(chemin('M110 36 L 283 36 C 300 36 309 43 316 53 C 320 60 326 66 338 67 C 356 66 372 60 388 63 C 400 66 410 72 420 81'),
           ((0,1.),(.55,1.15),(.8,1.7),(.92,2.),(1.,.15)))
    a.tube(chemin('M112 96 L 356 96 C 374 95 384 88 391 80 C 398 73 408 74 420 81'),((0,1.),(.6,1.2),(.85,1.7),(1.,.15)))
    a.tube(chemin('M318 68 C 336 66 356 71 372 67 C 386 64 396 68 406 75'),((0,.3),(.5,1.1),(1.,.2)),a.bronze,z=-.5)
    a.tube(FENTE,.95,a.or_,z=.3,ferme=True)
    # Jade et gland de soie.
    a.anneau(56,122.5,2.6,.7)
    a.gemme(56,133,6.1)
    a.gemme(56,125.9,1.5,a.or_pale)
    a.pompon(56,139,39,12.5)


# ---------------------------------------------------------------- Annonce, étirable au centre
@planche('Avis',(582,24,372,58.125),(1024,160),
         fonds=(dict(contour=chemin('M655 54 C 664 42 676 38 690 38 L 846 38 C 860 38 872 42 881 54 C 872 66 860 70 846 70 L 690 70 C 676 70 664 66 655 54 Z'),laque='jade',alpha=.86),))
def avis(a):
    for f in (lambda p:p,lambda p:miroir(p,768)):
        a.tube(f(chemin('M768 38.2 L 690 38.2 C 674 38.2 664 43 655 53')),((0,.75),(.5,.85),(.8,1.4),(1.,1.)))
        a.tube(f(chemin('M768 69.8 L 690 69.8 C 672 69.8 660 62 648 55 C 636 47 616 46 588 57')),((0,.75),(.42,.95),(.72,2.3),(1.,.12)),z=.6)
        a.tube(f(chemin('M662 47 C 652 56 640 59 628 53 C 620 49 610 50 600 54')),((0,.2),(.45,1.5),(1.,.15)),a.bronze,z=-.2)
        a.tube(f(chemin('M640 50 C 632 58 622 60 611 57')),((0,.2),(.5,.9),(1.,.12)),a.or_pale,z=.4)


# ---------------------------------------------------------------- Oréa, or et maisons
VILLE='M996 26 C 1012 26 1022 34 1036 36 L 1316 36 C 1336 36 1346 44 1353 53 L 1366 57.5 L 1353 62 C 1346 71 1336 79 1316 79 L 1036 79 C 1020 80 1012 88 996 88 C 978 88 965 74 965 57 C 965 40 978 26 996 26 Z'

@planche('Ville',(950,0,427,133.4375),(1024,320),fonds=(dict(contour=chemin(VILLE),laque='nuit',alpha=.90),))
def ville(a):
    # Croissant de la rose des vents.
    a.tube(chemin('M981 20 C 962 30 954 52 960 70 C 966 88 984 96 1004 90'),((0,.2),(.35,2.3),(.75,2.),(1.,.3)),z=1.)
    a.tube(chemin('M975 28 C 958 44 960 72 976 84 C 990 94 1012 90 1030 80'),((0,.2),(.4,1.4),(.8,1.3),(1.,.3)),a.bronze,z=-.2)
    a.tube(chemin('M984 24 C 1002 20 1016 34 1036 36 L 1316 36 C 1336 36 1346 44 1353 53 C 1358 56 1366 57 1375 57.5'),
           ((0,.3),(.1,1.6),(.2,1.1),(.8,1.),(.92,1.7),(1.,.12)),z=.4)
    a.tube(chemin('M1310 36 C 1326 30 1342 34 1348 46 C 1351 52 1356 56 1366 57.5'),((0,.2),(.5,1.1),(1.,.2)),a.or_pale,z=-.2)
    a.tube(chemin('M994 88 C 1012 90 1022 80 1040 79 L 1316 79 C 1336 79 1346 71 1353 62 C 1358 58.6 1366 58 1375 57.5'),
           ((0,.4),(.1,1.6),(.22,1.1),(.8,1.),(.92,1.7),(1.,.12)),z=.4)
    a.tube(chemin('M1096 37 C 1110 40 1121 49 1122 58 C 1122 67 1116 75 1106 78'),((0,.25),(.5,.8),(1.,.25)),a.or_pale)
    a.tube(chemin('M1176 80 C 1206 80 1226 88 1246 101 C 1264 112 1284 117 1306 117'),((0,.2),(.45,1.8),(1.,.12)),z=-.2)
    a.tube(chemin('M1222 80 C 1226 92 1238 105 1256 112'),((0,.3),(.5,1.2),(1.,.15)),a.bronze,z=-.6)
    # Rose des vents.
    a.anneau(996,57.5,15.5,.75,a.or_pale)
    a.etoile(996,57.5,(12,)*8,4.6,a.bronze,z=-1.2,tourne=22.5)
    a.etoile(996,57.5,(47,12,23,12,45,12,23,12),4.9,z=.6)
    a.gemme(996,57.5,2.,a.or_pale,z=2.2)
    a.anneau(1327,83.5,2.3,.65)
    a.gemme(1327,92.5,4.3)
    a.pompon(1327,97,27,8.6)


# ---------------------------------------------------------------- Boussole de la mini-carte
@planche('Boussole',(1356.7,2.7,180,180),(512,512))
def boussole(a):
    x,y=1446.7,92.7
    a.anneau(x,y,72.,2.6)
    a.anneau(x,y,76.,1.,a.bronze,z=-.8)
    a.anneau(x,y,67.6,.85,a.or_pale,z=.3)
    for dx,dy,t in ((0,-72,0),(72,0,90),(0,72,180),(-72,0,270)):
        cx,cy=x+dx,y+dy
        a.surface(cercle(cx,cy,12.2,64),a.laque,z=2.2,epaisseur=1.,biseau=.3)
        a.anneau(cx,cy,12.2,1.35,z=3.)
        ux,uy=dx/72,dy/72
        for s in (1,-1):
            a.etoile(cx+ux*s*15.4,cy+uy*s*15.4,(8.,3.,3.,3.),2.2,z=3.,tourne=-t if s>0 else 180-t)


# ---------------------------------------------------------------- Techniques, centrées sur 0
@planche('Techniques',(-256,-52,512,128),(1024,256),
         fonds=(dict(contour=arrondi(-66,29.5,66,57.5,14),laque='jade',alpha=.88),
                dict(contour=chemin('M-215 -8 C -120 -34 -60 -30 0 -20 C 60 -30 120 -34 215 -8 C 214 6 205 17 190 18 L -190 18 C -205 17 -214 6 -215 -8 Z'),laque='voile',alpha=.42)),
         trous=(cercle(-164,-6,29.6),cercle(46,-6,29.6)),ombre=.7)
def techniques(a):
    for cx in (-164,46):
        a.anneau(cx,-6,31.6,2.1,z=1.4)
        a.anneau(cx,-6,29.4,.7,a.or_pale,z=2.)
        a.anneau(cx,-6,34.4,.8,a.bronze,z=.2)
    for f in (lambda p:p,lambda p:miroir(p,0)):
        a.tube(f(chemin('M-248 9 C -232 4 -224 4 -218 -3 C -218 10 -206 19 -186 21 C -150 24 -110 22 -76 15 C -50 9 -36 4 -20 6 C -10 7 -4 12 0 19')),
               ((0,.12),(.10,2.1),(.17,1.9),(.4,1.2),(.75,1.5),(.92,2.),(1.,.4)),z=.8)
        a.tube(f(chemin('M-218 -3 C -222 8 -214 16 -200 18')),((0,.15),(.5,1.3),(1.,.2)),a.bronze,z=.2)
        a.tube(f(chemin('M-154 42 C -146 26 -128 20 -110 26 C -92 32 -84 48 -66 55')),((0,.12),(.35,2.),(.7,1.2),(1.,.3)),z=.3)
        a.tube(f(chemin('M-134 27 C -112 20 -92 24 -70 17')),((0,.2),(.5,1.1),(1.,.2)),a.or_pale,z=1.6)
    a.tube(arrondi(-66,29.5,66,57.5,14),1.05,z=1.,ferme=True)
    a.losange(0,-7,7.4,11.5,a.or_,z=.6)
    a.anneau(0,-7,1.,.4,a.or_pale,z=2.6)


# ---------------------------------------------------------------- Contexte, étirable au centre
CONTEXTE='M1041 845 C 1054 830 1054 806 1066 786 C 1076 768 1092 756 1108 748 C 1108 724 1122 699 1144 699 C 1162 699 1172 709 1178 716 C 1188 713 1196 712.5 1208 712.5 L 1404 712.5 C 1440 712.5 1470 706 1496 698 C 1498 716 1506 730 1508 752 L 1508 806 C 1508 826 1492 839 1468 839.5 L 1130 837 C 1098 836 1066 836 1041 845 Z'

@planche('Contexte',(1031,680,492,184.5),(1024,384),
         fonds=(dict(contour=chemin(CONTEXTE),laque='nuit',alpha=.91,volutes=((1448,752,1.),)),
                dict(contour=cercle(1144,731.5,31),laque='jade',alpha=.95)))
def contexte(a):
    a.anneau(1144,731.5,32.6,2.,z=1.)
    a.anneau(1144,731.5,30.2,.65,a.or_pale,z=1.6)
    a.tube(chemin('M1039 813 C 1042 790 1056 768 1080 756 C 1098 747 1104 742 1112 728 C 1118 712 1130 700 1146 698 C 1162 697 1172 706 1182 716'),
           ((0,.12),(.3,2.5),(.6,2.2),(.85,1.5),(1.,.4)),z=.8)
    a.tube(chemin('M1056 795 C 1066 768 1092 752 1116 752 C 1138 752 1150 762 1164 773'),((0,.2),(.45,2.),(1.,.12)),z=1.4)
    a.tube(chemin('M1041 846 C 1056 830 1052 812 1062 792 C 1070 776 1084 766 1098 760'),((0,.12),(.35,1.8),(1.,.3)),a.bronze,z=.2)
    a.tube(chemin('M1041 846 C 1066 836 1098 836 1130 837 L 1468 839.5 C 1492 839 1508 826 1508 806 L 1508 756'),
           ((0,.12),(.1,1.8),(.25,1.05),(.8,1.05),(.9,1.6),(1.,.6)),z=.4)
    a.tube(chemin('M1176 726 C 1180 716 1194 712.5 1208 712.5 L 1404 712.5 C 1444 712.5 1478 706 1500 694 C 1506 691 1508 688 1508 686 C 1510 698 1500 704 1500 716 C 1501 728 1508 738 1508 756'),
           ((0,.4),(.08,1.5),(.2,1.),(.6,1.05),(.8,2.),(.86,1.2),(1.,.8)),z=.8)
    a.tube(chemin('M1408 712 C 1442 706 1470 696 1500 692'),((0,.2),(.6,1.6),(1.,.2)),a.bronze,z=-.2)
    a.tube(chemin('M1452 710 C 1474 712 1492 720 1500 734'),((0,.2),(.5,1.),(1.,.15)),a.or_pale,z=.6)
    a.anneau(1508,731,2.6,.7,z=2.)
    a.gemme(1508,741.5,6.5,z=2.)
    a.pompon(1508,748,43,13.,z=2.)


# ================================================================ Choix de la voie
AILE='M572 51 C 584 58 600 64 616 57 C 632 50 634 33 652 27 C 662 24 672 27 677 37 C 668 31 660 32 654 38 C 644 50 640 62 622 68 C 604 72 584 64 572 51 Z'

@planche('Titre',(498,2,540,168.75),(1024,320),
         fonds=(dict(contour=chemin('M600 26 C 660 -6 876 -6 936 26 C 980 60 980 116 930 142 C 870 160 666 160 606 142 C 556 116 556 60 600 26 Z'),laque='voile',alpha=.60,flou=20.),),ombre=.85,estompe=(4.,48.,34.))
def titre(a):
    a.lettres('AELYRA',POLICES/'Cinzel-SemiBold.ttf',768,97,58,a.or_titre,interlettre=1.06,z=1.,relief=.8,biseau=1.5)
    for f in (lambda p:p,lambda p:miroir(p,768)):
        # Hampe des deux A, prolongée en paraphe.
        a.tube(f(chemin('M668 92 C 660 101 648 108 632 107 C 618 106 606 101 599 97')),((0,.9),(.3,1.5),(.7,1.1),(1.,.12)),a.or_pale,z=.6)
        # Aile de nacre sertie.
        a.surface(f(chemin(AILE)),a.nacre,z=-.6,epaisseur=.8,biseau=.5)
        a.tube(f(chemin('M677 37 C 670 25 660 23 650 27 C 632 34 632 50 616 57 C 600 64 584 58 572 51')),((0,.15),(.25,1.7),(.6,1.6),(1.,.8)),z=.6)
        a.tube(f(chemin('M677 37 C 668 31 660 32 654 38 C 644 50 640 62 622 68 C 604 72 584 64 572 51')),((0,.15),(.3,1.2),(.7,1.5),(1.,.8)),z=.6)
        a.tube(f(chemin('M620 57 C 630 52 636 40 648 34')),((0,.2),(.5,.7),(1.,.2)),a.or_pale,z=.4)
        # Grande courbe portante.
        a.tube(f(chemin('M505 84 C 500 60 516 44 540 43 C 566 42 576 58 592 66 C 608 73 624 72 640 67')),((0,.12),(.25,1.9),(.6,2.8),(.85,1.6),(1.,.12)),z=1.2)
        a.tube(f(chemin('M511 74 C 510 58 524 50 542 50 C 560 50 572 64 590 71')),((0,.15),(.45,1.3),(1.,.2)),a.bronze,z=.3)
        a.tube(f(chemin('M566 48 C 574 48 578 42 573 38 C 569 36 565 39 567 42')),((0,.4),(.6,1.1),(1.,.7)),z=1.6)
        # Branches de la rose centrale.
        a.tube(f(chemin('M749 35 C 736 33 728 38 716 44 C 704 50 690 50 679 43')),((0,.7),(.3,1.3),(1.,.12)),z=.4)
        a.tube(f(chemin('M714 46 C 706 44 704 38 708 35')),((0,.2),(.6,.7),(1.,.25)),a.bronze)
        # Perles et glands de jade.
        a.anneau(*f([(572.3,69)])[0],2.8,.75,z=1.8)
        a.gemme(*f([(572.3,82)])[0],9.,z=1.)
        a.anneau(*f([(572.3,95)])[0],2.6,.7,z=1.8)
        a.pompon(*f([(572.3,98.5)])[0],52,15.5,a.soie_jade)
        # Filets du sous-titre.
        a.tube(f([(628,129),(668,129)]),((0,.12),(.7,.55),(1.,.7)),a.or_pale)
        a.losange(*f([(673,129)])[0],3.4,3.9,z=.4)
    a.anneau(768,35,18.,1.5)
    a.anneau(768,35,14.6,.6,a.or_pale)
    a.etoile(768,35,(17,)*8,6.,a.bronze,z=-.8,tourne=22.5)
    a.etoile(768,35,(31,9,28,9,31,9,28,9),6.2,z=.8)
    a.etoile(768,35,(9.,3.2)*4,3.4,a.jade,z=2.3,pente=30)
    a.gemme(768,35,2.1,a.jade,z=3.6)


CARTE='M112 -35 L 292 -35 C 316 -35 326 -26 336 -16 C 344 -7 352 -4 354 8 L 355 24 C 354 36 346 44 330 46 L 112 46 Z'
VAGUE='M242 48 C 266 48 290 47 304 37 C 316 28 322 14 342 11 C 353 9.5 360 17 360 26 C 360 33 357 37 353 39 C 354 31 350 25 342 26 C 330 27 326 40 312 46 C 294 53 264 52 242 48 Z'

def _carte(a,vif):
    clair=a.or_pale if vif else a.or_
    a.anneau(107.3,0,46.6,2.4,clair,z=1.)
    a.anneau(107.3,0,43.6,.8,a.or_pale,z=1.6)
    a.tube(cercle(107.3,0,50.6,120,-150,215),((0,.2),(.5,1.5),(1.,.2)),a.bronze if not vif else a.or_,z=.2)
    # Mandorle autour du portrait.
    a.tube(chemin('M107 -57 C 82 -56 62 -42 55 -18 C 52 -8 48 -4 42 -2'),((0,.2),(.4,1.5),(1.,.5)),clair,z=.6)
    a.tube(chemin('M107 57 C 82 56 62 42 55 18 C 52 8 48 2 42 -2'),((0,.2),(.4,1.5),(1.,.5)),clair,z=.6)
    a.tube(chemin('M107 -57 C 124 -56 140 -47 149 -35'),((0,.2),(.5,1.2),(1.,.7)),clair,z=.6)
    a.tube(chemin('M107 57 C 124 57 138 53 148 46'),((0,.2),(.5,1.2),(1.,.7)),clair,z=.6)
    a.etoile(107.3,53.5,(5,3,7,3),2.4,a.or_pale,z=1.6)
    a.etoile(107.3,-53.5,(7,3,5,3),2.4,a.or_pale,z=1.6)
    # Rose des vents.
    a.anneau(47.7,-1.5,12.,1.1,clair,z=1.)
    a.etoile(47.7,-1.5,(10,)*8,4.,a.bronze if not vif else a.or_,z=.2,tourne=22.5)
    a.etoile(47.7,-1.5,(38,8,18,8,38,8,30,8),4.6,z=2.)
    a.etoile(47.7,-1.5,(5.6,2.2)*4,2.4,a.jade,z=3.,pente=30)
    # Liserés de la plaque.
    a.tube(chemin('M146 -35 L 292 -35 C 316 -35 326 -26 336 -16 C 344 -7 352 -4 354 8'),((0,.8),(.6,1.05),(.85,1.4),(1.,.3)),clair,z=.4)
    a.tube(chemin('M318 -26 C 332 -22 336 -8 350 -2'),((0,.2),(.5,.8),(1.,.2)),a.bronze if not vif else a.or_)
    a.tube(chemin('M124 46 L 226 46 C 246 46 258 50 280 50'),((0,.8),(.5,1.),(1.,.2)),clair,z=.4)
    # Crête de vague sertie.
    a.surface(chemin(VAGUE),a.nacre,z=.2,epaisseur=.8,biseau=.5)
    a.tube(chemin('M242 48 C 266 48 290 47 304 37 C 316 28 322 14 342 11 C 353 9.5 360 17 360 26 C 360 33 357 37 353 39'),((0,.12),(.4,1.1),(.75,1.7),(1.,.2)),clair,z=1.4)
    a.tube(chemin('M242 48 C 264 52 294 53 312 46 C 326 40 330 27 342 26 C 350 25 354 31 353 39'),((0,.12),(.5,1.),(.85,1.2),(1.,.2)),clair,z=1.4)
    a.tube(chemin('M276 48 C 298 47 310 38 320 27 C 328 18 336 16 346 18'),((0,.12),(.5,.8),(1.,.15)),a.or_pale,z=1.1)

@planche('Carte',(4,-68.625,366,137.25),(1024,384),
         fonds=(dict(contour=chemin(CARTE),laque='nuit',alpha=.90),dict(contour=cercle(107.3,0,46.5),laque='nuit',alpha=.95)),
         trous=(cercle(107.3,0,43.4),))
def carte(a):_carte(a,False)

@planche('CarteChoisie',(4,-68.625,366,137.25),(1024,384),
         fonds=(dict(contour=chemin(CARTE),laque='verte',alpha=.93),dict(contour=cercle(107.3,0,46.5),laque='verte',alpha=.95)),
         trous=(cercle(107.3,0,43.4),),
         lueurs=((9.,.55,(255,190,92)),(3.6,.80,(255,222,150))),estompe=(12.,14.,10.))
def carte_choisie(a):_carte(a,True)


PANNEAU='M1110 291 C 1124 282 1122 266 1130 246 C 1142 218 1168 194 1210 190 C 1250 186 1290 186 1330 192 C 1360 196 1380 190 1400 182 C 1424 173 1452 176 1467 158 C 1474 150 1478 142 1482 136 C 1485 180 1488 250 1496 312 C 1506 378 1518 420 1510 480 C 1500 540 1488 588 1440 632 C 1452 620 1452 612 1442 608 C 1430 604 1412 618 1396 625 C 1366 636 1340 654 1306 656 C 1270 658 1252 634 1222 624 C 1190 612 1158 618 1130 590 C 1118 580 1112 572 1108 566 C 1120 556 1124 540 1130 510 C 1140 460 1146 420 1144 372 C 1142 334 1132 312 1112 292 Z'
NACRE='M1306 183 C 1346 176 1380 152 1404 141 C 1428 130 1450 125 1467 125 C 1470 146 1462 160 1444 168 C 1426 176 1408 176 1384 184 C 1360 192 1334 193 1306 183 Z'

@planche('Panneau',(1098,100,426,568),(768,1024),
         fonds=(dict(contour=chemin(PANNEAU),laque='nuit',alpha=.93,rade=True),),ombre=.75)
def panneau(a):
    a.tube(chemin('M1110 291 C 1124 282 1122 266 1130 246 C 1142 218 1168 194 1210 190 C 1250 186 1290 186 1330 192 C 1360 196 1380 190 1400 182 C 1424 173 1452 176 1467 158 C 1476 146 1474 132 1482 122 C 1490 113 1506 113 1513 124 C 1516 130 1512 136 1508 134'),
           ((0,.15),(.06,2.),(.2,1.1),(.55,1.2),(.8,2.4),(.92,3.),(1.,.4)),z=1.)
    a.tube(chemin('M1290 188 C 1340 178 1376 152 1404 140 C 1430 129 1452 126 1470 123 C 1484 120 1500 116 1513 124'),((0,.15),(.45,1.6),(.8,2.6),(1.,.5)),z=1.4)
    a.tube(chemin('M1330 190 C 1352 182 1362 168 1384 158 C 1402 150 1420 146 1440 138'),((0,.2),(.5,1.1),(1.,.2)),a.or_pale,z=.6)
    a.surface(chemin(NACRE),a.nacre,z=-.4,epaisseur=.8,biseau=.5)
    a.tube(chemin('M1470 128 C 1484 140 1484 160 1486 186 C 1489 232 1490 270 1496 312 C 1506 378 1518 420 1510 480 C 1500 540 1488 588 1440 632'),
           ((0,1.),(.12,2.2),(.35,1.1),(.8,1.2),(.93,2.1),(1.,.12)),z=.6)
    a.tube(chemin('M1438 636 C 1452 622 1452 612 1442 608 C 1430 604 1412 618 1396 625 C 1366 636 1340 654 1306 656 C 1270 658 1252 634 1222 624 C 1190 612 1158 618 1130 590 C 1118 580 1110 574 1105 564'),
           ((0,.2),(.08,1.7),(.2,1.9),(.45,1.3),(.8,1.4),(.93,2.1),(1.,.15)),z=1.)
    a.tube(chemin('M1105 566 C 1120 556 1124 540 1130 510 C 1140 460 1146 420 1144 372 C 1142 334 1132 312 1110 291'),((0,.15),(.08,2.),(.25,1.1),(.8,1.1),(.94,2.1),(1.,.15)),z=.8)
    a.tube(chemin('M1118 290 C 1130 304 1140 322 1146 344'),((0,.2),(.4,1.2),(1.,.15)),a.bronze,z=-.2)
    a.tube(chemin('M1116 566 C 1126 578 1140 590 1158 600'),((0,.2),(.4,1.2),(1.,.15)),a.bronze,z=-.2)
    # Vagues de nacre et de jade au pied du panneau.
    a.surface(chemin('M1172 607 C 1198 606 1208 590 1232 587 C 1254 584 1274 594 1276 610 C 1264 602 1250 604 1248 616 C 1246 630 1262 638 1282 638 C 1256 648 1224 636 1206 624 C 1194 616 1184 612 1172 607 Z'),a.nacre,z=.2,epaisseur=.7,biseau=.5)
    a.surface(chemin('M1246 620 C 1262 612 1284 612 1300 618 C 1314 624 1318 632 1312 642 C 1306 634 1296 632 1290 640 C 1286 648 1300 652 1316 648 C 1300 658 1270 654 1246 638 Z'),a.eau,z=.6,epaisseur=.7,biseau=.5)
    a.tube(chemin('M1160 604 C 1196 606 1208 590 1232 587 C 1254 584 1274 594 1276 610'),((0,.12),(.6,1.4),(1.,.2)),z=1.5)
    a.tube(chemin('M1276 610 C 1264 602 1250 604 1248 616 C 1246 630 1262 638 1282 638'),((0,.2),(.5,1.),(1.,.2)),a.or_pale,z=1.5)
    a.tube(chemin('M1248 622 C 1264 612 1284 612 1300 618 C 1314 624 1318 632 1312 642'),((0,.12),(.6,1.2),(1.,.2)),z=1.7)
    a.tube(chemin('M1312 642 C 1306 634 1296 632 1290 640 C 1286 648 1300 652 1322 646 C 1350 636 1366 626 1392 624'),((0,.2),(.3,.9),(1.,.12)),a.or_pale,z=1.7)
    # Nœud, jade et gland.
    a.tube([(1480,134),(1480,186)],.8,a.bronze,z=1.)
    a.gemme(1480,190,7.2,a.jade,z=1.,etire=.8)
    for d in ('M1480 226 C 1468 210 1462 218 1468 224 C 1472 228 1476 228 1480 226','M1480 226 C 1492 210 1498 218 1492 224 C 1488 228 1484 228 1480 226',
              'M1480 226 C 1462 226 1454 234 1462 240 C 1470 244 1478 236 1480 226','M1480 226 C 1498 226 1506 234 1498 240 C 1490 244 1482 236 1480 226',
              'M1480 226 C 1470 238 1472 248 1480 250 C 1488 248 1490 238 1480 226','M1480 226 C 1472 214 1472 206 1480 203 C 1488 206 1488 214 1480 226'):
        a.tube(chemin(d),((0,1.5),(.5,1.7),(1.,1.5)),z=1.6)
    a.gemme(1480,226,3.6,a.or_pale,z=3.)
    a.gemme(1480,256,4.6,a.jade,z=1.6)
    a.pompon(1480,261,65,17,a.soie_jade,z=1.6)


BOUTON='M606 733 C 640 728 700 727 768 727 C 836 727 896 728 930 733 C 960 738 978 752 980 770 C 978 790 960 802 930 806 C 896 808 640 808 606 806 C 576 802 558 790 556 770 C 558 752 576 738 606 733 Z'

@planche('Bouton',(538,688,460,129.375),(1024,288),
         fonds=(dict(contour=chemin(BOUTON),laque='doree',alpha=1.),),ombre=.8)
def bouton(a):
    a.tube(chemin(BOUTON),2.5,z=1.,ferme=True)
    a.tube(arrondi(598,738.5,938,797,24),.8,a.bronze,z=.2,ferme=True)
    for f in (lambda p:p,lambda p:miroir(p,768)):
        a.tube(f(chemin('M543 779 C 552 774 562 780 568 790 C 576 802 590 808 610 809 L 700 809')),((0,.12),(.2,2.3),(.5,2.),(1.,.4)),z=1.6)
        a.tube(f(chemin('M543 779 C 556 782 560 772 566 760 C 574 744 590 734 612 731')),((0,.12),(.45,2.6),(1.,.4)),z=1.8)
        a.tube(f(chemin('M566 788 C 572 770 588 758 604 764 C 614 769 612 780 602 779 C 596 778 596 771 601 770')),((0,.3),(.45,2.),(.8,1.4),(1.,.7)),z=2.4)
        a.surface(f(chemin('M596 789 C 598 781 608 781 616 787 C 626 794 640 800 664 802 C 640 806 606 806 596 789 Z')),a.jade,z=1.2,epaisseur=1.4,biseau=.9)
        a.tube(f(chemin('M596 789 C 598 781 608 781 616 787 C 626 794 640 800 672 802')),((0,.8),(.4,1.4),(1.,.12)),z=2.2)
        a.tube(f(chemin('M690 728 C 716 727 726 712 744 708')),((0,.15),(.6,1.9),(1.,1.)),z=1.4)
        a.tube(f(chemin('M708 728 C 726 727 734 720 746 718')),((0,.15),(.6,1.2),(1.,.7)),a.bronze,z=1.)
    a.surface(cercle(768,720.5,22.5,90),a.bronze,z=1.6,epaisseur=1.6,biseau=.5)
    a.anneau(768,720.5,22.8,2.3,z=2.8)
    a.anneau(768,720.5,18.8,.7,a.or_pale,z=3.)
    a.etoile(768,720.5,(17,)*8,6.4,a.bronze,z=2.6,tourne=22.5)
    a.etoile(768,720.5,(29,9,22,9,29,9,22,9),6.4,z=3.6)
    a.gemme(768,720.5,2.2,a.or_pale,z=5.4)


# ================================================================ Petites pièces communes
@planche('Touche',(0,0,32,32),(128,128),fonds=(dict(contour=arrondi(2.4,2.4,29.6,29.6,6.2),laque='encre',alpha=.96),),ombre=.5)
def touche(a):
    a.tube(arrondi(2.4,2.4,29.6,29.6,6.2),1.05,z=.4,ferme=True)
    a.tube(arrondi(5.,5.,27.,27.,4.2),.32,a.bronze,ferme=True)


@planche('Filet',(-176,-5.5,352,11),(1024,32),ombre=.35)
def filet(a):
    for s in (1,-1):a.tube([(s*7,0),(s*80,0),(s*172,0)],((0,.62),(.4,.5),(1.,.08)),a.or_pale,pas=4)
    a.losange(0,0,5.,5.,z=.5)
    a.anneau(0,0,1.3,.35,a.bronze,z=1.6)


@planche('Pointe',(0,-7,56,14),(256,64),ombre=.35)
def pointe(a):
    a.tube([(1,0),(24,0),(42,0)],((0,.08),(.8,.6),(1.,.7)),a.or_pale)
    a.losange(47,0,6.2,6.2,z=.4)
    a.anneau(47,0,2.,.55,a.bronze,z=1.4)


@planche('CadreTechnique',(0,0,76,76),(256,256),trous=(arrondi(6.5,6.5,69.5,69.5,10),),
         fonds=(dict(contour=arrondi(3.5,3.5,72.5,72.5,12),laque='encre',alpha=.96),),ombre=.6)
def cadre_technique(a):
    a.tube(arrondi(4.5,4.5,71.5,71.5,11),2.,z=.6,ferme=True)
    a.tube(arrondi(7.8,7.8,68.2,68.2,9),.6,a.or_pale,z=1.,ferme=True)
    for x,y,r in ((7.5,7.5,0),(68.5,7.5,90),(68.5,68.5,180),(7.5,68.5,270)):
        a.anneau(x,y,4.4,1.2,z=1.6)
        a.gemme(x,y,2.1,a.or_pale,z=1.6)


@planche('Cadre',(0,0,128,128),(256,256),fonds=(dict(contour=arrondi(5,5,123,123,13),laque='nuit',alpha=.90),),ombre=.6)
def cadre(a):
    a.tube(arrondi(5,5,123,123,13),1.15,z=.4,ferme=True)
    a.tube(arrondi(9.5,9.5,118.5,118.5,9.5),.38,a.bronze,ferme=True)
    for sx,sy in ((1,1),(-1,1),(1,-1),(-1,-1)):
        f=lambda p:[(x if sx>0 else 128-x,y if sy>0 else 128-y) for x,y in p]
        a.tube(f(chemin('M4 38 C 1 24 3 8 18 4 C 26 2 34 3 40 5')),((0,.12),(.45,2.),(1.,.12)),z=1.)
        a.tube(f(chemin('M8 30 C 8 20 14 12 22 12 C 28 12 29 19 24 19.5 C 21 19.5 20.6 16.6 22.6 16')),((0,.15),(.6,1.1),(1.,.5)),a.or_pale,z=1.2)


# ================================================================ Icônes d'or (cadre de 40 points)
def _icone(nom):return planche('ICO_'+nom,(0,0,40,40),(128,128),ombre=.55)

@_icone('Pieces')
def ico_pieces(a):
    for x,y in ((21.5,31.5),(18.5,27.4),(20.8,23.2),(18.2,19.),(20.,14.4)):
        a.surface([(x+11.5*c,y+5.2*s) for c,s in ((cos(t/20*3.14159),sin(t/20*3.14159)) for t in range(41))],a.or_plein,z=(32-y)*.35,epaisseur=2.4,biseau=.8)
    a.tube([(20+8.*cos(t/20*3.14159),14.2+3.4*sin(t/20*3.14159)) for t in range(41)],.5,a.or_pale,z=8.6,ferme=True)
    a.losange(20,14.2,3.2,1.9,z=8.4)

@_icone('Maison')
def ico_maison(a):
    a.tube(chemin('M4 18 C 11 15 16 10 20 5 C 24 10 29 15 36 18'),((0,.5),(.5,1.9),(1.,.5)),z=1.)
    a.tube(chemin('M8 20.5 C 13 18 17 14 20 10.6 C 23 14 27 18 32 20.5'),((0,.4),(.5,1.),(1.,.4)),a.or_pale,z=.6)
    for x in (9.5,30.5):a.tube([(x,20),(x,35)],1.35,z=.4)
    a.tube([(6.5,35),(33.5,35)],1.35,z=.6)
    a.tube([(9.5,25),(30.5,25)],.8,z=.2)
    a.tube(chemin('M15.5 35 L 15.5 30 C 15.5 26.6 24.5 26.6 24.5 30 L 24.5 35'),1.05,z=.5)

@_icone('Enclume')
def ico_enclume(a):
    a.surface(chemin('M3 19.5 C 8 19.5 11 20.5 13 23 L 13 17 L 34 17 C 35.5 17 36.5 18 36.5 19.5 C 33 20.5 29.5 21.5 27 25 C 25.6 27 25.8 29.4 28.5 31.5 L 30.5 33 L 30.5 36 L 11 36 L 11 33 L 13.4 31.5 C 16 29.4 16.2 27.4 15 25.5 C 11 25.5 6 23.5 3 19.5 Z'),a.or_plein,z=.3,epaisseur=2.2,biseau=1.1)
    a.surface(chemin('M20 2 L 22 5 L 21.4 12.6 L 18.6 12.6 L 18 5 Z'),a.or_pale,z=.8,epaisseur=.8,biseau=.6)
    a.tube([(16,12.9),(24,12.9)],.85,z=1.4)
    a.tube([(20,13),(20,16)],.8,z=1.)

@_icone('Coffre')
def ico_coffre(a):
    a.surface(chemin('M5 18 C 5 10 9 7 14 7 L 26 7 C 31 7 35 10 35 18 Z'),a.or_plein,z=.3,epaisseur=1.8,biseau=1.)
    a.surface(chemin('M5 20.5 L 35 20.5 L 35 34 L 5 34 Z'),a.or_plein,z=.3,epaisseur=1.8,biseau=1.)
    for x in (11,29):a.tube([(x,7.5),(x,33.5)],1.,a.or_pale,z=2.)
    a.surface(cercle(20,20.5,4.2,40),a.or_pale,z=2.,epaisseur=1.2,biseau=.6)
    a.tube([(20,20),(20,22.6)],.75,a.laque,z=4.)

@_icone('Parole')
def ico_parole(a):
    a.tube(chemin('M20 6 C 30 6 36 11 36 18 C 36 25 30 30 20 30 C 18 30 16.4 29.9 14.8 29.5 C 12 32.6 8.6 34.4 5.4 34.6 C 7.6 32.4 8.4 29.6 8 26.6 C 5.4 24.4 4 21.4 4 18 C 4 11 10 6 20 6 Z'),1.35,z=.5,ferme=True)
    for x in (12.6,20,27.4):a.gemme(x,18,1.9,a.or_pale,z=.8)

@_icone('Loupe')
def ico_loupe(a):
    a.anneau(16.5,16.5,10.6,1.6,z=.6)
    a.anneau(16.5,16.5,7.8,.45,a.or_pale,z=.8)
    a.tube([(24.4,24.4),(35.4,35.4)],((0,1.2),(.25,2.3),(.9,2.1),(1.,1.2)),z=.6)
    a.etoile(16.5,16.5,(6.,2.,4.4,2.,6.,2.,4.4,2.),1.6,z=.6)

@_icone('Blason')
def ico_blason(a):
    a.tube(chemin('M20 4 C 25 7 30 8 34.5 8 C 35.5 20 31.5 30 20 36.5 C 8.5 30 4.5 20 5.5 8 C 10 8 15 7 20 4 Z'),1.5,z=.5,ferme=True)
    a.etoile(20,19,(10.5,3.4,8.,3.4,10.5,3.4,8.,3.4),2.7,z=.5)

@_icone('Rose')
def ico_rose(a):
    a.anneau(20,20,12.4,1.1,z=.4)
    a.etoile(20,20,(11.4,)*8,3.9,a.bronze,z=.1,tourne=22.5)
    a.etoile(20,20,(18.5,5.6,15,5.6,18.5,5.6,15,5.6),4.,z=.9)

@_icone('Sac')
def ico_sac(a):
    a.surface(chemin('M14 13 C 7 18 4 24 5 30 C 6 35 11 36.4 20 36.4 C 29 36.4 34 35 35 30 C 36 24 33 18 26 13 Z'),a.or_plein,z=.2,epaisseur=2.,biseau=1.3)
    a.surface(chemin('M13 5 C 16 7.4 18 5 20 5 C 22 5 24 7.4 27 5 C 27 8 26 10 25 11 L 15 11 C 14 10 13 8 13 5 Z'),a.or_plein,z=.2,epaisseur=1.4,biseau=.8)
    a.tube([(13.4,12.2),(26.6,12.2)],1.25,a.or_pale,z=1.6)
    a.losange(20,25,5.2,6.2,z=3.)

@_icone('Butin')
def ico_butin(a):
    for d in ('M20 4 L 29 14 L 20 14 Z','M20 4 L 11 14 L 20 14 Z','M11 14 L 20 14 L 20 36 Z','M29 14 L 20 14 L 20 36 Z','M11 14 L 6 17 L 20 36 Z','M29 14 L 34 17 L 20 36 Z'):
        a.surface(chemin(d),a.jade if d[1:3]=='20' else a.or_pale,z=.3,epaisseur=1.4,biseau=.7)
    a.tube(chemin('M20 4 L 29 14 L 34 17 L 20 36 L 6 17 L 11 14 Z'),.75,z=1.4,ferme=True)

@_icone('Foyer')
def ico_foyer(a):
    a.tube(chemin('M20 36 C 10 36 7 28 10 22 C 12 18 15 17 15 12 C 18 13 19 16 19 18 C 22 15 22 9 19 4 C 27 8 33 18 31 27 C 30 33 26 36 20 36 Z'),1.35,z=.5,ferme=True)
    a.surface(chemin('M20 33.5 C 15.5 33.5 14 29.5 16 26 C 17.4 23.6 19.6 22.6 20 19 C 24 22 26 26 25 29.6 C 24.3 32.2 22.6 33.5 20 33.5 Z'),a.or_pale,z=.4,epaisseur=1.,biseau=.7)


@planche('EmblemeVoie',(-34,-34,68,68),(256,256),ombre=.5)
def embleme(a):
    a.anneau(0,0,22.5,1.9,z=.4)
    a.anneau(0,0,18.8,.6,a.or_pale,z=.8)
    for t in (90,270):
        a.etoile(0,0,(31,3,3,3),2.6,z=.2,tourne=t)
    a.etoile(0,0,(33,4,4,4,33,4,4,4),4.6,z=1.2)
    for s in (1,-1):
        a.surface([(s*x,y) for x,y in chemin('M4 -7 L 10 -13 C 14 -9 16 -4 16 1 L 10 6 C 11 0 9 -4 4 -7 Z')],a.or_pale,z=.8,epaisseur=1.,biseau=.7)
