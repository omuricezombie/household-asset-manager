"""Generate the deployable PWA snapshot from the unchanged runtime source.
Never deploy the source repository root as v0.2.81. All output paths are relative.
"""
import argparse,base64,hashlib,json,pathlib,re,shutil
p=argparse.ArgumentParser()
p.add_argument('root',type=pathlib.Path);p.add_argument('out',type=pathlib.Path)
p.add_argument('--legacy79',type=pathlib.Path,required=True)
p.add_argument('--version',default='0.2.81-candidate.1');p.add_argument('--release',default='v0.2.81-candidate.1')
p.add_argument('--url-version',default='0281');p.add_argument('--previous',type=pathlib.Path)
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
fallbacks=[legacy(a.legacy79,'0.2.79'),legacy(root,'0.2.80')]
urls=parse((root/'service-worker.js').read_text())
assert len(urls)==303
urls+=['./assets/'+n+'?v=0280' for n in ('pet-ball.svg','pet-concept-atlas.webp','pet-yokai-concept.webp','pet-growth-atlas.webp','pet-rear-atlas.webp')]
assert len(set(urls))==308
m={'core':[],'assets':[]}
# Only the immediately preceding delivered manifest is retained. Its source
# bytes are checked before copying. It is not a source of user data.
if a.previous:
 prev=json.loads((a.previous/'pwa-release-manifest.json').read_text())
 assert prev['release']!=a.release
 for item in prev['manifest']['core']+prev['manifest']['assets']:
  s=item['source'];b=(a.previous/safe(s)).read_bytes()
  assert len(b)==item['bytes'] and digest(b)==item['sha256'],s
  write(s,b)
for u in urls:
 path=rel(u);b=(root/safe(u)).read_bytes();nu=u.replace('?v=0280','?v='+a.url_version)
 image=bool(re.search(r'\.(webp|png|svg|jpe?g|gif)$',path,re.I))
 if image:
  s='./'+path
  # Root icons are bootstrap resources, so use immutable object sources for them.
  if path in ('icon-192.png','icon-512.png') or ((out/path).exists() and (out/path).read_bytes()!=b):
   s='./__pwa_objects/'+digest(b)+pathlib.Path(path).suffix.lower()
 else:
  if path.endswith(('.html','.js','.css','.webmanifest')):
   b=b.replace(b'?v=0280',('?v='+a.url_version).encode()).replace(b'0.2.80',a.version.encode())
  assert '/' not in path
  s='./__pwa_'+a.release+'_'+path
 write(s,b)
 m['assets' if image else 'core'].append(dict(url=nu,source=s,bytes=len(b),sha256=digest(b)))
assert len(m['core'])==40 and len(m['assets'])==268 and len({x['sha256'] for x in m['assets']})==252
# Bootstrap manifest and icons are not immutable repair sources.
for path in ('icon-192.png','icon-512.png'):write(path,(root/path).read_bytes())
manifest=next(x for x in m['core'] if rel(x['url'])=='manifest.webmanifest')
write('manifest.webmanifest',(out/safe(manifest['source'])).read_bytes())
write('index.html',(here/'gate.html').read_text().replace('/*__LEGACY__*/',json.dumps(fallbacks,separators=(',',':'))).encode())
worker=(here/'pool.js').read_bytes()
assert hashlib.sha1(b'blob '+str(len(worker)).encode()+b'\0'+worker).hexdigest()=='bd1ddf6875e40cf5777b5aee9529463bb44c2081'
write('service-worker.js',('const LEGACY_CACHES='+json.dumps([f['cache'] for f in reversed(fallbacks)])+';\nconst RELEASE='+json.dumps(a.release)+';\nconst MANIFEST='+json.dumps(m,separators=(',',':'))+';\n').encode()+worker)
write('pwa-release-manifest.json',json.dumps({'release':a.release,'appVersion':a.version,'urlVersion':a.url_version,'manifest':m},indent=2).encode())
write('.nojekyll',b'')
# final audit: source integrity, no source root JS/CSS, no private files.
for x in m['core']+m['assets']:
 b=(out/safe(x['source'])).read_bytes();assert len(b)==x['bytes'] and digest(b)==x['sha256']
assert not (out/'app.js').exists()
print('PWA_BUILD_PASS',a.release,len(m['core']),len(m['assets']),len({x['sha256'] for x in m['assets']}),flush=True)
