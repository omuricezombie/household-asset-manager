from pathlib import Path
import re
r=Path('artifacts');r.mkdir(exist_ok=True)
s=Path('tests/pet_room_browser_mock.py').read_text().split('with sync_playwright() as pw:')[0]
s=s.replace("'hq-growth/animal-teen' in key", "'hq-growth/animal-' in key or 'hq-baby/animal' in key or 'animal-' in key or 'pet-unified-atlas' in key")
s=s.replace('points:500,items:[],bonus:0},\'2026-02\'', 'points:100,items:[],bonus:0},\'2026-02\'',1)
s=s.replace("uid:()=>crypto.randomUUID()", "uid:()=>('test-'+Date.now()+'-'+Math.random().toString(36).slice(2))")
exec(s)
html=html.replace('<p class="sub">v0.2.69-candidate.1</p>','<p class="sub">成長確認・保留 0.2.69-candidate.1（統合確認）</p>')
html=html.replace('</body>', '''<script>
const banner=document.createElement('section');banner.className='card';banner.style.cssText='margin:12px;padding:12px';banner.innerHTML=`<strong>成長確認・保留 0.2.69-candidate.1｜試験専用</strong><p class="muted">動物風の相棒・架空データです。成長ポイントだけを切り替えて確認できます。家計や本番保存に接続しません。画面更新で試験データは初期化されます。</p><div style="display:grid;grid-template-columns:1fr 1fr;gap:6px"><button data-points="100">Lv.2（幼体）</button><button data-points="250">Lv.3（成長条件）</button><button data-points="1000">Lv.6（成体条件）</button><button data-points="5000">Lv.12（最高Lv）</button><button id="mockReload">保存状態の再読込</button><button id="mockFailure">次回成長保存を失敗</button><button id="mockReset">試験初期化</button><button id="jumpGrowth">成長確認へ移動</button></div><p id="mockStatus" role="status" class="muted"></p>`;
document.querySelector('[data-screen="pet"]').prepend(banner);
const msg=t=>document.querySelector('#mockStatus').textContent=t;
window.growthFixture={
 get:()=>copy(records.get('petGrowthStageV1:'+qa.pet()?.activePet?.id)?.value),
 points:async n=>{const p=qa.pet();if(!p.activePet)return;for(const a of Object.values(p.awards)){if(a.petId===p.activePet.id)a.points=0;}p.awards['2026-01']={petId:p.activePet.id,points:n,items:[],bonus:0};await qa.replace(p,qa.stored());msg(n+' pt の試験状態');},
 reload:async()=>{await qa.replace(qa.pet(),qa.stored());msg('保存済み設定を再読込しました。');},
 reset:async()=>{await qa.replace(qa.seed(),null);for(const k of records.keys())if(k.startsWith('petGrowthStageV1:'))records.delete(k);await qa.replace(qa.seed(),null);msg('初期化しました。');},
 fail:()=>{failGrowth=true;msg('次回の成長保存を失敗させます。');},
};
for(const b of banner.querySelectorAll('[data-points]'))b.onclick=()=>void growthFixture.points(Number(b.dataset.points));
document.querySelector('#mockReload').onclick=()=>void growthFixture.reload();document.querySelector('#mockFailure').onclick=()=>growthFixture.fail();document.querySelector('#mockReset').onclick=()=>void growthFixture.reset();document.querySelector('#jumpGrowth').onclick=()=>{const e=document.querySelector('#petGrowthPanel');(e.classList.contains('hidden')?document.querySelector('#petRoom'):e).scrollIntoView({block:'center'});};
</script></body>''')
(r/'growth_choice_0269c1.html').write_text(html)
print('preview bytes',len(html.encode()))
