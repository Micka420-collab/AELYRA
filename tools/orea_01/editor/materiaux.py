"""Unreal 5.9. Fonctions d'édition à exécuter hors jeu, dans L_Quai."""
import unreal as u
lib=u.EditorAssetLibrary
sub=u.get_editor_subsystem
act=sub(u.EditorActorSubsystem)
lev=sub(u.LevelEditorSubsystem)
ed=u.MaterialEditingLibrary
V,R=u.Vector,u.Rotator
tools=u.AssetToolsHelpers.get_asset_tools()
def log(*args):
 u.log('Oréa • '+' '.join(str(v) for v in args))
def prop(o,k,v):
 o.set_editor_property(k,v)
def verifier_monde():
 if lev.is_in_play_in_editor() or sub(u.UnrealEditorSubsystem).get_editor_world().get_path_name()!='/Game/Orea/L_Quai.L_Quai':
  raise RuntimeError('Ouvrir L_Quai hors jeu')
def find(n):
 return next((a for a in act.get_all_level_actors() if a.get_actor_label()==n),None)
def spawn(cls,name,x,y,z,yaw=0):
 a=act.spawn_actor_from_class(cls,V(x,y,z),R(roll=0,pitch=0,yaw=yaw))
 if not a:raise RuntimeError('Création impossible '+name)
 a.set_actor_label(name)
 return a
folder='/Game/Orea/Mat'
mp=u.MaterialProperty
def mat(n,tr=False,two=True):
 key=folder+'/'+n
 m=u.load_asset(key) if lib.does_asset_exist(key) else tools.create_asset(n,folder,u.Material,u.MaterialFactoryNew())
 ed.delete_all_material_expressions(m)
 prop(m,'two_sided',two)
 if tr:
  prop(m,'blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
  prop(m,'shading_model',u.MaterialShadingModel.MSM_UNLIT)
 return m
def node(m,t,x=-1140,y=0):
 return ed.create_material_expression(m,t,x,y)
def color(m,r,g,b,y=30):
 a=node(m,u.MaterialExpressionConstant3Vector,-1150,y)
 prop(a,'constant',u.LinearColor(r,g,b,1.))
 return a
def gray(m,v,y=0):
 a=node(m,u.MaterialExpressionConstant,-1060,y)
 prop(a,'r',v);return a
def link(m,code,inputs,x=-510,y=-80,scalar=False):
 k=node(m,u.MaterialExpressionCustom,x,y)
 if scalar:prop(k,'output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
 pins=[]
 for name in inputs:
  a=u.CustomInput();prop(a,'input_name',name);pins.append(a)
 prop(k,'inputs',pins);prop(k,'code',code)
 for name,src in inputs.items():
  if not ed.connect_material_expressions(src,'',k,name):raise ValueError(name)
 return k
def plug(src,p):
 if not ed.connect_material_property(src,'',p):raise RuntimeError('Raccord '+str(p))
def finishmat(m):
 ed.recompile_material(m);lib.save_loaded_asset(m,False)
 log('shader',m.get_name())
 return m
def assign(a,surfs):
 c=a.static_mesh_component;c.modify();a.modify()
 for i,slot in enumerate(c.static_mesh.get_editor_property('static_materials')):
  key=str(slot.get_editor_property('material_slot_name')).removeprefix('M_')
  if key in surfs:c.set_material(i,surfs[key])
def wet(k,tone):
 m=mat('M_Quai_'+k,False,False)
 wp=node(m,u.MaterialExpressionWorldPosition,-1480,-100)
 timer=node(m,u.MaterialExpressionTime,-1480,180)
 water=node(m,u.MaterialExpressionScalarParameter,-1480,392)
 prop(water,'parameter_name','Averse');prop(water,'default_value',.15)
 # Bruit corrélé à différentes échelles + creux, grain et dépressions de surface.
 base=link(m,"""
  float2 q = Pos.xy * .05;
  float2 v = q * .265;
  float hum = sin(v.x+sin(2.53*v.y))*cos(v.y-.3*cos(v.x*1.13));
  float pool = smoothstep(-.24,.36,hum+.16*cos(q.x+q.y*2)+.08*sin(q.y*4.8));
  float2 a=q*1.38+sin(q.yx*.9);
  float rock = sin(a.x+2.17*cos(a.y))*.17+cos(1.37*a.y+sin(2.*a.x))*.13;
  float vein = pow(saturate(1.-abs(sin(a.x+sin(a.y*1.73)+.25*sin(a.y*3.2)))),14.);
  float grain=frac(52.982*frac(dot(floor(Pos.xy*1.34),float2(.06711056,.00583715))));
  return float3(.89+rock+vein*.1+grain*.14,.16+.84*pool,grain);
 """,{'Pos':wp},-1020,-394)
 albedo=link(m,'return Tint.rgb*Rock.x*(1.-Wet*.39)*(1.-Wet*Rock.y*.33);',{'Rock':base,'Wet':water,'Tint':color(m,*tone,-700)},-412,-478)
 plug(albedo,mp.MP_BASE_COLOR)
 rough=link(m,'return lerp(.652+.129*Rock.z,.37-.297*Rock.y+.026*Rock.z,Wet);',{'Rock':base,'Wet':water},-442,53,True)
 plug(rough,mp.MP_ROUGHNESS);plug(gray(m,.558,611),mp.MP_SPECULAR)
 normal=link(m,"""
  float2 uv=Pos.xy*.028;
  float2 cell=floor(uv);
  float rnd=frac(sin(dot(cell,float2(17.91,81.79)))*21757.18);
  float2 f=frac(uv)-.5+.23*sin(float2(rnd*48.,rnd*71.));
  float dist=length(f);
  float life=frac(T*1.63+rnd*7.61);
  float disk=dist-life*.337;
  float ripple=sin(disk*128.)*(1.-smoothstep(.0,.058,abs(disk)))*(1.-life);
  float2 micro=float2(sin(Pos.x*1.12+Pos.y*.719),sin(Pos.y*1.71+cos(Pos.x*.7)));
  float2 low=float2(cos(uv.x*9.24+uv.y*1.03),sin(uv.y*7.36+cos(uv.x*4.27)));
  float2 deriv=(.064*low+.027*micro+.039*(Rock.z-.5))*(1.-.86*Wet*Rock.y);
  return normalize(float3(deriv+.14*Wet*Rock.y*ripple*f/(dist+.01),1.));
 """,{'Pos':wp,'T':timer,'Rock':base,'Wet':water},-465,405)
 plug(normal,mp.MP_NORMAL)
 return finishmat(m)
def ghost():
 m=mat('M_Apercu',True)
 plug(color(m,.011,.133,.119,45),mp.MP_EMISSIVE_COLOR)
 f=node(m,u.MaterialExpressionFresnel,-1030,390)
 opacity=link(m,'return saturate(.32+.57*Rim);',{'Rim':f},-330,304,True)
 plug(opacity,mp.MP_OPACITY)
 return finishmat(m)

def hearth():
 m=mat('M_BraiseVivante',True,False)
 inputs={'W':node(m,u.MaterialExpressionWorldPosition,-1460,-380),
         'Clock':node(m,u.MaterialExpressionTime,-1460,25)}
 move=link(m,"""
  float z=saturate((W.z-7841.0)*.021);
  float a=W.x*.246+W.y*.088;
  float flutter=sin(a+Clock*9.5)+.57*sin(1.65*a-Clock*6.8)+.31*cos(2.2*a+Clock*14.);
  return float3(z*(4.8*flutter+3.*sin(4.2*Clock)),0.,z*(12.*flutter+1.));
 """,inputs,-950,-460)
 plug(move,mp.MP_WORLD_POSITION_OFFSET)
 temp=link(m,"""
  float h=(W.z-7826.)/67.;
  float x=.31*W.x+.193*W.y;
  float a=sin(x+sin(.846*x-6.*h+Clock*5.)+.96*cos(x*.61+Clock*4.-h*8.6));
  float b=sin(.4*W.y-.14*W.x-13.*h+Clock*7.4+a);
  float c=.4*sin(x*3.1-h*24.+Clock*9.2+b*.77);
  return saturate(.97-h*.87+.28*a+.14*b+.14*c);
 """,inputs,-815,140,True)
 glow=link(m,"""
  float3 copper=float3(.64,.029,.003);
  float3 yellow=float3(5.2,.92,.058);
  float3 core=float3(8.7,3.8,.402);
  return lerp(lerp(copper,yellow,saturate(Fire*1.25)),core,pow(Fire,5.));
 """,{'Fire':temp},-340,105)
 plug(glow,mp.MP_EMISSIVE_COLOR)
 fade=link(m,'return smoothstep(.16,.71,Fire)*.92;',{'Fire':temp},-345,336,True)
 plug(fade,mp.MP_OPACITY)
 return finishmat(m)
def opaline():
 m=mat('M_LanternesQuai')
 wp=node(m,u.MaterialExpressionWorldPosition,-1460,-40)
 tt=node(m,u.MaterialExpressionTime,-1460,236)
 rim=node(m,u.MaterialExpressionFresnel,-1460,424)
 prop(rim,'exponent',1.45)
 light=link(m,"""
  float band=abs(frac((W.z-7987.)/7.6)-.5);
  float ribs=1.-.52*smoothstep(.398,.493,band);
  float grain=sin(W.x*4.+W.y*7.1+W.z*1.1)*sin(W.z*6.21-W.y*.24);
  float v=.896+.094*sin(Clock*5.2+W.x*.13)+.043*sin(Clock*13.+W.y*.056)+grain*.066;
  float glow=lerp(1.,.32,saturate(Edge*1.77))*v*ribs;
  return float3(1.04,.225,.038)*glow;
 """,{'W':wp,'Clock':tt,'Edge':rim})
 plug(light,mp.MP_EMISSIVE_COLOR)
 plug(color(m,.093,.027,.005,230),mp.MP_BASE_COLOR)
 plug(gray(m,.42,415),mp.MP_ROUGHNESS)
 return finishmat(m)
def averse():
 m=mat('M_PluieSurOrea',True)
 uv=node(m,u.MaterialExpressionTextureCoordinate,-1000,3)
 T=node(m,u.MaterialExpressionTime,-1000,303)
 offset=link(m,"""
   float dt=frac(InputUV.x-T*(1.106+InputUV.y*.318));
   float fall=1025.*(dt-InputUV.x);
   return float3(fall*.092+sin(T+InputUV.y*45.)*5.,fall*.057,fall);
 """,{'InputUV':uv,'T':T})
 plug(offset,mp.MP_WORLD_POSITION_OFFSET)
 plug(color(m,.173,.203,.224,-239),mp.MP_EMISSIVE_COLOR)
 cd=node(m,u.MaterialExpressionPixelDepth,-820,517)
 opacity=link(m,'return (.074+.128*InputUV.y)*smoothstep(105.,352.,Depth);',{'InputUV':uv,'Depth':cd},-330,75,True)
 plug(opacity,mp.MP_OPACITY);finishmat(m)

def reconstruire():
 verifier_monde()
 for k,teinte in (('gneiss',(.104,.104,.121)),('gneissFer',(.066,.075,.085)),('gneissOr',(.124,.109,.086))):
  wet(k,teinte)
 averse()
 ghost()
 hearth()
 opaline()

