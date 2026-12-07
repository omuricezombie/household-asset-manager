"""Independent lab: exact legacy release, bridge, then new versioned URLs. No app changes in repo."""
import hashlib,json,pathlib,re,sys,shutil
root=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]).resolve(); here=pathlib.Path(__file__).resolve().parent; r2=here.parent/'pwa_reuse_r2'
if not r2.exists(): r2=here.parent/'r2'
source=(root/'service-worker.js').read_text(); old_cache=re.search(r"const CACHE='([^']+)'",source).group(1); assert old_cache=='household-asset-manager-v0.2.80'
urls=list(dict.fromkeys(re.findall(r"'([^']+)'",source.split('const FILES=[',1)[1].split('];',1)[0]))); assert len(urls)==303
installer=(r2/'asset_install.js').read_text(); lifecycle=(r2/'lifecycle.js').read_text()
# Exact allow-list: no unrelated caches, same URL pathname AND validated bytes/hash.
old="startNames.filter(n=>n.startsWith(prefix))"; assert installer.count(old)==1
installer=installer.replace(old,"startNames.filter(n=>n.startsWith(prefix)||n===LEGACY_CACHE)")
# Legacy cache remains untouched in install. Activation only after old tabs close.
# Preserve legacy cache as the one rollback generation on first activation; discard it
# once a prior activated new generation exists. This applies to the lab only.
old="for(const [n] of previous)if(!keep.has(n))await caches.delete(n);"; assert lifecycle.count(old)==1
lifecycle=lifecycle.replace(old,old+"\n if(previous.length && (await caches.keys()).includes(LEGACY_CACHE))await caches.delete(LEGACY_CACHE);")
# Preserve legacy cache on first activation; delete only explicitly marked, disposable
# lab orphan generations in a later test; do not speculate about production orphan ownership.
for ver in ('legacy','bridge','next','rollback'):
 dest=out/ver;dest.mkdir(parents=True,exist_ok=True); manifest={'core':[],'assets':[]}; seen=set()
 for u in urls:
  p='index.html' if u=='./' else u.split('?')[0].removeprefix('./'); data=(root/p).read_bytes()
  nu=u
  if ver=='next':
   nu=u.replace('?v=0280','?v=0281')
   if p.endswith(('.html','.js','.css','.webmanifest')):
    data=data.replace(b'?v=0280',b'?v=0281').replace(b'0.2.80',b'0.2.81-lab')
  if p not in seen:
   target=dest/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data);seen.add(p)
  manifest['assets' if re.search(r'\.(webp|png|svg|jpe?g|gif)(?:\?|$)',u,re.I) else 'core'].append(dict(url=nu,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
 if ver in ('legacy','rollback'):
  (dest/'service-worker.js').write_bytes((root/'service-worker.js').read_bytes())
 else:
  code='const LEGACY_CACHE='+json.dumps(old_cache)+';\nconst RELEASE='+json.dumps(ver)+';\nconst MANIFEST='+json.dumps(manifest,separators=(',',':'))+';\n'+installer+'\n'+lifecycle
  (dest/'service-worker.js').write_text(code)
 (dest/'lab-manifest.json').write_text(json.dumps(manifest))
 print(ver,len(manifest['core']),len(manifest['assets']))
# Exact unchanged runtime on bridge (including index and all assets).
for p in (out/'legacy').rglob('*'):
 if p.is_file() and p.name not in ('service-worker.js','lab-manifest.json'):
  assert p.read_bytes()==(out/'bridge'/p.relative_to(out/'legacy')).read_bytes(),p
print('bridge runtime byte identical')
