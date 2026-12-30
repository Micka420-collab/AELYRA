"""Oréa • Matériaux périodiques de 32 cm. Dépendances : numpy, Pillow.
python patine.py dossier_de_sortie [taille]
Les hauteurs sont en millimètres. Les aplats de couleur sont modulés par
l'instance du matériau, sans reflets ni éclairage peints dans l'albédo.
"""
from pathlib import Path
import math
import sys
import json
import numpy as np
from PIL import Image

F=np.float32
TAU=F(2*math.pi)

def sat(x):
    return np.clip(x,0.,1.)

def s(a,b,x):
    q=sat((x-a)/(b-a))
    return q*q*(3.-2.*q)

def grain(rng,n,w,h=None):
    """Champ bicubique avec garde circulaire de trois échantillons."""
    if h is None:h=w
    h,w=min(h,n),min(w,n)
    z=rng.standard_normal((h,w),dtype=F)
    if w==h==n:return z
    pad=3
    im=Image.fromarray(np.pad(z,pad,mode='wrap'))
    out=im.resize((n,n),Image.Resampling.BICUBIC,
                  box=(pad,pad,pad+w,pad+h))
    return np.asarray(out,dtype=F)

def stamp(a,x,y,Z,indices):
    iy,ix=indices
    n=len(a)
    k=np.ix_((iy+y)%n,(ix+x)%n)
    a[k]=np.maximum(a[k],Z)

def circles(rng,n,count,min_mm,max_mm,hammer=False):
    out=np.zeros((n,n),F)
    unit=n/320.
    for j in range(count):
        radius=unit*float(np.exp(rng.uniform(math.log(min_mm),math.log(max_mm))))
        size=int(np.ceil(radius*(1.68 if hammer else 1.35)+.5))
        v=np.arange(-size,size+1,dtype=np.int32)
        d=v.astype(F)
        x,y=rng.integers(0,n,2)
        u=(d+rng.uniform(-.45,.45))/(radius+.21)
        w=(d+rng.uniform(-.45,.45))[:,None]/(radius*rng.uniform(.64,1.26)+.21)
        if hammer:
            # Impact oblique, panne à angles adoucis, rebord poli. La pente
            # retombe à zéro avant le bord du tampon pour éviter tout cercle net.
            a=rng.uniform(-math.pi,math.pi)
            c,t=math.cos(a),math.sin(a)
            p,q=c*u+t*w,c*w-t*u
            p+=rng.uniform(-.27,.27)*q*q
            q+=rng.uniform(-.14,.14)*p*p
            f=sat(1.-(.76*(p*p+q*q)+.24*(p**4+q**4)))
            f=f*f*(3.-2.*f)
        else:
            f=sat(1-u*u-w*w)
            f=f*(1.8-.8*f)
        stamp(out,x,y,rng.uniform(.3,1.)*f,(v,v))
    return out

def scratches(rng,n,count,fuzz=False):
    """Stries fines en faisceaux de longueurs variables, extrémités effilées."""
    out=np.zeros((n,n),F)
    unit=n/320.
    for j in range(count):
        center=rng.uniform(0.,n,2)
        angle=rng.normal(.22,.19) if j%3==0 else rng.uniform(-math.pi,math.pi)
        scale=rng.uniform(1.,5.) if fuzz else float(np.exp(rng.uniform(.15,3.8)))
        for k in range(rng.choice((1,1,1,2,2,3,5))):
            a=angle+rng.normal(0,.044)
            c,t=math.cos(a),math.sin(a)
            x,y=np.rint(center+rng.normal(0,.08*scale*unit,2)).astype(np.int32)
            half=max(1.,scale*unit*rng.uniform(.22,.56))
            rad=unit*rng.uniform(.034,.12) if fuzz else unit*rng.uniform(.057,.267)
            bend=rng.uniform(-.017,.017)*half
            dx,dy=[int(math.ceil(abs(h*half)+rad+abs(bend)+1)) for h in (c,t)]
            ix=np.arange(-dx,dx+1,dtype=np.int32)
            iy=np.arange(-dy,dy+1,dtype=np.int32)
            u=ix.astype(F)+rng.uniform(-.48,.48)
            v=iy.astype(F)[:,None]+rng.uniform(-.48,.48)
            d=sat(1.-((u*c+v*t)/half)**2)
            dist=np.abs(-u*t+v*c+d*bend)
            width=rad*np.sqrt(d)
            cover=sat(width+.53-dist)*sat(2*width)
            amount=cover*d**.34*rng.uniform(.33,1.)
            stamp(out,x,y,amount,(iy,ix))
    return out

def forge(r,n):
    broad=grain(r,n,5)*.51+grain(r,n,18)*.42+grain(r,n,57)*.33
    ox=s(.59,1.75, broad+grain(r,n,122)*.25+grain(r,n,522)*.21)
    tooth=grain(r,n,790)
    # Sels isolés dans l'oxyde, marques de marteau et piqûres profondes.
    brine=ox*s(.31,1.28,tooth*.63+grain(r,n,235)*.6)
    pits=circles(r,n,3700,.118,1.08)*(.24+.76*sat(.28+ox+tooth*.45))
    hammer=circles(r,n,2080,2.4,9.3,True)
    # Fines passes de polissage sur deux axes, avec rayures transversales.
    polish=grain(r,n,11,1638)*.46+grain(r,n,65,1120)*.39+grain(r,n,1688,29)*.19
    fine=grain(r,n,n)
    cut=scratches(r,n,495)
    scuff=scratches(r,n,1230,True)
    h=(broad*.125+grain(r,n,82)*.031-hammer*.203+polish*.008+
       tooth*.004+fine*.0037-brine*.028-pits*.113-cut*.085-scuff*.038)
    alb=220.-broad*7.-ox*17.-brine*22.-pits*45.+tooth*3.+polish*6.+fine*2.9+cut*27.+scuff*14.
    rough=np.clip(.331+broad*.051+ox*.128+brine*.242+tooth*.029+
                  polish*.058+fine*.016+hammer*.041+pits*.201-cut*.152-scuff*.102,.148,.91)
    return alb,h,1.-pits*.38-brine*.10-cut*.091,rough,sat(1.-brine*.76-ox*.113-pits*.32),ox*10.-1.

def pebbles(r,n):
    """Grain de cuir irrégulier déformé, sans rupture aux bords."""
    w,h=156,199
    v=(np.arange(n,dtype=F)+.5)/n
    x=v*w+grain(r,n,12)*1.79+grain(r,n,63)*.202+grain(r,n,270)*.058
    y=v[:,None]*h+grain(r,n,15)*1.62+grain(r,n,60)*.187+grain(r,n,370)*.086
    u,v=np.floor(x).astype('int32'),np.floor(y).astype('int32')
    x-=u
    y-=v
    P=r.random((2,h,w),dtype=F)*.89+.055
    a=np.full_like(x,20.)
    b=a.copy()
    for i in range(-2,3):
        for j in range(-2,3):
            I,J=(v+i)%h,(u+j)%w
            d=(x-j-P[0,I,J])**2+(y-i-P[1,I,J])**2
            np.minimum(b,np.maximum(a,d),out=b)
            np.minimum(a,d,out=a)
    return np.sqrt(b)-np.sqrt(a)

def corroyage(r,n):
    base=grain(r,n,8)*.58+grain(r,n,24)*.46+grain(r,n,88)*.24
    pores=grain(r,n,796)
    grain_fin=grain(r,n,n)
    fissure=1.-s(.002,.186,pebbles(r,n))
    creux=fissure*sat(.52+.28*pores+.21*base)
    pli=np.abs(grain(r,n,11,28)*.88+grain(r,n,28,58)*.28+grain(r,n,166)*.064)
    ride=(1-s(.0,.17,pli))*sat(.41+base*.47)
    trace=scratches(r,n,127)
    h=base*.18+pores*.009+grain_fin*.005+grain(r,n,216)*.019-creux*.089-ride*.118-trace*.063
    alb=216.-base*12.-creux*41.-ride*27.+pores*3.+grain_fin*3.+trace*33.
    rough=np.clip(.54+.045*base+creux*.139+ride*.128+grain_fin*.044+pores*.036+trace*.18,.28,.92)
    return alb,h,1.-creux*.22-ride*.24-trace*.061,rough,0.,base*2.5+3.

def coutil(r,n):
    base=grain(r,n,6)*.52+grain(r,n,15)*.39+grain(r,n,81)*.25
    v=(np.arange(n,dtype=F)+.5)/n
    # Sergé 2/2 0,87 mm, fibres retordues dans chacune des deux directions.
    x=368*v+grain(r,n,8)*1.107+grain(r,n,48)*.18+grain(r,n,291)*.056
    y=368*v[:,None]+grain(r,n,10)*1.11+grain(r,n,62)*.21+grain(r,n,308)*.052
    u=1.-s(.23,.481,np.abs(x-np.rint(x)))
    w=1.-s(.20,.489,np.abs(y-np.rint(y)))
    warp=s(-.44,.44,np.sin(TAU*.25*(x-y+.5)))
    thread=u*warp+w*(1.-warp)
    retors=warp*np.cos(TAU*(1.75*x+.75*y))+(1.-warp)*np.cos(TAU*(1.75*y-.75*x))
    strands=warp*grain(r,n,658,27)+(1.-warp)*grain(r,n,35,702)
    fine=grain(r,n,n)
    # Petits points de renfort en quinconce, légèrement noyés dans le tissage.
    sx=(x%184)-92.
    sy=y/4.0+np.sign(sx)*.25
    hole=(1.-s(.11,.24,np.abs(sy-np.rint(sy))))*(1.-s(.11,.91,np.abs(np.abs(sx)-1.62)))
    seam=(1.-s(.088,.427,np.abs(np.abs(sx)-1.62)))*s(.032,.19,np.abs(sy-np.rint(sy)))
    h=base*.18+fine*.007+thread*.068+strands*.006+retors*.012+seam*.142-hole*.09
    alb=207.+thread*17.+base*8.+retors*4.+strands*5.+fine*3.4+seam*22.-hole*31.
    rough=np.clip(.818-thread*.076+fine*.039+strands*.022-seam*.146,.53,.98)
    return alb,h,.875+.118*thread-.12*hole,rough,0.,1.

def to_byte(p):
    return np.clip(np.rint(p),0.,255.).astype('uint8')

def normal_dx(h):
    # L'axe V descend dans le PNG. Les normales tangent DirectX ont Y vers le bas.
    scale=F(.5*h.shape[0]/320.)
    x=(np.roll(h,1,1)-np.roll(h,-1,1))*scale
    y=(np.roll(h,1,0)-np.roll(h,-1,0))*scale
    z=127.5/np.sqrt(1.+x*x+y*y)
    return np.stack((to_byte(127.5+z*x),to_byte(127.5+z*y),to_byte(127.5+z)),axis=2)

def statistics(im):
    assert im.dtype==np.uint8 and im.ndim==3 and im.shape[2]==3
    d=im.astype(F)
    # Mesurer le gradient de la couture comparé aux gradients intérieurs.
    ratios=[]
    for axis in (0,1):
        across=np.abs(d.take(-1,axis=axis)-d.take(0,axis=axis)).mean()
        interior=np.abs(np.diff(d,axis=axis)).mean()
        ratios.append(round(float(across/max(interior,.001)),3))
    return {'mean_rgb':[round(float(d[:,:,i].mean()),2) for i in range(3)],
            'seam_to_interior_gradient_yx':ratios}

def build(directory,size=2048):
    n=int(size)
    if n<128 or n>4096:raise ValueError('Résolution comprise entre 128 et 4096')
    folder=Path(directory)
    folder.mkdir(parents=True,exist_ok=True)
    data={'size':n,'tile_mm':320,'Albedo':'sRGB','ORM':['AO','roughness','metallic'],
          'Normal':'DirectX, green down','textures':{}}
    def save(serie,ch,im):
        f=folder/('T_'+serie+'_'+ch+'.png')
        Image.fromarray(im).save(f,compress_level=3)
        data['textures'][f.name]=statistics(im)
    for name,fn,seed in [('Forge',forge,3109),('Corroyage',corroyage,5183),('Coutil',coutil,2309)]:
        alb,h,ao,rough,metal,tone=fn(np.random.default_rng(seed),n)
        if not all(np.isfinite(p).all() for p in (alb,h,ao,rough,metal,tone)):
            raise ValueError('Canal non fini pour '+name)
        save(name,'Albedo',np.stack([to_byte(alb+tone),to_byte(alb),to_byte(alb-tone)],axis=2))
        save(name,'Normal',normal_dx(h))
        orm=np.empty((n,n,3),'uint8')
        for k,field in enumerate((ao,rough,metal)):orm[:,:,k]=to_byte(field*255.)
        save(name,'ORM',orm)
        del alb,h,ao,rough,metal,tone,orm,field
    (folder/'patine.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return data

if __name__=='__main__':
    build(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 2048)
