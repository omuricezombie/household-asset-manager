import json,subprocess,re,urllib.request,urllib.error,urllib.parse,concurrent.futures,time
repo='omuricezombie/household-asset-manager'
sha='2f0b2f1a8af6aacadad9cb89eff48f6afdd76481'
branch='human-qa-analysis-0299c1'
domain='household-asset-manager.pages.dev'
def api(p): return json.loads(subprocess.check_output(['gh','api','repos/'+repo+'/'+p]))
assert api('git/ref/heads/'+branch)['object']['sha']==sha
for i in range(12):
    c=[x for x in api('commits/'+sha+'/check-runs?per_page=100')['check_runs'] if x.get('app',{}).get('slug')=='cloudflare-workers-and-pages' and x['name']=='Cloudflare Pages' and x['head_sha']==sha]
    if c and c[-1]['status']=='completed': break
    time.sleep(10)
assert c and c[-1]['conclusion']=='success'
check=c[-1]
summary=check['output']['summary']
fixed=set(re.findall(r'https://([a-f0-9]{8})\.'+re.escape(domain)+r'(?![\w.-])',summary))
alias='https://human-qa-analysis-0299c1.'+domain
# Cloudflare shortened the alias in this exact successful deployment's check summary.
assert alias in summary
assert len(fixed)==1 and alias in summary
origin='https://'+next(iter(fixed))+'.'+domain
paths=subprocess.check_output(['git','ls-tree','-r','--name-only',sha+':qa-publish'],text=True).splitlines()
source='4ef4bc1c9bcba01a374d86111772cc4fd9cbe30b'
subprocess.check_call(['git','fetch','origin',source])
for path in paths:
    if path=='qa-fixture.html': continue
    assert subprocess.check_output(['git','rev-parse',source+':'+path])==subprocess.check_output(['git','rev-parse',sha+':qa-publish/'+path]),path
print('ASSET_MATCH',len(paths)-1)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a): return None
def probe(item):
    base,path=item
    try:
        with urllib.request.build_opener(NoRedirect).open(base+'/'+urllib.parse.quote(path,safe='/?=&'),timeout=20) as r: return False
    except urllib.error.HTTPError as e:
        return e.code in (401,403) or (e.code in (301,302,303,307,308) and (urllib.parse.urlparse(e.headers.get('Location','')).hostname or '').endswith('.cloudflareaccess.com'))
    except Exception: return False
items=[(o,p) for o in (origin,alias) for p in paths+['','index.html?qa=access-check-r1','styles.css?v=0299c1','app.js?v=0299c1','db.js?v=0299c1']]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool: results=list(pool.map(probe,items))
print('DELIVERY_RECEIPT '+json.dumps(dict(sha=sha,check_id=check['id'],origin=origin,alias=alias,passed=sum(results),total=len(results),authenticated_body_verified=False)))
assert all(results)