"""Lab only: preserve v0.2.80 root runtime, map newer core fetch to immutable sibling paths."""
import sys,pathlib,json,re,shutil,hashlib,subprocess
root=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]).resolve(); here=pathlib.Path(__file__).resolve().parent
subprocess.run([sys.executable,str(here.parent/'pwa_migration_r3/build_migration.py'),str(root),str(out)],check=True)
legacy=out/'legacy'; new=out/'next'; dest=out/'skip';shutil.copytree(legacy,dest,dirs_exist_ok=True)
m=json.loads((new/'lab-manifest.json').read_text());mapping={}
for a in m['core']:
 p='index.html' if a['url']=='./' else a['url'].split('?')[0].removeprefix('./'); assert '/' not in p,p
 src='__pwa_0281_'+p; b=(new/p).read_bytes();assert hashlib.sha256(b).hexdigest()==a['sha256'];(dest/src).write_bytes(b); a['source']='./'+src;mapping[a['url']]=a['source']
for a in m['assets']:
 p=a['url'].split('?')[0].removeprefix('./');assert (legacy/p).read_bytes()==(new/p).read_bytes()
code=(new/'service-worker.js').read_text();code=code.replace('const RELEASE="next";','const RELEASE="skip";');assert 'const RELEASE="skip";' in code
code=re.sub(r'const MANIFEST=.*?;\n',lambda _: 'const MANIFEST='+json.dumps(m,separators=(',',':'))+';\n',code,count=1)
old="const r=await fetcher(req);if(!await verified(r,a))throw Error('core verification failed: '+a.url);await targetCache.put(req,r);"
assert code.count(old)==1
# Use new network source but original logical key. Synthetic Response has no mapped URL;
# preserve only relevant type, avoid stale content-encoding/length metadata for decoded bytes.
code=code.replace(old,"const src=a.source?new RequestClass(absolute(a.source),{cache:'reload'}):req;const r=await fetcher(src);if(!await verified(r,a))throw Error('core verification failed: '+a.url);const headers=new Headers();for(const k of ['content-type','content-language']){const v=r.headers.get(k);if(v)headers.set(k,v);}await targetCache.put(req,a.source?new Response(await r.arrayBuffer(),{status:200,headers}):r);")
(dest/'service-worker.js').write_text(code);(dest/'lab-manifest.json').write_text(json.dumps(m))
for p in legacy.rglob('*'):
 if p.is_file() and p.name not in ('service-worker.js','lab-manifest.json'):assert p.read_bytes()==(dest/p.relative_to(legacy)).read_bytes(),p
print('skip fallback all legacy runtime bytes unchanged; mapped core',len(mapping),'distinct source files',len(set(mapping.values())))
