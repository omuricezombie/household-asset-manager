"""Real isolated browser: old settings, persistence, backup/restore, rollback and menu reload."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,json,http.server,threading,functools,tempfile,tarfile,subprocess,io
root=Path('.').resolve();checks=[];errors=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with tempfile.TemporaryDirectory() as tmp:
 old=Path(tmp)
 if os.environ.get('QA_STABLE_DIR'):old=Path(os.environ['QA_STABLE_DIR']).resolve()
 else:
  tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','archive','536b1350622fa145d06c856dc997f395a4a77da5'])),mode='r:').extractall(old,filter='data')
 class Handler(http.server.SimpleHTTPRequestHandler):
  def log_message(self,*args):pass
  def translate_path(self,path):
   if path.startswith('/old/'):return str(old/path[5:].split('?',1)[0])
   return super().translate_path(path)
 server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(root)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox']);c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block');p=c.new_page();p.set_default_timeout(10000);p.on('pageerror',lambda e:errors.append(str(e)))
   def ready(version):p.wait_for_function('v=>window.HAM?.DB?.APP_VERSION===v&&!document.body.classList.contains("app-booting")',arg=version)
   def presets():return p.evaluate("async()=> (await HAM.DB.get('settings','cashPresets')).value")
   def open_cash():
    p.locator('[data-nav=input]').click();p.locator('[data-input-panel=cash]').click();p.locator('#input-cash').wait_for(state='visible')
   def edit():
    p.locator('[data-input-panel=cash-presets]').click();p.wait_for_function('!document.getElementById("cashPresetEditorSave").disabled')
   def menu():p.locator('#manageNav').click();p.locator('#manageMenu').wait_for(state='visible')
   def back():p.evaluate('history.back()');p.wait_for_function('!document.getElementById("manageMenu").open&&!history.state?.manageMenu')
   original=[{'label':'旧版テスト','category':'日用品'}]
   p.goto(url+'/old/index.html');ready('0.2.62');p.evaluate("v=>HAM.DB.put('settings',{key:'cashPresets',value:v})",original)
   p.evaluate("()=>HAM.DB.put('transactions',{id:'synthetic-qa',date:HAM.DB.ymd(),month:HAM.DB.currentMonth(),kind:'expense',amount:321,paymentMethod:'cash',category:'日用品',sourceType:'manual'})")
   p.goto(url+'/index.html?v=0275c1');ready('0.2.75-candidate.1');ck('existing preset retained on upgrade',presets()==original);open_cash();ck('old button renders',p.locator('#cashPresets button').all_text_contents()==['旧版テスト']);edit();p.locator('[data-preset-label]').first.fill('変更後テスト');p.locator('#cashPresetEditorSave').click();p.locator('#input-cash').wait_for(state='visible');changed=[{'label':'変更後テスト','category':'日用品'}];ck('edit saved into IDB',presets()==changed);p.reload();ready('0.2.75-candidate.1');open_cash();ck('edit retained after reload',p.locator('#cashPresets button').all_text_contents()==['変更後テスト']);backup=p.evaluate('()=>HAM.DB.buildBackup()');ck('backup includes setting',next(x['value'] for x in backup['stores']['settings'] if x['key']=='cashPresets')==changed)
   edit();p.locator('[data-preset-action=delete]').first.click();p.locator('#cashPresetEditorSave').click();p.locator('#input-cash').wait_for(state='visible');ck('empty saved',presets()==[]);p.reload();ready('0.2.75-candidate.1');ck('empty remains across seed',presets()==[])
   p.evaluate('v=>HAM.DB.restoreBackup(v)',backup);p.reload();ready('0.2.75-candidate.1');open_cash();ck('backup restores buttons',p.locator('#cashPresets button').all_text_contents()==['変更後テスト']);ck('unrelated transaction unchanged',p.evaluate("()=>HAM.DB.get('transactions','synthetic-qa').then(t=>t.amount)")==321)
   p.locator('[data-nav=history]').click();p.locator('[data-screen=history].active').wait_for(state='visible');menu();p.reload();ready('0.2.75-candidate.1');p.locator('#manageMenu').wait_for(state='visible');ck('reload while menu open retains origin',p.locator('[data-screen=history].active').is_visible());back();ck('back closes reloaded menu',p.locator('[data-screen=history].active').is_visible());menu();p.locator('#manageMenu [data-nav=data]').click();p.locator('[data-screen=data].active').wait_for(state='visible');p.reload();ready('0.2.75-candidate.1');ck('reload retains data screen',p.locator('[data-screen=data].active').is_visible());back();p.locator('[data-screen=history].active').wait_for(state='visible');ck('back after reload returns analysis',p.locator('[data-screen=history].active').is_visible());ck('no page errors',not errors)
   p.goto(url+'/old/index.html');ready('0.2.62');ck('old DB open blocked',p.evaluate("()=>HAM.DB.open().then(()=>false,e=>e.name==='VersionError')"));p.goto(url+'/index.html?v=0275c1');ready('0.2.75-candidate.1');ck('reopen retains settings',presets()==changed);ck('reopen retains transaction',p.evaluate("()=>HAM.DB.get('transactions','synthetic-qa').then(t=>t.amount)")==321);b.close()
 finally:server.shutdown();server.server_close()
Path('AI_QA_0275c1_cash_manage_idb.json').write_text(json.dumps({'count':len(checks),'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
