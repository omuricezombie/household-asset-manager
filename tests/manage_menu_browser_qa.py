from profile_qa_helpers import open_cash_revision
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,json
checks=[];errors=[];dialogs=[];reject=[False]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'),args=['--no-sandbox']);c=b.new_context(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,device_scale_factor=1);p=c.new_page();p.set_default_timeout(5000);p.on('pageerror',lambda e:errors.append(str(e)))
 def dialog(d):
  dialogs.append(d.message)
  if reject[0]:d.dismiss()
  else:d.accept()
 p.on('dialog',dialog)
 p.set_content(Path(os.environ.get('QA_HTML','artifacts/household_v0278c1_manage_menu_qa.html')).read_text(),wait_until='domcontentloaded');p.wait_for_function('!!window.HAM?.DB&&!document.body.classList.contains("app-booting")');
 def active(k):return p.locator('[data-screen='+k+'].active').count()==1
 def wait(k):p.locator('[data-screen='+k+'].active').wait_for(state='visible')
 def opened():return p.locator('#manageMenu').evaluate('e=>e.open')
 def menu():p.locator('#manageNav').click();p.locator('#manageMenu').wait_for(state='visible')
 def shut():p.wait_for_function('!document.getElementById("manageMenu").open&&!history.state?.manageMenu')
 def close():p.locator('#manageMenuClose').click();shut()
 def choose(k):p.locator('#manageMenu [data-nav='+k+']').click();wait(k);shut()
 def go(k):p.locator('.bottom-nav [data-nav='+k+']').click();wait(k)
 def back(k):p.evaluate('history.back()');wait(k);shut()
 def snapshot():return p.evaluate("async()=>JSON.stringify(await Promise.all(['transactions','assetSnapshots','pointSnapshots','monthStatus','accounts'].map(async x=>(await HAM.DB.getAll(x)).map(v=>{if(x==='monthStatus')delete v.updatedAt;return v}))))")
 before=snapshot();ck('boot version',p.evaluate('HAM.DB.APP_VERSION')=='0.2.78-candidate.1');ck('five visible buttons while pet OFF',p.locator('.bottom-nav button:visible').count()==5)
 ck('five columns OFF',p.locator('.bottom-nav').evaluate('e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==5)
 ck('14 px navigation text',p.locator('[data-nav=home]').evaluate('e=>getComputedStyle(e).fontSize')=='14px')
 ck('monthend and data only in sheet',p.locator('.bottom-nav [data-nav=monthend],.bottom-nav [data-nav=data]').count()==0)
 menu();ck('sheet on bottom edge',abs(p.locator('#manageMenu').bounding_box()['y']+p.locator('#manageMenu').bounding_box()['height']-844)<2);ck('expanded accessible',p.locator('#manageNav').get_attribute('aria-expanded')=='true');ck('menu keeps home active',active('home'));close();ck('close leaves home',active('home'));ck('closed accessible',p.locator('#manageNav').get_attribute('aria-expanded')=='false')
 menu();p.evaluate('history.back()');shut();ck('browser back closes only sheet',active('home'))
 p.evaluate('history.forward()');p.wait_for_function('document.getElementById("manageMenu").open');ck('browser forward opens sheet',opened());p.keyboard.press('Escape');shut();ck('escape closes and removes sheet entry',active('home'))
 menu();p.mouse.click(10,100);shut();ck('outside closes sheet',active('home'))
 menu();choose('monthend');ck('monthend gear active',p.locator('#manageNav').get_attribute('aria-current')=='page');ck('monthend visible',active('monthend'));p.wait_for_selector('[data-asset-value]');field=p.locator('[data-asset-value]').first;original=field.input_value();field.fill('123');field.fill('');menu();p.locator('#manageMenu [data-nav=data]').click();p.wait_for_function('document.getElementById("toast").textContent.includes("未保存")');ck('invalid monthend input blocks navigation',active('monthend') and opened());close();ck('invalid monthend input retained',field.input_value()=='');field.evaluate('(e,v)=>{e.value=v;e.dataset.dirty="false"}',original);ck('no phantom menu entry',not p.evaluate('!!history.state.manageMenu'));back('home');ck('back from monthend to origin',active('home'))
 menu();choose('data');ck('data gear active',p.locator('#manageNav').get_attribute('aria-current')=='page');menu();ck('selected menu item',p.locator('#manageMenu [data-nav=data]').get_attribute('aria-current')=='page');choose('data');ck('same destination closes sheet',active('data'));back('home');ck('back data to home',active('home'))
 go('input');p.locator('[data-input-panel=cash]').click();p.locator('#cashAmount').fill('1234');menu();close();ck('cash panel retained',p.locator('#input-cash').is_visible());ck('cash draft retained',p.locator('#cashAmount').input_value()=='1,234');p.locator('[data-input-panel=cash-presets]').click();p.wait_for_function('!document.getElementById("cashPresetEditorSave").disabled');p.locator('[data-preset-row] input').first.fill('未保存テスト');menu();p.evaluate('history.back()');shut();ck('preset draft retained on menu back',p.locator('[data-preset-row] input').first.input_value()=='未保存テスト');p.evaluate('history.back()');p.locator('#input-cash').wait_for(state='visible');ck('preset cancel keeps old buttons',p.locator('#cashPresets button').first.inner_text()=='コインランドリー')
 go('correction');p.locator('[data-repair-mode=legacy]').click();p.wait_for_selector('#manualOrdinaryRows [data-revision-own]',state='attached');r=open_cash_revision(p,p.locator('#manualOrdinaryRows [data-cash-edit-row]').first.get_attribute('data-cash-edit-row'));inp=r.locator('[data-revision-own]');inp.fill('4321');reject[0]=True;menu();p.locator('#manageMenu [data-nav=data]').click();ck('dirty correction departure rejected',active('correction') and opened() and inp.input_value() in ['4321','4,321']);ck('dirty correction prompt',any('未保存' in x for x in dialogs));reject[0]=False;choose('data');ck('accepted correction departure',active('data'))
 p.locator('#petEnabled').check();p.wait_for_function('document.body.classList.contains("pet-game-enabled")');ck('six visible buttons ON',p.locator('.bottom-nav button:visible').count()==6);ck('pet ON nav order',p.locator('.bottom-nav button:visible').evaluate_all('es=>es.map(e=>e.dataset.nav||e.id)')==['home','pet','input','history','correction','manageNav']);ck('six columns ON',p.locator('.bottom-nav').evaluate('e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==6);go('pet');ck('pet tab routes',active('pet'));menu();choose('data');p.locator('#petEnabled').uncheck();p.wait_for_function('!document.body.classList.contains("pet-game-enabled")');ck('pet OFF restored five',p.locator('.bottom-nav button:visible').count()==5);ck('pet OFF nav order',p.locator('.bottom-nav button:visible').evaluate_all('es=>es.map(e=>e.dataset.nav||e.id)')==['home','input','history','correction','manageNav'])
 for width in [320,390,760]:
  p.set_viewport_size({'width':width,'height':844});ck('tap widths '+str(width),p.locator('.bottom-nav button:visible').evaluate_all('es=>es.every(e=>e.getBoundingClientRect().width>=44&&e.getBoundingClientRect().height>=44)'));menu();ck('menu fits '+str(width),p.locator('#manageMenu').evaluate('e=>e.scrollWidth<=e.clientWidth+1'));close()
 go('home');p.locator('[data-go=monthend]').first.click();wait('monthend');ck('home monthend shortcut maintained',active('monthend'));go('home');ck('unrelated household data unchanged',snapshot()==before);ck('no unexpected exit confirmation',not any('終了しますか' in s for s in dialogs));ck('no page errors',not errors)
 menu();p.screenshot(path='artifacts/menu_preview.png');p.evaluate("()=>{localStorage.setItem('ham-app-lock-v1',JSON.stringify({hash:'qa'}));window.dispatchEvent(new Event('pageshow'));}");p.wait_for_function('document.body.classList.contains("app-locked")&&!document.getElementById("manageMenu").open');ck('lock dismisses management menu',p.locator('#lockOverlay').is_visible());ck('no final page errors',not errors)
 b.close()
Path('manage_menu_qa_result.json').write_text(json.dumps({'mode':'Chromium mobile viewport / real app nav / memory DB','count':len(checks),'checks':checks,'errors':errors},ensure_ascii=False,indent=2))
