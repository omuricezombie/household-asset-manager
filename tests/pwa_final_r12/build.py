"""Independent migration gate, exact legacy HTML embedded, no persistent old root runtime."""
import pathlib,sys,json,hashlib,re,shutil,base64,subprocess
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();old79=pathlib.Path(sys.argv[3]).resolve();here=pathlib.Path(__file__).resolve().parent
subprocess.run([sys.executable,str(here.parent/'pwa_pool_r5/build_pool.py'),str(root),str(out)],check=True)
old80=out/'legacy'
def digest(b):return hashlib.sha256(b).hexdigest()
def exact_legacy(source, dest, ver):
 dest.mkdir(parents=True,exist_ok=True);sw=(source/'service-worker.js').read_text();cache=re.search(r"const CACHE='([^']+)'",sw).group(1);assert cache=='household-asset-manager-v'+ver
 urls=list(dict.fromkeys(re.findall(r"'([^']+)'",sw.split('const FILES=[',1)[1].split('];',1)[0])));core=[]
 for u in urls:
  p='index.html' if u=='./' else u.split('?')[0].removeprefix('./');data=(source/p).read_bytes();t=dest/p;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(data)
  if re.search(r'\.(?:js|css)(?:\?|$)',u,re.I):core.append(dict(url=u,bytes=len(data),sha256=digest(data)))
 (dest/'service-worker.js').write_bytes((source/'service-worker.js').read_bytes())
 return dict(cache=cache,version=ver,html=base64.b64encode((source/'index.html').read_bytes()).decode(),core=core)
fallbacks=[exact_legacy(old79,out/'old79','0.2.79'),exact_legacy(root,out/'old80','0.2.80')]
# Build a release whose network root contains only the gate, immutable core sources,
# original images, manifest and icons. Current SW supplies logical runtime URLs.
dest=out/'gate';shutil.copytree(out/'pool-a',dest,dirs_exist_ok=True)
m=json.loads((dest/'lab-manifest.json').read_text());assert len(m['assets'])==263 and len(m['core'])==40
# Explicit audited runtime references. Preserve exact existing source bytes.
extra=('pet-ball.svg','pet-concept-atlas.webp','pet-yokai-concept.webp','pet-growth-atlas.webp','pet-rear-atlas.webp')
for name in extra:
 rel='assets/'+name;source=root/rel;data=source.read_bytes();target=dest/rel
 if target.exists():assert target.read_bytes()==data
 else:target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
 m['assets'].append(dict(url='./'+rel+'?v=0281',bytes=len(data),sha256=digest(data)))
assert len(m['assets'])==268 and len({a['sha256'] for a in m['assets']})==252
(dest/'lab-manifest.json').write_text(json.dumps(m))
print('audited URL additions',len(extra),'unique extra bytes',sum((root/'assets'/n).stat().st_size for n in extra if n!='pet-ball.svg'))

for a in m['core']:
 p='index.html' if a['url']=='./' else a['url'].split('?')[0].removeprefix('./')
 if p not in ('index.html','manifest.webmanifest'):
  (dest/p).unlink(missing_ok=True)
# Root manifest is useful before control; preserve newer version bytes.
shutil.copyfile(dest/'__pwa_0281_manifest.webmanifest',dest/'manifest.webmanifest')
gate=(here/'gate.html').read_text().replace('/*__LEGACY__*/',json.dumps(fallbacks,separators=(',',':')))
(dest/'index.html').write_text(gate)
worker=(here/'pool.js').read_bytes();assert hashlib.sha1(b'blob '+str(len(worker)).encode()+b'\0'+worker).hexdigest()=='bd1ddf6875e40cf5777b5aee9529463bb44c2081'
for release in ['gate-a','gate-b']:
 d=out/release;shutil.copytree(dest,d,dirs_exist_ok=True)
 (d/'service-worker.js').write_bytes(('const LEGACY_CACHES='+json.dumps([f['cache'] for f in reversed(fallbacks)])+';\nconst RELEASE='+json.dumps(release)+';\nconst MANIFEST='+json.dumps(m,separators=(',',':'))+';\n').encode()+worker)
assert not (out/'gate-a/app.js').exists()
print('gate bytes',len(gate.encode()),'legacy static core counts',[len(x['core']) for x in fallbacks],'mapped core',len(m['core']))
