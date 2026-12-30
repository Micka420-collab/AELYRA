"""Oréa • Sylve des hauts-fonds, gardienne des racines immergées.
Blender -b --python-exit-code 1 --python Source/nymphe.py
Ajouter -- --sculpture uniquement pour examiner la géométrie sans le rig UE.
"""
import ast
from pathlib import Path

def charger(nom, fonctions=()):
    fichier=Path(__file__).resolve().with_name(nom+'.py')
    code=ast.parse(fichier.read_text(encoding='utf-8-sig'),str(fichier))
    if fonctions:
        code.body=[item for item in code.body if isinstance(item,ast.FunctionDef) and item.name in fonctions]
        if len(code.body)!=len(fonctions):
            raise RuntimeError('Fonction absente dans '+nom)
    else:
        # L'atelier commun s'arrête après la déclaration des outils Blender.
        fin=next(i for i,t in enumerate(code.body) if isinstance(t,ast.Expr) and
                 isinstance(t.value,ast.Call) and getattr(t.value.func,'id','')=='include')
        code.body=code.body[:fin+1]
    exec(compile(code,str(fichier),'exec'),globals())

charger('atelier2')
include('forge_export')
charger('reliques',('curve','silk','circ'))
charger('legendes',('retarget',))
random.seed(4319)
m=Model('SylveDesHautsFonds',people)
V=Vector
foret=['pine','sea','sage','leaf']

def branche(a,r,k='bark',res=3,n=7):
    silk(m,a,r,k,res,n)

def limbe(a,b,normal,w,k,arc=.45,veine=None,steps=6):
    """Limbe concave, nervure médiane saillante, deux faces jointes sur la tranche."""
    a,b=V(a),V(b)
    axe=(b-a).normalized()
    lat=axe.cross(V(normal))
    if lat.length<1e-5:lat=axe.orthogonal()
    lat.normalize()
    N=lat.cross(axe)
    anneaux=[]
    nerv=[]
    for j in range(steps+1):
        t=j/steps
        courant=max(0.,sin(pi*t))
        W=w*(.034+.954*courant**.84*(.79+.41*t))
        p=a.lerp(b,t)+N*(w*arc*courant)
        anneaux.append([p-N*W*.18-lat*W,p+N*(.25*W),p-N*.18*W+lat*W,p-N*.045*W])
        nerv.append(p+N*(.25*W))
    m.loft(anneaux,k,True)
    if veine:m.tube(nerv,[w*(.064-.053*t/steps) for t in range(steps+1)],veine,5)

def fleur(p,N,r,k='ivory'):
    p=V(p)
    N=V(N).normalized()
    L=N.orthogonal().normalized()
    A=N.cross(L)
    phase=U(-1,1)
    for t in angles(5):
        d=L*cos(t+phase)+A*sin(t+phase)
        limbe(p,p+r*(d+N*.48),N,r*.42,k,-.58,steps=4)
    m.egg(p+N*(r*.225),(r*.32,)*3,'gold',7,4)

def graine(x,y,z,r):
    m.gem((x,y,z),(r,.84*r,1.51*r),'ghost',9)
    for s in (-1,1):
        branche([(x,y,z-r*1.72),(x+s*r,y,z-r*.14),(x+s*r*.82,y,z+r*.69),(x,y,z+r*1.47)],[r*.185,r*.162,r*.111,r*.036],'gold',3,6)

def jambes(s):
    k=str(s)
    x=.112*s
    m.bone('Cuisse'+k,'Pelvis',(x,0,.87))
    m.shape([(x,.021,.411,.059,.069),(x,.024,.512,.069,.082),
             (x,.011,.64,.082,.099),(x,.002,.746,.096,.112),(x,0,.89,.105,.116)],'pine',17)
    for t in angles(6):
        X,Y=cos(t),sin(t)
        limbe((x+.087*X,.099*Y,.774),(x+.076*X,.024+.094*Y,.504+.038*Y),
              (X,Y,0),.049,'sea' if X<.1 else 'pine',.62,'brass')
    m.bone('Tibia'+k,'Cuisse'+k,(x,.025,.46))
    m.egg((x,.037,.455),(.072,.082,.077),'bark',14,7)
    m.shape([(x,0,.079,.049,.062),(x,-.004,.172,.051,.056),(x,-.026,.31,.069,.074),
             (x,-.029,.358,.072,.077),(x,.015,.436,.059,.072)],'bark',16)
    for j,t in enumerate(angles(8)):
        pts=[]
        for z,r,Y,twist in [(.084,.05,0,.15),(.183,.054,-.009,.72),(.33,.073,-.026,.44),(.413,.063,.003,0),(.476,.069,.026,-.32)]:
            pts.append((x+cos(t+twist)*r,Y+sin(t+twist)*r*1.13,z))
        branche(pts,[.009,.01,.015,.008,.002],'oak' if j%2 else 'bark',3,6)
    for i in (-1,1):
        limbe((x,.062,.197),(x+i*.067,.083,.466),(0,1,0),.035,'sea',.93,'gold')
    limbe((x,.093,.357),(x,.101,.549),(0,1,0),.053,'leaf',.77,'brass')
    graine(x,.145,.457,.014)
    m.bone('Pied'+k,'Tibia'+k,(x,0,.105))
    m.shape([(x,.045,.009,.071,.129),(x,.041,.039,.079,.139),(x,.037,.073,.064,.125),
             (x,.009,.113,.053,.077),(x,.002,.148,.046,.054)],'bark',14)
    for j in range(-2,3):
        q=j*.026
        branche([(x+q*.5,.014,.109),(x+q,.094,.069),(x+q,.169-.012*abs(j),.046),(x+q*1.46,.222-.018*abs(j),.017)],
                [.013,.019,.018,.0027],'oak',3,7)
    for j in (-1,0,1):
        limbe((x,.118,.074),(x+j*.059,.044,.18-.03*abs(j)),(0,1,0),.029,'sage',.46,'brass')

def robe():
    m.bone('Root',None,(0,0,0))
    m.bone('Pelvis','Root',(0,0,.91))
    m.shape([(0,0,.716,.208,.153),(0,0,.794,.213,.156),(0,0,.902,.186,.139),(0,0,.975,.145,.108)],'pine',22)
    for s in (-1,1):jambes(s)
    m.at('Pelvis')
    # Les pétales du jupon se prolongent en traîne à l'arrière.
    for i,t in enumerate(angles(16)):
        X,Y=sin(t),cos(t)
        taille=.326+.213*(1.-Y)+.041*sin(3*t)
        col='sea' if i%2 else 'pine'
        limbe((X*.15,Y*.115,.93),(X*.304,Y*.286-.068,.948-taille),
              (X,Y,0),.072,col,.945,'brass',9)
        u=t+.19
        limbe((.161*sin(u),.123*cos(u),.969),(.313*sin(t),.223*cos(t),.743-.1*abs(X)+.022*cos(i*4)),
              (X,Y,0),.064,'leaf' if i%3==1 else 'sage',.85,'gold',8)
        f=t-.133
        limbe((.153*sin(f),.122*cos(f),.966),(.245*X,.222*Y,.831+.033*cos(i*3)),
              (X,Y,0),.047,'pine',1.22,'brass')
    for s in (-1,1):
        branche([(0,.169,.921),(.124*s,.121,.954),(.188*s,0,.955),(.121*s,-.106,.958),(0,-.153,.943)],
                [.009,.014,.012,.014,.008],'brass')
        branche([(0,.161,.974),(.11*s,.14,.933),(.184*s,.054,.92),(.192*s,-.004,.967)],
                [.004,.007,.006,.003],'gold')
    fleur((0,.193,.932),(0,1,.04),.048,'rose')
    graine(0,.202,.846,.021)

def torse():
    m.bone('Torse','Pelvis',(0,0,.969))
    m.shape([(0,0,.909,.151,.113),(0,0,.985,.139,.11),(0,0,1.054,.129,.104),
             (0,0,1.159,.158,.121),(0,.011,1.249,.191,.144),(0,.01,1.304,.198,.143),
             (0,0,1.365,.218,.117),(0,0,1.412,.154,.092),(0,.006,1.448,.071,.064)],'pine',28)
    m.shape([(0,0,1.374,.087,.08),(0,.013,1.455,.066,.071),(0,.014,1.545,.072,.084)],'bark',18)
    for s in (-1,1):
        # Les nervures suivent le galbe de la cuirasse en chevrons.
        for j in range(5):
            z=.956+j*.057
            r=.139+.014*j
            pts=[(0,.12+.013*j,z),(s*.07,.094+.017*j,z+.059),(s*(r-.04),.075+.013*j,z+.102),
                 (s*(r+.017),.029,z+.139),(s*(r+.011),-.049,z+.174)]
            branche(pts,[.011,.019,.025,.021,.004],'bark' if j%2 else 'oak',4,8)
            branche([(x,y+.016,h+.009)for x,y,h in pts],[.002,.004,.004,.004,.001],'brass',4,5)
        for j in range(4):
            x=s*(.097+j*.045)
            limbe((.016*s,.173,1.209+j*.031),(x,.051-j*.02,1.427+.041*sin(j)),
                  (s*.52,1,0),.058,['sea','pine','leaf','sage'][j],.935,'gold',8)
            limbe((.009*s,-.114,1.017+j*.047),(s*(.121+j*.037),-.112,1.295+.037*j),
                  (s*.1,-1,0),.057,foret[j],.82,'brass',8)
        for j in range(4):
            x=s*(.109+j*.029)
            limbe((s*.106,.02-j*.04,1.392),(x,-.066-j*.054,1.517+.037*j-.009*j*j),(s*.35,1,0),.069,'sea',.22,'brass',8)
        branche([(.003*s,.176,1.238),(.072*s,.184,1.304),(.089*s,.134,1.375),(.117*s,.073,1.415)],
                [.005,.009,.011,.003],'gold')
    graine(0,.187,1.298,.043)
    for i in range(5):
        m.gem((0,.14+.012*i,1.024+.041*i),(.012,.009,.023),'brass' if i%2 else 'gold')
    # Collerette dorsale sous les racines qui servent de cheveux.
    for i in range(9):
        x=(i-4)*.03
        limbe((x,-.103,1.378),(x*1.92,-.261,.576+abs(x)*2.21),(0,-1,.12),.048,
              'pine' if i%2 else 'sea',.93,'gold',10)

def bras(s):
    x=s*.252
    k=str(s)
    m.bone('Bras'+k,'Torse',(x,0,1.339))
    h=V((x,0,1.344))
    a=V((x+s*.044,0,1.062))
    b=V((x+s*.072,.093,.855))
    m.egg(h,(.087,.089,.092),'pine',13,8)
    m.beam(h,a,.073,'pine',.047,15,True)
    for j,t in enumerate(angles(9)):
        X,Y=cos(t),sin(t)
        limbe(h+V((.042*X,.043*Y,.078)),h+V((.126*X,.134*Y,-.147+.04*cos(j))),
              (X,Y,.25),.049,foret[j%3],.71,'brass')
        limbe(h+V((.047*X,.048*Y,.046)),h+V((.12*X+s*.041,.12*Y,.139+.045*cos(t*s))),
              (X,Y,.3),.038,'leaf' if j%2==0 else 'sage',.37,'gold')
    fleur(h+V((.052*s,.115,.034)),(.3*s,1,.37),.055,'ivory')
    fleur(h+V((-.015*s,.112,.053)),(-.1*s,1,.4),.034,'rose')
    m.bone('Coude'+k,'Bras'+k,a)
    m.egg(a,(.053,.053,.058),'bark',12,6)
    m.beam(a,b,.054,'bark',.039,12,True)
    for j,t in enumerate(angles(7)):
        pts=[]
        for i in range(6):
            q=i/5
            phi=t+.76*s*q
            r=.054-.016*q+.015*sin(pi*q)
            pts.append(a.lerp(b,q)+r*V((cos(phi),.92*sin(phi),.385*sin(phi))))
        branche(pts,[.006,.015,.013,.012,.007,.005],'oak' if j%2 else 'bark',2,6)
        if j%2:
            limbe(pts[4],pts[1]+.043*V((cos(t),sin(t),1)),(cos(t),sin(t),0),.037,'sage',.6,'gold')
    m.bone('Main'+k,'Coude'+k,b)
    m.egg(b+V((0,.018,-.044)),(.046,.044,.072),'bark',12,6)
    for j in range(4):
        q=(j-1.5)*.021*s
        branche([b+V((q*.5,0,-.041)),b+V((q,.016,-.075)),b+V((q,.045,-.111)),
                 b+V((q,.072,-.118+.009*abs(j-1))),b+V((q,.086,-.113+.01*abs(j-1)))],
                [.012,.013,.009,.006,.002],'oak',3,6)
    branche([b+V((-.027*s,.014,-.02)),b+V((-.051*s,.048,-.051)),b+V((-.047*s,.084,-.076))],[.017,.015,.003],'oak')
    m.bone('Prise'+k,'Main'+k,(b.x,.127,.802))

def couronne(s):
    # Deux jeunes palétuviers s’enroulent autour d'une goutte de marée.
    tige=[(.077,.021,1.702),(.134,.021,1.773),(.194,.01,1.808),(.237,-.019,1.867),
          (.251,-.057,1.953),(.208,-.061,2.035),(.149,-.045,2.092),(.122,-.03,2.145)]
    rayons=[.048,.043,.037,.029,.023,.016,.009,.001]
    def ramifie(pts,rad,k='bark'):
        positions=[(x*s,y,z) for x,y,z in pts]
        branche(positions,rad,k,4,9)
        for strand in range(3):
            plage=[]
            for j,((x,y,z),r) in enumerate(zip(positions,rad)):
                t=j*.77+strand*2.1
                plage.append((x+s*r*cos(t)*.84,y+r*sin(t)*.91,z+.39*r*sin(t)))
            branche(plage,[r*.233 for r in rad],'oak' if strand else 'brass',4,5)
    ramifie(tige,rayons)
    ramifie([tige[2],(.263,.027,1.827),(.333,.045,1.878),(.358,.04,1.941)],[.024,.018,.009,.001])
    ramifie([tige[3],(.178,.019,1.89),(.142,.044,1.947),(.145,.065,1.984)],[.019,.013,.008,.001])
    ramifie([tige[4],(.268,-.067,2.01),(.274,-.068,2.069)],[.014,.009,.001])
    ramifie([tige[5],(.168,-.054,2.022),(.143,-.031,2.008)],[.013,.009,.002])
    ramifie([(.079,.058,1.749),(.107,.088,1.814),(.091,.095,1.883),(.045,.071,1.926)],[.027,.023,.012,.002],'oak')
    for j,(x,y,z) in enumerate([(.143,.013,1.781),(.188,.006,1.817),(.224,.004,1.858),
                                (.302,.037,1.851),(.342,.043,1.889),(.25,-.043,1.942),
                                (.237,-.05,1.993),(.195,-.046,2.048),(.156,-.044,2.083)]):
        for h in [-1,1]:
            largeur=U(.014,.032)
            sens=1 if j<6 else -1
            limbe((x*s,y,z),((x+h*largeur*2.46)*s,y+U(-.022,.025),z+largeur*(1.72+.93*h*sens)),
                  (s*.19,1,.26),largeur,foret[(j+h)%4],.46,'brass' if j%2==0 else None)
    for j,(x,y,z,r) in enumerate([(.143,.069,1.787,.044),(.184,.048,1.823,.038),(.207,.045,1.777,.026),
                                  (.241,.034,1.868,.024),(.315,.057,1.865,.022),(.234,-.025,1.982,.023),
                                  (.161,-.031,2.065,.017),(.105,.103,1.844,.017)]):
        fleur((s*x,y,z),(.14*s,1,.25),r*(1. if s<0 or j<3 else .78),'rose' if j in (0,3,4,6) else 'ivory')
    # Les pendants des ramures conservent une silhouette dégagée du visage.
    haut=V((s*.277,.027,1.842))
    bas=haut+V((.012*s,.012,-.177 if s<0 else -.131))
    branche([haut,haut.lerp(bas,.5)+V((.009*s,0,0)),bas],[.002,.002,.0016],'gold')
    for j in range(3):
        m.egg(haut.lerp(bas,.1+.38*j),(.005,.005,.009),'ivory',8,4)
    graine(*bas,.014)

def masque():
    m.bone('Tete','Torse',(0,.009,1.484))
    tete=[(1.476,.023,.072,.036),(1.485,.046,.069,.056),(1.504,.061,.055,.079),
          (1.535,.079,.04,.099),(1.57,.097,.027,.11),(1.595,.11,.015,.118),
          (1.625,.114,.008,.123),(1.657,.118,.004,.129),(1.691,.117,.001,.128),
          (1.722,.108,.002,.114),(1.756,.087,0,.088),(1.782,.046,0,.056)]
    m.shape([(0,y,z,w,d) for z,w,y,d in tete],'bark',32)
    # Plaques de bois blond sur les joues, ajourées autour des élytres lumineuses.
    def face(x,z,r=0):
        i=next((i for i in range(len(tete)-1) if z<=tete[i+1][0]),len(tete)-2)
        q=(z-tete[i][0])/(tete[i+1][0]-tete[i][0])
        _,w,y,d=[a*(1-q)+b*q for a,b in zip(tete[i],tete[i+1])]
        return V((x,y+d*sqrt(max(.025,1-(x/w)**2))+r,z))
    for s in [-1,1]:
        def bord(x,z,r=0):return face(x*s,z,r)
        # De la narine à la tempe, huit sections taillées en creux.
        for j in range(3):
            forme=[]
            for i in range(13):
                t=i/12
                x=.009+.104*t
                z=1.591+.044*t-.014*sin(pi*t)
                h=(.021+.019*sin(pi*t))*(1-.76*t)
                x*=1-.14*j*(1-t)
                z-=j*h*.72
                forme.append([bord(x,z,.004),bord(x,z-.33*h,.014),bord(x,z-.84*h,.008),bord(x,z-.41*h,-.004)])
            m.loft(forme,['oak','sand','bark'][j],True)
            m.tube([p[1] for p in forme],[.0016-.0008*i/12 for i in range(13)],'gold',5)
        for j in range(2):
            # Yeux sans iris, enchâssés dans les fentes en forme de graines.
            forme=[]
            for i in range(15):
                q=i/14
                t=.05+.91*q if j else q
                x=.012+.089*t
                z=1.599+.039*t-.009*sin(pi*t)
                h=.0005+(.012 if j else .021)*sin(pi*q)**.91
                r=.01+j*.004
                forme.append([bord(x,z+h,r),bord(x,z,r+.005),bord(x,z-h,r),bord(x,z,r-.009)])
            m.loft(forme,'ghost' if j else 'pine',True)
        for j in range(3):
            x=.048+j*.013;z=1.574+.005*j
            m.egg(bord(x,z,.018),(.0023,.002,.0031),'ghost',6,3)
        branche([bord(.005,1.611,.013),bord(.043,1.636,.017),bord(.091,1.671,.015),(.147*s,.053,1.732),(.177*s,.032,1.792)],
                [.003,.009,.016,.014,.001],'oak',5,9)
        branche([bord(.002,1.619,.019),bord(.036,1.635,.022),bord(.091,1.671,.028),(.151*s,.068,1.737),(.179*s,.033,1.792)],
                [.0019,.0038,.0032,.004,.001],'gold')
        for j in range(4):
            pts=[bord(.011*j+.002,1.63+.012*j,.009),bord(.037+.014*j,1.687+.004*j,.013),
                 bord(.061+.014*j,1.728,.009),(.079*s+.014*s*j,.047,1.803+.029*sin(j))]
            branche(pts,[.004,.013,.018,.001],'oak' if j%2 else 'bark',3,8)
            branche([v+V((0,.012,0)) for v in map(V,pts)],[.001,.002,.003,.001],'brass')
        branche([bord(0,1.516,.008),bord(.012,1.519,.007),bord(.031,1.519,.005),bord(.043,1.526,.002)],
                [.0012,.0014,.001,.0005],'pine',4,5)
        branche([bord(.024,1.547,.004),bord(.034,1.532,.007),bord(.026,1.511,.008),bord(.014,1.487,.006)],
                [.004,.003,.002,.001],'oak')
        for j in range(4):
            limbe((s*.086,.028,1.56+j*.017),(s*(.169+j*.017),-.044-.019*j,1.606+.05*j),(.5*s,1,0),
                  .029,'sea' if j%2 else 'leaf',.77,'brass')
        graine(.132*s,.037,1.548,.012)
        for j in range(9):
            t=j/8
            x=s*(.098-.081*t)
            pts=[(x,.011,1.734),(x+s*.021,-.088,1.731-.059*(1-t)),
                 (x+s*.038,-.121-.092*t,1.612),(x+s*.046,-.108-.184*t,1.471),
                 (x+s*(.071+.026*sin(j)),-.194-.112*t,1.19-.145*sin(j*2.18)-.15*t)]
            branche(pts,[.033,.041,.039,.025,.002],['pine','oak','bark'][j%3],5,8)
            branche([(x,y-.021,z) for x,y,z in pts],[.009,.008,.006,.003,.0008],'brass',4,5)
        couronne(s)
    m.shape([(0,.145,1.544,.007,.01),(0,.149,1.553,.014,.015),(0,.14,1.573,.012,.021),
             (0,.135,1.602,.009,.017),(0,.139,1.65,.008,.012)],'oak',12)
    graine(0,.141,1.689,.015)
    m.gem((0,.131,1.498),(.005,.005,.011),'gold')
    # Sigil de la goutte suspendu au-dessus de la cime du masque.
    graine(0,.072,1.946,.042)
    circ(m,0,.068,1.948,.081,.099,.003,'gold',38)
    for j,t in enumerate(angles(12)):
        if j%3==0:
            m.gem((.081*cos(t),.071,1.948+.099*sin(t)),(.007,.005,.009),'ivory',6)

def lanterne():
    global m
    m=Model('CaliceDesMarees',weapons)
    branche([(0,0,-.224),(-.012,0,-.149),(0,0,0),(0,0,.132),(.051,0,.243),(.029,0,.311)],
            [.003,.021,.022,.021,.012,.002],'bark',6,10)
    for i in range(7):
        z=-.119+.038*i
        m.beam((0,0,z),(0,0,z+.009),.024,'brass',n=10)
    for j,t in enumerate(angles(6)):
        X,Y=cos(t),sin(t)
        limbe((0,0,.112),(X*.156,Y*.156,.232+.029*cos(3*t)),(X,Y,1),.049,'leaf' if j%2 else 'sea',.82,'gold',7)
        branche([(0,0,.128),(X*.092,Y*.092,.211),(X*.082,Y*.082,.293),(X*.023,Y*.023,.358)],
                [.014,.007,.004,.002],'gold')
    graine(0,0,.268,.044)
    m.assemble()
    unwrap(scene_assets[m.name][0])

def main():
    robe()
    torse()
    for s in (-1,1):bras(s)
    masque()
    m.assemble()
    corps=scene_assets['SylveDesHautsFonds'][0]
    unwrap(corps)
    lanterne()
    print('SYLVE',info,flush=True)
    if '--sculpture' not in sys.argv:
        if not (root/'Tests'/'SKM_Quinn_Simple.fbx').is_file():
            raise FileNotFoundError('Rig de référence Tests/SKM_Quinn_Simple.fbx manquant')
        corps.data.transform(Matrix.Scale(100,4))
        retarget('SylveDesHautsFonds','SKM_Quinn_Simple','CaliceDesMarees','SK_Nymphe')
        corps.data.transform(Matrix.Scale(.01,4))
    scene_assets['CaliceDesMarees'][0].location=(.571,0,.859)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            s=area.spaces.active
            s.shading.color_type='MATERIAL'
            s.shading.show_cavity=True
            s.overlay.show_overlays=False
            s.region_3d.view_location=(0,0,1.12)
            s.region_3d.view_rotation=V((-.14,-1,-.06)).to_track_quat('-Z','Y')
            s.region_3d.view_distance=3.63
    bpy.ops.wm.save_as_mainfile(filepath=str(root/'Blender'/'SylveDesHautsFonds.blend'),compress=True)

main()
