"""Oréa | Atelier du logis. Aucune écriture d'asset et aucune commande éditeur.

Le niveau contient un pool de meubles mobiles, une caméra et un aperçu dédiés.
Tout changement définitif passe par les commandes du profil, jamais par les
transformations du fantôme. Les points d'ancrage sont exprimés en mètres.
"""
import math
import string
import traceback
import unreal as u
from orea_rules import HOUSES
import orea_finitions
from orea_mobilier import (CATALOG,ROOM,BATI,MAX_ITEMS,FAMILLES,LIGHTS,STYLES,
                           candidate,plafond,validate,revised,lift,search,Box,box,overlaps,child_of)

KEYS=(*string.ascii_uppercase,'Up','Down','Left','Right','Tab','Enter','BackSpace',
      'LeftShift','RightShift','MouseScrollUp','MouseScrollDown')
THEMES=({}, {'sea':'wine','teal':'copper','blue':'wine','navy':'red','plank':'oak',
             'plank2':'plank','limestone':'sand','bark':'wood'},
            {'sea':'navy','teal':'blue','wine':'deep','blue':'navy','plank':'wood',
             'plank2':'bark','limestone':'pale','bark':'deep'})
PLAN=('I','II','III')

def clamp(v,lo,hi):
    return min(hi,max(lo,v))

def point(key,x,y,z):
    row=HOUSES[key]
    return u.Vector((row[1]+x)*100.,-(row[2]+y)*100.,(78.109+z)*100.)

class Atelier:
    def __init__(self,session):
        self.s=session
        self.game=session.game
        self.enabled=False
        self.pool=session.objects
        self.camera=self.pool.get('Meuble_Camera')
        self.ghost=self.pool.get('Meuble_Apercu')
        self.cache={}
        self.original={}
        self.light_defaults={}
        self.dressed={}
        self.camera_active=False
        self.key=None
        self.preview_mat=None
        self._hide(self.ghost)
        hearth=u.load_asset('/Game/Orea/Mat/M_BraiseNanite')
        for key in ROOM:
            house=self._house(key)
            if house and hearth:
                c=house.static_mesh_component
                for i,slot in enumerate(c.static_mesh.get_editor_property('static_materials')):
                    if str(slot.get_editor_property('material_slot_name')).removeprefix('M_') in ('flame','ember'):
                        c.set_material(i,hearth)
            self.refresh(key)

    def _house(self,key):
        """Le corps sculpté d'une maison d'origine, le seul qu'on reteinte. La Sauge 07 est un assemblage : rien à reteindre."""
        house=self.pool.get('Maison_'+key)
        sculpted=getattr(house,'static_mesh_component',None) is not None
        if house and sculpted!=(BATI[key]=='origine'):
            u.log_warning('Atelier • les murs de '+key+' ne sont pas ceux de orea_mobilier.BATI')
        return house if sculpted else None

    def mesh(self,kind):
        if kind not in self.cache:
            name=CATALOG[kind].asset
            self.cache[kind]=u.load_asset('/Game/Orea/Meubles/'+name+'/'+name)
        return self.cache[kind]

    def _dye(self,tone):
        tag='MI_'+tone
        if tag not in self.cache:
            relief='steel iron gold sun brass wood oak bark ivory deep blue sea red wine sand bone copper rock pale limestone plank plank2 roof navy tin shingle'.split()
            prefix='MI_Relief_' if tone in relief else 'MI_'
            self.cache[tag]=u.load_asset('/Game/Orea/Mat/'+prefix+tone)
        return self.cache[tag]

    @staticmethod
    def _hide(a):
        if a:
            a.set_actor_hidden_in_game(True)
            a.set_actor_enable_collision(False)

    def _actor(self,key,index):
        return self.pool.get('Meuble_'+key+'_'+str(index))

    def _color(self,c,style,house=None,ghost=False):
        if house and not style and house not in self.original:return
        slots=c.static_mesh.get_editor_property('static_materials')
        if house and house not in self.original:
            self.original[house]=[c.get_material(i) for i in range(len(slots))]
        for i,slot in enumerate(slots):
            tone=str(slot.get_editor_property('material_slot_name')).removeprefix('M_')
            # Le même acteur est réutilisé après un changement de plan. Toujours
            # retirer les anciennes substitutions, même si le nombre de slots varie.
            if ghost and self.preview_mat:
                mat=self.preview_mat
            else:
                tint=THEMES[style].get(tone)
                mat=self._dye(tint) if tint else None
                if not mat:
                    mat=self.original[house][i] if house else slot.get_editor_property('material_interface')
            if mat and c.get_material(i)!=mat:c.set_material(i,mat)

    def _place(self,a,key,item,items,style,ghost=False,force=True):
        if not a:return False
        kind=item['kind']
        mesh=self.mesh(kind)
        if not mesh:
            self._hide(a)
            return False
        c=a.static_mesh_component
        changed=c.static_mesh!=mesh
        if changed:
            if not c.set_static_mesh(mesh) and c.static_mesh!=mesh:return False
        if changed or force:
            self._color(c,style,ghost=ghost)
            solid=not ghost and kind not in ('tapis','lustre','banniere')
            a.set_actor_enable_collision(solid)
            if solid:
                c.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
                c.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
                c.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN,u.CollisionResponseType.ECR_BLOCK)
        p=point(key,item['x'],item['y'],item['z']+lift(item,items,key))
        r=u.Rotator(yaw=item['yaw'],pitch=0,roll=0)
        a.set_actor_location_and_rotation(p,r,False,True)
        a.set_actor_hidden_in_game(False)
        return True

    def _lighting(self,key,index):
        actor=self.pool.get('Ambiance_'+key)
        if not actor:return
        light=actor.get_component_by_class(u.PointLightComponent)
        if not light:return
        if key not in self.light_defaults:
            self.light_defaults[key]=light.get_editor_property('intensity')
        # Conserver les unités et le réglage de la lampe définis dans le niveau.
        strength=self.light_defaults[key] or 950.
        tone=((1.,.61,.28),(1.,.63,.32),(.39,.75,1.))[index]
        light.set_light_color(u.LinearColor(*tone,1.),False)
        light.set_intensity(strength*(0.,1.,.89)[index])

    def refresh(self,key):
        """Reconstruire uniquement les 12 emplacements de cette maison à partir du profil."""
        config=self.game.layout(key)
        items=config['items']
        style=config['style']
        for n in range(MAX_ITEMS):
            a=self._actor(key,n)
            if n<len(items):
                self._place(a,key,items[n],items,style)
            else:
                self._hide(a)
        house=self._house(key)
        if house:self._color(house.static_mesh_component,style,house=key)
        elif BATI[key]!='origine' and self.pool.get('Maison_'+key):       # un assemblage : ses pièces changent d'habit une par une
            look=style,config['light']
            if self.dressed.get(key,(0,1))!=look:
                orea_finitions.habille(self.pool['Maison_'+key],style)
                orea_finitions.eclaire(self.pool['Maison_'+key],config['light'],self.light_defaults)
                self.dressed[key]=look
        show=self.pool.get('Exemple_'+key)            # le décor de démonstration s'efface devant les meubles du propriétaire
        if show:
            owned=key in self.game.data['maisons']
            show.set_actor_hidden_in_game(owned)
            show.set_actor_enable_collision(not owned)
        self._lighting(key,config['light'])
        if self.enabled and key==self.key:self.config=config

    def deshabille(self,key):
        """Rend la maison comme la carte l'a posée : la partie suivante relit ses lampes et la croit dans son habit d'origine."""
        house=self.pool.get('Maison_'+key)
        if house and BATI[key]!='origine' and self.dressed.get(key,(0,1))!=(0,1):
            orea_finitions.habille(house,0)
            orea_finitions.eclaire(house,1,self.light_defaults)
        self.dressed.pop(key,None)

    def _start_view(self):
        if not self.camera:return
        self._position_camera()
        self.s.regarder(self.camera,.22)
        self.camera_active=True
        self.visible=self.s.pawn.mesh.is_visible()
        if self.visible:self.s.pawn.mesh.set_visibility(False,False)

    def _position_camera(self,dt=None):
        if not self.camera:return
        item=self.draft
        info=CATALOG[item['kind']]
        w,d=ROOM[self.key][:2]
        x=clamp(item['x']+self.panx,-w*.5+.5,w*.5-.5)
        y=clamp(item['y']+self.pany,.56,d-.56)
        z=item['z']+min(.88,info.hauteur*.45)+.11
        # Le mode haut reste sous les solives et sous la mezzanine. La caméra ne franchit pas le mur.
        angle=math.radians(self.angle)
        cx=clamp(x-self.distance*math.sin(angle),-w*.5+.44,w*.5-.44)
        cy=clamp(y-self.distance*math.cos(angle),.47,d-.47)
        cz=clamp(z+self.height,.35,min(plafond(self.key,cy),plafond(self.key,y)))
        if self.cam and dt is not None:
            t=1.-math.exp(-dt*12.)
            cx,cy,cz=[a+(b-a)*t for a,b in zip(self.cam,(cx,cy,cz))]
        self.cam=(cx,cy,cz)
        pitch=math.degrees(math.atan2(z-cz,max(.04,math.hypot(x-cx,y-cy))))
        yaw=math.degrees(math.atan2(cy-y,x-cx))
        self.camera.set_actor_location_and_rotation(point(self.key,cx,cy,cz),
            u.Rotator(yaw=yaw,pitch=pitch,roll=0),False,True)

    def _view(self,index):
        self.view=index%4
        self.angle,self.distance,self.height=((0.,3.55,1.92),(0.,.97,3.18),
                                              (-59.,2.86,1.24),(180.,2.87,1.26))[self.view]
        self.panx=self.pany=0.

    def open(self,key):
        if self.enabled or key not in self.game.data['maisons']:return False
        if not self.ghost or not self._actor(key,0):
            self.s.tell('Atelier indisponible dans cette propriété')
            return False
        self.key=key
        self.config=self.game.layout(key)
        self.plan=self.game.active(key)
        self.undo=[]
        self.redo=[]
        self.kind='table'
        self.index=None
        self.category=0
        self.query=''
        self.typing=False
        self.x=0.
        self.y=4.5
        self.yaw=0.
        self.clock=0.
        self.repeat=0.
        self.note=''
        self.until=0.
        self.cam=None
        self._view(0)
        self.enabled=True
        self.s.overview=False
        self.s.hidden=False
        self.s.confirm=None
        self.camera_active=False
        self.visible=False
        try:
            if not self.preview_mat:self.preview_mat=u.load_asset('/Game/Orea/Mat/M_Apercu')
            self.s.pawn.character_movement.stop_movement_immediately()
            self.s.figer(True)
            self._draft(force=True)
            self._start_view()
            self._render()
            return True
        except Exception:
            self.close()
            u.log_warning('OREA Atelier '+traceback.format_exc())
            self.s.tell('Atelier momentanément indisponible')
            return False

    def close(self):
        if not self.enabled:return
        self.enabled=False
        if self.camera_active:
            self.s.regarder(None,.22)
            if self.visible:self.s.pawn.mesh.set_visibility(True,False)
            self.camera_active=False
        self.s.figer(False)
        self._hide(self.ghost)
        self.refresh(self.key)
        if self.s.ui:self.s.ui.render(('',)*len(self.s.ui.rows))
        self.s.last_text=None
        self.s.refresh=0.
        self.s.tell('Atelier fermé   •   Plan '+PLAN[self.plan])

    def _say(self,text,duration=2.):
        self.note=text
        self.until=self.clock+duration

    def _clear_selection(self):
        if self.index is not None:
            self.index=None
            self.refresh(self.key)

    def _list(self):
        return search(self.query,FAMILLES[self.category],self.config['favorites'])

    def _browse(self,step=0):
        self._clear_selection()
        options=self._list()
        if options:
            position=options.index(self.kind) if self.kind in options else 0
            self.kind=options[(position+step)%len(options)]
        self._draft(force=True)

    def _select(self,step=1):
        items=self.config['items']
        if not items:
            self._say('Aucun meuble posé')
            return
        idx=(self.index+step)%len(items) if self.index is not None else (0 if step>0 else len(items)-1)
        self._clear_selection()
        self.index=idx
        self.category=0
        self.query=''
        chosen=items[idx]
        self.kind=chosen['kind']
        self.x,self.y,self.yaw=chosen['x'],chosen['y'],chosen['yaw']
        self._hide(self._actor(self.key,idx))
        self._draft(force=True,exact=True)

    def _check_player(self,items):
        # Le personnage reste dans la pièce pendant le changement de caméra.
        pos=self.s.pawn.get_actor_location()
        _,x,y,*_=HOUSES[self.key]
        player=Box(pos.x*.01-x,-pos.y*.01-y,.86,.86,0,0,1.94)
        for item in items:
            if item['kind'] not in ('tapis','lustre','banniere') and overlaps(player,box(item)):
                raise ValueError('Place du personnage')

    def _draft(self,force=False,exact=False):
        items=self.config['items']
        others=[i for n,i in enumerate(items) if n!=self.index]
        self.draft=items[self.index] if exact else candidate(
            self.key,self.kind,self.x,self.y,self.yaw,others,self.config['grid'])
        self.proposal=revised(items,self.index,self.draft)
        self.error=''
        self.preview=True
        if self.kind not in self._list():
            self.error='Catalogue vide'
            self._hide(self.ghost)
            return
        if not self._place(self.ghost,self.key,self.draft,self.proposal,0,True,force):
            self.error='Modèle indisponible'
            return
        if self.index is not None:
            self._hide(self._actor(self.key,self.index))
            for n,item in enumerate(items):
                if child_of(item,items[self.index]):
                    self._place(self._actor(self.key,n),self.key,self.proposal[n],
                                self.proposal,self.config['style'],force=force)
        try:
            validate({**self.config,'items':self.proposal},self.key)
            self._check_player(self.proposal)
        except ValueError as exc:
            self.error=str(exc)

    def _commit(self,config,msg,history=True,suite=None):
        """Envoie le plan. L'atelier attend la confirmation, puis « suite » termine l'action."""
        old=self.config
        if config==old:
            self._say('Aucun changement')
            return
        if old['items']!=config['items']:
            validate(config,self.key)
            self._check_player(config['items'])
        key=self.key
        self.s.demander('furnish',key,config,
                        suite=lambda ok,reply:self._confirmer(key,old,msg,history,suite,ok,reply))

    def _suivre(self,key,ok,reply):
        """Vrai si l'atelier est toujours ouvert sur cette maison et la commande acceptée."""
        ouvert=self.enabled and self.key==key
        if ok:
            if ouvert:return True
            self.refresh(key)
        elif ouvert:self._say(reply)
        else:self.s.tell(reply)
        return False

    def _confirmer(self,key,old,msg,history,suite,ok,reply):
        if not self._suivre(key,ok,reply):return
        if history:
            self.undo=(self.undo+[old])[-32:]
            self.redo=[]
        self.index=None
        self.refresh(self.key)
        self._say(msg)
        self._draft(force=True)
        if suite:suite()

    def _finish(self):
        self.preview=False
        self._hide(self.ghost)
        self.error=''

    def _pose(self):
        if not self.preview:
            self._say('Déplace le curseur ou choisis un meuble')
            return
        if self.error:
            self._say(self.error)
            return
        verb='déplacé' if self.index is not None else 'posé'
        self._commit({**self.config,'items':self.proposal},CATALOG[self.kind].nom+' • '+verb,suite=self._finish)

    def _remove(self):
        if self.index is None:
            self._say('Sélectionne un meuble avec X')
            return
        remaining=revised(self.config['items'],self.index,None)
        self._commit({**self.config,'items':remaining},'Meuble retiré',suite=self._finish)

    def _history(self,forward):
        source,target=(self.redo,self.undo) if forward else (self.undo,self.redo)
        if not source:
            self._say('Aucune action à rétablir' if forward else 'Aucune action à annuler')
            return
        old=self.config
        def suite():
            source.pop()
            target.append(old)
            self._finish()
        self._commit(source[-1],'Modification rétablie' if forward else 'Modification annulée',False,suite)

    def _property(self,field):
        old=self.config[field]
        if field=='grid':
            val=not old
            msg='Grille de 25 cm' if val else 'Placement libre'
        elif field=='favorites':
            val=list(old)
            if self.kind in val:
                val.remove(self.kind)
                msg='Retiré des favoris'
            else:
                val.append(self.kind)
                msg='Ajouté aux favoris'
        else:
            val=(old+1)%3
            msg=('Lumière • '+LIGHTS[val] if field=='light' else 'Finitions • '+STYLES[val])
        selected=self.index
        active=self.preview
        def suite():
            if selected is not None:
                self.index=selected
                self._draft(force=True)
            elif self.kind not in self._list():self._browse()
            elif not active:self._finish()
        self._commit({**self.config,field:val},msg,suite=suite)

    def _plan(self,step):
        idx=(self.plan+step)%3
        key=self.key
        def suite(ok,msg):
            if not self._suivre(key,ok,msg):return
            self.index=None
            self.undo=[]
            self.redo=[]
            self.plan=idx
            self.refresh(key)
            self._draft(force=True)
            self._finish()
            self._say(msg)
        self.s.demander('activate',key,idx,suite=suite)

    def _motion(self,dt,pressed,held,shift):
        step=('Right' in pressed)-('Left' in pressed),('Up' in pressed)-('Down' in pressed)
        a,b=('Right' in held)-('Left' in held),('Up' in held)-('Down' in held)
        if 'V' in pressed:self._view(self.view+1)
        if 'MouseScrollDown' in pressed or 'MouseScrollUp' in pressed:
            self.distance=clamp(self.distance+.31*(('MouseScrollDown' in pressed)-('MouseScrollUp' in pressed)),.7,5.25)
        if 'O' in held:
            self.angle=(self.angle+dt*81*(a or step[0]))%360
            self.height=clamp(self.height+dt*2.*(b or step[1]),-1.6,3.8)
            return
        angle=math.radians(self.angle)
        def local(dx,dy):
            return dx*math.cos(angle)+dy*math.sin(angle),dy*math.cos(angle)-dx*math.sin(angle)
        if 'N' in held:
            dx,dy=local(a or step[0],b or step[1])
            self.panx=clamp(self.panx+3.*dx*dt,-5.,5.)
            self.pany=clamp(self.pany+3.*dy*dt,-5.,5.)
            return
        turn=('R' in pressed)-('T' in pressed)
        if turn:self.yaw=(self.yaw+turn*(5 if shift else 15))%360
        dx,dy=step
        if self.config['grid']:
            speed=.25
            if dx or dy:self.repeat=self.clock+.43
            elif (a or b) and self.clock>=self.repeat:
                dx,dy=a,b
                self.repeat=self.clock+.119
        else:
            dx,dy=a or dx,b or dy
            speed=(.38 if shift else 1.87)*max(.016,min(.1,dt))
        if not (dx or dy or turn):return
        ix,iy=local(dx,dy)
        w,d=ROOM[self.key][:2]
        self.x=clamp(self.x+ix*speed,-w*.5+.35,w*.5-.35)
        self.y=clamp(self.y+iy*speed,.25,d-.24)
        self._draft()

    def _render(self):
        item=self.draft
        f=CATALOG[self.kind]
        cfg=self.config
        name,_,_,price,*_=HOUSES[self.key]
        options=self._list()
        index=options.index(self.kind) if self.kind in options else 0
        start=max(0,min(index-2,len(options)-5))
        lines=[('›  ' if k==self.kind else '    ')+CATALOG[k].nom+('  *' if k in cfg['favorites'] else '')
               for k in options[start:start+5]]
        if not lines:lines=['Aucun résultat','C   Filtrer   ·   Y   Chercher']
        if self.typing:
            legend='Recherche    '+self.query+'|'
            footer='Entrée    Terminer'
        else:
            legend=('C    '+FAMILLES[self.category]+'     '+str(len(options))+' objets' if not self.query else 'Filtre    '+self.query)
            footer='Y   Chercher      F   Favori'
        left='\n'.join([legend,'',*lines,'',footer])
        mark='Grille   25 cm' if cfg['grid'] else 'Libre'
        title='Sélection   '+str(self.index+1) if self.index is not None else 'Aperçu' if self.preview else 'Enregistré'
        anchor=('Mur' if self.kind=='banniere' else 'Plafond' if self.kind=='lustre'
                else 'Plateau' if item['z'] else 'Sol')
        right='\n'.join([title+'     /     '+anchor, f.nom,
             f"{f.largeur:.2f} × {f.profondeur:.2f} × {f.hauteur:.2f} m",
             f"X  {item['x']:.2f}    Y  {item['y']:.2f}    {item['yaw']:.0f}°",'',
             'X    Sélectionner     B   Ôter',
             'U    Annuler     J   Rétablir',
             'V    Vue     Molette   Zoom',
             'O    Orbite      N   Déplacer'])
        status=(self.note if self.clock<self.until else self.error or
                ('E    Valider' if self.preview else 'Tab    Ajouter un objet'))
        controls='Flèches    Déplacer      R / T    Rotation      Maj    Précision'
        action='Tab   Parcourir      G   Grille      E   Valider      M   Fermer'
        if self.typing:
            controls='Saisis le nom du meuble'
            action='Retour arrière   Effacer     Entrée   Terminer'
        ui=self.s.ui
        if not ui:
            u.SystemLibrary.print_string(self.s.world,
                f.nom+'    '+status+'\n'+controls+'\n'+action,True,False,
                u.LinearColor(.96,.81,.48,1.),.4,'OreaAction')
            return
        rows=['']*len(ui.rows)
        rows[:7]=[f"{len(cfg['items'])} / {MAX_ITEMS} meubles      ·      {mark}",
                  'K   '+STYLES[cfg['style']]+'     L   '+LIGHTS[cfg['light']],
                  controls,action,name+'    ·    '+str(price)+' or    ·    P   Plan '+PLAN[self.plan],
                  status,'']
        start=getattr(self.s,'deco_row',7)
        if len(rows)>=start+2:rows[start:start+2]=[left,right]
        ui.render(rows)
        self.s.last_text=tuple(rows)

    def _actions(self,dt,pressed,held):
        shift='LeftShift' in held or 'RightShift' in held
        direction=-1 if shift else 1
        if self.typing:
            if 'Enter' in pressed:self.typing=False
            elif 'BackSpace' in pressed:self.query=self.query[:-1]
            elif pressed:
                self.query=(self.query+''.join(k for k in pressed if k in string.ascii_uppercase).lower())[:14]
            if pressed:self._browse()
            return
        if 'M' in pressed:
            self.close()
            return
        if pressed:self.until=0.
        if 'Y' in pressed:
            self.typing=True
            self.category=0
            self.query=''
            self._browse()
        elif 'C' in pressed:
            self.category=(self.category+direction)%len(FAMILLES)
            self.query=''
            self._browse()
        elif 'Tab' in pressed:self._browse(direction)
        elif 'X' in pressed:self._select(direction)
        elif 'U' in pressed or 'J' in pressed:self._history('J' in pressed)
        elif 'P' in pressed:self._plan(direction)
        elif 'G' in pressed:self._property('grid')
        elif 'K' in pressed:self._property('style')
        elif 'L' in pressed:self._property('light')
        elif 'F' in pressed:self._property('favorites')
        elif 'B' in pressed:self._remove()
        else:
            self._motion(dt,pressed,held,shift)
            if 'E' in pressed:self._pose()

    def update(self,dt,pressed,held):
        if not self.enabled:return
        if self.key not in self.game.data['maisons']:
            self.close()
            return
        self.clock+=dt
        if self.game.occupe:
            # Le plan envoyé ne change plus avant la réponse. Fermer reste toujours possible.
            pressed,held=pressed&{'M'},set()
        try:
            self._actions(dt,pressed,held)
        except (OSError,ValueError) as exc:
            self._say(str(exc)[:29] if isinstance(exc,ValueError) else 'Enregistrement refusé')
        if not self.enabled:return
        if self.camera_active:self._position_camera(dt)
        if pressed or self.clock>=getattr(self,'next_draw',0):
            self._render()
            self.next_draw=self.clock+.08
