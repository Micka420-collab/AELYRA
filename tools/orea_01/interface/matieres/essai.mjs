// Rend les matières de l'interface dans un navigateur, hors d'Unreal : la syntaxe et l'aspect se
// contrôlent avant d'ouvrir l'éditeur. Le code HLSL du dossier est traduit tel quel en GLSL.
//   node essai.mjs TEXTURES SORTIE [plan.png]
import {createRequire} from 'node:module';
import {readFileSync,existsSync,mkdirSync} from 'node:fs';
import {dirname,join} from 'node:path';
import {fileURLToPath} from 'node:url';
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT||'playwright');
const ici=dirname(fileURLToPath(import.meta.url));
const [textures,sortie,plan]=process.argv.slice(2);
mkdirSync(sortie,{recursive:true});
const glsl=t=>t
  .replace(/Texture2DSampleGrad\((\w+), \w+Sampler,/g,'textureGrad($1,')
  .replace(/Texture2DSample\((\w+), \w+Sampler,/g,'texture($1,')
  .replace(/\bfloat([234])\b/g,'vec$1').replace(/\blerp\b/g,'mix').replace(/\bfrac\b/g,'fract')
  .replace(/\bddx\b/g,'dFdx').replace(/\bddy\b/g,'dFdy').replace(/\batan2\b/g,'atan')
  .replace(/\bsaturate\b/g,'sature').replace(/\breturn /g,'sortie=');
const donnee=f=>'data:image/png;base64,'+readFileSync(f).toString('base64');
const image=n=>{const f=join(textures,`T_UI_${n}.png`);return existsSync(f)?donnee(f):null};
const cas=[
  ['vie-pleine','Vie',240,15,{Vie:1,Traine:1}],
  ['vie-perte','Vie',240,15,{Vie:.45,Traine:.72,Choc:.25}],
  ['vie-alerte','Vie',240,15,{Vie:.14,Traine:.14,Alerte:1,Temps:.25}],
  ['vie-soin','Vie',240,15,{Vie:.8,Traine:.8,Soin:.5}],
  ['vie-vide','Vie',240,15,{Vie:0,Traine:0}],
  ['sort-pret','Medaillon',58.8,58.8,{Image:'Sort_Yin_X'}],
  ['sort-recharge','Medaillon',58.8,58.8,{Image:'Sort_Yin_X',Recharge:.62}],
  ['sort-debut','Medaillon',58.8,58.8,{Image:'Sort_Kwang_L',Recharge:1}],
  ['sort-retour','Medaillon',58.8,58.8,{Image:'Sort_Yin_L',Eclat:.8}],
  ['sort-gris','Medaillon',86.8,86.8,{Image:'Sort_Voyageur_X',Gris:1}],
  ['carte-proche','Carte',138,138,{Centre:[.49,.495,.2246],Caps:[.12,.20,0],Repere:[.42,-.38,1],Temps:.5}],
  ['carte-bord','Carte',138,138,{Centre:[.49,.495,.2246],Caps:[.75,.70,0],Repere:[.80,.314,2]}],
  ['carte-limite','Carte',138,138,{Centre:[.93,.06,.2246],Caps:[0,0,0],Repere:[0,0,0]}],
];
const page=await (await (await chromium.launch()).newContext({viewport:{width:1100,height:760},deviceScaleFactor:1})).newPage();
const erreurs=[];
page.on('console',m=>{if(m.type()==='error')erreurs.push(m.text())});
await page.setContent('<body style="margin:0;background:#33434b;font:13px sans-serif;color:#eee;display:flex;flex-wrap:wrap;gap:14px;padding:14px;align-items:flex-end"></body>');
const ENTREES={Vie:['Vie','Traine','Alerte','Choc','Soin'],Medaillon:['Recharge','Eclat','Gris'],Carte:['Centre','Caps','Repere']};
for(const [nom,mat,l,h,v] of cas){
  const code=glsl(readFileSync(join(ici,mat+'.hlsl'),'utf8'));
  const noms=ENTREES[mat],vec=mat==='Carte';
  const tete=`#version 300 es
precision highp float;precision highp int;in vec2 UV;out vec4 rendu;uniform float Temps;
${noms.map(n=>`uniform ${vec?'vec3':'float'} ${n};`).join('')}
uniform sampler2D ${mat==='Carte'?'Plan,Fleche':'Image'};
float sature(float x){return clamp(x,0.,1.);}vec2 sature(vec2 x){return clamp(x,0.,1.);}vec3 sature(vec3 x){return clamp(x,0.,1.);}
void main(){vec4 sortie=vec4(0.);${mat==='Medaillon'?'vec3 Couleur=texture(Image,UV).rgb;':''}{
${code}
}vec3 k=clamp(sortie.rgb,0.,1.);k=mix(1.055*pow(k,vec3(1./2.4))-.055,k*12.92,step(k,vec3(.0031308)));rendu=vec4(k*sortie.a,sortie.a);}`;
  const im=mat==='Carte'?{Plan:plan?donnee(plan):null,Fleche:image('Fleche')}:mat==='Medaillon'?{Image:image(v.Image)}:{};
  const r=await page.evaluate(async({nom,tete,l,h,v,im,vec})=>{
    const k=1.25*1.395,c=document.createElement('canvas');c.width=Math.round(l*k);c.height=Math.round(h*k);
    const g=c.getContext('webgl2',{premultipliedAlpha:true,preserveDrawingBuffer:true});
    const sh=(t,s)=>{const o=g.createShader(t);g.shaderSource(o,s);g.compileShader(o);if(!g.getShaderParameter(o,g.COMPILE_STATUS))throw Error(nom+' : '+g.getShaderInfoLog(o));return o};
    const p=g.createProgram();
    g.attachShader(p,sh(g.VERTEX_SHADER,`#version 300 es
out vec2 UV;void main(){vec2 a=vec2(gl_VertexID&1,gl_VertexID>>1);UV=vec2(a.x,1.-a.y);gl_Position=vec4(a*2.-1.,0.,1.);}`));
    g.attachShader(p,sh(g.FRAGMENT_SHADER,tete));g.linkProgram(p);
    if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(nom+' : '+g.getProgramInfoLog(p));
    g.useProgram(p);let i=0;
    for(const [n,src] of Object.entries(im)){
      g.activeTexture(g.TEXTURE0+i);g.bindTexture(g.TEXTURE_2D,g.createTexture());
      if(src){const o=new Image;o.src=src;await o.decode();g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);g.texImage2D(g.TEXTURE_2D,0,g.SRGB8_ALPHA8,g.RGBA,g.UNSIGNED_BYTE,o)}
      else{const t=document.createElement('canvas');t.width=t.height=512;const x=t.getContext('2d');x.fillStyle='#31565c';x.fillRect(0,0,512,512);x.fillStyle='#9a835c';x.fillRect(0,210,512,60);x.fillStyle='#6d4a3a';for(let a=20;a<512;a+=70)x.fillRect(a,140,46,56);g.texImage2D(g.TEXTURE_2D,0,g.SRGB8_ALPHA8,g.RGBA,g.UNSIGNED_BYTE,t)}
      g.generateMipmap(g.TEXTURE_2D);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);
      for(const w of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,w,g.CLAMP_TO_EDGE);
      g.uniform1i(g.getUniformLocation(p,n),i++);
    }
    for(const [n,x] of Object.entries(v)){const o=g.getUniformLocation(p,n);if(Array.isArray(x))g.uniform3f(o,...x);else if(typeof x==='number')g.uniform1f(o,x)}
    g.viewport(0,0,c.width,c.height);g.drawArrays(g.TRIANGLE_STRIP,0,4);
    const px=new Uint8Array(c.width*c.height*4);g.readPixels(0,0,c.width,c.height,g.RGBA,g.UNSIGNED_BYTE,px);
    let max=0,opaques=0;for(let a=0;a<px.length;a+=4){max=Math.max(max,px[a],px[a+1],px[a+2]);opaques+=px[a+3]>250}
    const d=document.createElement('div');d.append(c,document.createElement('br'),nom);document.body.append(d);
    return {taille:[c.width,c.height],max,opaques:+(opaques/(c.width*c.height)).toFixed(3),erreur:g.getError()};
  },{nom,tete,l,h,v,im,vec});
  console.log(nom.padEnd(14),JSON.stringify(r));
}
await page.screenshot({path:join(sortie,'matieres.png')});
if(erreurs.length)console.log('ERREURS',erreurs);
await page.context().browser().close();
