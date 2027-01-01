"""Actual application, IndexedDB, CSS and same-origin update/rollback (synthetic only)."""
import argparse, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from ocr_release_qa import serve, wait_for_async_condition, SCOPE

STABLE='0.2.86'
CANDIDATE = '0.2.98-candidate.1'
H=3600000

def boot(page, v):
    page.wait_for_function("v=>window.HAM?.DB?.APP_VERSION===v&&!document.body.classList.contains('app-booting')",arg=v,timeout=30000)
    expect(page.locator('.app-header .sub').first).to_have_text('v'+v)
    wait_for_async_condition(page,"""async v=>{
      const names=(await caches.keys()).filter(k=>k.startsWith('household-asset-manager-'));
      return navigator.serviceWorker.controller?.state==='activated'&&names.length===1&&names[0]==='household-asset-manager-v'+v;
    }""",v,'active candidate cache '+v)

def switch(page, server, path, v):
    server.release=path
    page.evaluate("async()=>{await (await navigator.serviceWorker.getRegistration()).update()}")
    wait_for_async_condition(page,"""async v=>{
      const names=(await caches.keys()).filter(k=>k.startsWith('household-asset-manager-'));
      return navigator.serviceWorker.controller?.state==='activated'&&names.length===1&&names[0]==='household-asset-manager-v'+v;
    }""",v,'cache switch '+v)
    page.reload(wait_until='domcontentloaded')
    boot(page,v)

def run(page,server,url,args,checks):
    def ck(name,ok):
        assert ok,name
        checks.append(name);print('PASS',name,flush=True)
    page.clock.set_fixed_time('2026-12-18T04:00:00Z')
    page.goto(url);boot(page,STABLE)
    page.evaluate("""async()=>{
      const D=HAM.DB;
      await HAM.PetGame.replaceStoredData(async()=>{
        await D.put('settings',{key:'petGameStateV1',value:{version:2,enabled:true,startedMonth:D.currentMonth(),activePet:{...HAM.PetGame._test.newPet('fantasy'),id:'care-qa-legacy',affection:23},collection:[],awards:{},categories:[]}});
        await D.put('transactions',{id:'care-qa-cash',kind:'expense',date:'2026-12-18',month:D.currentMonth(),amount:123,category:'食費',paymentMethod:'cash'});
      })
    }""")
    old=page.evaluate('HAM.DB.buildBackup()')
    switch(page,server,args.candidate,CANDIDATE)
    page.locator('#petNav').click()
    expect(page.locator('#petFullnessText')).to_have_text('100%')
    ck('old pet and affection retained',page.evaluate("(async()=> (await HAM.DB.get('settings','petGameStateV1')).value.activePet.affection===23)()"))
    ck('existing finance record unchanged',page.evaluate("(async()=> (await HAM.DB.get('transactions','care-qa-cash')).amount===123)()"))
    ck('old backup valid',page.evaluate('x=>HAM.DB.validateBackup(x)',old))
    ck('all eight new assets cached',page.evaluate("""async()=>{const c=await caches.open('household-asset-manager-v'+HAM.DB.APP_VERSION);return (await c.keys()).filter(x=>x.url.includes('/assets/pet-care-r12/')).length===8}"""))
    def seed(species, hours_fed, hours_seen, stage='baby', bad=False):
        page.evaluate("""async({species,hours_fed,hours_seen,stage,bad})=>{
          const D=HAM.DB,id='care-qa-'+species+'-'+stage,at=Date.now(),H=3600000;
          await HAM.PetGame.replaceStoredData(async()=>{
            await D.put('settings',{key:'petGameStateV1',value:{version:2,enabled:true,startedMonth:D.currentMonth(),activePet:{...HAM.PetGame._test.newPet(species),id,affection:23},collection:[],awards:{},categories:[]}});
            await D.put('settings',{key:'petGrowthStageV1:'+id,value:{version:1,stage,deferred:false,teenAt:null,adultAt:null}});
            await D.put('settings',{key:'petCareV1:'+id,value:bad?{version:99}:{version:1,lastFedAt:at-hours_fed*H,lastSeenAt:at-hours_seen*H}});
          })
        }""",dict(species=species,hours_fed=hours_fed,hours_seen=hours_seen,stage=stage,bad=bad))
    ch=page.locator('#petAvatar .pet-character')
    def asset():return page.locator('#petAvatar .pet-illustration>.pet-art-image:first-child').evaluate('e=>getComputedStyle(e).backgroundImage')
    for spec in ['animal','fantasy','fairy','yokai','dino']:
        seed(spec,8,8);expect(page.locator('#petFullnessText')).to_have_text('50%')
        expect(ch).to_have_attribute('data-care-face','hungry')
        ck(spec+' hungry asset',f'{spec}-hungry.' in asset())
        seed(spec,14,14);expect(page.locator('#petFullnessText')).to_have_text('0%')
        ck(spec+' hungry text', 'おなかすいた' in page.locator('#petSpeech').inner_text())
        seed(spec,24,24);expect(ch).to_have_attribute('data-care-arrival','sleep')
        expect(ch).to_have_attribute('data-sleep-state','sleep')
        ck(spec+' absence sleep asset', (f'{spec}-absence.webp' if spec in ['fantasy','yokai','dino'] else f'{spec}-sleep.webp') in asset())
        expect(ch).to_have_attribute('data-care-arrival','welcome',timeout=5000)
        expect(ch).to_have_attribute('data-care-face','hungry',timeout=5000)
        ck(spec+' wake and hunger return',page.locator('#petFullnessText').inner_text()=='0%')
    # Existing actions, save and journal remain the only affection paths.
    row=lambda:page.evaluate("async()=> (await HAM.DB.get('settings','petGameStateV1')).value.activePet")
    oldpet=row()
    page.locator('[data-pet-action=pet]').click();page.wait_for_function("document.querySelector('#petAvatar .pet-character').classList.contains('pet-mood-pet')")
    expect(ch).to_have_attribute('data-care-face','hungry',timeout=5000)
    ck('petting does not feed',page.locator('#petFullnessText').inner_text()=='0%' and row()['affection']>=oldpet['affection'])
    page.locator('[data-pet-action=feed]').click();expect(page.locator('#petFullnessText')).to_have_text('100%')
    page.evaluate('HAM.PetGame.flushPendingSave()')
    ck('fed timestamp saved for individual',page.evaluate("""async()=>{const p=(await HAM.DB.get('settings','petGameStateV1')).value.activePet;return (await HAM.DB.get('settings','petCareV1:'+p.id)).value.lastFedAt===Date.now()}"""))
    page.reload();boot(page,CANDIDATE);page.locator('#petNav').click();expect(page.locator('#petFullnessText')).to_have_text('100%')
    ck('reload retained fullness',True)
    for stage in ['teen','adult']:
        seed('fantasy',14,14,stage);expect(page.locator('#petFullnessText')).to_have_text('0%');expect(ch).to_have_attribute('data-growth',stage)
        ck(stage+' existing artwork',ch.get_attribute('data-care-face') is None)
    seed('animal',0,0,bad=True);expect(page.locator('#petFullnessText')).to_have_text('確認できません')
    ck('malformed optional record not overwritten',page.evaluate("(async()=> (await HAM.DB.get('settings','petCareV1:care-qa-animal-baby')).value.version===99)()"))
    seed('dino',8,8);expect(page.locator('#petFullnessText')).to_have_text('50%')
    page.evaluate('HAM.PetGame.flushPendingSave()')
    backup=page.evaluate('HAM.DB.buildBackup()')
    ck('candidate backup valid',page.evaluate('x=>HAM.DB.validateBackup(x)',backup))
    switch(page,server,args.stable,STABLE)
    ck('rollback accepts new optional setting',page.evaluate('x=>HAM.DB.validateBackup(x)',backup))
    ck('rollback preserves per-pet record',page.evaluate("async()=> (await HAM.DB.get('settings','petCareV1:care-qa-dino-baby')).value.version===1"))
    switch(page,server,args.candidate,CANDIDATE)
    page.locator('#petNav').click();expect(page.locator('#petFullnessText')).to_have_text('50%')
    ck('reupdate retains fullness',True)
    page.evaluate("""async backup=>{await HAM.PetGame.replaceStoredData(()=>HAM.DB.restoreBackup(backup))}""",backup)
    expect(page.locator('#petFullnessText')).to_have_text('50%')
    ck('candidate JSON restore retained care and transaction',page.evaluate("async()=> (await HAM.DB.get('transactions','care-qa-cash')).amount===123"))
    page.context.set_offline(True);page.reload();boot(page,CANDIDATE);page.locator('#petNav').click()
    expect(page.locator('#petFullnessText')).to_have_text('50%')
    ck('offline reload retains hunger art','dino-hungry.webp' in asset())

def main():
    p=argparse.ArgumentParser();p.add_argument('stable',type=Path);p.add_argument('candidate',type=Path);a=p.parse_args()
    a.stable=a.stable.resolve();a.candidate=a.candidate.resolve();checks=[];errors=[]
    with serve(a.stable) as (server,url),sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--no-sandbox','--no-proxy-server'])
        page=browser.new_context(timezone_id='Asia/Tokyo',viewport={'width':390,'height':844},is_mobile=True,has_touch=True).new_page()
        page.on('pageerror',lambda e:errors.append(str(e)))
        try:run(page,server,url,a,checks)
        finally:
            Path('artifacts').mkdir(exist_ok=True)
            Path('artifacts/pet_care_browser_result.json').write_text(json.dumps({'checks':checks,'pageErrors':errors},ensure_ascii=False,indent=2))
            browser.close()
    assert not errors,errors
    print('TOTAL',len(checks))
if __name__=='__main__':main()
