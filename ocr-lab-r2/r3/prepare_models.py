import pathlib,hashlib,gzip,shutil,json,urllib.request
root=pathlib.Path(__file__).resolve().parent.parent; assets=root/'site/assets';out=root/'results';
for d in ['fast','best_int']:(assets/d).mkdir(exist_ok=True)
shutil.copyfile(assets/'jpn.traineddata.gz',assets/'best_int/jpn.traineddata.gz')
# Official release tag, record source and exact byte hashes.
base='https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/'
for name in ['jpn.traineddata','LICENSE']:
 with urllib.request.urlopen(base+name,timeout=45) as r:b=r.read()
 if name=='jpn.traineddata':(assets/'fast/jpn.traineddata.gz').write_bytes(gzip.compress(b,compresslevel=9,mtime=0))
 else:(assets/'fast/LICENSE').write_bytes(b)
# naptha distribution repository license accompanies its integerized data.
with urllib.request.urlopen('https://raw.githubusercontent.com/naptha/tessdata/gh-pages/LICENSE',timeout=45) as r:(assets/'best_int/LICENSE').write_bytes(r.read())
items=[]
for p in sorted(assets.rglob('*')):
 if p.is_file():items.append({'file':str(p.relative_to(assets)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
record={'source_fast':base,'source_best_int':'@tesseract.js-data/jpn@1.0.0 4.0.0_best_int','items':items};(out/'models3.json').write_text(json.dumps(record,indent=2));print('MODELS '+json.dumps(record),flush=True)
