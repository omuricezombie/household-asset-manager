/* Reference-only pending statement store. No mutation of formal records or coverage. */
(function(g){'use strict';
 const KEY='dcardPendingV1',fmt='dcard-pending-v1';
 const clone=x=>JSON.parse(JSON.stringify(x));
 const month=x=>typeof x==='string'&&/^20\d{2}-(0[1-9]|1[0-2])$/.test(x);
 const date=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&!isNaN(Date.parse(x+'T00:00:00Z'))&&new Date(x+'T00:00:00Z').toISOString().slice(0,10)===x;
 const fail=s=>{throw Error(s)};
 const empty=()=>({version:1,revision:0,statements:{}});
 function validateSnapshot(s){
  if(!s||s.format!==fmt||s.status!=='provisional'||s.coverageComplete!==false||!month(s.paymentMonth)||!Array.isArray(s.rows)||!s.rows.length||s.rows.length>20000)fail('未確定明細の形式が不正です。');
  const counts=new Map(),sums={};
  for(const r of s.rows){
   if(!r||!date(r.date)||r.paymentMonth!==s.paymentMonth||typeof r.merchantRaw!=='string'||!r.merchantRaw||r.merchantRaw.length>1000||typeof r.merchantNormalized!=='string'||typeof r.cardUser!=='string'||!r.cardUser||!['expense','refund'].includes(r.kind)||!Number.isSafeInteger(r.amount)||r.amount<=0||r.amount>99999999||typeof r.signature!=='string'||r.signature.length>4096||!['dcard','id','dbarai'].includes(r.paymentMethod)||typeof r.category!=='string'||!r.category||r.category.length>100)fail('未確定明細の内容が不正です。');
   let sig;try{sig=JSON.parse(r.signature)}catch{fail('明細識別情報が不正です。')}
   if(!Array.isArray(sig)||sig.length!==8||sig[0]!==r.date||sig[1]!==r.merchantRaw||sig[2]!==r.cardUser||!['1回払','1回払い'].includes(sig[3])||sig[4]!==r.amount*(r.kind==='refund'?-1:1)||sig[5]!==r.paymentMonth||sig[6]!==r.paymentMonth||typeof sig[7]!=='string')fail('明細識別情報が一致しません。');
   const n=(counts.get(r.signature)||0)+1;counts.set(r.signature,n);if(r.ordinal!==n)fail('同一明細の出現順が不正です。');
   const m=r.date.slice(0,7),v=sums[m]??={count:0,amount:0};v.count++;v.amount+=sig[4];
  }
  if(!s.byMonth||Object.keys(s.byMonth).length!==Object.keys(sums).length||Object.entries(sums).some(([m,v])=>s.byMonth[m]?.count!==v.count||s.byMonth[m]?.amount!==v.amount))fail('利用月別の集計が一致しません。');
  return true;
 }
 function validate(s){if(!s||s.version!==1||!Number.isSafeInteger(s.revision)||s.revision<0||!s.statements||typeof s.statements!=='object'||Array.isArray(s.statements)||Object.keys(s.statements).length>240)fail('未確定CSV保存形式が不正です。');for(const [m,x] of Object.entries(s.statements)){if(!month(m)||x.snapshot?.paymentMonth!==m||!Number.isSafeInteger(x.revision)||x.revision<1||x.revision>s.revision||typeof x.savedAt!=='string'||!Number.isFinite(Date.parse(x.savedAt)))fail('未確定CSVの保存情報が不正です。');validateSnapshot(x.snapshot)}return true;}
 function read(s){if(s==null)return empty();validate(s);return clone(s)}
 const confirmed=(imports,m)=>imports.some(i=>typeof i.paymentDate==='string'&&i.paymentDate.slice(0,7)===m);
 function prepare(raw,snapshot,imports,M){const s=read(raw);validateSnapshot(snapshot);const m=snapshot.paymentMonth;if(confirmed(imports,m))fail('この請求月は確定CSV取込済みです。');const prior=s.statements[m];const d=M.compare(prior?.snapshot,snapshot);return {paymentMonth:m,expectedRevision:s.revision,expectedStatementRevision:prior?.revision??0,expectedStatement:JSON.stringify(prior??null),added:d.added,removed:d.removed,unchanged:d.unchanged,requiresConfirmation:d.requiresConfirmation,noChange:d.added===0&&d.removed===0,snapshot:clone(snapshot)};}
 function commit(raw,preview,imports,M,{allowRemoval=false,savedAt}={}){const s=read(raw);if(!preview||preview.expectedRevision!==s.revision)fail('明細が更新されています。再読込してください。');const next=prepare(s,preview.snapshot,imports,M);if(next.expectedStatementRevision!==preview.expectedStatementRevision||next.expectedStatement!==preview.expectedStatement||next.paymentMonth!==preview.paymentMonth)fail('明細が更新されています。再読込してください。');if(next.noChange)return s;if(next.requiresConfirmation&&!allowRemoval)fail('減少または変更された明細を確認してください。');if(typeof savedAt!=='string'||!Number.isFinite(Date.parse(savedAt)))fail('保存日時が不正です。');const revision=s.revision+1;if(!Number.isSafeInteger(revision))fail('保存上限です。');s.revision=revision;s.statements[next.paymentMonth]={revision,savedAt,snapshot:next.snapshot};validate(s);return s;}
 // Confirmed import is authoritative for its billing period. Retain pending data for recovery but do not count it.
 // If existing formal card records cannot be attributed to a known billing period, suppress pending addition for that calendar month.
 function monthView(raw,imports,formal,m,today){const s=read(raw);if(!month(m)||!date(today))fail('対象日が不正です。');const upto=m>=today.slice(0,7)?today:m+'-31';const active=[],archived=[];const relevant=formal.filter(t=>t.sourceType==='dcard_csv'&&t.date?.slice(0,7)===m&&t.date<=upto);const ids=new Map(imports.map(i=>[i.id,i]));const unresolved=relevant.some(t=>!t.sourceImportId||!ids.get(t.sourceImportId)?.paymentDate||!month(ids.get(t.sourceImportId).paymentDate.slice(0,7)));
  for(const [pay,x] of Object.entries(s.statements)){const rows=x.snapshot.rows.filter(r=>r.date.slice(0,7)===m&&r.date<=upto);if(!rows.length)continue;const entry={paymentMonth:pay,savedAt:x.savedAt,rows};(confirmed(imports,pay)?archived:active).push(entry);}
  const rows=unresolved?[]:active.flatMap(x=>x.rows.map(clone));const total=rows.reduce((a,r)=>a+(r.kind==='refund'?-r.amount:r.amount),0);return {rows,count:rows.length,total:rows.length?total:null,activeMonths:active.map(x=>x.paymentMonth),archivedMonths:archived.map(x=>x.paymentMonth),unresolved,coverageComplete:false,formalWrites:0,provisional:true};
 }
 const api={KEY,empty,read,validate,validateSnapshot,prepare,commit,monthView};if(typeof module!=='undefined')module.exports=api;else g.DCardPendingStore=api;
})(typeof window==='undefined'?globalThis:window);
