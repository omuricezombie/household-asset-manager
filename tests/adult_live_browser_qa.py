from pathlib import Path
from playwright.sync_api import sync_playwright
import json,sys,os
checks=[];errors=[];warnings=[]
def ck(n,v):
 assert v,n
 checks.append(n);print('PASS',n,flush=True)
html=Path(sys.argv[1]).read_text()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox','--disable-dev-shm-usage']);p=b.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True);p.on('pageerror',lambda e:errors.append(str(e)));p.on('console',lambda m:warnings.append(m.text) if m.type in ('warning','error') else None)
 p.clock.install();p.set_content(html,wait_until='domcontentloaded',timeout=45000);p.wait_for_function('window.__qaReady===true');p.wait_for_function('document.querySelector("#petAvatar .pet-illustration")?.dataset.adultLive==="true"');
 def snap():return p.evaluate('HAM.PetGame._test.sleepSnapshot()')
 def state(v):p.wait_for_function('(s)=>HAM.PetGame._test.sleepSnapshot()?.state===s',arg=v)
 def adv(ms):p.clock.fast_forward(int(ms)+40)
 def action(a):p.evaluate('(a)=>document.querySelector(`[data-pet-action=${a}]`).click()',a);p.wait_for_function('(a)=>document.querySelector("#petAvatar .adult-live")?.dataset.action===a',arg=a)
 def nav(n):p.evaluate('__qa.nav('+json.dumps(n)+')')
 def seed(k,pts):p.evaluate('async({k,pts})=>{await __qa.reset(k,pts)}',{'k':k,'pts':pts});p.wait_for_function('(k)=>document.querySelector("#petAvatar .pet-character")?.dataset.type===k',arg=k)
 c=p.locator('#petAvatar .adult-live canvas');l=p.locator('#petAvatar .adult-live');ch=p.locator('#petAvatar .pet-character');
 ck('adult renderer mounted',ch.get_attribute('data-growth')=='adult' and c.count()==1);ck('other renderer excluded',p.locator('#petAvatar .teen-live').count()==0);before=p.evaluate('__qa.save()');p.evaluate("window.__furnPose('left')");ck('left before action',c.get_attribute('data-direction')=='left');
 for a,d in [('pet',1700),('feed',1700),('rest',3200),('brush',2700),('ball',4100)]:
  action(a);ck(a+' active',l.get_attribute('data-action')==a);ck(a+' parent paused',ch.evaluate('e=>getComputedStyle(e).animationPlayState')=='paused');
  if a=='ball':
   for ms,phase in [(900,'chase'),(1200,'pickup'),(500,'carry'),(600,'release')]:
    adv(ms);ck('ball '+phase,l.get_attribute('data-ball-phase')==phase)
   adv(1000)
  else:
   adv(900);ck(a+' frame',c.get_attribute('data-frame') in ('half','closed'));adv(d-900)
  p.wait_for_function('document.querySelector("#petAvatar .adult-live")?.dataset.action==="idle"');state('idle');ck(a+' returns idle',True)
  if a=='pet':ck('returns original direction',c.get_attribute('data-direction')=='left')
 after=p.evaluate('__qa.save()');ck('reward ledger unchanged',before['awards']==after['awards']);ck('bond daily cap from affection 30',after['activePet']['affection']==35 and after['activePet']['daily']['used']==5)
 p.evaluate('window.__qaController.forceSleep()');state('drowsy');adv(3650);state('sleep');ck('sleep uses adopted pose',c.get_attribute('data-sleep-pose')=='true');ck('zzz visible',ch.locator('.pet-sleep-zzz').evaluate('e=>getComputedStyle(e).display')=='block');ck('sleep no renderer timer',not p.evaluate('HAM.PetAdultAnimal._test.running()'))
 nav('home');p.wait_for_function('document.querySelector("#petVisitor .adult-live canvas")?.dataset.sleepPose==="true"');ck('home preserves sleep',snap()['state']=='sleep');nav('input');ck('offscreen pause',snap()['paused']);r=snap()['remaining'];adv(30000);ck('offscreen time unchanged',snap()['remaining']==r and not p.evaluate('HAM.PetAdultAnimal._test.running()'));nav('pet');p.wait_for_function('document.querySelector("#petAvatar .adult-live canvas")?.dataset.sleepPose==="true"');p.evaluate('document.querySelector("[data-pet-action=brush]").click()');state('wake');adv(800);p.wait_for_function('document.querySelector("#petAvatar .adult-live")?.dataset.action==="brush"');ck('wake then brush',True);adv(2800);state('idle')
 action('ball');adv(900);action('pet');ck('interruption hides ball',l.locator('.adult-ball').evaluate('e=>getComputedStyle(e).display')=='none');adv(1800);state('idle');p.emulate_media(reduced_motion='reduce');p.wait_for_timeout(150);action('ball');ck('reduced ball static',l.get_attribute('data-ball-phase')=='static');adv(4200);state('idle');p.emulate_media(reduced_motion='no-preference');p.wait_for_timeout(150)
 seed('fantasy',1000);p.wait_for_function('document.querySelector("#petAvatar .pet-illustration")?.dataset.fourLive==="true"');ck('other adult uses dedicated renderer',p.locator('#petAvatar .adult-live').count()==0 and snap()['state']=='idle');seed('animal',250);p.wait_for_function('document.querySelector("#petAvatar .teen-live canvas")');ck('teen renderer unchanged',p.locator('#petAvatar .adult-live').count()==0);ck('teen brush downward',p.locator('#petAvatar .teen-live').evaluate('e=>getComputedStyle(e).getPropertyValue("--t-tool")').strip()!='');seed('animal',100);ck('baby renderer unchanged',p.locator('#petAvatar .adult-live').count()==0 and snap()['state']=='idle');ck('no JS errors',not errors);print('WARNINGS',warnings[:5]);b.close()
Path('AI_QA_0274c2_adult_browser.json').write_text(json.dumps({'checks':checks,'count':len(checks),'errors':errors,'warnings':warnings},ensure_ascii=False,indent=2));print('TOTAL',len(checks))
