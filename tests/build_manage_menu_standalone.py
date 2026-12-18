"""Standalone Human QA: candidate markup/styles/scripts; only DB I/O and boot seed replaced. No real DB or SW."""
from pathlib import Path
import re,sys
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path('artifacts/household_v0280_manage_menu_qa.html')
out.parent.mkdir(parents=True,exist_ok=True)
html=Path('index.html').read_text();css='\n'.join(Path(n).read_text() for n in re.findall(r'<link rel="stylesheet" href="([^?]+)\?[^\"]+">',html))
# No production assets or real data needed for analysis-only confirmation.
css=re.sub(r'url\([^)]*assets/[^)]*\)', 'none',css)
html=re.sub(r'<link rel="(?:stylesheet|manifest)"[^>]+>','',html)
storage='''<script>(()=>{for(const k of ['localStorage','sessionStorage']){const d=new Map();Object.defineProperty(window,k,{value:{getItem:x=>d.get(String(x))??null,setItem:(x,v)=>d.set(String(x),String(v)),removeItem:x=>d.delete(String(x)),clear:()=>d.clear()},configurable:true});}})();</script>'''
html=html.replace('</head>',storage+'<style>'+css+'\n.qa-note{max-width:760px;margin:8px auto;padding:8px 12px;background:var(--card);font-size:12px;border:1px solid var(--line)}</style></head>')
html=html.replace('</header>','</header><div class="qa-note">管理メニュー r1：確認用・人工データのみ（保存はメモリ内）。右下の歯車から月末・データ管理へ。クイック入力設定も組込済み。再読込で初期状態。PWA・実データ保存は対象外です。</div>')
mem='''const mem=Object.fromEntries(STORES.map(n=>[n,[]]));
const clone=v=>v===undefined?undefined:JSON.parse(JSON.stringify(v));
const keyOf=(n,v)=>({meta:v.key,settings:v.key,assetSnapshots:[v.month,v.accountId],pointSnapshots:[v.month,v.pointAccountId],monthStatus:v.month}[n]??v.id);
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
async function open(){return null;}
// These isolated finance previews explicitly do not simulate pet-care persistence.
const recordPetCare=undefined,validPetCare=undefined;
async function get(n,k){return clone(mem[n].find(v=>same(keyOf(n,v),k)));}
async function getAll(n){return clone(mem[n]);}
async function put(n,v){const i=mem[n].findIndex(x=>same(keyOf(n,x),keyOf(n,v)));if(i<0)mem[n].push(clone(v));else mem[n][i]=clone(v);return keyOf(n,v);}
async function del(n,k){mem[n]=mem[n].filter(v=>!same(keyOf(n,v),k));}
async function clear(n){mem[n]=[];}
async function getAllByIndex(n,i,k){return clone(mem[n].filter(v=>same(v[i],k)));}
async function getByIndex(n,i,k){return (await getAllByIndex(n,i,k))[0];}
async function bulkPut(n,vs){for(const v of vs)await put(n,v);}
async function bulkDelete(n,ks){for(const k of ks)await del(n,k);}
async function assetTrendEvidence(){return {accounts:clone(mem.accounts),assetSnapshots:clone(mem.assetSnapshots)};}
async function transferBalanceEvidence(){return Object.fromEntries(['accounts','assetSnapshots','settings','transactions'].map(n=>[n,clone(mem[n])]));}
async function householdEvidence(){const names=['transactions','monthStatus','settings','cardImports','accounts','assetSnapshots','pointAccounts','pointSnapshots','paymentPlans','categoryRules'];return Object.fromEntries(names.map(n=>[n,clone(mem[n])]));}
async function atomicChanges(puts,deletes={},advanceGuard=null,expected=null){if(expected)for(const n of Object.keys(expected))if(stableStringify(mem[n])!==stableStringify(expected[n]))throw Error('stale QA fixture');for(const n of Object.keys(puts))await bulkPut(n,puts[n]);for(const n of Object.keys(deletes))await bulkDelete(n,deletes[n]);}
async function commitRewardLedger(expected,owner,awards,normalizeState){const row=expected.settings.find(x=>x.key==='petGameStateV1'),old=Number(row?.value?.version)>=2?row.value:normalizeState?.(row?.value);if(!old||old.activePet?.id!==owner||!old.enabled)throw Error('stale QA pet');await atomicChanges({settings:[{...row,value:{...old,awards}}]}, {}, null, expected);}
'''
fixture=Path('tests/analysis_swipe_fixture.js').read_text()
def inline(m):
 n=m.group(1).split('?')[0];s=Path(n).read_text()
 if n=='db.js':
  a=s.index('  function open(){');b=s.index('  function defaultCashPresets');logic=s[s.index('  const ADVANCE_METHODS'):s.index('  async function editTransactionAtomically')];s=s[:a]+mem+logic+'''\nfunction validPetGrowth(){return false;} async function comparePetGrowth(){throw Error('試作対象外');}async function comparePetName(){throw Error('試作対象外');}async function reviseManualExpense(){throw Error('分析QA対象外');}async function reviseManualCashDate(){throw Error('分析QA対象外');}async function registerAdvanceRepayment(){throw Error('分析QA対象外');}\n'''+"  async function seed(){\n    const m=await get('meta','app');\n    if(!m) await put('meta',{key:'app',schemaVersion:SCHEMA_VERSION,appVersion:APP_VERSION,createdAt:now(),updatedAt:now()});\n    else if(m.schemaVersion!==SCHEMA_VERSION) throw new Error(`schemaVersion ${m.schemaVersion} は未対応です。`);\n    if(!await get('settings','cashPresets')) await put('settings',{key:'cashPresets',value:defaultCashPresets()});\n    if(!await get('settings','reminderDay')) await put('settings',{key:'reminderDay',value:10});\n    if(!(await getAll('accounts')).length){await bulkPut('accounts',[\n      {id:'cash-wallet',name:'財布現金',category:'cash',active:true,sortOrder:20,createdAt:now()},\n      {id:'stock-total',name:'株式',category:'stock',active:true,sortOrder:30,createdAt:now()},\n      {id:'dc-total',name:'DC',category:'dc',active:true,sortOrder:40,createdAt:now()}\n    ]);}\n    if(!(await getAll('pointAccounts')).length) await put('pointAccounts',{id:'dpoint',name:'dポイント',active:true,sortOrder:10,createdAt:now()});\n  }\n\n"+s[b:];s=s.replace("const DB_NAME='householdAssetManagerDB_v2'","const DB_NAME='analysisQA-memory-only'");s+='\n'+fixture
 if n=='app.js':
  s=s.replace('await DB.open();await DB.seed();','await DB.open();await DB.seed();await seedAnalysisQA();',1)
  s=s.replace("if(location.protocol==='https:'||location.hostname==='localhost') navigator.serviceWorker?.register('service-worker.js',{updateViaCache:'none'}).catch(()=>{});", "/* standalone: Service Worker disabled; optional pet navigation can be toggled with synthetic data */")
  # Explicitly keep this QA document off session/history persistent settings (if file URL disallows pushState).
  # Actual application gesture and render paths remain unmodified.
 if n=='db.js' and '  async function updateYarikuri(mutator){' in s:
  a=s.index('  async function updateYarikuri(mutator){');b=s.index('  const EXTERNAL_REFERENCE_KEY=',a);s=s[:a]+"  async function updateYarikuri(mutator){const old=(await get('settings','yarikuriV1'))?.value;const next=mutator(old);if(next===undefined)return old;global.YariStore.validate(next);await put('settings',{key:'yarikuriV1',value:next});return next;}\n"+s[b:]
 if n=='db.js':
  a=s.index('  async function mutateExternalReference(');b=s.index('  async function mergeExternalReference(',a);s=s[:a]+"  async function mutateExternalReference(mutator){const old=await readExternalReference();const next=validateExternalReference({version:1,datasets:mutator(old)});if(next.datasets.length)await put('settings',{key:EXTERNAL_REFERENCE_KEY,value:next});else await del('settings',EXTERNAL_REFERENCE_KEY);return next.datasets;}\n"+s[b:]
 if n=='db.js':
  # Standalone fixture deliberately replaces real IndexedDB I/O; use only the in-memory stores.
  a=s.index('  async function readAllStores(){');b=s.index('  // Separate reference-only setting.',a);s=s[:a]+"  async function readAllStores(){return clone(mem); }\n"+s[b:]
  a=s.index('  async function replaceAllStores(');b=s.index('  async function restoreBackup(',a);s=s[:a]+"  async function replaceAllStores(storesData){const next=clone(storesData);for(const name of STORES)mem[name]=next[name];}\n"+s[b:]
 return '<script>'+s.replace('</script','<\\/script')+'</script>'
html=re.sub(r'<script src="([^\"]+)"\s*></script>',inline,html)
out.write_text(html);print(out,out.stat().st_size)
