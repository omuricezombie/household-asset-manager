"""Static exact URL audit of generated runtime. Deliberately separates literal and expanded dynamic references."""
import pathlib,sys,json,re,hashlib
from urllib.parse import urlsplit
root=pathlib.Path(sys.argv[1]);d=root/'v0.2.81-candidate.3';m=json.loads((d/'pwa-release-manifest.json').read_text())['manifest']
norm=lambda u:u.removeprefix('./')
entries={norm(x['url']):x for x in m['core']+m['assets']};paths={u.split('?')[0] for u in entries}
checks=[];missing=[];unresolved=[];literal=set();dynamic=set()
def check(n,ok):
 assert ok,n;checks.append(n);print('PASS',n,flush=True)
def add(u,src,exact=True):
 u=norm(u)
 if u.startswith(('data:','https:','http:','#')):return
 if exact:
  literal.add(u)
  if u not in entries:missing.append((src,u,'exact'))
 else:
  if u not in paths:missing.append((src,u,'path'))
for a in m['core']+m['assets']:
 p=d/norm(a.get('source',a['url'])).split('?')[0]
 if a['url']=='./' and not a.get('source'):p=d/'index.html'
 b=p.read_bytes()
 assert len(b)==a['bytes'] and hashlib.sha256(b).hexdigest()==a['sha256'],p
check('all immutable source bytes and hashes',len(entries)==308)
for a in m['core']:
 u=norm(a['url']);p=d/norm(a.get('source',u)).split('?')[0];s=p.read_text()
 if u=='index.html' or a['url']=='./' or u.endswith('.html'):
  for ref in re.findall(r'(?:src|href)=["\x27]([^"\x27]+)["\x27]',s):
   if re.search(r'\.(?:js|css|webmanifest|webp|png|svg)(?:\?|$)',ref):add(ref,u)
 elif '.css?' in u:
  for ref in re.findall(r'url\(\s*["\x27]?([^)\s"\x27]+)',s):
   if not ref.startswith(('data:','#')):add(ref,u)
 elif '.js?' in u:
  for ref in re.findall(r'assets/[A-Za-z0-9_./-]+\.(?:webp|png|svg|jpe?g|gif)(?:\?v=\d+)?',s):
   # data tables store bare paths and loaders append the release query.
   if ref in entries:add(ref,u)
   elif ref+'?v=0281' in entries:dynamic.add(ref+'?v=0281')
   else:add(ref,u,False)
 elif u.endswith('.webmanifest'):
  for x in json.loads(s).get('icons',[]):add(x['src'],u)
for species in ('animal','dino','fantasy','fairy','yokai'):
 for k in ('base','face','motion','food'):dynamic.add('assets/hq-baby/'+species+'-'+k+'.webp?v=0281')
 for k in ('teen','adult'):dynamic.add('assets/hq-growth/'+species+'-'+k+'.webp?v=0281')
for k in ('blink.webp','mouth.webp','sleep.webp','food.svg','brush.svg'):dynamic.add('assets/hq-adult-animal/'+k+'?v=0281')
for u in dynamic:
 if u not in entries:missing.append(('dynamic loader expansion',u,'exact'))
print('RUNTIME_AUDIT',json.dumps({'literalCount':len(literal),'expandedCount':len(dynamic),'missing':missing}),flush=True)
# report unresolved references rather than inventing coverage
result={'checks':checks,'literalCount':len(literal),'expandedCount':len(dynamic),'missing':missing,'note':'static audit covers literal/known dynamic expansions; not every interactive runtime state'}
pathlib.Path(__file__).with_name('audit_result.json').write_text(json.dumps(result,indent=2))
assert not missing,missing
print('RUNTIME_AUDIT_PASS',len(literal),len(dynamic),flush=True)
