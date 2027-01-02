"""Oréa | Les finitions d'une maison assemblée : peintures, étoffes et lumière, changées sur place, sans toucher aux fichiers du jeu.

Une maison d'origine est un seul corps sculpté, que orea_deco reteinte couleur par couleur. La Sauge 07 est un assemblage : chaque pièce qui change
porte l'étiquette Finitions=Volet+Croisee, et la variante d'une matière a le même nom, suivi de _Aurore ou de _Crepuscule.
Les lanternes de la rue (étiquette Bati) restent allumées : la lumière choisie ne règle que le dedans."""
import unreal as u

SUFFIXES=('','_Aurore','_Crepuscule')
# Une lampe du dedans, puis un feu : (part de son intensité, teinte linéaire ou None pour garder la sienne).
LAMPES=((0.,None),(1.,None),(.75,(.34,.56,1.)))
FEUX=((.35,None),(1.,None),(.55,None))

def etiquettes(c):
    return [str(t) for t in c.get_editor_property('component_tags')]

def souche(nom):
    """MI_Sauge07_Volet_Dehors_Aurore -> MI_Sauge07_Volet_Dehors."""
    for s in SUFFIXES[1:]:
        nom=nom.removesuffix(s)
    return nom

def habille(maison,style):
    """Passe chaque matière concernée à la variante choisie. Rend le nombre de matières changées."""
    n=0
    for c in maison.get_components_by_class(u.StaticMeshComponent):
        voulues=next((t[10:].split('+') for t in etiquettes(c) if t.startswith('Finitions=')),())
        if not voulues:continue
        for i in range(c.get_num_materials()):
            mat=c.get_material(i)
            if not mat or not mat.get_name().startswith('MI_Sauge07_'):continue
            base=souche(mat.get_name())
            if base.split('_')[2] not in voulues or mat.get_name()==base+SUFFIXES[style]:continue
            neuve=u.load_asset(mat.get_path_name().rsplit('/',1)[0]+'/'+base+SUFFIXES[style])
            if neuve:
                c.set_material(i,neuve)
                n+=1
            else:u.log_warning('Atelier • matière absente : '+base+SUFFIXES[style])
    return n

def eclaire(maison,index,origine):
    """Règle les lampes et les feux du dedans. `origine` garde, d'un appel à l'autre, l'intensité et la teinte posées dans le niveau."""
    for c in maison.get_components_by_class(u.PointLightComponent):
        tags=etiquettes(c)
        if 'Lumiere' not in tags or 'Bati' in tags:continue
        cle=c.get_path_name()
        if cle not in origine:origine[cle]=(c.get_editor_property('intensity'),c.get_light_color())
        force,teinte=origine[cle]
        part,ton=(FEUX if 'Feu' in tags else LAMPES)[index]
        c.set_light_color(u.LinearColor(*ton,1.) if ton else teinte,True)
        c.set_intensity(force*part)
