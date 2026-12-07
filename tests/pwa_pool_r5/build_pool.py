import pathlib,sys,json,hashlib,subprocess,shutil
root=pathlib.Path(sys.argv[1]).resolve();out=pathlib.Path(sys.argv[2]).resolve();here=pathlib.Path(__file__).resolve().parent
subprocess.run([sys.executable,str(here.parent/'pwa_skip_r4/build_skip.py'),str(root),str(out)],check=True)
for ver in ['pool-a','pool-b','pool-c','pool-d']:
 dest=out/ver;shutil.copytree(out/'skip',dest,dirs_exist_ok=True);m=json.loads((dest/'lab-manifest.json').read_text())
 # Lab-only RIFF JUNK chunk changes one WebP hash without altering the image.
 a=next(x for x in m['assets'] if 'hq-adult-four/' in x['url']);p=dest/a['url'].split('?')[0].removeprefix('./')
 if ver=='pool-b':
  b=p.read_bytes();assert b[:4]==b'RIFF' and b[8:12]==b'WEBP';chunk=b'JUNK'+(4).to_bytes(4,'little')+b'lab!';b=b[:4]+(len(b)+len(chunk)-8).to_bytes(4,'little')+b[8:]+chunk
  # immutable mapped asset path, preserve old root bytes
  src='__pwa_pool_b_image.webp';(dest/src).write_bytes(b);a.update(source='./'+src,bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
 (dest/'lab-manifest.json').write_text(json.dumps(m));(dest/'service-worker.js').write_text('const LEGACY_CACHE="household-asset-manager-v0.2.80";\nconst RELEASE='+json.dumps(ver)+';\nconst MANIFEST='+json.dumps(m,separators=(',',':'))+';\n'+(here/'pool.js').read_text())
 print(ver,len(m['core']),len(m['assets']),len({a['sha256'] for a in m['assets']}))
