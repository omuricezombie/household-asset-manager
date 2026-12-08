"""Exact approved integration bytes and complete runtime delta from v0.2.69."""
from pathlib import Path
import hashlib,json,os,re,subprocess
P=Path('.'); spec=json.loads(Path('tests/pet_room_provenance.json').read_text());base=spec['base_commit'];local=os.environ.get('QA_STABLE_DIR');checks=[]
def ck(n,v):
 assert v,n
 checks.append(n)
# These exact build/QA inputs are independently checked by pwa-candidate-qa.yml; they are never served as source runtime.
PWA_BUILD_INPUTS={'pwa/README.md','pwa/audit.py','pwa/build.py','pwa/gate.html','pwa/native_qa.py','pwa/pool.js','pwa/qa.py','pwa/reentry_qa.py'}
def runtime(n):return n not in PWA_BUILD_INPUTS and not n.startswith(('tests/','.github/','artifacts/','AI_QA_','.git/')) and n not in ('.gitignore','hq-integration-qa.html','qa_analysis.json','qa_db_mock.json') and not n.startswith(('README','RELEASE_'))
def sha(b):return hashlib.sha256(b).hexdigest()
if local:
 B=Path(local);old={str(p.relative_to(B)) for p in B.rglob('*') if p.is_file() and '.git' not in p.relative_to(B).parts};prior=lambda n:(B/n).read_bytes()
else:
 old=set(subprocess.check_output(['git','ls-tree','-r','--name-only',base],text=True).splitlines());prior=lambda n:subprocess.check_output(['git','show',base+':'+n])
old={n for n in old if runtime(n)};now={str(p) for p in P.rglob('*') if p.is_file() and runtime(str(p))};delta=spec['approved_runtime_delta'];ck('no removed runtime paths',old<=now);ck('only approved new runtime paths',now-old==set(delta)-old)
for n in sorted(now):
 actual=Path(n).read_bytes()
 if n in delta:ck('approved integration SHA256 '+n,sha(actual)==delta[n]);ck('changed or new '+n,n not in old or actual!=prior(n))
 else:ck('stable runtime bytes '+n,actual==prior(n))
ck('QA fixture only version changes',Path('hq-integration-qa.html').read_bytes()==prior('hq-integration-qa.html').replace(b'?v=0279',b'?v=0280').replace(b'0.2.79',b'0.2.80'));ck('QA fixture digest',sha(Path('hq-integration-qa.html').read_bytes())==spec['qa_fixture_sha256'])
for n,old_v,new_v in [('DB_NAME',b"'householdAssetManagerDB_v2'",b"'householdAssetManagerDB_v2'"),('DB_VERSION',b'2',b'2'),('SCHEMA_VERSION',b'3',b'3')]:
 pattern=rb'const '+n.encode()+rb'=([^;]+);';ck(n+' unchanged schema and DB identity',re.search(pattern,Path('db.js').read_bytes()).group(1)==new_v and re.search(pattern,prior('db.js')).group(1)==old_v)
for n in ['dcard-import.js','pet-art.js','teen-art-data.js']:ck('finance/renderer unchanged '+n,Path(n).read_bytes()==prior(n))
sw=Path('service-worker.js').read_text();files=re.findall(r"'([^']+)'",sw.split('const FILES=')[1].split('];')[0]);ck('release cache identity',"const CACHE='household-asset-manager-v0.2.80';" in sw);ck('no duplicate keys',len(files)==len(set(files))==303)
for n in files:ck('valid cache '+n,(Path(n.split('?')[0]).exists()) and ('?' not in n or n.endswith('?v=0280')))
html=Path('index.html').read_text();urls=re.findall(r'(?:src|href)="([^"]+\.(?:css|js)[^"]*)"',html)
for n in urls:ck('HTML version + cache '+n,n.endswith('?v=0280') and './'+n in files)
for n in sorted(Path('assets/habitats').glob('*.webp')):ck('habitat cache '+str(n),'./'+str(n) in files)
for n in sorted(P.glob('*.js')):subprocess.run(['node','--check',str(n)],check=True);ck('syntax '+str(n),True)
Path('AI_QA_0280_room_static.json').write_text(json.dumps({'count':len(checks),'checks':checks},indent=2));print('ROOM STATIC PASS',len(checks))
