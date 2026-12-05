import pathlib,hashlib,json,tarfile,shutil,sys
root=pathlib.Path(__file__).resolve().parent
dist='--dist' in sys.argv
base=root/('dist' if dist else 'public')
out=root/'results';out.mkdir(exist_ok=True)
if not dist:
 for pkg,short in [('@paddleocr/paddleocr-js','paddleocr-js'),('onnxruntime-web','onnxruntime-web'),('@techstark/opencv-js','opencv-js'),('clipper-lib','clipper-lib'),('js-yaml','js-yaml')]:
  src=root.parent/'node_modules'/pkg
  for p in src.iterdir():
   if p.name.upper().startswith(('LICENSE','NOTICE','COPYING','COPYRIGHT')):
    shutil.copyfile(p,base/'licenses'/(short+'-'+p.name))
 for p in (base/'models').glob('*.tar'):
  with tarfile.open(p,'r:') as t:
   names=t.getnames()
   assert any(n.endswith('inference.onnx') for n in names) and any(n.endswith('inference.yml') for n in names),names
   print('MODEL_TAR',p.name,names,flush=True)
files=[{'file':str(p.relative_to(base)),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(base.rglob('*')) if p.is_file()]
(out/('dist_inventory.json' if dist else 'asset_inventory.json')).write_text(json.dumps(files,indent=2))
print('INVENTORY '+json.dumps(files),flush=True)
