import pathlib, re, hashlib, json, sys
root=pathlib.Path(sys.argv[1]); out=pathlib.Path(__file__).parent
src=(root/'service-worker.js').read_text(); urls=list(dict.fromkeys(re.findall(r"'([^']+)'",src.split('const FILES=[',1)[1].split('];',1)[0])))
manifest={"sourceVersion":"0.2.80","sourceTree":"33e66d838d385f1ee4b6bc4d89794825b6bec5e2","core":[],"assets":[]}
for u in urls:
 b=(root/('index.html' if u=='./' else u.split('?')[0])).read_bytes(); row={"url":u,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}; manifest['assets' if re.search(r'\.(?:webp|png|svg|jpe?g|gif)(?:\?|$)',u,re.I) else 'core'].append(row)
(out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
