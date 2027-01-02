# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa • orfèvrerie de l'interface, modelée et rendue avec Blender (bpy 5.2, Cycles).

Aucune ressource tierce : or, jade, nacre et soie sont des matières procédurales.
"""
import math
import random
import bpy
import bmesh
from traces import repartir,profil,aire

CYCLE=[]


def _entree(noeud,nom,valeur):
    noeud.inputs[nom].default_value=valeur


def matiere(nom,**valeurs):
    m=bpy.data.materials.new(nom)
    m.use_nodes=True
    p=m.node_tree.nodes['Principled BSDF']
    for k,v in valeurs.items():_entree(p,k,v)
    return m,p


def _lien(m,a,b):
    m.node_tree.links.new(a,b)


def _usure(m,p,clair,sombre,distance,grain,relief,bombe=0.):
    """Creux assombris, arêtes claires et léger martelage."""
    n=m.node_tree.nodes
    ao=n.new('ShaderNodeAmbientOcclusion')
    ao.samples=6
    _entree(ao,'Distance',distance)
    courbe=n.new('ShaderNodeMath');courbe.operation='POWER';courbe.inputs[1].default_value=1.55
    bruit=n.new('ShaderNodeTexNoise')
    _entree(bruit,'Scale',grain);_entree(bruit,'Detail',5.);_entree(bruit,'Roughness',.6)
    geo=n.new('ShaderNodeNewGeometry')
    melange=n.new('ShaderNodeMix');melange.data_type='RGBA'
    melange.inputs['A'].default_value=(*sombre,1.)
    melange.inputs['B'].default_value=(*clair,1.)
    _lien(m,geo.outputs['Position'],bruit.inputs['Vector'])
    _lien(m,ao.outputs['AO'],courbe.inputs[0])
    _lien(m,courbe.outputs[0],melange.inputs['Factor'])
    _lien(m,melange.outputs['Result'],p.inputs['Base Color'])
    bosse=n.new('ShaderNodeBump')
    _entree(bosse,'Strength',relief);_entree(bosse,'Distance',.6)
    _lien(m,bruit.outputs['Fac'],bosse.inputs['Height'])
    if bombe:
        # Une face plane vue de dessus renverrait une teinte uniforme : on la galbe.
        coord=n.new('ShaderNodeTexCoord')
        centre=n.new('ShaderNodeVectorMath');centre.operation='SUBTRACT';centre.inputs[1].default_value=(.5,.42,.5)
        force=n.new('ShaderNodeVectorMath');force.operation='MULTIPLY';force.inputs[1].default_value=(bombe*.35,bombe,0.)
        somme=n.new('ShaderNodeVectorMath');somme.operation='ADD'
        unite=n.new('ShaderNodeVectorMath');unite.operation='NORMALIZE'
        _lien(m,coord.outputs['Generated'],centre.inputs[0])
        _lien(m,centre.outputs[0],force.inputs[0])
        _lien(m,geo.outputs['Normal'],somme.inputs[0])
        _lien(m,force.outputs[0],somme.inputs[1])
        _lien(m,somme.outputs[0],unite.inputs[0])
        _lien(m,unite.outputs[0],bosse.inputs['Normal'])
    _lien(m,bosse.outputs['Normal'],p.inputs['Normal'])


def preparer(largeur,hauteur,pixels,echantillons=96,origine=(0.,0.)):
    """Scène neuve, caméra orthographique : 1 unité Blender = 1 point de maquette."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    s.cycles.samples=echantillons
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.012
    s.cycles.use_denoising=False
    s.cycles.max_bounces=6
    s.cycles.filter_width=1.2
    s.render.film_transparent=True
    s.render.resolution_x=pixels
    s.render.resolution_y=int(round(pixels*hauteur/largeur))
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGBA'
    s.render.image_settings.color_depth='16'
    s.view_settings.view_transform='Standard'
    cam=bpy.data.cameras.new('Vue')
    cam.type='ORTHO'
    cam.ortho_scale=max(largeur,hauteur)
    cam.clip_end=4000
    o=bpy.data.objects.new('Vue',cam)
    o.location=(origine[0]+largeur/2,-(origine[1]+hauteur/2),900)
    s.collection.objects.link(o)
    s.camera=o
    monde=bpy.data.worlds.new('Studio')
    s.world=monde
    monde.use_nodes=True
    n=monde.node_tree.nodes
    n.clear()
    sortie=n.new('ShaderNodeOutputWorld')
    fond=n.new('ShaderNodeBackground')
    rampe=n.new('ShaderNodeValToRGB')
    coord=n.new('ShaderNodeTexCoord')
    separer=n.new('ShaderNodeSeparateXYZ')
    borne=n.new('ShaderNodeMapRange')
    _entree(borne,'From Min',-1.)
    L=monde.node_tree.links
    L.new(coord.outputs['Generated'],separer.inputs[0])
    L.new(separer.outputs['Z'],borne.inputs['Value'])
    L.new(borne.outputs['Result'],rampe.inputs['Fac'])
    L.new(rampe.outputs['Color'],fond.inputs['Color'])
    L.new(fond.outputs[0],sortie.inputs[0])
    e=rampe.color_ramp.elements
    e[0].position,e[0].color=0.,(.34,.20,.12,1.)
    e[1].position,e[1].color=1.,(.52,.49,.45,1.)
    for pos,c in ((.36,(.09,.05,.032,1.)),(.50,(.02,.018,.022,1.)),(.66,(.13,.115,.11,1.)),(.86,(.36,.335,.30,1.))):
        x=e.new(pos);x.color=c
    centre=(o.location.x,o.location.y,0.)
    def panneau(nom,direction,taille,energie,couleur):
        l=bpy.data.lights.new(nom,'AREA')
        l.shape='RECTANGLE'
        l.size,l.size_y=taille
        l.energy=energie*1e6
        l.color=couleur
        ob=bpy.data.objects.new(nom,l)
        d=1500.
        k=math.sqrt(sum(v*v for v in direction))
        ob.location=[c+v/k*d for c,v in zip(centre,direction)]
        from mathutils import Vector
        ob.rotation_euler=(Vector(centre)-ob.location).to_track_quat('-Z','Y').to_euler()
        ob.visible_camera=False
        s.collection.objects.link(ob)
    panneau('Clef',(-.75,1.05,1.05),(1500,520),19.,(1.,.95,.86))
    panneau('Contre',(1.2,-.35,.62),(360,1300),6.5,(.80,.92,1.))
    panneau('Bas',(-.2,-1.3,.5),(1500,220),4.6,(1.,.70,.42))
    return s


class Atelier:
    """Fabrique les pièces d'une planche."""
    def __init__(self,scene,graine=7):
        self.s=scene
        self.alea=random.Random(graine)
        self.or_,p=matiere('Or',Metallic=1.,Roughness=.24)
        _usure(self.or_,p,(.95,.60,.27),(.17,.070,.024),5.5,.16,.10)
        self.bronze,p=matiere('Bronze',Metallic=1.,Roughness=.36)
        _usure(self.bronze,p,(.60,.34,.145),(.09,.038,.015),6.,.18,.16)
        self.or_pale,p=matiere('OrPale',Metallic=1.,Roughness=.20)
        _usure(self.or_pale,p,(1.,.79,.49),(.42,.21,.085),4.,.2,.06)
        self.jade,p=matiere('Jade',**{'Base Color':(.075,.40,.265,1.),'Roughness':.17,'Subsurface Weight':.45,
            'Subsurface Radius':(1.2,3.2,2.2),'Subsurface Scale':1.6,'Coat Weight':1.,'Coat Roughness':.05})
        self._veines(self.jade,p,(.045,.30,.20),(.27,.69,.52),.16)
        self.soie,p=matiere('Soie',**{'Base Color':(.72,.41,.15,1.),'Roughness':.42,'Metallic':.55,'Sheen Weight':.3})
        self.soie_jade,p=matiere('SoieJade',**{'Base Color':(.085,.45,.33,1.),'Roughness':.42,'Sheen Weight':.7,
            'Sheen Tint':(.5,1.,.85,1.),'Coat Weight':.25})
        self.nacre,p=matiere('Nacre',**{'Roughness':.22,'Coat Weight':1.,'Coat Roughness':.06,'Metallic':.45})
        self._irise(self.nacre,p)
        self.laque,p=matiere('Laque',**{'Base Color':(.0035,.009,.012,1.),'Roughness':.55,'Specular IOR Level':.06})
        self.or_titre,p=matiere('OrTitre',Metallic=1.,Roughness=.23)
        _usure(self.or_titre,p,(1.,.71,.37),(.30,.13,.045),4.,.2,.04,bombe=.95)
        self.or_plein,p=matiere('OrPlein',Metallic=1.,Roughness=.26)
        _usure(self.or_plein,p,(1.,.68,.33),(.20,.085,.03),3.2,.3,.05,bombe=.85)
        self.ivoire,p=matiere('Ivoire',**{'Base Color':(.80,.70,.52,1.),'Roughness':.4})
        self.eau,p=matiere('Eau',**{'Roughness':.2,'Coat Weight':1.,'Coat Roughness':.05})
        self._veines(self.eau,p,(.022,.13,.16),(.16,.55,.52),.07)

    def _veines(self,m,p,a,b,echelle):
        n=m.node_tree.nodes
        geo=n.new('ShaderNodeNewGeometry')
        bruit=n.new('ShaderNodeTexNoise')
        _entree(bruit,'Scale',echelle);_entree(bruit,'Detail',7.);_entree(bruit,'Distortion',1.6)
        r=n.new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].position,r.color_ramp.elements[0].color=.33,(*a,1.)
        r.color_ramp.elements[1].position,r.color_ramp.elements[1].color=.70,(*b,1.)
        _lien(m,geo.outputs['Position'],bruit.inputs['Vector'])
        _lien(m,bruit.outputs['Fac'],r.inputs['Fac'])
        _lien(m,r.outputs['Color'],p.inputs['Base Color'])

    def _irise(self,m,p):
        n=m.node_tree.nodes
        geo=n.new('ShaderNodeNewGeometry')
        etirer=n.new('ShaderNodeMapping')
        _entree(etirer,'Rotation',(0.,0.,math.radians(-28)))
        _entree(etirer,'Scale',(.55,1.9,1.))
        bruit=n.new('ShaderNodeTexNoise')
        _entree(bruit,'Scale',.046);_entree(bruit,'Detail',3.);_entree(bruit,'Distortion',2.2)
        r=n.new('ShaderNodeValToRGB')
        r.color_ramp.interpolation='B_SPLINE'
        e=r.color_ramp.elements
        e[0].position,e[0].color=.26,(.035,.17,.21,1.)
        e[1].position,e[1].color=.76,(.30,.17,.25,1.)
        for pos,c in ((.37,(.13,.33,.33,1.)),(.45,(.52,.55,.46,1.)),(.52,(.17,.31,.44,1.)),(.60,(.50,.42,.44,1.)),(.68,(.20,.24,.38,1.))):
            x=e.new(pos);x.color=c
        vague=n.new('ShaderNodeBump')
        _entree(vague,'Strength',.55);_entree(vague,'Distance',5.)
        _lien(m,geo.outputs['Position'],etirer.inputs['Vector'])
        _lien(m,etirer.outputs['Vector'],bruit.inputs['Vector'])
        _lien(m,bruit.outputs['Fac'],r.inputs['Fac'])
        _lien(m,r.outputs['Color'],p.inputs['Base Color'])
        _lien(m,bruit.outputs['Fac'],vague.inputs['Height'])
        _lien(m,vague.outputs['Normal'],p.inputs['Normal'])
        _lien(m,vague.outputs['Normal'],p.inputs['Coat Normal'])

    def _objet(self,nom,donnees,mat):
        o=bpy.data.objects.new(nom,donnees)
        donnees.materials.append(mat)
        self.s.collection.objects.link(o)
        return o

    def tube(self,points,rayon,mat=None,z=0.,pas=2.2,aplati=.8,ferme=False,hauteur=None):
        """Fil d'or d'épaisseur variable. `rayon` : nombre ou profil ((position, rayon), …)."""
        q=repartir(points,pas)
        if ferme and math.hypot(q[0][0]-q[-1][0],q[0][1]-q[-1][1])<1e-3:q=q[:-1]
        c=bpy.data.curves.new('Fil','CURVE')
        c.dimensions='3D'
        c.bevel_depth=1.
        c.bevel_resolution=5
        c.use_fill_caps=True
        c.twist_mode='Z_UP'
        sp=c.splines.new('POLY')
        sp.points.add(len(q)-1)
        n=len(q)
        for i,(x,y) in enumerate(q):
            t=i/max(1,n-1)
            r=profil(rayon,t) if isinstance(rayon,(tuple,list)) else rayon
            h=(profil(hauteur,t) if isinstance(hauteur,(tuple,list)) else hauteur) or 0.
            sp.points[i].co=(x,-y,(z+h)/aplati,1.)
            sp.points[i].radius=max(.03,r)
        sp.use_cyclic_u=ferme
        sp.use_smooth=True
        o=self._objet('Fil',c,mat or self.or_)
        o.scale=(1,1,aplati)
        return o

    def natte(self,points,rayon,brins=3,ecart=2.,mat=None,z=0.,torsion=0.):
        """Plusieurs fils parallèles qui se rejoignent aux pointes."""
        from traces import decaler
        q=repartir(points,2.4)
        for i in range(brins):
            u=(i-(brins-1)/2)
            def decal(t,u=u,i=i):
                fuseau=math.sin(math.pi*min(1.,max(0.,t)))**.62
                return ecart*fuseau*(u*math.cos(torsion*math.pi*t)+.35*math.sin(torsion*math.pi*t*2+i))
            cle=rayon if isinstance(rayon,(tuple,list)) else ((0.,.15),(.2,rayon),(.8,rayon),(1.,.15))
            self.tube(decaler(q,decal),tuple((a,b*(1.-.13*abs(u))) for a,b in cle),mat,z=z+.5*(1-abs(u)),aplati=.85)

    def surface(self,contour,mat,z=0.,epaisseur=1.2,biseau=.8,bombe=0.):
        """Pièce pleine, à chant biseauté, découpée selon un contour fermé."""
        q=repartir(contour,2.)
        if math.hypot(q[0][0]-q[-1][0],q[0][1]-q[-1][1])<1e-3:q=q[:-1]
        c=bpy.data.curves.new('Plaque','CURVE')
        c.dimensions='2D'
        c.fill_mode='BOTH'
        c.extrude=epaisseur/2
        c.bevel_depth=biseau
        c.bevel_resolution=3
        c.offset=-biseau
        sp=c.splines.new('POLY')
        sp.points.add(len(q)-1)
        for i,(x,y) in enumerate(q):sp.points[i].co=(x,-y,0.,1.)
        sp.use_cyclic_u=True
        o=self._objet('Plaque',c,mat)
        o.location.z=z
        return o

    def gemme(self,cx,cy,r,mat=None,z=0.,etire=1.):
        bm=bmesh.new()
        bmesh.ops.create_uvsphere(bm,u_segments=48,v_segments=28,radius=r)
        me=bpy.data.meshes.new('Perle')
        for f in bm.faces:f.smooth=True
        bm.to_mesh(me);bm.free()
        o=self._objet('Perle',me,mat or self.jade)
        o.location=(cx,-cy,z)
        o.scale=(1,etire,1)
        return o

    def anneau(self,cx,cy,r,tube,mat=None,z=0.,aplati=.8):
        n=max(64,int(r*4))
        from traces import cercle
        return self.tube(cercle(cx,cy,r,n),tube,mat,z=z,pas=2*math.pi*r/n,aplati=aplati,ferme=True)

    def etoile(self,cx,cy,rayons,creux,mat=None,z=0.,pente=27.,tourne=0.):
        """Rose des vents à facettes : une face claire, une face sombre par branche."""
        bm=bmesh.new()
        n=len(rayons)
        haut=creux*math.sin(math.pi/n)*math.tan(math.radians(pente))
        sommet=bm.verts.new((cx,-cy,z+haut))
        tour=[]
        for i,r in enumerate(rayons):
            a=math.radians(90+tourne-360*i/n)
            b=math.radians(90+tourne-360*(i+.5)/n)
            p=bm.verts.new((cx+r*math.cos(a),-cy+r*math.sin(a),z))
            q=bm.verts.new((cx+creux*math.cos(b),-cy+creux*math.sin(b),z))
            tour+=[p,q]
        for i in range(len(tour)):
            bm.faces.new((sommet,tour[(i+1)%len(tour)],tour[i]))
        bm.normal_update()
        for f in bm.faces:
            if f.normal.z<0:f.normal_flip()
        bm.normal_update()
        me=bpy.data.meshes.new('Etoile')
        bm.to_mesh(me);bm.free()
        return self._objet('Etoile',me,mat or self.or_pale)

    def losange(self,cx,cy,w,h,mat=None,z=0.,pente=20.):
        return self.etoile(cx,cy,(h,w,h,w),w*h/math.hypot(w,h)*.92,mat,z,pente)

    def pompon(self,cx,cy,longueur,largeur,mat=None,tete=None,z=0.,fils=54):
        """Gland de soie : une tête d'or, une ligature et des fils qui tombent."""
        mat=mat or self.soie
        r=largeur/2
        self.gemme(cx,cy+r*.62,r*.66,tete or self.or_,z,1.15)
        for k in range(3):self.anneau_plat(cx,cy+r*1.45+k*r*.30,r*(.52+.05*k),r*.17,tete or self.or_,z)
        haut=cy+r*1.75
        for i in range(fils):
            u=(i+.5)/fils*2-1
            u+=self.alea.uniform(-.02,.02)
            bas=cy+longueur-self.alea.uniform(0,longueur*.05)-abs(u)**3*longueur*.05
            x0=cx+u*r*.50
            x1=cx+u*r*(1.02+self.alea.uniform(-.05,.05))
            prof=math.sqrt(max(0.,1-u*u))*r*.85
            pts=[(x0,haut),(x0+(x1-x0)*.62,haut+(bas-haut)*.22),(x0+(x1-x0)*.93,haut+(bas-haut)*.6),(x1,bas)]
            from traces import chemin
            d='M%.3f %.3f C%.3f %.3f %.3f %.3f %.3f %.3f'%(*pts[0],*pts[1],*pts[2],*pts[3])
            e=r*.075*self.alea.uniform(.8,1.25)
            self.tube(chemin(d,14),((0.,e),(.85,e*1.15),(1.,e*.45)),mat,z=z+prof-(r*.4 if i%3==0 else 0),pas=2.5,aplati=1.)

    def lettres(self,texte,police,cx,base,taille,mat=None,z=0.,relief=1.1,biseau=.7,interlettre=1.):
        """Inscription en relief. `base` est la ligne de base, `taille` le corps en points."""
        c=bpy.data.curves.new('Texte','FONT')
        c.font=bpy.data.fonts.load(str(police),check_existing=True)
        c.body=texte
        c.size=taille
        c.align_x='CENTER'
        c.space_character=interlettre
        c.extrude=relief
        c.bevel_depth=biseau
        c.bevel_resolution=3
        c.offset=-biseau*.55
        o=self._objet('Texte',c,mat or self.or_pale)
        o.location=(cx,-base,z)
        return o

    def anneau_plat(self,cx,cy,rx,ep,mat,z):
        from traces import chemin
        self.tube([(cx-rx,cy),(cx-rx*.5,cy+ep*.35),(cx,cy+ep*.45),(cx+rx*.5,cy+ep*.35),(cx+rx,cy)],
                  ((0.,ep*.6),(.5,ep),(1.,ep*.6)),mat,z=z+rx*.72,pas=.8,aplati=1.)

    def rendre(self,fichier):
        self.s.render.filepath=str(fichier)
        bpy.ops.render.render(write_still=True)
