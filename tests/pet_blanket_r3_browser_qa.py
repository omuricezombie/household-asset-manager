#!/usr/bin/env python3
"""R3 visual/lifecycle QA against real product, real IndexedDB, synthetic pets only."""
import json, re, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from pet_hide_animal_integration_qa import boot_and_open_pet, go_pet_room, seed_pet_js
from pet_blanket_r3_gap_qa import start_switchable_server, wait_phase, wait_idle, attach_error_collectors, get_active_pet
ROOT = Path(__file__).resolve().parents[1]
BASE = "51e595c5b9f841927786a78e238f8da74ecba2e0"
OUT = ROOT / "artifacts" / "blanket-r3"
OUT.mkdir(parents=True, exist_ok=True)
def check_static():
    sw = (ROOT / "service-worker.js").read_text()
    idx = (ROOT / "index.html").read_text()
    entries = re.findall(r"'([^']+)'", re.search(r"const FILES=\[(.*?)\];", sw, re.S).group(1))
    assert len(entries) == len(set(entries)) == 351
    for url in entries:
        assert (ROOT / (url.split("?")[0].lstrip("./") or "index.html")).is_file(), url
    for name, ver in [("pet-blanket.css", "0297c3"), ("pet-game.js", "0298c1"), ("db.js", "0298c1")]:
        assert f"{name}?v={ver}" in idx and f"./{name}?v={ver}" in entries
    for path in ["pet-hide.css","pet-game.css","pet-bond30.css","pet-sleep.css","pet-illustration.js","assets/hq-baby/animal-face.webp","assets/animal-drowsy-mouth.webp","assets/bond30/baby-animal.svg"]:
        assert (ROOT/path).read_bytes() == subprocess.check_output(["git","show",f"{BASE}:{path}"],cwd=ROOT), path
    before=subprocess.check_output(["git","show",f"{BASE}:db.js"],cwd=ROOT).decode()
    assert (ROOT/"db.js").read_text() == before.replace("const APP_VERSION='0.2.96';","const APP_VERSION='0.2.98-candidate.1';")
    print("PASS static protected assets / DB version only / complete cache 351",flush=True)
def layering(page):
    return page.evaluate("""() => {
        const c=document.querySelector('#petAvatar .pet-character'), a=c.querySelector('.pet-illustration'), q=c.querySelector('.pet-blanket-r3-quilt'), r=a.querySelector('.bond30-layer');
        const qs=getComputedStyle(q), as=getComputedStyle(a);
        const result={sameParent:q.parentElement===a.parentElement,artZ:as.zIndex,quiltZ:qs.zIndex,artIsolation:as.isolation,pointer:qs.pointerEvents,opacity:qs.opacity,ribbonVisible:!r.hidden&&getComputedStyle(r).visibility==='visible'&&getComputedStyle(r).display!=='none'};
        const old=[q.style.pointerEvents,r.style.pointerEvents];q.style.pointerEvents='auto';r.style.pointerEvents='auto';
        try {const b=q.getBoundingClientRect(),x=b.x+b.width/2,y=b.y+b.height*.55;const stack=document.elementsFromPoint(x,y);result.quilt=stack.indexOf(q);result.ribbon=stack.indexOf(r);result.inViewport=b.x>=0&&b.right<=innerWidth;}
        finally{q.style.pointerEvents=old[0];r.style.pointerEvents=old[1];}
        return result;
    }""")
def assert_layer(page):
    page.locator('#petAvatar').scroll_into_view_if_needed()
    x=layering(page)
    assert x["sameParent"] and x["artZ"]=="0" and x["quiltZ"]=="20" and x["artIsolation"]=="isolate" and x["pointer"]=="none" and x["opacity"]=="1" and x["ribbonVisible"],x
    assert 0<=x["quilt"]<x["ribbon"] and x["inViewport"],x
    return x
def run():
    check_static()
    server,port=start_switchable_server(ROOT)
    records=[]
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for width,motion in [(390,"no-preference"),(360,"reduce")]:
                context=browser.new_context(viewport={"width":width,"height":844},reduced_motion=motion,service_workers="block")
                page=context.new_page()
                errors,failed,http=attach_error_collectors(page,f"http://127.0.0.1:{port}/")
                boot_and_open_pet(page,port);page.evaluate(seed_pet_js("animal",points=800));go_pet_room(page)
                ch=page.locator("#petAvatar .pet-character");q=ch.locator(".pet-blanket-r3-quilt")
                page.evaluate("""() => {window.__blanketTimes=[];let old;const c=document.querySelector('#petAvatar .pet-character');new MutationObserver(()=>{const v=c.dataset.blanketPhase||'idle';if(v!==old){old=v;window.__blanketTimes.push([v,performance.now()]);}}).observe(c,{attributes:true,attributeFilter:['data-blanket-phase']});}""")
                page.click('[data-pet-action="blanket"]');wait_phase(page,"cover")
                assert ch.get_attribute("data-facing")=="front"
                assert q.count()==1
                cover=assert_layer(page)
                if motion=='reduce': assert q.evaluate('(e)=>getComputedStyle(e).animationName')=='none'
                page.wait_for_timeout(150)
                page.screenshot(path=str(OUT/f"cover-{width}.png"))
                wait_phase(page,"doze");doze=assert_layer(page)
                assert ch.locator(".pet-blanket-r3-zzz").is_visible()
                face=ch.locator(".pet-art-front>.pet-art-image").first
                assert face.evaluate("(e)=>getComputedStyle(e).backgroundPositionX")=="50%"
                assert "animal-drowsy-mouth" in face.evaluate("(e)=>getComputedStyle(e,'::after').backgroundImage")
                if motion=="reduce": assert ch.locator(".pet-illustration").evaluate("(e)=>getComputedStyle(e).animationName")=="none"
                page.screenshot(path=str(OUT/f"doze-{width}.png"))
                wait_phase(page,"wake")
                if motion=="reduce": assert q.evaluate("(e)=>getComputedStyle(e).animationName")=="none" and q.evaluate("(e)=>getComputedStyle(e).opacity")=="0"
                assert face.evaluate("(e)=>getComputedStyle(e).backgroundPositionX")=="25%"
                wait_idle(page);assert not q.is_visible();assert not ch.locator(".pet-blanket-r3-zzz").is_visible()
                assert get_active_pet(page)["affection"]==41
                times=dict(page.evaluate("window.__blanketTimes"))
                assert 3000<=times["idle"]-times["cover"]<=4200,times
                assert 450<=times["doze"]-times["cover"]<=1100,times
                assert 2400<=times["wake"]-times["cover"]<=3400,times
                # Mid-animation navigate and resume: no residual visual.
                page.click('[data-pet-action="blanket"]');wait_phase(page,"cover")
                page.click('[data-go="home"]');go_pet_room(page);wait_idle(page);assert not q.is_visible()
                # OS-like visibility event and a resumed clock beyond the end while timers have not run.
                page.click('[data-pet-action="blanket"]');wait_phase(page,"cover")
                page.evaluate("""()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'));}""")
                wait_idle(page)
                page.evaluate("""()=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'));}""")
                page.click('[data-pet-action="blanket"]');wait_phase(page,"cover")
                page.evaluate("""()=>{const real=Date.now;Date.now=()=>real()+4000;try{document.dispatchEvent(new Event('visibilitychange'));}finally{Date.now=real;}}""")
                wait_idle(page);assert not q.is_visible()
                # Actual growth UI: advance while covered, then ensure no baby effect on teenager.
                page.evaluate(seed_pet_js("animal",points=800,deferred=True));go_pet_room(page)
                page.click('[data-pet-action="blanket"]');wait_phase(page,"cover")
                page.click("#petGrowthReopen");page.click("#petGrowthAdvance")
                page.wait_for_function("()=>document.querySelector('#petAvatar .pet-character')?.dataset.growth==='teen'")
                assert ch.get_attribute("data-blanket-phase") is None
                assert q.count()==0
                page.wait_for_timeout(3500);assert ch.get_attribute("data-blanket-phase") is None
                # Other species uses existing calm path.
                page.evaluate(seed_pet_js("yokai"));go_pet_room(page)
                page.click('[data-pet-action="blanket"]')
                page.wait_for_function("()=>document.querySelector('#petAvatar .pet-character')?.classList.contains('pet-mood-calm')")
                assert ch.get_attribute("data-blanket-phase") is None and q.count()==0
                assert not errors and not http and not failed,(errors,http,failed)
                records.append({"width":width,"motion":motion,"cover":cover,"doze":doze,"timingMs":times["idle"]-times["cover"],"errors":errors,"httpErrors":http})
                print("BLANKET_R3_BROWSER_PASS",width,motion,flush=True)
                context.close()
            browser.close()
    finally: server.shutdown()
    (OUT/"result.json").write_text(json.dumps(records,ensure_ascii=False,indent=2))
if __name__=="__main__": run()
