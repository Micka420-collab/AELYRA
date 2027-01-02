"""Oréa | lumière du quai, bancs de brume et cadence des images Play In Editor.

Les courbes d'éclairage sont évaluées en temps de jeu. Les mesures d'intervalle
entre deux appels du jeu utilisent au contraire l'horloge réelle, non plafonnée.
Aucune commande console. Seuls les composants marqués du monde PIE sont touchés.
"""
from collections import deque
from math import ceil
import time

# Minuit, aube, midi, crépuscule. La carte d'origine donne les valeurs de midi.
PHASES=('Nuit','Aube','Jour','Crépuscule')
FADE=1.65
HOLD=75.
SPEED=12
PROFILES=('Faible','Moyen','Élevé','Épique','Cinématique')


def _smooth(t):
    t=min(1.,max(0.,t))
    return t*t*(3.-2.*t)


def _mix(a,b,t):
    if isinstance(a,tuple):
        return tuple(_mix(x,y,t) for x,y in zip(a,b))
    return a+(b-a)*t


def _linear(c):
    # Les lumières exposent FColor (sRGB 8 bits), la brume FLinearColor.
    def decode(v):
        q=v/255.
        return q/12.92 if q<=.04045 else ((q+.055)/1.055)**2.4
    rgb=(c.r,c.g,c.b)
    return tuple(map(decode,rgb)) if type(c.r) is int or max(rgb)>1.01 else tuple(map(float,rgb))


def _anchors(base):
    def row(sun,sky,fog,distance,sun_rgb,sky_rgb,fog_rgb):
        return dict(sun=base.get('sun',0.)*sun, sky=base.get('sky',0.)*sky,
                    fog=base.get('fog',0.)*fog, distance=base.get('distance',0.)*distance,
                    sun_color=sun_rgb, sky_color=sky_rgb, fog_color=fog_rgb)
    return (
        row(.195,.38,1.26,.83,(.24,.45,1.),(.36,.55,1.),(.067,.126,.305)),
        row(.76,.85,1.71,.59,(1.,.687,.482),(.813,.852,1.),(.432,.462,.605)),
        row(1.,1.,1.,1.,base.get('sun_color',(1.,)*3),base.get('sky_color',(1.,)*3),
            base.get('fog_color',(.285,.406,.566))),
        row(.695,.71,1.29,.82,(1.,.397,.175),(1.,.702,.666),(.566,.321,.294)),
    )


class Horloge:
    """Journée de 24 minutes ou de deux minutes en accéléré."""
    def __init__(self):
        self.hour=12.
        self.hold=HOLD
        self.fast=False
        self.transition=None
        self.weather=0.
    @property
    def phase(self):
        return PHASES[int((self.hour+3)//6)%4]
    def advance(self):
        # Un deuxième appui pendant le fondu sélectionne tout de suite la suite.
        start=self.hour
        next_hour=(self.transition[1]+6 if self.transition else 6*(1+int(start//6)))
        self.transition=(start,next_hour,0.)
        self.hold=0. if self.fast else 22.
        return PHASES[int(next_hour//6)%4]
    def accelerate(self):
        self.fast=not self.fast
        self.hold=0.
    def tick(self,dt):
        dt=max(dt,0.)
        if self.transition:
            a,b,t=self.transition
            t+=dt
            hour=_mix(a,b,_smooth(t/FADE)) if t<FADE else b
            if hour>=24.:
                # Minuit passé, le départ et l'arrivée changent de jour ensemble. Sinon un nouvel appui
                # repartirait de 1 h vers 36 h et ferait défiler une journée de trop.
                hour,a,b=hour-24.,a-24.,b-24.
            self.hour=hour%24.
            self.transition=None if t>=FADE else (a,b,t)
            return
        if self.hold>0:
            dt,self.hold=max(0.,dt-self.hold),max(0.,self.hold-dt)
        amount=dt*(SPEED if self.fast else 1)
        self.hour=(self.hour+amount/60.)%24.
        self.weather=(self.weather+amount)%236.
    def mist(self):
        # Brume venue du port, indépendante de la couleur du soleil.
        t=self.weather
        return _smooth((t-18.)/36.)*(1.-_smooth((t-66.)/54.))
    def sample(self,anchors):
        t=self.hour/6.
        a,b=anchors[int(t)],anchors[(int(t)+1)%4]
        q=_smooth(t-int(t))
        state={k:_mix(v,b[k],q) for k,v in a.items()}
        bank=self.mist()
        state['fog']*=1.+.87*bank
        state['distance']*=1.-.56*bank
        state['sun']*=1.-.19*bank
        state['fog_color']=_mix(state['fog_color'],(.407,.493,.568),.33*bank)
        return state


class Cadence:
    """Derniers intervalles réels entre deux passages de la boucle, sans estimation GPU."""
    def __init__(self):
        self.last=None
        self.frames=0
        self.samples=deque(maxlen=360)
    def tick(self,now):
        if self.last is not None and now>self.last:
            self.samples.append((now-self.last)*1000.)
            self.frames+=1
        self.last=now
    def report(self):
        samples=sorted(self.samples)
        n=len(samples)
        mean=sum(samples)/n if n else 0.
        return dict(frames=self.frames, window=n, fps=round(1000./mean,2) if mean else 0.,
                    mean_ms=round(mean,2), p95_ms=round(samples[ceil(n*.95)-1],2) if n else 0.,
                    max_ms=round(samples[-1],2) if n else 0.,
                    over_50ms=sum(d>50. for d in samples))


# Ce que devient la lumière sous l'averse. Un ciel couvert n'a presque plus de soleil direct, donc plus d'ombre
# nette : la clarté vient de toute la voûte. Elle éclaire plus qu'un ciel bleu, sinon le héros reste noir devant la
# brume claire ; 0,95, 1,8 puis 3,5 ont été comparés sur les mêmes vues du jeu.
COUVERT=dict(sun=.02,sky=3.5,distance=.16)


def mouiller(eau,pluie,dt):
    """Eau au sol, de 0 à 1 : trempé en sept secondes d'averse, sec deux minutes après la dernière goutte."""
    return min(1.,eau+dt/7.) if pluie>.35 else max(0.,eau-dt/120.)


class Ciel:
    def __init__(self,session):
        import unreal as u
        self.u=u
        self.session=session
        self.clock=Horloge()
        self.frames=Cadence()
        self.timer=0.
        self.closed=False
        self.base={}
        self.last={}
        self.setters={}
        self.errors=[]
        self.profile=None
        self.changes=0
        self.rain=session.objects.get('Averse_Pluie')
        self.wet=1. if self.rain else 0.
        self.target=self.wet
        # « wet » est la pluie qui tombe. L'eau restée au sol suit plus lentement.
        self.mouille=self.wet
        self.film=-1.
        # Les filets posés dans la carte s'effacent quand l'ambiance du port dessine sa propre pluie.
        self.filets=True
        self.paving=[]
        self.visible=None
        self.front=0.
        self.grade_timer=-1.
        self.sound=None
        self.sound_gain=0.
        self.sound_sent=-1.
        self.volume=session.objects.get('Averse_Couleur')
        if 'UEDPIE_' not in session.world.get_path_name():
            self.errors.append('Hors PIE')
            self.closed=True
            return
        sun=self._component('Soleil','DirectionalLightComponent')
        sky=self._component('Ciel','SkyLightComponent')
        fog=self._component('Brume','ExponentialHeightFogComponent')
        for component,key in ((sun,'sun'),(sky,'sky')):
            self._bind(component,key,'intensity','set_intensity')
            self._bind(component,key+'_color','light_color','set_light_color')
        self._bind(fog,'fog','fog_density','set_fog_density')
        self._bind(fog,'distance','start_distance','set_start_distance')
        self._bind(fog,'fog_color','fog_inscattering_luminance','set_fog_inscattering_color')
        if self.rain and hasattr(fog,'set_sky_atmosphere_ambient_contribution_color_scale'):
            self._bind(fog,'air_color','sky_atmosphere_ambient_contribution_color_scale',
                       'set_sky_atmosphere_ambient_contribution_color_scale')
        self.anchors=_anchors(self.base)
        self._setup_clouds()
        if self.rain:
            try:
                clip=u.load_asset('/Game/Orea/Sons/PluieOrea')
                if clip:
                    self.sound=u.GameplayStatics.spawn_sound2d(session.world,clip,volume_multiplier=.015)
            except Exception as exc:
                self.errors.append('Pluie '+str(exc)[:96])
            # Averse_Sol, Averse_Sol_Ponton… : autant d'acteurs que le quai en demande.
            for label,actor in session.objects.items():
                if label.startswith('Averse_Sol'):self._soak(label,actor,'M_Quai_gneiss')
            self._soak('Averse_Coupe',session.objects.get('Averse_Coupe'),'M_Seau_Eau')
            self._weather(0.,set())
            self._light(True)
    def _soak(self,label,actor,known):
        """Relie à la pluie chaque matériau de l'acteur qui lit « Averse » ou « Mouille ». Les autres gardent le leur."""
        if not actor:return
        try:
            c=actor.static_mesh_component
            for i in range(c.get_num_materials()):
                source=c.get_material(i)
                if not source:continue
                mat=c.create_dynamic_material_instance(i,source)
                # Un paramètre absent se lit 0, alors que ces deux-là valent .19 au sec.
                if source.get_name().startswith(known) or any(
                        mat.get_scalar_parameter_value(k)>0. for k in ('Averse','Mouille')):self.paving.append(mat)
                else:c.set_material(i,source)
        except Exception as exc:
            self.errors.append(label+' '+str(exc)[:96])
    def _component(self,label,cls):
        actor=self.session.objects.get('Ciel_'+label)
        if actor is None:
            self.errors.append(label+' absent')
            return None
        try:
            if not actor.get_path_name().startswith(self.session.world.get_path_name()+':'):
                self.errors.append(label+' hors monde')
                return None
            return actor.get_component_by_class(getattr(self.u,cls))
        except Exception as exc:
            self.errors.append(label+' '+str(exc)[:96])
            return None
    def _bind(self,component,key,prop,method):
        if component is None:
            return
        try:
            value=component.get_editor_property(prop)
            setter=getattr(component,method)
            if key.endswith('_color'):
                value=_linear(value)
            self.base[key]=self.last[key]=value
            self.setters[key]=setter
        except Exception as exc:
            self.errors.append(key+' '+str(exc)[:96])
    def _send(self,key,value,force=False):
        if key not in self.setters:
            return
        prev=self.last[key]
        if value==prev:
            return
        if not force:
            if isinstance(value,tuple):
                if max(abs(x-y) for x,y in zip(value,prev))<.003:
                    return
            elif abs(value-prev)<max(.00001,abs(self.base[key])*.001):
                return
        try:
            converted=self.u.LinearColor(*value,1.) if isinstance(value,tuple) else value
            self.setters[key](converted)
            self.last[key]=value
            self.changes+=1
        except Exception as exc:
            # Une fonction absente d'une version du moteur ne doit pas bloquer le jeu.
            self.errors.append(key+' '+str(exc)[:96])
            del self.setters[key]
    def _setup_clouds(self):
        cloud=self._component('Nuages','VolumetricCloudComponent')
        if cloud is None:
            return
        for key,name in [('cloud','view_sample_count_scale'),
                         ('shadow','shadow_view_sample_count_scale'),
                         ('reflection','reflection_view_sample_count_scale'),
                         ('reflect_shadow','shadow_reflection_view_sample_count_scale')]:
            if hasattr(cloud,'set_'+name):
                prop=name+'_value' if hasattr(cloud,name+'_value') else name
                self._bind(cloud,key,prop,'set_'+name)
    def _quality(self):
        if 'cloud' not in self.setters:
            self.session.tell('Réglage des nuages indisponible')
            return
        # Le sixième appui rétablit les valeurs exactes de la scène.
        index=0 if self.profile is None else self.profile+1
        self.profile=None if index==len(PROFILES) else index
        factors=((.20,.20),(.44,.33),(.70,.58),(1.,1.),(1.33,1.24))
        for key in ('cloud','shadow','reflection','reflect_shadow'):
            if key not in self.setters:
                continue
            value=self.base[key]
            if self.profile is not None:
                scale=factors[self.profile][0 if key=='cloud' else 1]
                value=max(.05,min(4.,value*scale)) if value>0 else value
            self._send(key,value,True)
        self.session.tell('Nuages    •    '+self.grade)
    @property
    def grade(self):
        return PROFILES[self.profile] if self.profile is not None else 'Origine'
    def _ambience(self,dt,covered):
        if self.sound is None:return
        # Laisser passer le bruit sourd des toits à l'abri. Le niveau suit
        # le front de pluie et rejoint la nouvelle cible en une demi-seconde.
        target=(.064 if covered else .41)*self.wet
        self.sound_gain+=(target-self.sound_gain)*min(1.,6.5*dt)
        if abs(self.sound_gain-target)<.0008:self.sound_gain=target
        if abs(self.sound_gain-self.sound_sent)<.004 and (
                self.sound_gain!=target or self.sound_sent==target):return
        try:
            self.sound.set_volume_multiplier(self.sound_gain)
            self.sound_sent=self.sound_gain
        except Exception as exc:
            self.errors.append('Volume '+str(exc)[:96])
            self.sound=None
    def _weather(self,dt,pressed):
        self.front+=dt
        # Le premier grain précède une éclaircie. Une commande manuelle
        # redémarre la durée de la phase pour laisser le temps d'explorer.
        if 'P' in pressed or self.front>(165. if self.target else 218.):
            self.target=1.-self.target
            self.front=0.
            self.session.tell('Pluie du large' if self.target else 'Éclaircie sur le quai')
        old=self.wet
        self.wet=min(1.,max(0.,old+(dt*.58 if self.target else -dt*.58)))
        if dt==0. or self.wet!=old:
            for mat in self.paving:
                if mat:mat.set_scalar_parameter_value('Averse',.19+.81*self.wet)
        self.mouille=mouiller(self.mouille,self.wet,dt)
        if abs(self.mouille-self.film)>=.008 or self.mouille!=self.film and self.mouille in (0.,1.):
            self.film=self.mouille
            for mat in self.paving:
                if mat:mat.set_scalar_parameter_value('Mouille',.19+.81*self.film)
        p=self.session.pawn
        if p:
            pos=p.get_actor_location()
            x,y,z=pos.x*.01,-pos.y*.01,pos.z*.01
            covered=bool(self.session.indoor or self.session.atelier.enabled or
                         self.session.collection.enabled or (9.5<y<19. and abs(x+139.05)<5.4)
                         or z<76. or z>86.)
            self._ambience(dt,covered)
            show=self.filets and self.wet>.35 and not covered
            if show!=self.visible:
                self.rain.set_actor_hidden_in_game(not show)
                self.visible=show
            if show:
                v=self.rain.get_actor_location()
                if (pos.x-v.x)**2+(pos.y-v.y)**2>350.**2:
                    self.rain.set_actor_location(self.u.Vector(pos.x,pos.y,pos.z-96.),False,True)
        return old!=self.wet
    def _exposure(self,wet):
        pp=self.volume
        if pp is None or wet==self.grade_timer:return
        self.grade_timer=wet
        try:
            s=pp.get_editor_property('settings')
            # Conserver le détail des étoffes claires et du laiton en plein jour.
            for name,v in [('auto_exposure_bias',-.425-wet*.271),
                           ('vignette_intensity',.218+wet*.13),
                           ('bloom_intensity',.183+wet*.067),
                           ('color_saturation',self.u.Vector4(x=1.,y=1.,z=1.,w=.945-wet*.178)),
                           ('color_contrast',self.u.Vector4(x=1.,y=1.,z=1.,w=1.005+wet*.019))]:
                s.set_editor_property('override_'+name,True)
                s.set_editor_property(name,v)
            pp.set_editor_property('settings',s)
        except Exception as exc:
            self.errors.append('Lumière '+str(exc)[:155])
            self.volume=None
    def _light(self,force=False):
        values=self.clock.sample(self.anchors)
        wet=self.wet
        self._exposure(wet)
        if 'air_color' in self.base:
            values['air_color']=_mix(self.base['air_color'],(.04,.044,.049),wet)
        if wet>0.:
            for key,scale in COUVERT.items():
                values[key]*=1.-wet*(1.-scale)
            values['fog']=_mix(values['fog'],.194,wet)
            for key,tone in [('sun_color',(.603,.676,.786)),('sky_color',(.59,.679,.80)),
                             ('fog_color',(.026,.034,.045))]:
                values[key]=_mix(values[key],tone,wet*.987)
        for key,value in values.items():self._send(key,value,force)
    def update(self,dt,pressed):
        if self.closed:
            return
        self.frames.tick(time.perf_counter())
        held=getattr(self.session,'previous',())
        if 'T' in pressed:
            if 'LeftShift' in held or 'LeftShift' in pressed:
                self.clock.accelerate()
                self.session.tell('Horloge    •    '+('×12' if self.clock.fast else 'Rythme normal'))
            else:
                self.session.tell('Oréa    •    '+self.clock.advance())
            self.timer=0.
        if 'G' in pressed:
            self._quality()
        wet_change=self._weather(dt,pressed) if self.rain else False
        fading=self.clock.transition is not None
        self.clock.tick(dt)
        arrived=fading and self.clock.transition is None
        if not fading and self.clock.hold>0 and not wet_change:
            return
        if wet_change and self.wet in (0.,1.):self.timer=0.
        self.timer-=dt
        if self.timer>0 and not arrived:
            return
        # 15 Hz pendant un fondu manuel, 4 Hz pendant l'accélération, 1 Hz sinon.
        # La direction du soleil est conservée pour garder le cache des ombres.
        self.timer=1./15 if fading or wet_change else .25 if self.clock.fast else 1.
        self._light(arrived)
    def report(self):
        return dict(**self.frames.report(),hour=round(self.clock.hour,3),phase=self.clock.phase,
                    speed=SPEED if self.clock.fast else 1, mist=round(self.clock.mist(),2),
                    profile=self.grade, channels=sorted(self.setters), changes=self.changes, wet=round(self.wet,2),
                    mouille=round(self.mouille,2),
                    errors=list(self.errors),sun=self.last.get('sun'),sky=self.last.get('sky'),
                    fog=self.last.get('fog'),cloud=self.last.get('cloud'),volume=round(self.sound_gain,3))
    def close(self,world_ended=False):
        if self.closed:
            return
        self.closed=True
        if world_ended:
            # La destruction du monde PIE a déjà libéré ses composants.
            self.sound=None
            self.profile=None
            self.setters.clear()
            return
        if self.sound is not None:
            try:self.sound.stop()
            except RuntimeError:pass  # le monde PIE peut déjà être détruit
            self.sound=None
        for key,original in self.base.items():
            self._send(key,original,True)
        self.profile=None
        self.setters.clear()
