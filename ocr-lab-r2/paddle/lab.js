import {PaddleOCR} from '@paddleocr/paddleocr-js';
let ocr=null;
function rowText(items){
 const a=items.filter(x=>typeof x.text==='string'&&x.text.trim()).map(x=>{const p=x.poly;const xs=p.map(y=>y[0]),ys=p.map(y=>y[1]);return {text:x.text,x:Math.min(...xs),y:(Math.min(...ys)+Math.max(...ys))/2,h:Math.max(...ys)-Math.min(...ys)};}).sort((a,b)=>a.y-b.y);
 const rows=[];
 for(const item of a){const last=rows.at(-1);if(last&&Math.abs(last.y-item.y)<Math.max(3,Math.min(last.h,item.h)*0.45)){last.items.push(item);}else rows.push({y:item.y,h:item.h,items:[item]});}
 return rows.map(r=>r.items.sort((a,b)=>a.x-b.x).map(i=>i.text).join(' ')).join('\n');
}
window.paddleLab={async init(){const t=performance.now();ocr=await PaddleOCR.create({textDetectionModelName:'PP-OCRv6_small_det',textRecognitionModelName:'PP-OCRv6_small_rec',textDetectionModelAsset:{url:new URL('models/det.tar',location.href).href},textRecognitionModelAsset:{url:new URL('models/rec.tar',location.href).href},worker:false,ortOptions:{backend:'wasm',numThreads:1,wasmPaths:new URL('ort/',location.href).href}});return {ms:performance.now()-t};},async recognize(file){const t=performance.now();const [r]=await ocr.predict(file,{textDetLimitSideLen:1600,textDetLimitType:'max',textRecScoreThresh:0.0});const text=rowText(r.items);return {ms:performance.now()-t,text,items:r.items,parsed:window.ReceiptOCRLab2.parse(text),metrics:r.metrics};},async read(path){return this.recognize(await (await fetch(path)).blob());},async close(){await ocr?.dispose();ocr=null;},rowText};