import pathlib, json, gzip, base64, re, hashlib, html, zipfile
P=pathlib.Path(__file__).resolve().parent
site=P/'assets/paddle/dist'; source=P/'r4_ui_template.html'
s=source.read_text();scripts=list(re.finditer(r'<script(?:\s[^>]*)?>(.*?)</script>',s,re.S));assert len(scripts)==4
sample=json.loads(scripts[2][1])['sample']; config=json.loads((P/'config.json').read_text()); config['ortOptions']['disableWasmProxy']=True
w=next((site/'assets').glob('worker-entry*.js')).read_text(); old='''  ortModulePromise = Promise.resolve().then(function() {
    return ort_bundle_min;
  });''';assert w.count(old)==1; w=w.replace(old,'  ortModulePromise = import(globalThis.__trialOrtURL);'); boundary='attachWorkerMessageHandler(createPaddleOCRWorkerMessageHandler());';assert w.count(boundary)==1; w=w[:w.index(boundary)+len(boundary)];
# All URLs created inside the worker to avoid file-origin blob URL cross-context fetch issues.
w+='''\n// Household standalone lab adapter: use verified ORT 1.31.1; all asset blobs supplied locally.
const originalHandler=self.onmessage; const assetURLs=[];
self.onmessage=e=>{const m=e.data;if(m.type==='init'&&m.payload.assets){try{const a=m.payload.assets;const url=k=>{const u=URL.createObjectURL(a[k]);assetURLs.push(u);return u;};globalThis.__trialOrtURL=url('ort');const o=m.payload.options;o.pipelineConfig.assets.det.url=url('det');o.pipelineConfig.assets.rec.url=url('rec');o.ortOptions.wasmPaths={mjs:url('mjs'),wasm:url('wasm')};delete m.payload.assets;}catch(err){self.postMessage(createTransportError(m.requestId,err));return;}}originalHandler(e);};
'''
assets={'worker':(w.encode(),'text/javascript'),'ort':(next((site/'assets').glob('ort.bundle*.js')).read_bytes(),'text/javascript'),'mjs':((site/'ort/ort-wasm-simd-threaded.jsep.mjs').read_bytes(),'text/javascript'),'wasm':((site/'ort/ort-wasm-simd-threaded.jsep.wasm').read_bytes(),'application/wasm'),'det':((site/'models/det.tar').read_bytes(),'application/octet-stream'),'rec':((site/'models/rec.tar').read_bytes(),'application/octet-stream')}
# Keep the asset strings out of the JS source parser, decode incrementally on first use.
packed={}; inventory=[]
for k,(data,mime) in assets.items():
 z=gzip.compress(data,compresslevel=6,mtime=0); packed[k]={'b64':base64.b64encode(z).decode(),'mime':mime}; inventory.append({'name':k,'raw_bytes':len(data),'gzip_bytes':len(z),'sha256':hashlib.sha256(data).hexdigest()})
js=scripts[3][1]; start=js.index('async function create(job)'); end=js.index('async function start(options={})',start); js=js[:start]+(P/'worker_adapter.js').read_text()+'\n'+js[end:];
js=js.replace('options.deadlineMs??45000','options.deadlineMs??90000').replace('const r=await api.recognize(file);','const r=await api.recognize(file,960);').replace('ReceiptOCRLab2.parse(r.data.text)','parsePaddle(r.data.text)').replace('const second=await api.recognize(corrected);','const second=await api.recognize(corrected,1280);').replace('ReceiptOCRLab2.parse(second.data.text)','parsePaddle(second.data.text)');
# Retry at higher detection resolution on same image when no confident crop; preserve merge guards.
js=js.replace('if(detected){status(\'紙面を自動検出して再読み取り中…\');job.crop=detected;const corrected=await prepareImage(chosen,job);','{status(\'不足項目を再読み取り中…\');job.crop=detected;const corrected=detected?await prepareImage(chosen,job):file;')
js=js.replace('await api.terminate();check(job);job.raw=null;','await api.terminate();check(job);')
js=js.replace('job.disposed=true;clearTimeout(job.timer);','job.disposed=true;clearTimeout(job.timer);job.abortPending?.();job.abortPending=null;')
# Do not parse the full model JSON on every sample click.
js=js.replace("function getAssets(){return JSON.parse($('embedded').textContent);}","function getAssets(){return {sample:$('sampleData').textContent};}")
js=js.replace("window.addEventListener('pagehide',()=>{rotationEpoch++;rotating=false;cancel();if(previewURL)URL.revokeObjectURL(previewURL);});","window.addEventListener('pagehide',()=>{rotationEpoch++;rotating=false;cancel();choose(null);});")
parser= scripts[1][1]; # retains r4 extended parser, add independently tested cash spacing
parser+='\nfunction parsePaddle(s){return ReceiptOCRLab2.parse(String(s).normalize("NFKC").replace(/^([ \\t]*)現金(?=[¥\\\\]?[ \\t]*(?:\\d{1,3}(?:,\\d{3})+|\\d+)[ \\t]*(?:円)?[ \\t]*$)/gm,"$1現金 "));}\n'
replacement=['', '<script>'+parser+'</script>', '<script type="application/json" id="trialConfig">'+json.dumps(config,ensure_ascii=False).replace('</','<\\/')+'</script><script type="application/octet-stream" id="sampleData">'+sample+'</script>'+''.join('<script type="application/octet-stream" id="asset-'+k+'" data-mime="'+v['mime']+'">'+v['b64']+'</script>' for k,v in packed.items()), '<script>'+js+'</script>']
for m,r in reversed(list(zip(scripts,replacement))): s=s[:m.start()]+r+s[m.end():]
s=s.replace('実OCR確認試作 r4｜日本語 fastモデル・自動紙面検出・明暗補正','PaddleOCR 実機確認試作 r1｜日本語 v6 small・自動再認識').replace('通常は自動補正します。','通常はそのまま認識し、不足時に自動補正します。')
s=s.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\' \'unsafe-eval\' \'wasm-unsafe-eval\' blob:; worker-src blob:; connect-src blob: data:; img-src blob: data:; style-src \'unsafe-inline\'; object-src \'none\'">',1)
# retain supplied license files, add ORT MIT text as published standard license and attribution (actual upstream notice completeness still to verify)
licenses='PaddleOCR.js 0.4.2 / PaddleOCR PP-OCRv6 small / Apache-2.0\nONNX Runtime Web 1.31.1 / MIT / Copyright (c) Microsoft Corporation.\nOpenCV.js 4.10.0 / Apache-2.0; js-yaml / MIT; clipper-lib / BSL-1.0.\nWorker adapter modified: standalone asset loading, ORT version alignment.\n'+ '\n\n'.join(p.name+'\n'+p.read_text() for p in sorted((site/'licenses').glob('*')))
licenses+='\n\n'+(P/'additional_licenses.txt').read_text()
s=re.sub(r'(<pre id="licenses">).*?(</pre>)',lambda m:m[1]+html.escape(licenses)+m[2],s,flags=re.S)
out=P/'household_receipt_paddle_trial_r1.html';out.write_text(s);(P/'asset_inventory.json').write_text(json.dumps(inventory,indent=2));print(out.stat().st_size,hashlib.sha256(out.read_bytes()).hexdigest(),inventory)
