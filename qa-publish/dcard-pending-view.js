/* Reference view only: never treats a pending statement as a complete calendar month. */
(function(g){'use strict';
 const signed=r=>(r.kind==='refund'?-1:1)*r.amount;
 function view(S,raw,imports,formal,m,today,effExpense){
  const p=S.monthView(raw,imports,formal,m,today);if(!p.activeMonths.length&&!p.archivedMonths.length)return null;
  const until=m===today.slice(0,7)?today:m+'-31',inMonth=x=>x.date?.slice(0,7)===m&&x.date<=until;
  const confirmed=formal.filter(x=>x.sourceType==='dcard_csv'&&['expense','refund'].includes(x.kind)&&inMonth(x));
  // A match across different billing periods is not proof of identity. Do not deduplicate by guess.
  const key=x=>JSON.stringify([x.date,x.merchantNormalized||x.merchantRaw||'',x.kind,Number(x.amount)]);
  const confirmedKeys=new Set(confirmed.map(key)),periods=new Map();let overlap=false;
  for(const row of p.rows){const k=key(row),prev=periods.get(k);if(confirmedKeys.has(k)||(prev&&prev!==row.paymentMonth))overlap=true;periods.set(k,row.paymentMonth);}
  const blocked=p.unresolved||overlap;
  const pending=blocked?[]:p.rows;
  const cash=formal.filter(x=>x.sourceType==='manual'&&x.paymentMethod==='cash'&&x.kind==='expense'&&inMonth(x)&&!x.isTemporaryExpense&&!x.isOtherPersonExpense&&!x.advanceRecordId&&!x.linkedCsvTransactionId&&effExpense(x)>0);
  // Keep the reference amount separate from formal spending. Pending includes unsettled advances etc.
  const rows=[...confirmed.map(x=>({date:x.date,category:x.category,value:x.kind==='refund'?-Number(x.amount):effExpense(x)})),...cash.map(x=>({date:x.date,category:x.category,value:effExpense(x)})),...pending.map(x=>({date:x.date,category:x.category,value:signed(x)}))];
  const sum=xs=>xs.reduce((a,x)=>a+x.value,0),cats={};for(const x of rows)cats[x.category||'未分類']=(cats[x.category||'未分類']||0)+x.value;
  const start=new Date(today+'T00:00:00Z');start.setUTCDate(start.getUTCDate()-6);const week=start.toISOString().slice(0,10);const dayRows=rows.filter(x=>x.date===today),weekRows=rows.filter(x=>x.date>=week);
  return {...p,blocked,overlap,pendingTotal:blocked?null:p.total,categories:cats,total:blocked?null:rows.length?sum(rows):null,count:rows.length,today:blocked?null:dayRows.length?sum(dayRows):null,todayCount:dayRows.length,week:blocked?null:weekRows.length?sum(weekRows):null,weekCount:weekRows.length,cashTotal:cash.reduce((a,x)=>a+effExpense(x),0),cashCount:cash.length,confirmedTotal:confirmed.reduce((a,x)=>a+(x.kind==='refund'?-Number(x.amount):effExpense(x)),0),confirmedCount:confirmed.length,latestSavedAt:Object.values(S.read(raw).statements).filter(x=>[...p.activeMonths,...p.archivedMonths].includes(x.snapshot.paymentMonth)).map(x=>x.savedAt).sort().at(-1)};
 }
 // The broader monthly reference uses ALL registered expenses, not the narrower yarikuri cash/card subset.
 function monthlyReference(S,raw,imports,formal,m,today,effExpense){
  const v=view(S,raw,imports,formal,m,today,effExpense);if(!v?.activeMonths.length)return null;
  const tx=formal.filter(x=>x.month===m||(!x.month&&x.date?.slice(0,7)===m));
  const registered=tx.reduce((a,x)=>a+(x.kind==='refund'?-Number(x.amount||0):effExpense(x)),0);
  // A manual credit/e-money/QR expense may be included in the unconfirmed card statement.
  // Without verified funding information we cannot safely add those amounts again.
  const ambiguous=tx.some(x=>x.sourceType!=='dcard_csv'&&['expense','refund'].includes(x.kind)&&['credit_card','electronic_money','qr','dcard','dbarai','id'].includes(x.paymentMethod)&&!x.linkedCsvTransactionId&&!x.advanceRecordId&&(x.kind==='refund'||effExpense(x)>0));
  const blocked=v.blocked||ambiguous;
  return {registered,blocked,ambiguous,pending:blocked?null:v.pendingTotal,total:blocked||v.pendingTotal==null?null:registered+v.pendingTotal,latestSavedAt:v.latestSavedAt,activeMonths:v.activeMonths};
 }
 const api={view,monthlyReference};if(typeof module!=='undefined')module.exports=api;else g.DCardPendingView=api;
})(typeof window==='undefined'?globalThis:window);
