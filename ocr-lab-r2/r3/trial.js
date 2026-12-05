'use strict';
(()=>{
const $=id=>document.getElementById(id),nativeWorker=window.Worker;
let chosen=null,previewURL=null,active=null,sequence=0;
const status=(message)=>{$('status').textContent=message;};
const busy=(v)=>{$('read').disabled=v||!chosen;$('cancel').disabled=!v;$('progress').hidden=!v;};
function clearFields(){for(const id of ['amount','date','merchant','payment','raw'])$(id).value='';$('warnings').textContent='';$('timing').textContent='';}
const decode=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
function getAssets(){return JSON.parse($('embedded').textContent);}
function urlFor(job,data,type){const u=URL.createObjectURL(new Blob([data],{type}));job.urls.push(u);return u;}
function dispose(job,hard=true){if(job.disposed)return;job.disposed=true;clearTimeout(job.timer);if(hard&&job.raw){job.raw.onmessage=null;job.raw.onerror=null;job.raw.terminate();}for(const u of job.urls)URL.revokeObjectURL(u);job.urls.length=0;job.raw=null;}
function cancel(message='読み取りを取り消しました。'){const job=active;if(!job)return;active=null;sequence++;job.reject(new Error('cancelled'));dispose(job);busy(false);status(message);}
function alive(job){return active===job&&!job.disposed&&job.seq===sequence;}
function check(job){if(!alive(job))throw Error('cancelled');}
function choose(file){cancel();clearFields();if(previewURL)URL.revokeObjectURL(previewURL);previewURL=null;$('preview').hidden=true;$('preview').removeAttribute('src');chosen=null;
 if(!file){busy(false);status('画像を選択してください。');return false;}
 if(!file.type.startsWith('image/')||file.size>12*1024*1024){busy(false);status('12MB以内の画像ファイルを選択してください。');return false;}
 chosen=file;previewURL=URL.createObjectURL(file);$('preview').src=previewURL;$('preview').hidden=false;busy(false);status('画像を選択しました。読み取るを押してください。');return true;
}
async function prepareImage(file,job){const bmp=await createImageBitmap(file,{imageOrientation:'from-image'});try{check(job);const w=bmp.width,h=bmp.height;const scale=Math.min(1,2400/Math.max(w,h),Math.sqrt(3e6/(w*h)));if(scale>=1)return file;const c=document.createElement('canvas');c.width=Math.max(1,Math.round(w*scale));c.height=Math.max(1,Math.round(h*scale));c.getContext('2d').drawImage(bmp,0,0,c.width,c.height);const blob=await new Promise((resolve,reject)=>c.toBlob(b=>b?resolve(b):reject(Error('画像変換失敗')),'image/png'));check(job);return blob;}finally{bmp.close();}}
async function create(job){const assets=getAssets();const modelTarget='https://receipt-assets.invalid/jpn.traineddata.gz';
 // Single self-contained worker: core runs before vendor worker, model response supplied from embedded bytes.
 // This avoids importScripts/fetch of separate blob URLs under file:// opaque origin.
 const prefix=`const originalFetch=self.fetch.bind(self);self.fetch=(input,init)=>{const u=typeof input==='string'?input:input.url||String(input);if(u===${JSON.stringify(modelTarget)})return Promise.resolve(new Response(Uint8Array.from(atob(${JSON.stringify(assets.model)}),c=>c.charCodeAt(0)),{headers:{'Content-Type':'application/gzip'}}));if(u.startsWith('blob:')||u.startsWith('data:'))return originalFetch(input,init);throw Error('Blocked external OCR request');};\n`;
 const worker=urlFor(job,prefix+new TextDecoder().decode(decode(assets.core))+'\n;\n'+new TextDecoder().decode(decode(assets.worker)),'application/javascript');
 // Isolated demo only: capture the worker synchronously for abort during createWorker.
 // No vendor byte changes. This capture adapter must be re-evaluated before application integration.
 function CapturedWorker(...args){const raw=new nativeWorker(...args);job.raw=raw;return raw;}CapturedWorker.prototype=nativeWorker.prototype;
 let pending;window.Worker=CapturedWorker;try{pending=Tesseract.createWorker('jpn',1,{workerPath:worker,corePath:worker+'#.js',langPath:'https://receipt-assets.invalid',workerBlobURL:false,cacheMethod:'none',logger:m=>{if(!alive(job))return;$('progress').value=Number(m.progress)||0;status(m.status==='recognizing text'?'レシートを読み取り中…':'OCRを準備中…');},errorHandler:e=>{if(alive(job))job.reject(new Error(String(e)));}});}finally{window.Worker=nativeWorker;}
 if(!job.raw){pending.catch(()=>{});throw Error('OCRの起動制御に対応していない環境です。');}
 const api=await pending;check(job);await api.setParameters({tessedit_pageseg_mode:'6'});check(job);return api;
}
async function start(options={}){if(active||!chosen)return false;clearFields();const job={seq:++sequence,urls:[],raw:null,disposed:false,reject:null,timer:null};const stop=new Promise((_,reject)=>job.reject=reject);active=job;busy(true);$('progress').value=0;status('画像を準備中…');const t=performance.now();job.timer=setTimeout(()=>job.reject(new Error('読み取りがタイムアウトしました。もう一度お試しください。')),options.deadlineMs??45000);
 const task=(async()=>{const file=await prepareImage(chosen,job);check(job);if(options.failBeforeInit)throw Error('試験用初期化失敗');const api=await create(job);check(job);const init=performance.now()-t;const r=await api.recognize(file);check(job);const ms=performance.now()-t;await api.terminate();check(job);job.raw=null;return {r,init,ms};})();
 try{const {r,init,ms}=await Promise.race([task,stop]);if(!alive(job))return false;const p=ReceiptOCRLab2.parse(r.data.text);for(const id of ['amount','date','merchant','payment'])$(id).value=p[id]??'';$('raw').value=r.data.text;$('warnings').textContent=p.warnings.join('\n');$('timing').textContent=`準備 ${(init/1000).toFixed(2)}秒 / 全体 ${(ms/1000).toFixed(2)}秒`;status('読み取り完了。金額・日付・支払方法を確認してください。');return true;}
 catch(e){if(alive(job)){clearFields();status(e.message==='cancelled'?'取り消しました。':String(e.message||e));}return false;}
 finally{if(active===job){active=null;dispose(job);busy(false);}}
}
$('file').onchange=e=>{choose(e.target.files[0]);e.target.value='';};$('camera').onchange=e=>{choose(e.target.files[0]);e.target.value='';};$('read').onclick=()=>void start();$('cancel').onclick=()=>cancel();$('sample').onclick=()=>{const file=new File([decode(getAssets().sample)],'sample.png',{type:'image/png'});if(choose(file))void start();};
window.addEventListener('pagehide',()=>{cancel();if(previewURL)URL.revokeObjectURL(previewURL);});document.addEventListener('visibilitychange',()=>{if(document.hidden&&active)cancel('画面を離れたため読み取りを取り消しました。');});
$('preview').onerror=()=>{if(chosen){choose(null);status('画像を表示できません。別の画像を選択してください。');}};
// Standalone QA interface (no finance/data writes).
window.ReceiptTrial={start,cancel,choose,state:()=>({active:!!active,worker:!!active?.raw,chosen:!!chosen})};
})();
