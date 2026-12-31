// Test des transformations uniquement, sans navigateur ni rendu GPU.
const fs=require('node:fs'),vm=require('node:vm')
const page=fs.readFileSync('Maison-Sauge.html','utf8')
const source=page.split('<script>')[1].split('</script>')[0]
const checks=`
if (Object.keys(G).length!==67 || L.length!==146) throw Error("Catalogue")
for(const [id,[coords,faces,uv]] of Object.entries(G)){
 if(faces.length%4 || coords.length%3 || uv.length!==faces.length*1.5) throw Error(id)
 if(uv.some(c=>!Number.isFinite(c)||c<0||c>1)) throw Error("UV "+id)
}
const lamp=L.find(row=>row[0]==='Lanterne')
const on=lights(L,false)
if(on.length!==48||on.filter((x,j)=>j%4===3&&x>0).length!==10)throw Error('Éclairage')
const moved=lamp.slice();moved[1]+=1
if(Math.abs(lights([moved],false)[0]-lamp[1]-1)>1e-5)throw Error('Déplacement lumière')
moved[7]=true
if(lights([moved],true).some(Boolean))throw Error('Lumière masquée')
refresh=()=>{}
const h=L.find(x=>x[0]=='Poignee')
i=L.findIndex(x=>x[0]=='Porte')
const a=L[i],near=(a,b)=>{if(Math.abs(a-b)>1e-8)throw Error(a+' != '+b)}
const reset=h.slice()
door();near(h[1],-.62);near(h[2],1.28);door()
for(let j=1;j<=4;j++)near(h[j],reset[j])
edit(p=>{p[1]+=.8;p[2]-=.5;p[3]+=.3;p[4]+=Math.PI/2})
near(h[1],.18);near(h[2],.78);near(h[3],1.34);near(h[4],Math.PI/2)
door();door();near(a[4],Math.PI/2)
edit(p=>p[7]=true);if(!h[7])throw Error('Poignée visible')
;[L,i]=hist.pop();if(L.find(x=>x[0]=='Poignee')[7])throw Error('Annulation')
`
new vm.Script(source)
vm.runInNewContext(source.split('function save()')[0]+checks,{structuredClone},{timeout:5000})
console.log('OK - lumières, pivot, fermeture, déplacements, rotation, masquage, annulation')
