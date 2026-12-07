import pathlib,json,hashlib,sys,shutil
here=pathlib.Path(__file__).resolve().parent
base=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
original=json.loads((here/'manifest.json').read_text())
for version in ('a','b','c'):
 content_version='a' if version=='c' else version
 dest=out/version;dest.mkdir(exist_ok=True)
 m=json.loads(json.dumps(original)); seen=set()
 for item in m['core']+m['assets']:
  p='index.html' if item['url']=='./' else item['url'].split('?')[0].removeprefix('./')
  data=(base/p).read_bytes(); assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256'],p
  if p=='index.html':data+=f'\n<!-- PWA lab {content_version} -->\n'.encode()
  if p=='app.js':data+=f'\n;globalThis.PWA_LAB_VERSION={json.dumps(content_version)};\n'.encode()
  item.update(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
  if p not in seen:
   target=dest/p;target.parent.mkdir(parents=True,exist_ok=True)
   if p in ('index.html','app.js'):target.write_bytes(data)
   else:shutil.copyfile(base/p,target)
   seen.add(p)
 code='const RELEASE='+json.dumps(version)+';\nconst MANIFEST='+json.dumps(m,separators=(',',':'))+';\n'+(here/'asset_install.js').read_text()+'\n'+(here/'lifecycle.js').read_text()
 (dest/'service-worker.js').write_text(code)
 print(version,len(seen),len(m['core'])+len(m['assets']))
