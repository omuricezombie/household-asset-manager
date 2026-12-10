"""Generate the deployable PWA snapshot from the unchanged runtime source.
Use the generated directory for the v0.2.83 candidate. All output paths are relative.
"""
import argparse,base64,hashlib,json,pathlib,re
p=argparse.ArgumentParser()
p.add_argument('root',type=pathlib.Path);p.add_argument('out',type=pathlib.Path)
p.add_argument('--legacy79',type=pathlib.Path,required=True)
p.add_argument('--legacy80',type=pathlib.Path,required=True)
p.add_argument('--version',default='0.2.83-candidate.1');p.add_argument('--release',default='v0.2.83-candidate.1')
p.add_argument('--url-version',default='0283');p.add_argument('--previous',type=pathlib.Path,required=True)
a=p.parse_args();root=a.root.resolve();out=a.out.resolve();here=pathlib.Path(__file__).resolve().parent
assert re.fullmatch(r'[A-Za-z0-9._-]{1,80}',a.release) and re.fullmatch(r'\d+',a.url_version)
assert out!=root and root not in out.parents and not out.exists(), 'use a fresh external output directory'
out.mkdir(parents=True)
def digest(b):return hashlib.sha256(b).hexdigest()
def parse(sw):return list(dict.fromkeys(re.findall(r"'([^']+)'",sw.split('const FILES=[',1)[1].split('];',1)[0])))
def rel(u):return 'index.html' if u=='./' else u.split('?')[0].removeprefix('./')
def safe(s):
 q=pathlib.PurePosixPath(rel(s))
 assert not q.is_absolute() and '..' not in q.parts and q.parts
 return q
def write(s,b):
 t=out/safe(s);t.parent.mkdir(parents=True,exist_ok=True)
 if t.exists():assert t.read_bytes()==b,('immutable source conflict',s)
 else:t.write_bytes(b)
def legacy(source,ver):
 sw=(source/'service-worker.js').read_text()
 assert re.search(r"const CACHE='([^']+)'",sw).group(1)=='household-asset-manager-v'+ver
 core=[]
 for u in parse(sw):
  if re.search(r'\.(?:js|css)(?:\?|$)',u,re.I):
   b=(source/safe(u)).read_bytes();core.append(dict(url=u,bytes=len(b),sha256=digest(b)))
 return dict(cache='household-asset-manager-v'+ver,version=ver,html=base64.b64encode((source/'index.html').read_bytes()).decode(),core=core)
fallbacks=[legacy(a.legacy79,'0.2.79'),legacy(a.legacy80,'0.2.80'),legacy(root,'0.2.82')]
assert len(fallbacks[-1]['core'])==41
urls=parse((root/'service-worker.js').read_text())
assert len(urls)==307
urls+=['./assets/'+n+'?v=0280' for n in ('pet-ball.svg','pet-concept-atlas.webp','pet-yokai-concept.webp','pet-growth-atlas.webp','pet-rear-atlas.webp')]
assert len(urls)==len(set(urls))==312
m={'core':[],'assets':[]}
# Only the immediately preceding delivered manifest is retained. Its source
# bytes are checked before copying. It is not a source of user data.
prev=json.loads((a.previous/'pwa-release-manifest.json').read_text())
expected_previous='v0.2.81-candidate.3' if a.release==p.get_default('release') else p.get_default('release')
assert prev['release']==expected_previous
for item in prev['manifest']['core']+prev['manifest']['assets']:
 s=item['source'];b=(a.previous/safe(s)).read_bytes()
 assert len(b)==item['bytes'] and digest(b)==item['sha256'],s
 write(s,b)
def bump_query(value):
 return re.sub(rb'\?v=(?:0280|0282)(?![0-9A-Za-z])',('?v='+a.url_version).encode(),value)
for u in urls:
 path=rel(u);b=(root/safe(u)).read_bytes();nu=bump_query(u.encode()).decode()
 image=bool(re.search(r'\.(webp|png|svg|jpe?g|gif)$',path,re.I))
 if image:
  s='./'+path
  # Root icons are bootstrap resources, so use immutable object sources for them.
  if path in ('icon-192.png','icon-512.png') or ((out/path).exists() and (out/path).read_bytes()!=b):
   s='./__pwa_objects/'+digest(b)+pathlib.Path(path).suffix.lower()
 else:
  if path.endswith(('.html','.js','.css','.webmanifest')):
   b=bump_query(b).replace(b'0.2.82',a.version.encode())
  assert '/' not in path
  s='./__pwa_'+a.release+'_'+path
 write(s,b)
 m['assets' if image else 'core'].append(dict(url=nu,source=s,bytes=len(b),sha256=digest(b)))
assert {x['sha256'] for x in m['assets']}=={x['sha256'] for x in prev['manifest']['assets']}
assert len(m['core'])==44 and len(m['assets'])==268 and len({x['sha256'] for x in m['assets']})==252
# Bootstrap manifest and icons are not immutable repair sources.
for path in ('icon-192.png','icon-512.png'):write(path,(root/path).read_bytes())
manifest=next(x for x in m['core'] if rel(x['url'])=='manifest.webmanifest')
write('manifest.webmanifest',(out/safe(manifest['source'])).read_bytes())
write('index.html',(here/'gate.html').read_text().replace('/*__LEGACY__*/',json.dumps(fallbacks,separators=(',',':'))).encode())
worker=(here/'pool.js').read_bytes()
assert hashlib.sha1(b'blob '+str(len(worker)).encode()+b'\0'+worker).hexdigest()=='dfbcd28c188e992cbef0cc2bf9fb7a83ee7e1f88'
write('service-worker.js',('const LEGACY_CACHES='+json.dumps([f['cache'] for f in reversed(fallbacks)])+';\nconst RELEASE='+json.dumps(a.release)+';\nconst MANIFEST='+json.dumps(m,separators=(',',':'))+';\n').encode()+worker)
write('pwa-release-manifest.json',json.dumps({'release':a.release,'appVersion':a.version,'urlVersion':a.url_version,'manifest':m},indent=2).encode())
write('.nojekyll',b'')
# final audit: source integrity, no source root JS/CSS, no private files.
for x in m['core']+m['assets']:
 b=(out/safe(x['source'])).read_bytes();assert len(b)==x['bytes'] and digest(b)==x['sha256']
assert not (out/'app.js').exists()
print('PWA_BUILD_PASS',a.release,len(m['core']),len(m['assets']),len({x['sha256'] for x in m['assets']}),flush=True)
