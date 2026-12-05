import pathlib,hashlib,base64,json,html
root=pathlib.Path(__file__).resolve().parent.parent;assets=root/'site/assets';out=root/'results';out.mkdir(exist_ok=True)
files={'core':assets/'tesseract-core-lstm.wasm.js','model':assets/'fast/jpn.traineddata.gz','worker':assets/'worker.min.js','sample':root/'fixtures/convenience_clean.png'}
# exact checked model/core/worker/main package SHA from lab r3; fail closed on mismatched assets.
expected={'core':'775a35df6f2ae100e02609443e6bd5cafcd07983dd6175454ca4a432a7730687','model':'e63ef6c7bab048da264712946a674009b258f64b501d803bb70b95352763048f','worker':'38645599043239c0eb6db08a6504a92dcdc292200535f3e9339cd77c4443b842','main':'10fff78484067759c43028a02a72d76d0b90eb17302bb23b58a9ec5410bc928b'}
for k,p in {**files,'main':assets/'tesseract.min.js'}.items():
 if k in expected and hashlib.sha256(p.read_bytes()).hexdigest()!=expected[k]:raise RuntimeError('asset mismatch '+k)
embedded=json.dumps({k:base64.b64encode(p.read_bytes()).decode() for k,p in files.items()},separators=(',',':'))
license_text='Tesseract.js 6.0.1 / core 6.0.0 / Apache-2.0\nJapanese tessdata_fast 4.1.0 / Apache-2.0\nhttps://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0\nhttps://github.com/naptha/tesseract.js\n\n'+ '\n\n'.join(p.name+'\n'+p.read_text() for p in [assets/'js-LICENSE.md',assets/'core-LICENSE',assets/'fast/LICENSE'])
template=(root/'r3/trial.html').read_text();sub={'LICENSES':html.escape(license_text),'TESSERACT':(assets/'tesseract.min.js').read_text().replace('</script','<\\/script'),'PARSER':(root/'receipt_parser_lab2.js').read_text(),'ASSETS':embedded,'TRIAL':(root/'r3/trial.js').read_text()}
for k,v in sub.items():template=template.replace('%%'+k+'%%',v)
p=out/'household_receipt_real_ocr_trial_r1.html';p.write_text(template);print('TRIAL '+json.dumps({'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}),flush=True)
