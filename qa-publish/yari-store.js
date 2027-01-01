/* Reference-only records in an independent settings row; no formal transaction writes. */
(function(g){'use strict';
 const M=typeof module!=='undefined'?require('./yari-model.js'):g.YariModel;
 const key='yarikuriV1',monthValid=m=>typeof m==='string'&&/^\d{4}-(0[1-9]|1[0-2])$/.test(m);
 const dateValid=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&!isNaN(Date.parse(d+'T00:00:00Z'))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d;
 const text=(x,max)=>typeof x==='string'&&x.length<=max;
 const fail=()=>{throw Error('仮やりくりの保存データが不正です。上書きせず保持します。');};
 const candidates=['日用品','趣味費','娯楽費','漫画・本','リフレッシュ費','貸本','交際費','衣料費','美容費'];
 const hobby=['趣味費','娯楽費','漫画・本','リフレッシュ費','貸本','交際費'];
 function validate(s){
  if(!s||s.version!==1||!monthValid(s.firstMonth)||!Array.isArray(s.rows)||!s.focusLocks||typeof s.focusLocks!=='object'||Array.isArray(s.focusLocks))fail();
  const ids=new Set(),captures=new Set();
  for(const x of s.rows){if(!x||!text(x.id,128)||!x.id||ids.has(x.id)||!dateValid(x.date)||x.date.slice(0,7)<s.firstMonth||!text(x.merchant,100)||!Number.isSafeInteger(x.amount)||x.amount<=0||x.amount>99999999||!M.cats.includes(x.category)||typeof x.dateEstimated!=='boolean'||!(x.captureId===null||(text(x.captureId,128)&&x.captureId&&!captures.has(x.captureId))))fail();ids.add(x.id);if(x.captureId)captures.add(x.captureId);}
  for(const [month,c] of Object.entries(s.focusLocks)){
   if(!monthValid(month)||month<=s.firstMonth||!c||typeof c.selected!=='boolean'||!Array.isArray(c.groups)||c.groups.length!==3)fail();
   const keys=new Set();for(const [i,group] of c.groups.entries()){
    if(!group||!Array.isArray(group.categories)||!group.categories.length)fail();const a=group.categories;
    if(i===0){if(group.label!=='食費'||a.length!==1||a[0]!=='食費')fail();}
    else if(!((a.length===1&&group.label===a[0]&&candidates.includes(a[0]))||(group.label==='趣味・娯楽・交際'&&a.join('|')===hobby.join('|'))||(group.label==='その他の趣味・娯楽・交際'&&a.every(k=>hobby.includes(k))&&a.length<hobby.length)))fail();
    for(const k of a){if(keys.has(k))fail();keys.add(k);}
   }
  }
  return s;
 }
 const initial=month=>validate({version:1,firstMonth:month,rows:[],focusLocks:{}});
 function read(raw){return raw===undefined?null:validate(raw);}
 function start(raw,month){return raw===undefined?initial(month):undefined;}
 function add(raw,record,today,classify){const s=read(raw)||initial(today.slice(0,7));if(s.firstMonth>today.slice(0,7))throw Error('端末の日付を確認してください。');const r=M.add(s.rows,record,today,classify);if(!r.ok)throw Error(r.reason);if(r.row.date.slice(0,7)<s.firstMonth)throw Error('利用開始月より前の日付は保存できません。');return validate({...s,rows:r.rows});}
 function remove(raw,id){const s=read(raw);if(!s||!s.rows.some(x=>x.id===id))return undefined;return validate({...s,rows:M.remove(s.rows,id)});}
 function lock(raw,month,choice){const s=read(raw);if(!s||month<=s.firstMonth||s.focusLocks[month])return undefined;return validate({...s,focusLocks:{...s.focusLocks,[month]:choice}});}
 const api={key,validate,initial,read,start,add,remove,lock};if(typeof module!=='undefined')module.exports=api;else g.YariStore=api;
})(typeof window==='undefined'?globalThis:window);
