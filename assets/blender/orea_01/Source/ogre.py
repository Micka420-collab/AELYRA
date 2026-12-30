"""Oréa • Brisequille, ancien sondeur des profondeurs.

Exécuter dans Blender en arrière-plan avec --python-exit-code 1 --python Source/ogre.py.
La peau et la tenue sont modelées en mètres. L'ancre est une pièce d'armurerie
indépendante avant son accrochage à la main droite sur le squelette du jeu.
"""
from pathlib import Path
import ast


def partie_fonctions(nom, arret):
    chemin = Path(__file__).with_name(nom+'.py')
    source = chemin.read_text(encoding='utf-8-sig')
    arbre = ast.parse(source)
    fin = next(i for i, ligne in enumerate(arbre.body) if
               isinstance(ligne, ast.FunctionDef) and ligne.name == arret)
    arbre.body = arbre.body[:fin+1]
    exec(compile(arbre, str(chemin), 'exec'), globals())


partie_fonctions('atelier2','include')
include('utils')
include('forge_export')
partie_fonctions('reliques','bezel')
partie_fonctions('liaison','retarget')


def rivet(m, x, y, z, r=.007, k='gold'):
    m.egg((x,y,z),(r,.79*r,r),k,6,3)


def lunette(m, x, y, z, r, face='teal', grille=False):
    """Anneau de métal boulonné, verre en retrait et joint d'étanchéité."""
    m.beam((x,y-r*.34,z),(x,y,z),r*1.03,'brass',n=20,sm=True)
    m.egg((x,y,z),(r*.85,r*.26,r*.85),face,20,7)
    circ(m,x,y+.095*r,z,.96*r,.96*r,.13*r,'gold',22)
    circ(m,x,y+.113*r,z,.764*r,.764*r,.056*r,'iron',20)
    for a in angles(10):
        rivet(m,x+.95*r*cos(a),y+.206*r,z+.95*r*sin(a),.081*r,'iron')
    if grille:
        for i in [-1,0,1]:
            q=.39*i
            h=sqrt(.75**2-q*q)
            m.beam((x+q*r,y+.26*r,z-h*r),(x+q*r,y+.26*r,z+h*r),.045*r,'brass',n=7)
        m.beam((x-.73*r,y+.29*r,z),(x+.73*r,y+.29*r,z),.053*r,'gold',n=7)
    else:
        for i in range(-4,5):
            a=.46*i
            m.beam((x+.4*r*sin(a),y+.25*r,z+.4*r*cos(a)),
                   (x+.63*r*sin(a),y+.23*r,z+.63*r*cos(a)),r*.034,'iron',n=4)
        m.beam((x+.14*r,y+.29*r,z-.11*r),(x-.47*r,y+.29*r,z+.34*r),r*.053,'leather',n=5)
        rivet(m,x,y+.31*r,z,r*.114,'gold')


def figure(m):
    m.bone('Tete','Torse',(0,.009,1.484))
    # Les joues convergent vers un large menton recourbé comme une étrave.
    sections=[(1.472,.121,.046,.054),(1.485,.114,.095,.086),
              (1.51,.092,.127,.121),(1.54,.085,.145,.143),
              (1.559,.076,.154,.147),(1.595,.056,.166,.155),
              (1.63,.042,.171,.156),(1.651,.034,.165,.152),
              (1.683,.026,.153,.143),(1.705,.008,.156,.152),
              (1.736,-.009,.143,.15),(1.762,-.024,.12,.134),
              (1.788,-.043,.08,.096),(1.796,-.05,.03,.046)]
    m.shape([(0,y,z,w,d) for z,y,w,d in sections],'sea',32)
    m.egg((0,.17,1.525),(.127,.081,.064),'sage',24,10)
    m.egg((0,.16,1.595),(.109,.067,.041),'sage',22,9)
    m.shape([(0,y,z,w,d) for y,z,w,d in [
        (.205,1.598,.028,.025),(.222,1.611,.051,.035),
        (.217,1.63,.044,.036),(.202,1.661,.024,.021),
        (.181,1.698,.018,.021)]],'sea',18)
    # Ligne sinueuse de la mâchoire, défenses cassées et petits crocs.
    for s in (-1,1):
        m.egg((.041*s,.225,1.612),(.031,.024,.018),'sea',14,6)
        m.egg((.041*s,.247,1.613),(.014,.005,.006),'ink',12,5)
        silk(m,[(0,.239,1.565),(.038*s,.236,1.563),(.079*s,.22,1.571),
                (.116*s,.194,1.577),(.135*s,.15,1.594)],[.006,.008,.009,.006,.001],'ink')
        silk(m,[(0,.245,1.556),(.053*s,.238,1.554),(.11*s,.199,1.568),
                (.13*s,.163,1.573)],[.008,.01,.008,.0015],'sea')
        for i in range(3):
            m.beam((s*(.014+.021*i),.241-.004*i,1.559),
                   (s*(.018+.021*i),.24-.004*i,1.575+.003*i),
                   .008,'ivory',.001,8,True)
        h=.112 if s<0 else .089
        silk(m,[(s*.073,.215,1.518),(s*.089,.239,1.539),
                (s*.109,.241,1.57),(s*.118,.233,1.598),
                (s*.121,.21,1.539+h)],
             [.025,.024,.017,.011,.0007 if s<0 else .006],'ivory',5,12)
        m.beam((s*.083,.232,1.532),(s*.09,.24,1.542),.025,'brass',.024,14)
        # Orbites saillantes, nictitante et arcades à petites cornes.
        m.egg((s*.106,.121,1.622),(.068,.063,.042),'sage',19,8)
        m.egg((s*.079,.174,1.662),(.043,.024,.028),'ink',17,8)
        m.egg((s*.076,.188,1.661),(.031,.016,.018),'gold',17,8)
        m.egg((s*.067,.201,1.661),(.014,.009,.014),'ember',14,6)
        m.egg((s*.065,.209,1.661),(.004,.003,.012),'ink',10,5)
        rivet(m,s*.069,.212,1.666,.003,'ivory')
        silk(m,[(s*.022,.192,1.658),(s*.063,.191,1.684),(s*.113,.167,1.699),
                (s*.157,.087,1.709),(s*.168,.022,1.701)],
             [.017,.025,.023,.014,.001],'sea',5,10)
        silk(m,[(s*.044,.189,1.654),(s*.078,.19,1.64),(s*.109,.166,1.648),
                (s*.149,.122,1.662)],[.002,.007,.006,.001],'sea')
        for j in range(4):
            q=j*.009
            silk(m,[(s*(.107+q),.132-q,1.62-j*.006),(s*(.152+q*.5),.09-q,1.639-j*.008),
                    (s*.17,.027-q,1.646-j*.012)],[.002,.006,.002],'sea',3,6)
        # Membrane d'ouïe nervurée dont la dernière pointe manque d'un côté.
        src=(s*.14,.028,1.631)
        rayons=[(s*(.216+.022*sin(i*.88)),-.085-.045*sin(i*.64),
                 1.775-i*.048-(.021 if i==0 and s>0 else 0))for i in range(6)]
        for i,p in enumerate(rayons):
            mid=Vector(src).lerp(Vector(p),.53)+Vector((.03*s,.006,.01))
            silk(m,[src,mid,p],[.018,.012,.001],'sage',4,7)
            if i:
                a=Vector(rayons[i-1])
                b=Vector(p)
                v=(a+b)*.375+Vector(src)*.25
                mask=[src,a,v,b]
                m.loft([mask,[Vector(t)+Vector((s*.007,.006,0)) for t in mask]],'teal',True)
        for i in range(7):
            a=.4+i*.305
            rivet(m,s*(.129+.03*sin(a)),.141-i*.012,1.704+.02*cos(a),.004+.002*sin(i),'sage')
    # Couronne dorsale de poisson de roche.
    for i in range(6):
        x=(i-2.5)*.043
        a=abs(x)*.68
        silk(m,[(x,.121-a,1.694),(x,.055,1.767-a*.55),
                (x,-.078,1.863-a),(x,-.167,1.82-a)],
             [.009,.025,.015,.001],'teal' if i in (2,3) else 'sage',4,8)
    circ(m,-.184,.015,1.562,.018,.032,.005,'gold',18)
    m.gem((-.184,.014,1.516),(.012,.009,.022),'ivory')
    for s in (-1,1):
        silk(m,[(s*.013,.195,1.505),(s*.024,.211,1.476),(s*.041,.218,1.436),
                (s*.058,.21,1.422)],[.01,.012,.007,.001],'sea',5,7)


def scaphandre(m):
    m.bone('Torse','Pelvis',(0,0,.969))
    m.shape([(0,y,z,w,d)for z,y,w,d in [
        (.907,0,.208,.165),(.98,.01,.23,.186),(1.059,.028,.265,.203),
        (1.118,.023,.273,.211),(1.212,-.002,.29,.211),
        (1.311,-.012,.302,.187),(1.387,-.014,.263,.178),
        (1.432,-.008,.193,.153),(1.517,.009,.137,.129)]],'leather',28)
    m.beam((0,-.015,1.396),(0,.037,1.586),.153,'sea',.138,18,True)
    # Corselet articulé. La jauge de profondeur est hors d'axe.
    for i in range(4):
        z=1.006+i*.073
        y=.018-.004*i
        w=.247+.021*i
        d=.203+.021*sin(.9*i)
        m.shape([(0,y,z,w,d),(0,y,z+.016,w+.008,d+.011),
                 (0,y,z+.078,w+.012,d+.009),(0,y,z+.087,w+.009,d+.004)],
                'iron' if i<2 else 'brass',24)
        m.shape([(0,y,z,w+.004,d+.005),(0,y,z+.01,w+.01,d+.013)],'copper',24)
        for s in (-1,1):
            for j in range(4):
                t=.55+.19*j
                rivet(m,s*(w+.006)*sin(t),y+(d+.009)*cos(t),z+.025,.007,'gold')
    for w,d,z,h,k in [(.328,.232,1.287,.048,'iron'),(.322,.232,1.326,.056,'copper'),
                      (.301,.219,1.38,.017,'gold'),(.269,.197,1.396,.042,'brass'),
                      (.275,.202,1.437,.017,'gold')]:
        m.shape([(0,-.009,z,w,d),(0,-.009,z+h,w-.012,d-.003)],k,32)
    for a in angles(18):
        x=.261*cos(a)
        y=.193*sin(a)-.009
        m.beam((x,y,1.444),(x,y,1.461),.012,'iron',n=6)
    lunette(m,-.04,.253,1.231,.099,'ivory')
    for s in (-1,1):
        silk(m,[(s*.203,.089,1.398),(s*.171,.183,1.324),(s*.153,.222,1.177),
                (s*.17,.201,1.079),(s*.186,.11,.953)],
             [.025,.022,.021,.022,.024],'leather',3,9)
        for i in range(6):
            rivet(m,s*(.154+.011*cos(i*.93)),.223+.018*sin(.65*i),1.298-i*.042,.006,'brass')
        # Deux réservoirs reliés à des tuyaux annelés.
        x=.12*s
        y=-.229
        m.shape([(x,y,z,r,r)for z,r in [(.978,.036),(.994,.078),(1.04,.091),
                 (1.445,.091),(1.493,.071),(1.521,.033),(1.566,.03)]],'copper',18)
        for z,r,h in [(1.025,.092,.03),(1.154,.095,.042),(1.342,.095,.042),(1.444,.092,.023),(1.543,.04,.021)]:
            cyl(m,z,h,r,'iron',x,y)
        pts=list(map(Vector,[(x,y,1.55),(.198*s,-.233,1.61),(.267*s,-.139,1.575),
                               (.281*s,.044,1.495),(.255*s,.148,1.377)]))
        silk(m,pts,.031,'iron',6,10)
        for j in range(18):
            q=j/18.
            m.beam(curve(pts,q),curve(pts,q+.026),.033,'brass',n=9)
    m.box((0,-.233,1.251),(.327,.111,.168),'leather')
    for z in [1.143,1.348]:
        m.box((0,-.312,z),(.39,.038,.045),'brass')
    circ(m,0,-.345,1.244,.086,.086,.012,'copper',24)
    for a in angles(5):
        m.beam((0,-.345,1.244),(.08*cos(a),-.345,1.244+.08*sin(a)),.008,'brass',n=6)
    m.beam((0,-.293,1.244),(0,-.368,1.244),.025,'gold',n=7)


def bras(m,s):
    x=s*.278
    k=str(s)
    m.bone('Bras'+k,'Torse',(x,0,1.339))
    a=(x+s*.065,0,1.062)
    b=(x+s*.119,.107,.855)
    m.beam((x,0,1.35),a,.116,'sea',.095,18,True)
    m.egg((x+.05*s,.024,1.199),(.127,.131,.163),'sea',16,10)
    m.shape([(x+.061*s,0,1.084,.111,.111),(x+.06*s,0,1.127,.116,.127)],'leather',17)
    m.shape([(x+.06*s,0,1.098,.114,.117),(x+.06*s,0,1.112,.117,.127)],'brass',17)
    x0=x+.062*s
    # Une cloche de plongée de récupération sert d'épaulière.
    f=1.09 if s<0 else .89
    m.shape([(x0,0,1.346+z*f,w*f,d*f)for z,w,d in [
        (-.127,.163,.175),(-.081,.181,.186),(.023,.177,.193),
        (.094,.153,.163),(.156,.106,.112),(.177,.059,.068)]],
            'copper' if s<0 else 'iron',24)
    for z,w,d,h,mat in [(-.138,.179,.184,.023,'brass'),(-.101,.184,.192,.013,'gold'),
                        (.031,.181,.195,.015,'brass'),(.14,.125,.133,.018,'gold')]:
        m.shape([(x0,0,1.346+z*f,w*f,d*f),(x0,0,1.346+(z+h)*f,w*f,d*f)],mat,24)
    for i,t in enumerate(angles(12)):
        def polar(z,w,d):
            return x0+cos(t)*w*f,sin(t)*d*f,1.346+z*f
        rivet(m,*polar(-.067,.181,.191),.01,'gold')
        if i%2:
            silk(m,[polar(.038,.173,.19),polar(.095,.154,.167),polar(.152,.109,.116),
                    polar(.177,.05,.058)],.009,'brass',3,6)
    if s<0:
        lunette(m,x0,.201,1.361,.087,'teal',True)
        m.beam((x0,0,1.529),(x0,0,1.563),.056,'iron',n=16)
        circ(m,x0,0,1.587,.051,.041,.013,'brass',18)
    else:
        # Des crochets de harpon cassés dépassent de la spallière droite.
        for i in range(-1,2):
            y=i*.083
            silk(m,[(x0+.055,y,1.426),(x0+.122,y,1.473),
                    (x0+.176,y,1.534-.021*abs(i)),(x0+.196,y,1.586-.031*abs(i))],
                 [.046,.031,.018,.001],'ivory',4,9)
            m.beam((x0+.07,y,1.437),(x0+.095,y,1.454),.045,'brass',.041,12)
        circ(m,x0,.157,1.339,.052,.054,.009,'copper',16)
        m.gem((x0,.167,1.341),(.035,.022,.054),'teal')
    m.bone('Coude'+k,'Bras'+k,a)
    m.egg(a,(.117,.108,.122),'sea',14,7)
    def p(t):return Vector(a).lerp(Vector(b),t)
    m.beam(a,b,.123,'leather',.077,16,True)
    for q,r,t,k0 in [(.016,.131,.10,'brass'),(.16,.131,.28,'iron'),
                     (.31,.124,.06,'gold'),(.483,.112,.23,'copper'),(.72,.098,.064,'brass'),
                     (.85,.091,.143,'iron'),(.934,.092,.032,'gold')]:
        m.beam(p(q),p(q+t),r,k0,r*.949,14,True)
    u,v=Vector((s*.986,0,.2)),Vector((0,.88,.462))
    for j in range(7):
        a0=-1.24+j*.412
        d=u*cos(a0)+v*sin(a0)
        m.beam(p(.218)+d*.119,p(.705)+d*.096,.012,'iron',.009,6)
        rivet(m,*(p(.29)+d*.128),.009,'gold')
    m.bone('Main'+k,'Coude'+k,b)
    x=b[0]
    m.egg((x,.124,.807),(.086,.098,.092),'sea',17,8)
    for j in range(4):
        z=.756+.034*j
        silk(m,[(x+.031*s,.139,z),(x+.054*s,.184,z),(x+.018*s,.214,z),
                (x-.026*s,.211,z),(x-.043*s,.191,z)],
             [.027,.023,.021,.018,.014],'sage',3,7)
        m.egg((x-.034*s,.203,z),(.017,.014,.013),'ivory',8,4)
        rivet(m,x+.065*s,.183,z,.012,'sea')
    silk(m,[(x-.065*s,.124,.848),(x-.092*s,.164,.822),
            (x-.078*s,.201,.804),(x-.058*s,.212,.789)],
         [.035,.033,.027,.02],'sea',4,8)
    m.bone('Prise'+k,'Main'+k,(x,.147,.805))


def cuissardes(m,s):
    x=s*.115
    k=str(s)
    m.bone('Cuisse'+k,'Pelvis',(x,0,.87))
    m.shape([(x+s*dx,y,z,w,d)for z,dx,y,w,d in [(.437,.002,.021,.082,.084),
             (.521,.01,.026,.097,.106),(.627,.018,.004,.119,.127),
             (.747,.017,.007,.127,.148),(.864,0,.012,.122,.113)]],'leather',17)
    for i in range(3):
        z=.588+i*.074
        a=x+.036*s
        r=.114+i*.007
        m.shape([(a,0,z,r,.136),(a,0,z+.022,r+.005,.139),
                 (a,0,z+.083,r+.003,.148)],'iron',16)
        m.shape([(a,0,z,r+.004,.14),(a,0,z+.016,r+.008,.142)],'brass',16)
        for t in (0,.58,1.16):
            rivet(m,a+s*(r+.006)*sin(t),.143*cos(t),z+.033,.007,'copper')
    m.bone('Tibia'+k,'Cuisse'+k,(x,.025,.46))
    m.egg((x,.026,.463),(.102,.115,.118),'iron',16,8)
    lunette(m,x,.149,.461,.075,'teal',True)
    m.shape([(x,-.013,z,w,d)for z,w,d in [(.072,.086,.092),(.158,.081,.099),
             (.225,.089,.111),(.343,.102,.127),(.421,.098,.117)]],'brass',18)
    for z,r,h in [(.138,.097,.038),(.207,.098,.018),(.332,.11,.029),(.377,.108,.013)]:
        m.shape([(x,-.013,z,r,r*1.19),(x,-.013,z+h,r+.004,r*1.195)],'iron',18)
    for i in range(-2,3):
        t=i*.59
        m.beam((x+.085*sin(t),-.013+.096*cos(t),.15),
               (x+.106*sin(t),-.013+.124*cos(t),.344),.009,'copper',.012,7)
    m.bone('Pied'+k,'Tibia'+k,(x,0,.105))
    m.shape([(x,y,z,w,d)for z,w,y,d in [(.012,.098,.074,.177),(.058,.109,.073,.187),
             (.101,.102,.069,.175),(.12,.097,.035,.126),(.157,.085,.002,.104)]],'leather',18)
    m.shape([(x,.074,.003,.107,.186),(x,.074,.034,.114,.192),
             (x,.071,.044,.111,.19)],'iron',18)
    m.egg((x,.168,.075),(.112,.104,.063),'copper',17,8)
    for i in range(5):
        rivet(m,x+.104*sin(i*.46-.92),.167+.101*cos(i*.46-.92),.073,.008,'brass')


def ceinture(m):
    m.at('Pelvis')
    m.shape([(0,0,.727,.232,.162),(0,0,.842,.24,.188),(0,.006,.967,.213,.16)],'leather',20)
    m.shape([(0,.005,.849,.245,.201),(0,.008,.947,.241,.195)],'iron',22)
    for z in [.85,.939]:
        m.shape([(0,.006,z,.248,.199),(0,.006,z+.016,.251,.201)],'copper',22)
    for i in range(15):
        a=i*tau/15
        rivet(m,.248*sin(a),.007+.205*cos(a),.899,.013,'gold')
    for s in (-1,1):
        m.box((.205*s,.113,.842),(.102,.098,.146),'leather',s*.27)
        m.box((.209*s,.124,.876),(.115,.111,.049),'brass',s*.27)
        rivet(m,.21*s,.185,.869,.014)
        for i in range(6):
            q=i/5
            x=s*(.061+.116*q)
            y=.191-.056*q
            z=.879-.064*sin(pi*q)
            circ(m,x,y,z,.017,.012 if i%2 else .021,.004,'copper',10)
    circ(m,0,.213,.886,.059,.061,.011,'brass',18)
    m.beam((0,.206,.84),(0,.206,.926),.007,'gold')
    m.beam((-.033,.208,.911),(.033,.208,.911),.006,'gold')
    for s in (-1,1):
        silk(m,[(0,.209,.848),(.028*s,.209,.855),(.044*s,.209,.882)],[.006,.007,.001],'gold')
    # Plastron de toile cousu et sa ganse.
    m.prism([(-.095,.843),(-.088,.649),(-.022,.588),(.029,.617),
             (.086,.646),(.095,.841)],.167,.029,'sea')
    for s in (-1,1):
        silk(m,[(s*.087,.183,.823),(s*.079,.183,.66),(-.018,.183,.601)],.006,'brass',2,5)
        for i in range(6):
            z=.81-i*.023
            m.beam((s*.065,.182,z),(s*.076,.185,z+.008),.0025,'ivory',n=5)


def ancre():
    """L'ancre est saisie à mi-hampe. Les deux becs sont dépareillés."""
    m=Model('AncreAbysse',weapons)
    m.beam((0,0,-.183),(0,0,.655),.035,'iron',.046,12,True)
    for i in range(12):
        cyl(m,-.142+i*.027,.024,.039,'leather')
    for z,r in [(-.176,.046),(.17,.05),(.265,.055),(.366,.055),(.577,.057)]:
        cyl(m,z,.023,r,'brass')
    circ(m,0,0,-.213,.049,.048,.014,'copper',22)
    m.beam((-.164,0,.316),(.164,0,.316),.036,'brass',n=9)
    for s in (-1,1):
        m.beam((s*.131,0,.316),(s*.173,0,.316),.042,'iron',n=9)
        m.gem((s*.173,0,.316),(.034,.031,.05),'gold')
        h=.39 if s<0 else .465
        m.loft([[(s*x0+q,y,z)for q,y in [(w,0),(w*.42,d),(-w*.5,d),
                    (-w,0),(-w*.46,-d),(w*.48,-d)]]
                for x0,z,w,d in [(.0,.655,.038,.045),(.077,.632,.039,.037),
                     (.16,.591,.05,.034),(.205,.536,.063,.029),(.23,.486,.074,.021),(.234,h,.003,.004)]],
                ['iron','copper','iron','iron','copper','iron'])
        m.prism([(s*.163,.49),(s*.167,.557),(s*.316,.54),(s*.234,h)],0,.037,'iron')
        silk(m,[(0,.044,.661),(s*.091,.042,.629),(s*.183,.032,.563),
                (s*.22,.027,.493),(s*.234,.006,h)], [.012,.014,.011,.007,.001],'brass')
        for side in (-1,1):
            lunette(m,0,.052*side,.628,.073,'teal',True) if side==1 and s==1 else None
            m.gem((s*.218,.029*side,.515),(.019,.011,.025),'gold')
    m.gem((0,0,.692),(.05,.037,.089),'iron')
    return m.assemble()


def build():
    m=Model('Brisequille',wild)
    m.bone('Root',None,(0,0,0))
    m.bone('Pelvis','Root',(0,0,.91))
    ceinture(m)
    for s in (-1,1):cuissardes(m,s)
    scaphandre(m)
    for s in (-1,1):bras(m,s)
    figure(m)
    m.assemble()
    w=ancre()
    body=scene_assets[m.name][0]
    club=scene_assets[w.name][0]
    unwrap(body)
    unwrap(club)
    fbx(w.name,club)
    print('BRISEQUILLE',info,flush=True)
    assert all(len(v.groups)==1 for v in body.data.vertices)
    assert 1.8<body.dimensions.z<1.96 and len(body.data.vertices)<90000
    if (root/'Tests'/'SKM_Quinn_Simple.fbx').is_file():
        body.data.transform(Matrix.Scale(100,4))
        retarget(m.name,'SKM_Quinn_Simple',w.name,'SK_Brisequille')
        body.data.transform(Matrix.Scale(.01,4))
        print('BRISEQUILLE_RIG_OK',flush=True)
    else:
        print('BRISEQUILLE_PREVIEW • Squelette absent, FBX du personnage non produit',flush=True)
    club.location=(-.947,.017,.684)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.overlay.show_overlays=False
            view.shading.color_type='MATERIAL'
            view.shading.show_cavity=True
            view.region_3d.view_distance=3.1
            view.region_3d.view_location=(0,0,.93)
            view.region_3d.view_rotation=Vector((-.5,-3,-.25)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/'Brisequille.blend'),compress=True)


build()
