from pathlib import Path
from playwright.sync_api import sync_playwright
import functools,http.server,threading,json,os,shutil
REPO=Path(__file__).resolve().parents[1]
import tempfile,subprocess
_temp=tempfile.TemporaryDirectory()
ROOT=Path(_temp.name)
for n in ('db.js','analysis.js','registered-reference-model.js','external-reference-model.js'):shutil.copyfile(REPO/n,ROOT/n)
old=os.environ.get('QA_REFERENCE_OLD_DB')
(ROOT/'rollback_db.js').write_bytes(Path(old).read_bytes() if old else subprocess.check_output(['git','show','20de45c6b34c794616283b24730d6bc896e1d8a3:db.js'],cwd=REPO))
(ROOT/'core_old.html').write_text('<!doctype html><meta charset="utf-8"><script src="rollback_db.js"></script>')
(ROOT/'core_new.html').write_text('<!doctype html><meta charset="utf-8"><script src="external-reference-model.js"></script><script src="db.js"></script><script src="analysis.js"></script><script src="registered-reference-model.js"></script>')
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}"
checks=[];errors=[]
def ck(name,v):
 assert v,name
 checks.append(name);print('PASS',name,flush=True)
try:
 with sync_playwright() as p:
  b=p.chromium.launch(**({'executable_path':os.environ['CHROMIUM_BIN']} if os.environ.get('CHROMIUM_BIN') else {}),args=['--no-sandbox']);ctx=b.new_context();page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
  def openp(path):
   page.goto(url+'/'+path,timeout=7000);page.evaluate('HAM.DB.open()');return page.evaluate('HAM.DB.APP_VERSION')
  def ev(s,arg=None):return page.evaluate(s,arg)
  def read():return ev('HAM.DB.readExternalReference()')
  def finance():return ev('async()=>{const x=await HAM.DB.householdEvidence();delete x.settings;return x}')
  def pack(id='synthetic-a',value=1200):return {'format':'household-reference-v1','datasets':[{'id':id,'title':'架空資料','source':'架空テスト','definition':'架空購入額','note':'実データなし','through':'2026-01','monthly':[{'month':'2026-01','scope':'same','value':value,'note':''}],'annual':[]}]}
  ck('old DB opens',openp('core_old.html')=='0.2.78')
  ev('async()=>{await HAM.DB.put("transactions",{id:"synthetic",month:"2026-01",date:"2026-01-01",kind:"expense",amount:500,category:"食費",paymentMethod:"cash"});await HAM.DB.put("settings",{key:"synthetic-other",value:{keep:true}})}')
  old=ev('HAM.DB.buildBackup()');original=finance();ck('new same-origin opens',openp('core_new.html')=='0.2.80-candidate.1');ck('empty reference',read()==[]);ck('finance preserved on open',finance()==original)
  ev('p=>HAM.DB.mergeExternalReference(p)',pack());ck('register',read()[0]['monthly'][0]['value']==1200);ck('finance nonaddition',finance()==original)
  ev('p=>HAM.DB.mergeExternalReference(p)',pack(value=900));ck('same id replace',len(read())==1 and read()[0]['monthly'][0]['value']==900)
  ev('ps=>Promise.all(ps.map(p=>HAM.DB.mergeExternalReference(p)))',[pack('synthetic-b'),pack('synthetic-c')]);ck('concurrent adds preserve all',len(read())==3)
  before=read();bad=pack('synthetic-b');bad['datasets'][0]['monthly'][0]['value']='1200';ck('invalid merge rejected',ev('async p=>{try{await HAM.DB.mergeExternalReference(p);return false}catch{return true}}',bad));ck('invalid merge atomic',read()==before)
  ck('reference analysis independent',ev('async()=>{const a=await HAM.Analysis.loadRegistered("2026-01");return a.history.months.find(x=>x.month==="2026-01")?.categories?.["食費"]===500}'))
  ev('HAM.DB.deleteExternalReference("synthetic-b")');ck('single delete',sorted(x['id'] for x in read())==['synthetic-a','synthetic-c']);ck('other settings preserved',ev('async()=>(await HAM.DB.get("settings","synthetic-other")).value.keep'))
  after=read();openp('core_new.html');ck('reload persistence',read()==after)
  backup=ev('HAM.DB.buildBackup()');ck('new backup validates',ev('p=>HAM.DB.validateBackup(p)',backup));ck('old backup validates new',ev('p=>HAM.DB.validateBackup(p)',old))
  ck('corrupt reference rejected despite recomputed hash',ev('''async p=>{const row=p.stores.settings.find(x=>x.key==='externalReferenceV1');row.value.datasets[0].monthly[0].value='bad';p.integrity.dataHash=await HAM.DB.sha256Text(HAM.DB.stableStringify(p.stores));try{await HAM.DB.restoreBackup(p);return false}catch{return true}}''',backup));ck('failed restore no change',read()==after and finance()==original)
  ck('duplicate setting rejected',ev('''async p=>{p.stores.settings.push(p.stores.settings.find(x=>x.key==='externalReferenceV1'));p.counts.settings++;p.integrity.dataHash=await HAM.DB.sha256Text(HAM.DB.stableStringify(p.stores));try{await HAM.DB.validateBackup(p);return false}catch{return true}}''',backup))
  openp('core_old.html');ck('rollback old reads finance',finance()==original);ck('old accepts new backup',ev('p=>HAM.DB.validateBackup(p)',backup));ev('p=>HAM.DB.restoreBackup(p)',backup);roundtrip=ev('HAM.DB.buildBackup()');ck('old roundtrip retains reference',any(x['key']=='externalReferenceV1' for x in roundtrip['stores']['settings']));openp('core_new.html');ck('same DB rollback retains reference',read()==after);ev('p=>HAM.DB.restoreBackup(p)',roundtrip);ck('old exported backup restores reference',read()==after and finance()==original)
  ev('p=>HAM.DB.restoreBackup(p)',old);ck('old backup restore clears references intentionally',read()==[] and finance()==original)
  ev('p=>HAM.DB.mergeExternalReference(p)',pack());ev('HAM.DB.deleteExternalReference("synthetic-a")');ck('last delete removes reference setting',read()==[] and ev('async()=>!(await HAM.DB.get("settings","externalReferenceV1"))'));ck('no browser errors',not errors);ctx.close();b.close()
finally:
 server.shutdown();server.server_close();(REPO/'artifacts').mkdir(exist_ok=True);(REPO/'artifacts/reference_core_idb_result.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
