"""Actual integrated UI + serialized settings transaction double. No real IndexedDB or service worker."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json,re,os,base64
P=Path('.');html=(P/'index.html').read_text(); checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
# Use actual CSS and 8 accepted backgrounds; use a small subset of real companion artwork to limit local loading.
paths={}
for file in (P/'assets').rglob('*'):
 if file.is_file() and file.suffix in ['.webp','.png','.svg']:
  mime={'.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml'}[file.suffix];data=file.read_bytes();key=str(file)
  if not ('habitats/' in key or file.suffix=='.svg' or 'hq-adult-animal/' in key or 'hq-teen/animal' in key or 'hq-growth/animal-teen' in key):mime='image/png';data=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aU2sAAAAASUVORK5CYII=')
  paths[key]={'type':mime,'data':base64.b64encode(data).decode()}
blobjs='const embeddedAssets='+json.dumps(paths,separators=(',',':'))+''';const blobPaths={};for(const[k,v]of Object.entries(embeddedAssets)){const t=atob(v.data),a=new Uint8Array(t.length);for(let i=0;i<t.length;i++)a[i]=t.charCodeAt(i);blobPaths[k]=URL.createObjectURL(new Blob([a],{type:v.type}));}function mapArtUrls(text){return text.replace(/url\\((['"]?)(?:\\.\\/)?(assets\\/[^)'"\\s]+)\\1\\)/g,(whole,q,path)=>blobPaths[path.split('?')[0]]?'url('+blobPaths[path.split('?')[0]]+')':whole);}'''
styles=[]
for url in re.findall(r'<link rel="stylesheet" href="([^"?]+)[^"]*">',html):styles.append((P/url).read_text())
html=re.sub(r'<link\b[^>]*>','',html);html=re.sub(r'<script src="[^"]+"></script>','',html)
html=html.replace('</head>','<script>'+blobjs+'\nconst style=document.createElement("style");style.textContent=mapArtUrls('+json.dumps('\n'.join(styles))+');document.head.append(style);</script></head>')
fixture=r'''window.HAM={};const records=new Map(),copy=x=>structuredClone(x),petKey='petGameStateV1',roomKey='petRoomRewardsV1';let tail=Promise.resolve(),failNext=false;const ymd=()=>new Date().toISOString().slice(0,10);
function seed(id='test-animal',type='animal',affection=100){return {version:2,enabled:true,startedMonth:'2026-01',activePet:{id,type,name:'QA',startedMonth:'2026-01',bornAt:'2026-01-01',affection,traits:{pet:0,food:0,play:0,calm:0},daily:{date:ymd(),used:0,traitsUsed:0}},collection:[],awards:{'2026-01':{petId:id,points:1000,items:[],bonus:0},'2026-02':{petId:'older',points:500,items:[],bonus:0},'2026-03':{petId:'older',points:500,items:[],bonus:0}}};}
records.set(petKey,{key:petKey,value:seed()});HAM.DB={get:async(s,k)=>s==='settings'?copy(records.get(k)):undefined,getAll:async()=>[],put:async(s,x)=>{if(s==='settings')records.set(x.key,copy(x));},ymd,currentMonth:()=>ymd().slice(0,7),now:()=>new Date().toISOString(),uid:()=>crypto.randomUUID(),prevMonth:s=>{const [y,m]=s.split('-').map(Number);return new Date(Date.UTC(y,m-2,1)).toISOString().slice(0,7)}};HAM.DB.stableStringify=v=>JSON.stringify(v,(_,x)=>x&&typeof x==='object'&&!Array.isArray(x)?Object.fromEntries(Object.keys(x).sort().map(k=>[k,x[k]])):x);HAM.DB.householdEvidence=async()=>{const names=['transactions','monthStatus','settings','cardImports','accounts','assetSnapshots','pointAccounts','pointSnapshots','paymentPlans','categoryRules'];const out={};for(const n of names)out[n]=await HAM.DB.getAll(n);const pet=await HAM.DB.get('settings','petGameStateV1');if(pet)out.settings=[pet];return out;};HAM.DB.commitRewardLedger=async(expected,owner,awards,normalize)=>{const now=await HAM.DB.get('settings','petGameStateV1');const old=normalize(now?.value);if(old.activePet?.id!==owner||!old.enabled||HAM.DB.stableStringify(now)!==HAM.DB.stableStringify(expected.settings.find(x=>x.key==='petGameStateV1')))throw Error('stale QA pet');await HAM.DB.put('settings',{...now,value:{...old,awards}});};HAM.Analysis={};function validPetGrowth(value){
    return value&&value.version===1&&['baby','teen','adult'].includes(value.stage)&&typeof value.deferred==='boolean'&&
      ['teenAt','adultAt'].every(k=>value[k]===null||(typeof value[k]==='string'&&Number.isFinite(Date.parse(value[k]))));
  }

let failGrowth=false;
HAM.DB.validPetGrowth=validPetGrowth;
HAM.DB.comparePetGrowth=async(id,expected,value,minPoints=0)=>{
 const key='petGrowthStageV1:'+id,old=records.get(key)?.value??null,pet=records.get(petKey)?.value;
 if(failGrowth){failGrowth=false;throw Error('simulated growth save error');}
 if(pet?.activePet?.id!==id||JSON.stringify(old)!==JSON.stringify(expected??null)||!validPetGrowth(value))throw Error('stale or invalid growth');
 const pts=Object.values(pet.awards).filter(a=>a.petId===id).reduce((n,a)=>n+a.points,0);
 if(pts<minPoints)throw Error('insufficient points');
 records.set(key,{key,value:copy(value)});
};

const transactionDB={transaction(name,mode){if(name!=='settings')throw Error(name);let finish;const prev=tail;tail=new Promise(r=>finish=r);let aborted=false,staged=null,requests=[];const tx={objectStore(){return {get(k){let r={};requests.push([k,r]);return r},put(v){if(mode!=='readwrite')throw Error('readonly');staged=copy(v)}}},abort(){aborted=true}};prev.then(()=>{try{for(const [k,r] of requests){if(aborted)break;r.result=copy(records.get(k));r.onsuccess?.()}if(aborted)tx.onabort?.();else if(staged&&failNext){failNext=false;tx.onabort?.();}else{if(staged)records.set(staged.key,staged);tx.oncomplete?.()}}finally{finish()}});return tx;}};
'''
js=[fixture]+[(P/n).read_text() for n in ['pet-art.js','pet-illustration.js','sleep-controller.js','teen-art-data.js','pet-teen.js','adult-animal-art-data.js','pet-adult-animal.js','pet-game.js','pet-room-store.js','pet-room.js']]
js=[x.replace("im.src=p+'?v=0273c1'","im.src=blobPaths[p]||p+'?v=0273c1'").replace("im.src=url+'?v=0273c1'","im.src=blobPaths[url]||url+'?v=0273c1'") for x in js]
for i,x in enumerate(js):
 if 'function createSleepController(' in x:js[i]=x+"\nconst savedController=createSleepController;createSleepController=opts=>{const ctl=savedController({...opts,short:false});window.__adultQaController=ctl;return ctl};"
# Resolve inline artwork URLs using the same mutation approach as the independent prototype.
js.append(r'''function mapInline(root){for(const el of [root,...(root.querySelectorAll?.('[style]')||[])]){if(el.nodeType!==1)continue;const old=el.getAttribute('style');if(old){const next=mapArtUrls(old);if(next!==old)el.setAttribute('style',next);}}}new MutationObserver(ms=>{for(const m of ms){if(m.type==='attributes')mapInline(m.target);else for(const n of m.addedNodes)mapInline(n);}}).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['style']});function nav(n){for(const el of document.querySelectorAll('[data-screen]'))el.classList.toggle('active',el.dataset.screen===n);HAM.PetGame.onScreen(n);window.scrollTo(0,0)}for(const b of document.querySelectorAll('[data-nav],[data-go]'))b.onclick=()=>nav(b.dataset.nav||b.dataset.go);window.qa={nav,records,seed,fail:()=>{failNext=true},stored:()=>copy(records.get(roomKey)?.value),pet:()=>copy(records.get(petKey)?.value),replace:async(p,q)=>HAM.PetGame.replaceStoredData(async()=>{records.set(petKey,{key:petKey,value:p});if(q)records.set(roomKey,{key:roomKey,value:q});else records.delete(roomKey);})};(async()=>{HAM.PetRoom.init(transactionDB);await HAM.PetGame.init(nav);document.body.classList.remove('app-booting');nav('pet');window.ready=true;})().catch(e=>console.error(e));''')
js.append("window.forceAdultSleep=()=>{const ctl=window.__adultQaController;ctl.forceSleep()};")
html=html.replace('</body>', '\n'.join('<script>'+s+'</script>' for s in js)+'</body>')

with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox','--disable-dev-shm-usage']);p=b.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True);p.set_default_timeout(12000);p.on('pageerror',lambda e:errors.append(str(e)));p.set_content(html,wait_until='domcontentloaded');p.wait_for_function('window.ready && document.querySelector("#petAvatar .adult-live canvas")');p.wait_for_function('!document.querySelector("#furnRest").disabled');ck('adult furniture renderer ready',True)
 p.locator('#furnitureQa>summary').click();p.locator('#furnRest').select_option('bed');p.wait_for_function('qa.stored()?.rooms["test-animal"]?.rest==="bed"&&!document.querySelector("#furnRest").disabled');ck('bed stored',True);p.evaluate('forceAdultSleep()');p.wait_for_function('HAM.PetGame.sleepSnapshot()?.bedPhase==="first"');ck('first drowsy',True);p.wait_for_function('HAM.PetGame.sleepSnapshot()?.bedPhase==="travel"');ck('travel phase',True);p.wait_for_function('HAM.PetGame.sleepSnapshot()?.bedPhase==="second"');ck('second drowsy after travel',True);p.wait_for_function('document.querySelector("#petAvatar .adult-live canvas")?.dataset.sleepPose==="true"');ck('sleep after arrival',p.evaluate('HAM.PetGame.sleepSnapshot()?.state==="sleep"&&document.querySelector("#petRoom").dataset.furnLink==="bed"&&!HAM.PetRoom.moving()'));Path('artifacts').mkdir(exist_ok=True);p.locator('#petRoom').screenshot(path='artifacts/adult_bed.png');p.evaluate('document.querySelector("[data-pet-action=brush]").click()');p.wait_for_function('document.querySelector("#petAvatar .adult-live")?.dataset.action==="brush"');ck('wake and brush',True);p.wait_for_function('document.querySelector("#petAvatar .adult-live")?.dataset.action==="idle"');ck('brush returns',True);ck('no JS errors',not errors);b.close()
Path('AI_QA_0273c1_adult_furniture.json').write_text(json.dumps({'checks':checks,'count':len(checks),'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
