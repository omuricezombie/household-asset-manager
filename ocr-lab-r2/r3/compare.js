'use strict';
window.compareLab={worker:null};
compareLab.create=async function(model){if(!['fast','best_int'].includes(model))throw Error('model');const base=new URL('assets/',location.href).href,t=performance.now();const w=await Tesseract.createWorker('jpn',1,{workerPath:base+'worker.min.js',corePath:base,langPath:base+model,workerBlobURL:false,cacheMethod:'none',errorHandler:e=>console.error(String(e))});this.worker=w;await w.setParameters({tessedit_pageseg_mode:'6'});return performance.now()-t;};
compareLab.read=async function(file){const blob=await (await fetch(file)).blob(),t=performance.now(),r=await this.worker.recognize(blob);return {ms:performance.now()-t,confidence:r.data.confidence,text:r.data.text,parsed:ReceiptOCRLab2.parse(r.data.text)};};
compareLab.close=async function(){if(this.worker){await this.worker.terminate();this.worker=null;}};
