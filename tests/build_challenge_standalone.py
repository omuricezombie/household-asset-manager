from pathlib import Path
import os
r=Path('artifacts');r.mkdir(exist_ok=True)
s=Path('tests/pet_room_browser_mock.py').read_text().split('with sync_playwright() as pw:')[0]
# Keep representative animal artwork, and all accepted backgrounds. Non-target species are not exposed in preview.
s=s.replace("'hq-growth/animal-teen' in key", "'hq-growth/animal-teen' in key or 'hq-baby/animal' in key or 'animal-' in key or 'pet-unified-atlas' in key")
s=s.replace("const ymd=()=>new Date().toISOString().slice(0,10);","const ymd=()=> '2026-11-29';let scenario='progress';")
s=s.replace("getAll:async()=>[]", "getAll:async(s)=>copy(sample(s))")
s=s.replace("HAM.Analysis={};",'''HAM.Analysis={};
function sample(s){
 const months=scenario==='insufficient'?['2026-09']:['2026-07','2026-08','2026-09'];
 const tx=months.flatMap(m=>[['食費',30000],['日用品',6000],['趣味費',4000],['医療',6000]].map(([category,amount])=>({month:m,date:m+'-10',kind:'expense',category,amount})));
 if(scenario!=='empty')tx.push(...[['食費',21000],['日用品',4200],['趣味費',4300],['医療',7000]].map(([category,amount])=>({month:'2026-11',date:'2026-11-12',kind:'expense',category,amount})),{month:'2026-11',kind:'income',amount:250000},{month:'2026-11',kind:'expense',category:'食費',amount:9000,isTemporaryExpense:true},{month:'2026-11',kind:'transfer',amount:30000});
 if(s==='transactions')return tx;
 if(s==='cardImports')return ['2026-08','2026-09','2026-10','2026-11',...(scenario==='final'?['2026-12','2027-01']:[])].map(m=>({paymentDate:m+'-10'}));
 if(s==='monthStatus')return ['final','pending'].includes(scenario)?[{month:'2026-11',completedAt:'2026-11-29'}]:[];
 return [];
}
function challengeSeed(){const p=seed();p.activePet.name='試作の相棒';p.categories=['食費','日用品','趣味費','医療'];p.awards['2026-10']={petId:p.activePet.id,points:100,items:[{category:'日用品',points:100,target:4500,best:4500,kind:'new'}],bonus:0};return p;}
records.set(petKey,{key:petKey,value:challengeSeed()});''')
s=s.replace("['pet-art.js','pet-illustration.js'", "['analysis.js','pet-art.js','pet-illustration.js'")
s=s.replace("includes(\"300\")", "includes(\"320\")")
exec(s)
# Add a separate fixture-only toolbar. No test controls in actual source.
html=html.replace('<p class="sub">v0.2.74-candidate.2</p>','<p class="sub">v0.2.74-candidate.2｜統合確認</p>')
html=html.replace('</body>', '''<script>
document.querySelector('#globalMonth').value='2026-11';document.querySelector('#globalMonth').disabled=true;for(const n of document.querySelectorAll('[data-nav]'))n.classList.toggle('active',n.dataset.nav==='pet');
const banner=document.createElement('section');banner.className='card';banner.style.cssText='margin:12px;padding:12px;';banner.innerHTML=`<strong>月次節約チャレンジ v0.2.74-candidate.2（試験専用）</strong><p class="muted">架空データ・2026年11月。選択すると試験状態を切り替えます。実データ・本番保存には接続しません。</p><div style="display:grid;grid-template-columns:1fr 1fr;gap:6px"><button data-scenario="progress">月途中</button><button data-scenario="pending">明細待ち</button><button data-scenario="final">月末確定</button><button data-scenario="insufficient">比較不足</button><button data-scenario="empty">今月未入力</button><button id="forceRoomError">保存エラー試験</button></div><p id="scenarioNote" class="muted"></p><button id="jumpChallenge">チャレンジへ移動</button>`;
document.querySelector('[data-screen="pet"]').prepend(banner);
window.setScenario=async name=>{scenario=name;await qa.replace(challengeSeed(),qa.stored());document.querySelector('#petChallenge').open=true;document.querySelector('#scenarioNote').textContent='試験状態：'+name;};
for(const b of banner.querySelectorAll('[data-scenario]'))b.onclick=()=>void setScenario(b.dataset.scenario);
document.querySelector('#jumpChallenge').onclick=()=>{const e=document.querySelector('#petChallenge');e.open=true;e.scrollIntoView({block:'center'});};
document.querySelector('#forceRoomError').onclick=()=>{document.querySelector('#furnitureQa').open=true;qa.fail();const e=document.querySelector('#furnBg');e.value=e.value==='dusk'?'lake':'dusk';e.dispatchEvent(new Event('change'));document.querySelector('#furnSaveStatus').scrollIntoView({block:'center'});};
</script></body>''')
(r/'monthly_challenge_v0274c2.html').write_text(html)
print('preview bytes',len(html.encode()))
