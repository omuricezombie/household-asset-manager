import pathlib,sys,hashlib
root=pathlib.Path(sys.argv[1]);here=pathlib.Path(__file__).resolve().parent
worker=(here/'pool.js').read_bytes()
assert hashlib.sha1(b'blob '+str(len(worker)).encode()+b'\0'+worker).hexdigest()=='508d97ce771310130686d4a09f77d86319af8b18'
old=(here.parent/'pwa_pool_r5/pool.js').read_bytes()
assert hashlib.sha1(b'blob '+str(len(old)).encode()+b'\0'+old).hexdigest()=='fe1926806dbc55a3b3dba44546d83357cf2a6ebf'
for release in ('pool-a','pool-b','pool-c','pool-d'):
 p=root/release/'service-worker.js';s=p.read_bytes();assert s.endswith(old);p.write_bytes(s[:-len(old)]+worker)
print('r10 worker overlay applied to 4 real app variants; no runtime/asset changes')
