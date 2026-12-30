"""Oréa • construit l'interface dans l'éditeur : textures, polices, matières et Widget Blueprints.

Hors partie, dans Unreal :
    import interface_unreal;interface_unreal.construire()

La source est le dossier interface/ voisin : textures/, polices/, matieres/ et, sur le poste
seulement, portraits/ (rendus de modèles sous licence, jamais publiés). La mise en page vient de
runtime/orea_maquette.py : la changer puis relancer suffit, les écrans sont vidés et refaits sur
place. Le travail avance par petits pas entre deux images de l'éditeur, puis écrit
Saved/Automation/Interface.json.
"""
import json
from pathlib import Path
import time
import traceback

import unreal as u
import orea_hud as hud
import orea_maquette as mq
from orea_voies import VOIES

SOURCE=Path(__file__).resolve().parent/'interface'
DOSSIER='/Game/Orea/Interface'
TOUT=('textures','polices','matieres','ecrans')
POLICES={'corps':('F_Alegreya_Medium','Alegreya-Medium.ttf'),'gras':('F_Alegreya_Bold','Alegreya-Bold.ttf'),
         'italique':('F_Alegreya_Italic','Alegreya-Italic.ttf'),'titre':('F_Cinzel','Cinzel-SemiBold.ttf')}
# Entrées de chaque matière : UV et Temps sont fournis par le moteur, le reste par la vue du jeu.
MATIERES={
    'Vie':dict(temps=True,scalaires=dict(Vie=1.,Traine=1.,Alerte=0.,Choc=0.,Soin=0.)),
    'Medaillon':dict(couleur=('Image','EmblemeVoie'),scalaires=dict(Recharge=0.,Eclat=0.,Gris=0.)),
    'Carte':dict(temps=True,textures=dict(Plan='Plan',Fleche='Fleche'),
                 vecteurs=dict(Centre=(.5,.5,hud.PORTEE/hud.PLAN[2]),Caps=(0.,0.,0.),Repere=(0.,0.,0.)))}
U,E,M=mq.UNITES,u.EditorAssetLibrary,u.MaterialEditingLibrary
INVISIBLE=u.SlateVisibility.HIT_TEST_INVISIBLE
HORIZONTAL={None:u.HorizontalAlignment.H_ALIGN_FILL,'gauche':u.HorizontalAlignment.H_ALIGN_LEFT,
            'centre':u.HorizontalAlignment.H_ALIGN_CENTER,'droite':u.HorizontalAlignment.H_ALIGN_RIGHT}
VERTICAL={None:u.VerticalAlignment.V_ALIGN_FILL,'haut':u.VerticalAlignment.V_ALIGN_TOP,
          'centre':u.VerticalAlignment.V_ALIGN_CENTER,'bas':u.VerticalAlignment.V_ALIGN_BOTTOM}
JUSTIFIE={None:u.TextJustify.LEFT,'gauche':u.TextJustify.LEFT,'centre':u.TextJustify.CENTER,'droite':u.TextJustify.RIGHT}

# Contenu montré dans l'éditeur de widgets. Le jeu le remplace dès sa première image.
EXEMPLE=('ORÉA    /    35 or    ·    0 maison','X  Pas du vent   •   L  Lame de vent   •   K  Voies',
         'Armurerie du quai    /    Lame de l’Aube','O    Examiner      B    Changer d’arme      I    Inventaire',
         '','Yin     10 / 10 PV',1.,'','')


def point(x,y):
    return u.Vector2D(x=x*U,y=y*U)


def marge(g,h,d,b):
    return u.Margin(left=g*U,top=h*U,right=d*U,bottom=b*U)


def couleur(hexa):
    return u.SlateColor(specified_color=u.LinearColor(*mq.lineaire(hexa)))


def exiger(ok,motif):
    if not ok:raise RuntimeError(motif)
    return ok


def charger(chemin):
    return exiger(u.load_asset(chemin),'Asset absent : '+chemin)


# Textures et polices ------------------------------------------------------------------------------
def importer(fichier,dossier,nom,fabrique=None):
    t=u.AssetImportTask()
    for k,v in dict(filename=str(fichier),destination_path=dossier,destination_name=nom,automated=True,
                    replace_existing=True,save=False).items():t.set_editor_property(k,v)
    if fabrique:t.set_editor_property('factory',fabrique)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return charger(f'{dossier}/{nom}')


def textures(source,r):
    """Compression BC7 et mips : nettes à 1080p comme en 4K, toujours prêtes en mémoire."""
    T=u.TextureCompressionSettings,u.TextureGroup,u.TextureMipGenSettings,u.TextureFilter,u.TextureAddress
    fichiers=sorted(source.glob('textures/T_UI_*.png'))+sorted(source.glob('portraits/T_UI_*.png'))
    exiger(fichiers,'Aucune texture dans '+str(source))
    for f in fichiers:
        t=importer(f,DOSSIER+'/Textures',f.stem)
        t.set_editor_properties(dict(compression_settings=T[0].TC_BC7,lod_group=T[1].TEXTUREGROUP_UI,srgb=True,
                                     mip_gen_settings=T[2].TMGS_SIMPLE_AVERAGE,filter=T[3].TF_TRILINEAR,never_stream=True,
                                     address_x=T[4].TA_CLAMP,address_y=T[4].TA_CLAMP))
        r['textures'][f.stem]=[t.blueprint_get_size_x(),t.blueprint_get_size_y()]
        yield


def polices(source,r):
    dossier=DOSSIER+'/Polices'
    for nom,fichier in POLICES.values():
        if not E.does_asset_exist(f'{dossier}/{nom}'):
            f=u.FontFileImportFactory()
            f.set_editor_property('batch_create_font_asset',u.BatchCreateFontAsset.YES)
            importer(source/'polices'/fichier,dossier,'FF'+nom[1:],f)
            exiger(E.rename_asset(f'{dossier}/FF{nom[1:]}_Font',f'{dossier}/{nom}'),'Police refusée : '+nom)
        r['polices'].append(charger(f'{dossier}/{nom}').get_name())
        yield


# Matières -----------------------------------------------------------------------------------------
def matiere(source,nom,d):
    """Un nœud HLSL lu dans matieres/, ses paramètres, puis couleur et opacité de l'interface."""
    dossier,titre=DOSSIER+'/Matieres','M_UI_'+nom
    chemin=f'{dossier}/{titre}'
    m=u.load_asset(chemin) if E.does_asset_exist(chemin) else u.AssetToolsHelpers.get_asset_tools().create_asset(
        titre,dossier,u.Material,u.MaterialFactoryNew())
    exiger(m,'Matière refusée : '+titre)
    M.delete_all_material_expressions(m)
    m.set_editor_property('material_domain',u.MaterialDomain.MD_UI)
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
    def neuf(classe,x,y,**p):
        n=exiger(M.create_material_expression(m,classe,x,y),'Nœud refusé : '+titre)
        for k,v in p.items():n.set_editor_property(k,v)
        return n
    image=lambda t:charger(f'{DOSSIER}/Textures/T_UI_{t}')
    entrees=[('UV',neuf(u.MaterialExpressionTextureCoordinate,-900,-300),'')]
    if d.get('temps'):entrees.append(('Temps',neuf(u.MaterialExpressionTime,-900,-200),''))
    if d.get('couleur'):
        cle,t=d['couleur']
        entrees.append(('Couleur',neuf(u.MaterialExpressionTextureSampleParameter2D,-1100,-100,parameter_name=cle,texture=image(t),
                                       sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR),'RGB'))
    for i,(cle,v) in enumerate(d.get('scalaires',{}).items()):
        entrees.append((cle,neuf(u.MaterialExpressionScalarParameter,-900,100+i*90,parameter_name=cle,default_value=v),''))
    for i,(cle,v) in enumerate(d.get('vecteurs',{}).items()):
        entrees.append((cle,neuf(u.MaterialExpressionVectorParameter,-900,100+i*220,parameter_name=cle,default_value=u.LinearColor(*v,1.)),'RGB'))
    for i,(cle,t) in enumerate(d.get('textures',{}).items()):
        entrees.append((cle,neuf(u.MaterialExpressionTextureObjectParameter,-1200,100+i*260,parameter_name=cle,texture=image(t),
                                 sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR),''))
    code=(source/'matieres'/(nom+'.hlsl')).read_text(encoding='utf-8')
    c=neuf(u.MaterialExpressionCustom,-420,0,description='Oréa '+nom,output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,code=code)
    liste=[]
    for cle,_,_ in entrees:
        e=u.CustomInput()
        e.set_editor_property('input_name',cle)
        liste.append(e)
    c.set_editor_property('inputs',liste)
    for cle,n,sortie in entrees:exiger(M.connect_material_expressions(n,sortie,c,cle),f'Lien refusé : {titre} {cle}')
    for y,canaux,but in ((-60,'rgb',u.MaterialProperty.MP_EMISSIVE_COLOR),(90,'a',u.MaterialProperty.MP_OPACITY)):
        k=neuf(u.MaterialExpressionComponentMask,-140,y,**{x:x in canaux for x in 'rgba'})
        exiger(M.connect_material_expressions(c,'',k,'') and M.connect_material_property(k,'',but),'Sortie refusée : '+titre)
    fautes=[str(x) for x in M.recompile_material(m)]
    exiger(not fautes,titre+' : '+' | '.join(fautes))
    s=M.get_statistics(m)
    return {k:s.get_editor_property(k) for k in ('num_pixel_shader_instructions','num_pixel_texture_samples')}


def matieres(source,r):
    if not E.does_asset_exist(DOSSIER+'/Textures/T_UI_Plan'):raise RuntimeError('Plan du quai absent : textures/T_UI_Plan.png')
    for nom,d in MATIERES.items():
        r['matieres'][nom]=matiere(source,nom,d)
        yield


# Widget Blueprints --------------------------------------------------------------------------------
class Ecran:
    """Traduit un arbre de la maquette en widgets. Une unité de la maquette vaut 1,25 unité UMG."""
    CLASSES={k:getattr(u,k) for k in ('CanvasPanel','Overlay','Border','HorizontalBox','VerticalBox','SizeBox','ScaleBox','Image','TextBlock')}

    def __init__(self,nom,arbre,exemple):
        self.s=u.get_editor_subsystem(u.WidgetBlueprintEditorSubsystem)
        chemin=f'{DOSSIER}/{nom}'
        self.nom,self.arbre,self.exemple=nom,arbre,exemple
        self.bp=exiger(u.load_asset(chemin) if E.does_asset_exist(chemin) else
                       self.s.create_widget_blueprint(DOSSIER,nom,u.UserWidget),'Écran refusé : '+nom)
        self.pilotes=hud.pilotes()[nom]
        self.polices={k:charger(f'{DOSSIER}/Polices/{n}') for k,(n,_) in POLICES.items()}
        self.nombre=0
        for i in self.s.get_widgets(self.bp).widgets:
            if not i.parent and not i.named_slot_host:
                exiger(self.s.remove_widget(self.bp,i.widget),'Écran non vidé : '+nom)
                break

    def ajouter(self,classe,nom,hote):
        w=self.s.create_and_add_widget(self.bp,classe,nom,hote).widget
        exiger(w and w.get_name()==nom,'Élément refusé : '+nom)
        w.set_visibility(INVISIBLE)
        self.s.toggle_widget_as_variable(self.bp,w,nom in self.pilotes,False)
        self.nombre+=1
        return w

    def poser(self,n,parent=None,hote=None):
        nom,genre=n['nom'],n['type']
        dehors=None
        if genre=='Border' and n.get('mini'):
            # Une taille minimale demande une boîte autour du cadre : elle porte le nom que le jeu pilote.
            dehors=self.ajouter(u.SizeBox,nom,hote)
            dehors.set_min_desired_width(n['mini'][0]*U)
            dehors.set_min_desired_height(n['mini'][1]*U)
            w=self.ajouter(u.Border,nom+'Cadre',dehors)
        else:w=self.ajouter(self.CLASSES[genre],nom,hote)
        regler=getattr(self,'_'+genre.lower(),None)
        if regler:regler(w,n)
        if hote:self.fente(dehors or w,n,parent)
        vu=self.exemple.get((nom,'visible'),True)
        if vu is not True:(dehors or w).set_visibility(u.SlateVisibility.HIDDEN if vu=='place' else u.SlateVisibility.COLLAPSED)
        yield
        for e in n.get('enfants',()):yield from self.poser(e,n,w)

    def fente(self,w,n,parent):
        """Place de l'élément dans son parent."""
        s=w.slot
        if isinstance(s,u.CanvasPanelSlot):
            x,y=mq.place(n,parent)
            a=u.Vector2D(*n.get('ancre',(0.,0.)))
            s.set_anchors(u.Anchors(minimum=a,maximum=a))
            s.set_alignment(u.Vector2D(*n.get('pivot',(0.,0.))))
            s.set_position(point(x,y))
            s.set_auto_size(bool(n.get('auto')))
            if not n.get('auto'):s.set_size(point(n['l'],n['h']))
            return
        r=n.get('retrait',(0.,)*4)
        if isinstance(s,u.BorderSlot):r=[a+b for a,b in zip(r,parent.get('marge',(0.,)*4))]
        s.set_padding(marge(*r))
        s.set_horizontal_alignment(HORIZONTAL[n.get('halign')])
        s.set_vertical_alignment(VERTICAL[n.get('valign')])
        if isinstance(s,(u.HorizontalBoxSlot,u.VerticalBoxSlot)):
            part=n.get('remplir')
            s.set_size(u.SlateChildSize(value=part or 1.,size_rule=u.SlateSizeRule.FILL if part else u.SlateSizeRule.AUTOMATIC))

    @staticmethod
    def brosse(objet,taille,genre=u.SlateBrushDrawType.IMAGE,coins=None,teinte=None):
        b=u.SlateBrush()
        if objet:b.set_editor_property('resource_object',objet)
        t=b.get_editor_property('image_size')
        t.x,t.y=taille[0]*U,taille[1]*U
        b.set_editor_property('image_size',t)
        b.set_editor_property('draw_as',genre)
        if coins:b.set_editor_property('margin',u.Margin(left=coins[0],top=coins[1],right=coins[2],bottom=coins[3]))
        if teinte:b.set_editor_property('tint_color',u.SlateColor(specified_color=u.LinearColor(*teinte)))
        return b

    def texture(self,nom):
        return charger(nom if nom[0]=='/' else f'{DOSSIER}/Textures/T_UI_{nom}')

    def _image(self,w,n):
        taille=(n['l'],n['h'])
        if n.get('materiau'):w.set_brush(self.brosse(charger(f'{DOSSIER}/Matieres/M_UI_{n["materiau"]}'),taille))
        else:w.set_brush(self.brosse(self.texture(self.exemple.get((n['nom'],'image')) or n['texture']),taille))
        teinte=self.exemple.get((n['nom'],'teinte'),n.get('teinte'))
        if teinte:w.set_color_and_opacity(u.LinearColor(*teinte[:3],teinte[3] if len(teinte)>3 else 1.))
        if n.get('miroir'):w.set_render_scale(u.Vector2D(-1.,1.))

    def _border(self,w,n):
        if n.get('texture'):w.set_brush(self.brosse(self.texture(n['texture']),n['taille'],u.SlateBrushDrawType.BOX,n['decoupe']))
        else:w.set_brush(self.brosse(None,(8.,8.),teinte=n['teinte']))
        w.set_padding(marge(*n.get('marge',(0.,)*4)))

    def _sizebox(self,w,n):
        if n.get('large'):w.set_width_override(n['large']*U)
        if n.get('haut'):w.set_height_override(n['haut']*U)

    def _scalebox(self,w,n):
        w.set_stretch(u.Stretch.SCALE_TO_FIT)
        w.set_stretch_direction(u.StretchDirection.DOWN_ONLY)

    def _textblock(self,w,n):
        f=u.SlateFontInfo()
        f.set_editor_property('font_object',self.polices[n['police']])
        f.set_editor_property('size',n['corps']*mq.POLICE)
        w.set_font(f)
        w.set_text(self.exemple.get((n['nom'],'texte'),n['contenu']))
        w.set_color_and_opacity(couleur(self.exemple.get((n['nom'],'couleur'),n['couleur'])))
        w.set_editor_property('justification',JUSTIFIE[n.get('aligne')])
        if n.get('ombre',True):
            x,y,a=mq.OMBRE
            w.set_shadow_offset(point(x,y))
            w.set_shadow_color_and_opacity(u.LinearColor(0.,0.,0.,a))
        if n.get('largeur'):w.set_editor_property('wrap_text_at',n['largeur']*U)
        if n.get('abrege'):w.set_text_overflow_policy(u.TextOverflowPolicy.ELLIPSIS)

    def compiler(self):
        exiger(self.s.compile_widget_blueprint(self.bp),'Compilation refusée : '+self.nom)
        noms={str(i.widget_name) for i in self.s.get_widgets(self.bp).widgets if i.is_variable}
        exiger(noms==self.pilotes,f'{self.nom} : variables inattendues {sorted(noms^self.pilotes)[:12]}')


def apercu(e,dossier):
    """Image de l'écran telle que la montre l'éditeur de widgets, pour un premier coup d'œil."""
    d=u.get_default_object(u.load_class(None,f'{DOSSIER}/{e.nom}.{e.nom}_C'))
    d.set_editor_property('design_size_mode',u.DesignPreviewSizeMode.CUSTOM)
    d.set_editor_property('design_time_size',point(mq.LARGEUR,mq.HAUTEUR))
    dossier.mkdir(parents=True,exist_ok=True)
    f=dossier/(e.nom+'.png')
    return str(f) if e.s.export_widget_preview_to_png(e.bp,str(f)) else ''


def ecrans(source,r):
    saved=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
    exemples={'WBP_Exploration':hud.etat(hud.composer('exploration',EXEMPLE,None,'armurerie'),voie='Yin'),
              'WBP_ChoixVoie':hud.etat_voies(next(iter(VOIES)))}
    for nom,arbre in mq.ECRANS.items():
        e=Ecran(nom,arbre,exemples[nom])
        yield from e.poser(arbre)
        e.compiler()
        yield
        r['ecrans'][nom]=dict(elements=e.nombre,variables=len(e.pilotes),apercu=apercu(e,saved/'Screenshots'/'interface'))
        yield


# Déroulement --------------------------------------------------------------------------------------
def construire(source=SOURCE,quoi=TOUT):
    niveau=u.get_editor_subsystem(u.LevelEditorSubsystem)
    exiger(not niveau.is_in_play_in_editor(),'Arrêter la partie avant de construire l’interface')
    source=Path(source)
    rapport=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'Automation'/'Interface.json'
    rapport.parent.mkdir(parents=True,exist_ok=True)
    r=dict(statut='En cours',textures={},polices=[],matieres={},ecrans={})
    ecrire=lambda:rapport.write_text(json.dumps(r,ensure_ascii=False,indent=1),encoding='utf-8')
    ecrire()
    def travail():
        for x in quoi:yield from globals()[x](source,r)
        exiger(E.save_directory(DOSSIER,only_if_is_dirty=True,recursive=True),'Enregistrement refusé')
    suite=travail()
    e=dict(debut=time.monotonic(),occupe=False)
    def pas(dt):
        # Une fenêtre de progression fait tourner l'éditeur pendant un import : ne pas y rentrer deux fois.
        if e['occupe']:return
        e['occupe']=True
        fin=time.perf_counter()+.15
        try:
            while time.perf_counter()<fin:next(suite)
        except StopIteration:finir('Réussi')
        except Exception:
            r['motif']=traceback.format_exc()
            finir('Échec')
        finally:e['occupe']=False
    def finir(statut):
        u.unregister_slate_post_tick_callback(poignee)
        r['statut']=statut
        r['duree_s']=round(time.monotonic()-e['debut'],1)
        ecrire()
        u.log(f'Oréa • interface • {statut} • {r["duree_s"]} s')
    poignee=u.register_slate_post_tick_callback(pas)
