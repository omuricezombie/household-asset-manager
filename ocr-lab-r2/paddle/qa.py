import pathlib,json,threading,http.server,functools,time,statistics,traceback,sys,shutil,hashlib
from PIL import Image,ImageDraw,ImageFilter
from playwright.sync_api import sync_playwright
root=pathlib.Path(__file__).resolve().parent.parent
site=root/'paddle/dist';out=root/'paddle/results';out.mkdir(exist_ok=True)
rows=[]
for filename in ['fixtures.json','holdout_native.json','new_fixtures.json','r3/fresh.json']:
 for row in json.loads((root/filename).read_text()):
  file=row['file'];e=row['expected'].copy();e['payment']='credit_card' if e['payment']=='card' else e['payment']
  target=site/file;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/file,target)
  rows.append({'file':file,'expected':e,'split':'existing'})
# New synthetic receipt-in-scene variants (no personal photos).
for i,row in enumerate([x for x in rows if x['file'] in ['fixtures/convenience_clean.png','fixtures/supermarket_clean.png','new_fixtures/receipt.png','r3/fresh/market.png']]):
 im=Image.open(site/row['file']).convert('RGB')
 im.thumbnail((720,1400));im=im.rotate([3,-4,6,-2][i],Image.Resampling.BICUBIC,expand=True,fillcolor=(115,108,98))
 bg=Image.new('RGB',(im.width+320,im.height+250),(115,108,98));d=ImageDraw.Draw(bg)
 for j in range(0,bg.height,13):d.line((0,j,bg.width,j+25),fill=(130,122,110),width=2)
 bg.paste(im,(120,90));bg=bg.filter(ImageFilter.GaussianBlur(.35))
 path=f'paddle_synthetic_{i}.jpg';bg.save(site/path,quality=88);rows.append({'file':path,'expected':row['expected'],'split':'scene'})
class Handler(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_POST(self):self.send_error(405)
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(site)));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/'
report={'models':{},'errors':[],'requests':[]}
def summary(rr):
 return {'n':len(rr),'scores':{k:sum(r['parsed'].get(k)==r['expected'][k] for r in rr) for k in ['amount','date','payment','merchant']},'unsafe':[{'file':r['file'],'field':k,'got':r['parsed'].get(k),'expected':r['expected'][k]} for r in rr for k in ['amount','date','payment'] if r['parsed'].get(k) not in ('',None,r['expected'][k])],'median_ms':statistics.median(r['ms'] for r in rr) if rr else None}
try:
 with sync_playwright() as p:
  b=p.chromium.launch(headless=True,args=['--disable-background-networking'])
  for version in ['PP-OCRv5','PP-OCRv6']:
   state={'init':True,'blocked':[],'pageerrors':[],'downloads':[]}
   ctx=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,service_workers='block')
   def route(r):
    q=r.request
    if q.method=='GET' and q.url.startswith(url):return r.continue_()
    if state['init'] and q.method in ('GET','OPTIONS') and q.url.startswith('https://'):
     state['downloads'].append(q.url);return r.continue_()
    state['blocked'].append({'method':q.method,'url':q.url});r.abort()
   ctx.route('**/*',route);page=ctx.new_page();page.on('pageerror',lambda e:state['pageerrors'].append(str(e)))
   model={'rows':[]};report['models'][version]=model
   try:
    page.goto(url);page.wait_for_function('!!window.paddleLab',timeout=60000)
    model['init']=page.evaluate('async v=>await Promise.race([paddleLab.init(v),new Promise((_,r)=>setTimeout(()=>r(Error("init timeout")),120000))])',version);state['init']=False
    for row in rows:
     got=page.evaluate('async f=>await Promise.race([paddleLab.read(f),new Promise((_,r)=>setTimeout(()=>r(Error("read timeout")),45000))])',row['file'])
     model['rows'].append({**row,**got})
     print('READ '+json.dumps({'version':version,'file':row['file'],'parsed':got['parsed'],'ms':got['ms']},ensure_ascii=False),flush=True)
    page.evaluate('()=>paddleLab.close()')
   except Exception as e:model['error']=str(e);traceback.print_exc()
   finally:
    model.update(state);model['summary']=summary(model['rows']);model['scene']=summary([r for r in model['rows'] if r['split']=='scene']);ctx.close()
    print('MODEL '+json.dumps({k:v for k,v in model.items() if k!='rows'},ensure_ascii=False),flush=True)
  b.close()
except Exception as e:report['errors'].append(str(e));traceback.print_exc()
finally:
 server.shutdown();(out/'paddle_comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
if report['errors'] or not any(len(m['rows'])==len(rows) and not m.get('error') and not m['blocked'] and not m['pageerrors'] for m in report['models'].values()):sys.exit(1)
