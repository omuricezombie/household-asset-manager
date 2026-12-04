from pathlib import Path
r=Path('artifacts');r.mkdir(exist_ok=True)
s=Path('tests/pet_room_browser_mock.py').read_text().split('with sync_playwright() as pw:')[0]
# Real representative animal and fairy art, all accepted habitats; other species placeholder only.
s=s.replace("'hq-teen/animal' in key or 'hq-growth/animal-teen' in key", "any(t in key for t in ('hq-teen/animal','hq-growth/animal-','hq-baby/animal-','hq-growth/fairy-','hq-baby/fairy-','animal-','fairy-','pet-unified-atlas'))")
s=s.replace("const ymd=()=>new Date().toISOString().slice(0,10);", "const ymd=()=> '2026-11-29';")
s=s.replace("uid:()=>crypto.randomUUID()", "uid:()=>('test-'+Date.now()+'-'+Math.random().toString(36).slice(2))")
s=s.replace("HAM.Analysis={};", '''HAM.Analysis={};
const growthKey=id=>'petGrowthStageV1:'+id;
function albumSeed(mode='normal'){
 const p=seed('test-animal','animal',65);p.activePet.name='こむぎ';p.activePet.bornAt='2026-07-01';p.activePet.startedMonth='2026-07';p.startedMonth='2026-01';
 const old={...seed('old-fairy','fairy',100).activePet,name:'ひかり',bornAt:'2026-01-03',completedAt:'2026-06-30',finalLevel:6,earnedPoints:1000,finalPersonality:'のんびり'};
 p.collection=[old]; const award=(id,bonus,items=[])=>({petId:id,bonus,items,points:bonus+items.reduce((n,i)=>n+i.points,0),earnedAt:'2026-10-31'});
 const item=(category,kind)=>({category,kind,points:100,target:2000,best:2000});
 p.awards={'2026-01':award(old.id,150,[item('日用品','new')]),'2026-02':award(old.id,150,[item('日用品','maintain')]),'2026-03':award(old.id,150), '2026-04':award(old.id,150,[item('食費','new')]),'2026-07':award(p.activePet.id,150), '2026-08':award(p.activePet.id,150,[item('食費','new')]),'2026-09':award(p.activePet.id,150,[item('食費','maintain')]),'2026-10':award(p.activePet.id,0), '2026-06':award('unowned-old',150)};
 if(mode==='corrected')p.awards['2026-08']=award(p.activePet.id,0);
 if(mode==='early'){p.activePet.bornAt='';p.awards=Object.fromEntries(Object.entries(p.awards).filter(([m,a])=>a.petId!==p.activePet.id));}
 if(mode==='noactive')p.activePet=null;
 return p;
}
function seedGrowth(mode){records.set(growthKey('test-animal'),{key:growthKey('test-animal'),value:{version:1,stage:mode==='early'?'baby':'teen',deferred:false,teenAt:mode==='early'?null:'2026-09-02T02:00:00Z',adultAt:null}});records.set(growthKey('old-fairy'),{key:growthKey('old-fairy'),value:{version:1,stage:'adult',deferred:false,teenAt:null,adultAt:'2026-06-20T00:00:00Z'}});}
seedGrowth('normal');records.set(petKey,{key:petKey,value:albumSeed()});''')
s=s.replace('const transactionDB=',"""let failName=false,nameGate=null,nameRelease=null;
HAM.DB.comparePetName=async(id,expected,name,normalize)=>{if(nameGate)await nameGate;if(failName){failName=false;throw Error('simulated name save error')}const row=records.get(petKey),v=normalize(row?.value);if(!v.enabled||v.activePet?.id!==id||v.activePet.name!==expected)throw Error('stale pet');records.set(petKey,{key:petKey,value:{...row.value,activePet:{...row.value.activePet,name}}})};
window.nameTest={fail:()=>{failName=true},hold:()=>{nameGate=new Promise(r=>nameRelease=r)},release:()=>{nameGate=null;nameRelease?.()}};
const transactionDB=""")
exec(s)
html=html.replace('<p class="sub">v0.2.69-candidate.1</p>','<p class="sub">相棒の名前変更｜v0.2.69-candidate.1 統合確認</p>')
html=html.replace('</body>', '''<script>
const banner=document.createElement('section');banner.className='card';banner.style.cssText='margin:12px;padding:12px';banner.innerHTML=`<strong>相棒の名前変更｜v0.2.69-candidate.1 統合確認</strong><p class="muted">架空データのみ。現在の相棒は動物風、歴代は妖精風の代表画像。実データ・IndexedDB・本番保存に接続しません。試験用の他種族画像は省略しています。</p><div style="display:grid;grid-template-columns:1fr 1fr;gap:6px"><button data-album-mode="normal">通常の記録</button><button data-album-mode="corrected">報酬訂正後</button><button data-album-mode="early">記録が少ない相棒</button><button data-album-mode="noactive">歴代の相棒のみ</button></div><button id="jumpAlbum" style="width:100%;margin-top:8px">思い出・記念品を開く</button><p id="albumFixtureStatus" class="muted"></p>`;
document.querySelector('[data-screen="pet"]').prepend(banner);
const openAlbum=()=>{const el=document.querySelector('#petAlbum');el.open=true;el.scrollIntoView({block:'start'});};
window.albumFixture=async mode=>{seedGrowth(mode);await qa.replace(albumSeed(mode),null);document.querySelector('#albumFixtureStatus').textContent='試験状態：'+mode;openAlbum();};
for(const b of banner.querySelectorAll('[data-album-mode]'))b.onclick=()=>void albumFixture(b.dataset.albumMode);
document.querySelector('#jumpAlbum').onclick=openAlbum;
</script></body>''')
(r/'household_rename_0269c1.html').write_text(html)
print('preview bytes',len(html.encode()))
