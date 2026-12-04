from playwright.sync_api import sync_playwright
from pathlib import Path
import sys,os
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN') or None,args=['--no-sandbox']);p=b.new_page(viewport={'width':390,'height':844});p.set_default_timeout(8000);errors=[];warnings=[];p.on('pageerror',lambda e:errors.append(str(e)));p.on('console',lambda e:warnings.append(e.text) if e.type in ('warning','error') else None)
 p.goto(Path(sys.argv[1] if len(sys.argv)>1 else 'artifacts/household_bond_human_qa.html').resolve().as_uri());p.wait_for_function('window.__qaReady===true');print('READY',flush=True)
 p.wait_for_function('document.querySelector("#petBondDays").textContent==="6日"');assert not p.locator('#petBondGift').is_visible();print('6-day locked',flush=True)
 p.locator('[data-pet-action=pet]').click();p.wait_for_function('document.querySelector("#petBondDays").textContent==="7日"');assert p.locator('#petBondGift').evaluate('e=>e.open');print('7-day gift',flush=True)
 p.locator('[data-gift-color=blue]').click();p.wait_for_function('document.querySelector("#petRoom").dataset.bondBall==="blue" && !document.querySelector("#petBondGift").open');assert p.locator('#petAffection').inner_text()=='100/100';print('blue + compact + affection 100',flush=True)
 p.locator('#petBondGift>summary').click();p.locator('[data-gift-color=pink]').click();p.wait_for_function('document.querySelector("#petRoom").dataset.bondBall==="pink"');p.locator('[data-pet-action=ball]').click();p.wait_for_function('document.querySelector("#petAvatar .pet-character").dataset.action==="ball"');print('pink ball play',flush=True)
 p.locator('#petAlbum>summary').click();p.wait_for_function('document.querySelector("#petAlbumContent").textContent.includes("7日")');print('album',flush=True)
 p.locator('#qaStage').select_option('19');p.wait_for_function('document.querySelector("#petAffection").textContent==="19/100"');assert p.locator('[data-pet-action=brush]').is_disabled();p.locator('[data-pet-action=pet]').click();p.wait_for_function('!document.querySelector("[data-pet-action=brush]").disabled');print('brush threshold',flush=True)
 p.locator('#qaStage').select_option('49');p.wait_for_function('document.querySelector("#petAffection").textContent==="49/100"');assert p.locator('[data-pet-action=ball]').is_disabled();p.locator('[data-pet-action=pet]').click();p.wait_for_function('!document.querySelector("[data-pet-action=ball]").disabled');print('ball threshold',flush=True)
 print('errors',errors,'warnings',warnings[:12]);assert not errors; assert not any('交流記録の保存失敗' in x or 'Pet game render failed' in x for x in warnings),warnings; b.close()
print('BOND HUMAN QA WRAPPER PASS',flush=True)
