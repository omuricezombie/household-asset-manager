"""Synthetic real IndexedDB on isolated origin. No production data."""
from pathlib import Path
from datetime import datetime, timezone
import functools,http.server,threading,json,os,subprocess
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1];checks=[];errors=[]
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  if self.path=='/rollback-db.html':
   data=b'<!doctype html><script src="/rollback-db.js"></script>';kind='text/html'
  elif self.path=='/rollback-db.js':
   data=subprocess.check_output(['git','show','c65c8637bb4e173eff1311053a3f3e77eaeb3c7c:db.js'],cwd=root);kind='text/javascript'
  else:return super().do_GET()
  self.send_response(200);self.send_header('Content-Type',kind);self.end_headers();self.wfile.write(data)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/index.html'
def ck(name,ok):
 assert ok,name;checks.append(name);print('PASS',name,flush=True)
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);c=b.new_context(viewport={'width':390,'height':844},service_workers='block',timezone_id='Asia/Tokyo');p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.set_default_timeout(15000)
  p.clock.set_fixed_time(datetime(2026,12,4,3,tzinfo=timezone.utc))
  def ready():p.wait_for_function('window.HAM?.PetGame&&!document.body.classList.contains("app-booting")')
  def room():
   if not p.locator('[data-screen=pet]').evaluate('e=>e.classList.contains("active")'):p.locator('#petNav').click()
  def days(n):p.wait_for_function('n=>document.querySelector("#petBondDays").textContent===n+"日"',arg=n)
  def row(k):return p.evaluate('k=>HAM.DB.get("settings",k)',k)
  def seed(id,born):
   p.evaluate('''async({id,born})=>{const d=HAM.DB,g=HAM.PetGame;await g.replaceStoredData(async()=>{const old=(await d.get('settings','petGameStateV1'))?.value;const pet={...g._test.newPet('animal'),id,bornAt:born,affection:100};await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:true,activePet:pet,startedMonth:d.currentMonth(),collection:old?.activePet?[old.activePet]:[],awards:{},categories:[]}})})}''',{'id':id,'born':born});room()
  def fill(n):
   if not p.locator('#petBondCarry').evaluate('e=>e.open'):p.locator('#petBondCarry>summary').click()
   p.locator('#petCarryDays').fill(str(n))
  def submit(n):
   fill(n);p.once('dialog',lambda d:d.accept());p.locator('#petCarrySubmit').click()
  p.goto(url);ready();seed('old','2026-11-24T00:00:00Z');days(0);p.wait_for_function('document.querySelector("#petCarryDays").max==="10"');ck('old pet eligible',p.locator('#petBondCarry').is_visible())
  p.evaluate('HAM.DB.put("transactions",{id:"qa-finance",kind:"expense",amount:321,category:"日用品",paymentMethod:"cash",month:"2026-12",date:"2026-12-04",sourceType:"manual"})');finance=p.evaluate('HAM.DB.getAll("transactions")')
  old=p.evaluate('HAM.DB.buildBackup()');fill(11);p.locator('#petCarrySubmit').click();ck('overlimit rejected',row('petBondCarryV1:old') is None)
  p.locator('[data-pet-action=pet]').click();days(1);before=row('petGameStateV1');raw=row('petBondJournalV1:old');submit(6);days(7);carry=row('petBondCarryV1:old');ck('six imported plus one recorded',carry['value']['days']==6 and carry['value']['recordedAtImport']==1 and row('petBondJournalV1:old')==raw);ck('import leaves care and finance unchanged',row('petGameStateV1')==before and p.evaluate('HAM.DB.getAll("transactions")')==finance);ck('import hides after success',not p.locator('#petBondCarry').is_visible());ck('gift unlocks',p.locator('#petBondGift').is_visible());p.locator('[data-gift-color=blue]').click();p.wait_for_function('document.querySelector("#petRoom").dataset.bondBall==="blue"');ck('gift color persisted',row('petBondGiftV1:old')['value']['ballColor']=='blue')
  p.locator('[data-pet-action=pet]').click();p.evaluate('HAM.PetGame.flushPendingSave()');days(7);ck('same day once',row('petBondJournalV1:old')==raw)
  backup=p.evaluate('HAM.DB.buildBackup()');p.reload();ready();room();days(7);ck('reload retains carry',row('petBondCarryV1:old')==carry and not p.locator('#petBondCarry').is_visible())
  p.evaluate('b=>HAM.PetGame.replaceStoredData(()=>HAM.DB.restoreBackup(b))',old);days(0);ck('old backup no phantom carry',row('petBondCarryV1:old') is None);p.evaluate('b=>HAM.PetGame.replaceStoredData(()=>HAM.DB.restoreBackup(b))',backup);days(7);ck('new backup restores carry',row('petBondCarryV1:old')==carry)
  q=c.new_page();q.goto(url.replace('/index.html','/rollback-db.html'));q.wait_for_function('window.HAM?.DB');q.evaluate('HAM.DB.open()');ck('v0.2.68 accepts backup',q.evaluate('HAM.DB.APP_VERSION')=='0.2.68' and q.evaluate('b=>HAM.DB.validateBackup(b)',backup));ck('rollback retains separate carry',any(x['key']=='petBondCarryV1:old' for x in q.evaluate('HAM.DB.buildBackup()')['stores']['settings']));q.close()
  seed('new','2026-12-04T00:00:00Z');days(0);ck('new individual no carry',not p.locator('#petBondCarry').is_visible() and row('petBondCarryV1:new') is None)
  seed('future-threshold','2026-11-24T00:00:00Z');days(0);submit(6);days(6);p.locator('[data-pet-action=pet]').click();days(7);ck('actual future milestone date stored',row('petBondCarryV1:future-threshold')['value']['milestones']['7']=='2026-12-04');ck('finance unchanged',p.evaluate('HAM.DB.getAll("transactions")')==finance)
  seed('race','2026-11-24T00:00:00Z');days(0)
  q=c.new_page();q.clock.set_fixed_time(datetime(2026,12,4,3,tzinfo=timezone.utc));q.goto(url);q.wait_for_function('window.HAM?.PetGame&&!document.body.classList.contains("app-booting")');q.locator('#petNav').click();q.wait_for_function('document.querySelector("#petCarryDays").max==="10"')
  p.evaluate('''()=>{const d=HAM.DB,real=d.atomicChanges;d.atomicChanges=async function(puts,...args){if(puts.settings?.some(x=>x.key==='petBondCarryV1:race')){window.qaCarryRace=true;await new Promise(r=>window.qaCarryResume=r);}return real.call(d,puts,...args);};}''');submit(6);p.wait_for_function('window.qaCarryRace===true');q.locator('#petBondCarry>summary').click();q.locator('#petCarryDays').fill('7');q.once('dialog',lambda d:d.accept());q.locator('#petCarrySubmit').click();q.wait_for_function('document.querySelector("#petBondDays").textContent==="7日"');p.evaluate('window.qaCarryResume()');days(7);ck('two tabs cannot import twice',row('petBondCarryV1:race')['value']['days']==7);q.close();ck('no page errors',not errors);b.close()
finally:
 server.shutdown();server.server_close();out=root/'artifacts/pet_bond_carry_idb_result.json';out.parent.mkdir(exist_ok=True);out.write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2))
