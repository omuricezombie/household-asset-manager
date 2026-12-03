"""Real-browser integration test. Run against reconstructed source using an isolated local origin and synthetic data only. Never use production Pages or real backups."""
import argparse, functools, http.server, json, os, threading, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parents[1]);parser.add_argument('--output',type=Path,default=Path('artifacts/pet_bond_idb_result.json'));args=parser.parse_args()
root=args.source.resolve();checks=[];errors=[];failure=None
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self):
        if self.path == '/rollback-db.html':
            data=b'<!doctype html><html><script src="/rollback-db.js"></script></html>'
            kind='text/html'
        elif self.path == '/rollback-db.js':
            data=subprocess.check_output(['git','show','890cf6f9ac2b7dd5ccfadf0fe72a8f38a3bc7235:db.js'],cwd=root)
            kind='text/javascript'
        else: return super().do_GET()
        self.send_response(200);self.send_header('Content-Type',kind);self.end_headers();self.wfile.write(data)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/index.html'
def ck(name,ok):
    assert ok,name
    checks.append(name);print('PASS',name,flush=True)
try:
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block');p=c.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.set_default_timeout(15000)
        def ready(): p.wait_for_function('window.HAM?.PetGame && !document.body.classList.contains("app-booting")')
        def row(key): return p.evaluate('k=>HAM.DB.get("settings",k)',key)
        def days(n): p.wait_for_function('n=>document.querySelector("#petBondDays").textContent===n+"日"',arg=n)
        def color(x): p.wait_for_function('x=>document.querySelector("#petRoom").dataset.bondBall===x',arg=x)
        def room():
            if not p.locator('[data-screen=pet]').evaluate('e=>e.classList.contains("active")'):p.locator('#petNav').click()
        p.goto(url);ready();ck('schema3 DB opens',p.evaluate('HAM.DB.SCHEMA_VERSION')==3)
        p.evaluate('''async()=>{const d=HAM.DB,g=HAM.PetGame;await g.replaceStoredData(async()=>{const pet={...g._test.newPet('animal'),id:'qa-pet',affection:100};await d.put('settings',{key:'petGameStateV1',value:{version:2,enabled:true,activePet:pet,startedMonth:d.currentMonth(),collection:[],awards:{},categories:[]}});await d.put('transactions',{id:'qa-finance',kind:'expense',amount:321,category:'日用品',paymentMethod:'cash',month:d.currentMonth(),date:d.ymd(),sourceType:'manual'});});}''');room();days(0)
        orig=p.evaluate('HAM.DB.getAll("transactions")');old=p.evaluate('HAM.DB.buildBackup()');ck('no historical days fabricated',row('petBondJournalV1:qa-pet') is None)
        p.evaluate('''async()=>{const d=HAM.DB;await HAM.PetGame.replaceStoredData(async()=>{const today=d.ymd(),date=n=>new Date(Date.parse(today+'T00:00:00Z')+n*86400000).toISOString().slice(0,10);await d.put('settings',{key:'petBondJournalV1:qa-pet',value:{version:1,days:6,firstDay:date(-6),lastDay:date(-1),milestones:{}}});});}''');days(6);ck('locked before seventh day',not p.locator('#petBondGift').is_visible())
        p.locator('[data-pet-action=pet]').click();days(7);ck('actual care persists day 7',row('petBondJournalV1:qa-pet')['value']['days']==7);ck('first gift expanded',p.locator('#petBondGift').evaluate('e=>e.open'))
        p.locator('[data-pet-action=pet]').click();p.wait_for_function('HAM.DB.get("settings","petGameStateV1").then(r=>r.value.activePet.daily.traitsUsed>=2)');p.evaluate('HAM.PetGame.flushPendingSave()');ck('same day counted once',row('petBondJournalV1:qa-pet')['value']['days']==7)
        before=row('petGameStateV1');journal=row('petBondJournalV1:qa-pet')
        p.locator('[data-gift-color=blue]').click();color('blue');p.wait_for_function('!document.querySelector("#petBondGift").open');ck('actual gift persisted',row('petBondGiftV1:qa-pet')['value']=={'version':1,'ballColor':'blue'});ck('gift leaves care and finance unchanged',row('petGameStateV1')==before and row('petBondJournalV1:qa-pet')==journal and p.evaluate('HAM.DB.getAll("transactions")')==orig)
        backup=p.evaluate('HAM.DB.buildBackup()');ck('both settings in JSON backup',all(any(r['key']==k for r in backup['stores']['settings']) for k in ['petBondGiftV1:qa-pet','petBondJournalV1:qa-pet']))
        p.reload();ready();room();days(7);color('blue');ck('real reload compact and color kept',not p.locator('#petBondGift').evaluate('e=>e.open'))
        p.evaluate('b=>HAM.PetGame.replaceStoredData(()=>HAM.DB.restoreBackup(b))',old);days(0);color('normal');ck('old backup removes new settings',row('petBondJournalV1:qa-pet') is None and row('petBondGiftV1:qa-pet') is None)
        p.evaluate('b=>HAM.PetGame.replaceStoredData(()=>HAM.DB.restoreBackup(b))',backup);days(7);color('blue');ck('new backup restores both settings and transactions',row('petBondJournalV1:qa-pet')==journal and row('petBondGiftV1:qa-pet')['value']['ballColor']=='blue' and p.evaluate('HAM.DB.getAll("transactions")')==orig)
        # Open the same real DB with the previous stable DB module, not a simulated store.
        q=c.new_page();q.on('pageerror',lambda e:errors.append(str(e)));q.goto(url.replace('/index.html','/rollback-db.html'));q.wait_for_function('window.HAM?.DB');q.evaluate('HAM.DB.open()')
        ck('v0.2.67 DB module accepts schema3 backup',q.evaluate('HAM.DB.APP_VERSION')=='0.2.67' and q.evaluate('b=>HAM.DB.validateBackup(b)',backup))
        rolled=q.evaluate('HAM.DB.buildBackup()');ck('v0.2.67 retains new settings',all(any(r['key']==k for r in rolled['stores']['settings']) for k in ['petBondGiftV1:qa-pet','petBondJournalV1:qa-pet']))
        # Force a concurrent settings revision between read and actual atomic commit.
        p.evaluate("""()=>{const d=HAM.DB,real=d.atomicChanges;window.qaBondConflict=false;d.atomicChanges=async function(puts,deletes,guard,expected){if(puts.settings?.some(x=>x.key==='petBondGiftV1:qa-pet')){window.qaBondConflict=true;await new Promise(resolve=>window.qaBondResume=resolve);}return real.call(d,puts,deletes,guard,expected);};}""")
        p.locator('#petBondGift>summary').click();p.locator('[data-gift-color=green]').click();p.wait_for_function('window.qaBondConflict===true')
        q.evaluate('HAM.DB.put("settings",{key:"petBondGiftV1:qa-pet",value:{version:1,ballColor:"pink"}})');p.evaluate('window.qaBondResume()');p.wait_for_function('document.querySelector("#petGiftStatus").textContent.includes("保存できません")');ck('stale gift change cannot overwrite another tab',row('petBondGiftV1:qa-pet')['value']['ballColor']=='pink');q.close()
        p.reload();ready();room();days(7);color('pink')
        p.evaluate("""async()=>{const d=HAM.DB;await HAM.PetGame.replaceStoredData(async()=>{const r=await d.get('settings','petGameStateV1'),old=r.value.activePet;await d.put('settings',{...r,value:{...r.value,activePet:{...HAM.PetGame._test.newPet('fairy'),id:'qa-pet-2'},collection:[...r.value.collection,old]}})})}""");days(0);color('normal');ck('second companion does not inherit gift or days',row('petBondGiftV1:qa-pet-2') is None and row('petBondJournalV1:qa-pet-2') is None)
        p.locator('[data-pet-action=pet]').click();days(1);ck('second companion saves independently',row('petBondJournalV1:qa-pet-2')['value']['days']==1 and row('petBondJournalV1:qa-pet')==journal and row('petBondGiftV1:qa-pet')['value']['ballColor']=='pink')
        ck('all care keeps finance transactions unchanged',p.evaluate('HAM.DB.getAll("transactions")')==orig);ck('no page errors',not errors);b.close()
except Exception as e:
    failure=str(e);raise
finally:
    server.shutdown();server.server_close();args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps({'checks':checks,'errors':errors,'failure':failure},ensure_ascii=False,indent=2))
