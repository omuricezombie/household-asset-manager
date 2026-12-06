from profile_qa_helpers import open_cash_revision
from playwright.sync_api import sync_playwright
from pathlib import Path
import os,json
checks=[];errors=[];dialogs=[];reject=[False]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN',None),args=['--no-sandbox']);p=b.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True);p.set_default_timeout(7000);p.on('pageerror',lambda e:errors.append(str(e)))
 def dlg(d):
  dialogs.append(d.message)
  if reject[0]:d.dismiss()
  else:d.accept()
 p.on('dialog',dlg);p.set_content(Path(os.environ.get('QA_HTML','artifacts/household_advance_0280c1.html')).read_text());p.wait_for_function('!!window.HAM?.DB&&!document.body.classList.contains("app-booting")')
 nav=lambda k:p.locator('[data-nav='+k+']');active=lambda k:p.locator('[data-screen='+k+'].active').count()==1
 def go(k):nav(k).click();p.wait_for_function('k=>document.querySelector("[data-screen="+k+"].active")!==null',arg=k)
 def ready():p.wait_for_function('!!document.querySelector("[data-cash-edit-row=qa-cash]")')
 ck('initial home',active('home'));ck('preview six items',p.locator('.bottom-nav button:visible').count()==6);p.evaluate('HAM.PetGame.setEnabled(false)');p.wait_for_function('!document.body.classList.contains("pet-game-enabled")');ck('pet off five items',p.locator('.bottom-nav button:visible').count()==5)
 ck('shortened labels',[x.inner_text() for x in p.locator('.bottom-nav button:visible').all()]==['ホーム','入力','分析','修正',''])
 p.evaluate('HAM.PetGame.setEnabled(true)');p.wait_for_function('document.body.classList.contains("pet-game-enabled")');ck('pet on six items',p.locator('.bottom-nav button:visible').count()==6)
 for w in [320,360,390,430,700,768]:
  p.set_viewport_size({'width':w,'height':844});p.wait_for_timeout(50)
  ck(f'nav {w}px six targets >=44px and labels fit',p.evaluate('''()=>{const a=[...document.querySelectorAll('.bottom-nav button')].filter(e=>e.offsetWidth);return a.length===6&&a.every(e=>{const r=e.getBoundingClientRect();return r.width>=44&&r.height>=44&&r.left>=-1&&r.right<=innerWidth+1&&e.scrollWidth<=e.clientWidth})}'''))
 p.set_viewport_size({'width':390,'height':844});go('history');ck('analysis only',p.locator('[data-screen=history] #historyCashEditList').count()==0 and p.locator('#historyMonthly').is_visible());ck('all correction sections unique',p.evaluate('''()=>['historyCashEditList','manualAdvancePaymentEditList','advanceCardList','historyMerchantEditList','historyOtherExpenseList'].every(id=>document.querySelectorAll('#'+id).length===1&&!!document.getElementById(id).closest('[data-screen=correction]'))'''))
 go('correction');ready();p.wait_for_function('!document.querySelector("#cashCorrectionDetails").open');ck('all five closed',p.locator('[data-screen=correction] > .card > details[open]').count()==0);ck('cash not duplicated in noncash',p.locator('[data-manual-advance-payment=qa-full]').count()==0 and p.locator('[data-manual-advance-payment=qa-pending]').count()==1)
 ck('month shared',p.locator('#globalMonth').input_value()==p.evaluate('HAM.DB.currentMonth()'));ck('refresh remembers correction',p.evaluate('sessionStorage.getItem("ham-active-tab-v1")')=='correction');p.screenshot(path='qa_correction_nav.png')
 p.locator('[data-repair-mode=legacy]').click();p.locator('#cashCorrectionDetails > summary').click();r=open_cash_revision(p,'qa-cash');r.locator('[data-revision-own]').fill('2000');reject[0]=True;go_no=nav('history').click();p.wait_for_timeout(100);ck('cancel navigation keeps draft',active('correction') and r.locator('[data-revision-own]').input_value() in ['2,000','2000']);ck('dirty prompt',any('未保存' in x for x in dialogs))
 m=p.locator('#globalMonth').input_value();prev=p.evaluate('HAM.DB.prevMonth(HAM.DB.currentMonth())');p.locator('#globalMonth').fill(prev);p.wait_for_timeout(150);ck('cancel month keeps current',p.locator('#globalMonth').input_value()==m);ck('cancel month keeps draft',r.locator('[data-revision-own]').input_value() in ['2,000','2000'])
 p.evaluate('history.back()');p.wait_for_timeout(200);ck('cancel Android-like back retains correction',active('correction') and r.locator('[data-revision-own]').input_value() in ['2,000','2000']);reject[0]=False;p.evaluate('history.back()');p.locator('#repairMenu').wait_for();ck('accept back returns correction menu',active('correction'));p.evaluate('history.back()');p.wait_for_function('document.querySelector("[data-screen=history].active")');ck('accept back returns analysis',active('history'));go('correction');ready();p.wait_for_function('document.querySelector("[data-cash-edit-row=qa-cash] [data-revision-own]")?.value==="5,000"');ck('discard does not save',p.evaluate('HAM.DB.get("transactions","qa-cash").then(t=>t.ownShare==null)'))
 p.locator('#globalMonth').fill(prev);p.wait_for_function('!document.querySelector("[data-cash-edit-row=qa-cash]")');ck('past month filters manual',p.locator('[data-manual-advance-payment=qa-pending]').count()==0);go('history');ck('analysis shares previous month',p.locator('#globalMonth').input_value()==prev);go('input');p.locator('[data-input-panel=advance]').click();ck('input shortcut removed',p.locator('[data-correction-open]').count()==0);go('correction');p.locator('[data-repair-mode=legacy]').click();p.locator('#cardAdvanceCorrectionDetails > summary').click() if not p.locator('#cardAdvanceCorrectionDetails').evaluate('e=>e.open') else None;ck('bottom nav opens card correction',active('correction') and p.locator('#cardAdvanceCorrectionDetails').evaluate('e=>e.open'));p.evaluate('history.back()');p.locator('#repairMenu').wait_for();p.evaluate('history.back()');p.wait_for_function('document.querySelector("[data-screen=input].active")&&!document.querySelector("#input-advance").classList.contains("hidden")');ck('back restores input panel',p.locator('#input-advance').is_visible());ck('new advance and repay remain input',p.locator('#advanceSave').count()==1 and p.locator('#advanceOutstanding').count()==1)
 p.evaluate('HAM.PetGame.setEnabled(false)');p.wait_for_function('!document.body.classList.contains("pet-game-enabled")');ck('pet off again five items',p.locator('.bottom-nav button:visible').count()==5);ck('no browser errors',not errors);b.close()
Path('qa_nav.json').write_text(json.dumps({'checks':checks,'errors':errors},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
