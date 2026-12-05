/* Isolated reference-only model. No writes to the formal household DB. */
(function(g){'use strict';
 const clone=x=>JSON.parse(JSON.stringify(x));
 const cats=['食費','日用品','衣料費','交通費','医療','教育費','サブスク','交際費','通信・光熱費','家電','美容費','娯楽費','趣味費','漫画・本','リフレッシュ費','仕送り','洗濯','貸本','家賃','その他','未分類'];
 const validDate=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&!isNaN(Date.parse(d+'T00:00:00Z'))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d;
 const amount=v=>Number.isSafeInteger(v)&&v>0&&v<=99999999;
 function add(rows,raw,today,categoryFn){
  if(!amount(raw.amount))return {ok:false,reason:'金額を読み取れませんでした。スキップするか、金額だけ入力できます。',rows};
  const date=validDate(raw.date)&&raw.date<=today?raw.date:today;
  const merchant=typeof raw.merchant==='string'?raw.merchant.slice(0,100).trim():'';
  if(raw.captureId&&rows.some(x=>x.captureId===raw.captureId))return {ok:false,reason:'同じ撮影の再保存を防ぎました。',rows};
  const category=raw.category||categoryFn(merchant);
  const id=raw.id;if(typeof id!=='string'||!id||rows.some(x=>x.id===id))return {ok:false,reason:'既に登録済みです。',rows};
  const row={id,date,merchant,amount:raw.amount,category:cats.includes(category)?category:'未分類',captureId:raw.captureId||null,dateEstimated:date!==raw.date};
  return {ok:true,row,rows:[...rows,row]};
 }
 function aggregate({month,today,rows,formal,complete,effExpense}){
  const covered=month<today.slice(0,7)&&complete===true;
  const until=month===today.slice(0,7)?today:month+'-31';
  const sample=rows.filter(x=>x.date.slice(0,7)===month&&x.date<=until);
  const official=formal.filter(x=>x.sourceType==='dcard_csv'&&['expense','refund'].includes(x.kind)&&x.date?.slice(0,7)===month&&x.date<=until);
  const officialAmount=x=>x.kind==='refund'?-Number(x.amount||0):effExpense(x);
  // Recorded cash personal expense, including own share of a partial advance. Never copy to provisional storage.
  const cash=formal.filter(x=>x.sourceType==='manual'&&x.paymentMethod==='cash'&&x.kind==='expense'&&x.date?.slice(0,7)===month&&x.date<=until&&!x.isTemporaryExpense&&!x.isOtherPersonExpense&&!x.advanceRecordId&&!x.linkedCsvTransactionId&&effExpense(x)>0);
  const chosen=[...(covered?official:sample).map(x=>({date:x.date,category:x.category,value:covered?officialAmount(x):x.amount})),...cash.map(x=>({date:x.date,category:x.category,value:effExpense(x)}))];
  const value=x=>x.value;
  const tally=xs=>xs.reduce((s,x)=>s+value(x),0);
  const categories={};for(const x of chosen){const c=x.category||'未分類';categories[c]=(categories[c]||0)+value(x);}
  const start=new Date(today+'T00:00:00Z');start.setUTCDate(start.getUTCDate()-6);const weekStart=start.toISOString().slice(0,10);
  const current=month===today.slice(0,7);
  return {covered,current,count:chosen.length,total:chosen.length||covered?tally(chosen):null,today:current?tally(chosen.filter(x=>x.date===today)):null,todayCount:current?chosen.filter(x=>x.date===today).length:0,week:current?tally(chosen.filter(x=>x.date>=weekStart)):null,weekCount:current?chosen.filter(x=>x.date>=weekStart).length:0,categories,officialTotal:official.reduce((s,x)=>s+officialAmount(x),0),officialCount:official.length,sampleCount:sample.length,sampleTotal:sample.reduce((s,x)=>s+x.amount,0),cashCount:cash.length,cashTotal:cash.reduce((s,x)=>s+effExpense(x),0),source:covered?'csv':'receipt'};
 }
 // Presentation-only grouping. No reclassification of formal or provisional records.
 const focusGroups=[{label:'食費',categories:['食費']},{label:'漫画・本',categories:['漫画・本']},{label:'その他の趣味・娯楽・交際',categories:['趣味費','娯楽費','リフレッシュ費','貸本','交際費']}];
 // Apply the new fallback to old unselected locks without rewriting saved settings.
 // Confirmed ranked slots remain selected; the manga/book category is never bundled.
 function displayFocusGroups(choice){
  if(!choice?.selected)return clone(focusGroups);
  return choice.groups.map(g=>{
   if(!['趣味・娯楽・交際','その他の趣味・娯楽・交際'].includes(g.label))return clone(g);
   // Legacy selected fallback bundled books. Use its slot for books instead;
   // no saved lock migration, and the other ranked slot remains intact.
   if(g.categories.includes('漫画・本'))return {label:'漫画・本',categories:['漫画・本']};
   return clone(g);
  });
 }
 function focus(categories,groups=focusGroups){return groups.map(({label,categories:keys})=>{const present=keys.filter(k=>Object.prototype.hasOwnProperty.call(categories,k));return {label,amount:present.length?present.reduce((a,k)=>a+categories[k],0):null};});}
 // Previous confirmed month, regular personal expenses only. No ranking of necessities.
 const focusCandidates=['日用品','趣味費','娯楽費','漫画・本','リフレッシュ費','貸本','交際費','衣料費','美容費'];
 function chooseFocus({firstMonth=false,confirmed=false,transactions=[],effExpense=x=>x.ownShare??x.amount,previous=null}={}){
  const defaults=()=>({selected:false,groups:clone(focusGroups)});
  if(firstMonth)return defaults();
  if(previous?.selected)return clone(previous);
  if(!confirmed)return defaults();
  const sums=Object.fromEntries(focusCandidates.map(k=>[k,0]));
  for(const t of transactions){if(!Object.hasOwn(sums,t.category)||t.isTemporaryExpense||t.isOtherPersonExpense||Number(t.advanceShare)>0)continue;
   if(t.kind==='expense'){const v=Number(effExpense(t));if(Number.isFinite(v)&&v>0)sums[t.category]+=v;}
   else if(t.kind==='refund'){const v=Number(t.amount);if(Number.isFinite(v)&&v>0)sums[t.category]-=v;}
  }
  const ranked=focusCandidates.filter(k=>sums[k]>0).sort((a,b)=>sums[b]-sums[a]||focusCandidates.indexOf(a)-focusCandidates.indexOf(b));
  if(!ranked.length)return defaults();
  const groups=[clone(focusGroups[0]),...ranked.slice(0,2).map(k=>({label:k,categories:[k]}))];
  // Fill unused slots with non-overlapping default groups. No double display of one expense.
  for(const def of focusGroups.slice(1)){if(groups.length>=3)break;const keys=def.categories.filter(k=>!groups.some(g=>g.categories.includes(k)));if(keys.length)groups.push({label:keys.length===def.categories.length?def.label:'その他の趣味・娯楽・交際',categories:keys});}
  return {selected:true,groups};
 }
 const api={add,aggregate,focus,chooseFocus,displayFocusGroups,remove:(rows,id)=>rows.filter(x=>x.id!==id),cats,clone};if(typeof module!=='undefined')module.exports=api;else g.YariModel=api;
})(typeof window==='undefined'?globalThis:window);
