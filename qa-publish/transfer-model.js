(function(){const module={exports:{}};
'use strict';
// Pure, read-only independent model. No storage or UI writes.
const assert=(b,msg)=>{if(!b)throw Error(msg)};
const day=s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s+'T00:00:00Z'))&&new Date(s+'T00:00:00Z').toISOString().slice(0,10)===s;
const amount=n=>Number.isSafeInteger(n)&&n>0;
const nonnegative=n=>Number.isSafeInteger(n)&&n>=0;
const text=s=>typeof s==='string'&&s.length>0;
const sum=ns=>{let n=0;for(const v of ns){n+=v;assert(Number.isSafeInteger(n),'overflow')}return n};
function validate(row){assert(row&&text(row.id)&&text(row.from)&&text(row.to)&&row.from!==row.to&&amount(row.amount)&&day(row.sent)&&Array.isArray(row.events),'invalid transfer');const ids=new Set();for(const e of row.events){assert(e&&text(e.id)&&!ids.has(e.id)&&['receipt','return'].includes(e.type)&&amount(e.amount)&&day(e.date)&&e.date>=row.sent,'invalid event');ids.add(e.id)}assert(sum(row.events.map(e=>e.amount))<=row.amount,'over settlement');return row}
function fromR1(row){assert(row.received===null||day(row.received),'invalid r1 receipt');const {received,...base}=row;return validate({...base,events:received===null?[]:[{id:'legacy-receipt',type:'receipt',date:received,amount:row.amount}]})}
function stateAt(row,date){validate(row);assert(day(date),'invalid as-of');if(date<row.sent)return {status:'outside',sent:0,received:0,returned:0,pending:0,completedOn:null};const events=row.events.filter(e=>e.date<=date);const received=sum(events.filter(e=>e.type==='receipt').map(e=>e.amount)),returned=sum(events.filter(e=>e.type==='return').map(e=>e.amount));const pending=row.amount-received-returned;return {status:pending?(received||returned?'partial':'pending'):returned===row.amount?'returned':returned?'mixed':'completed',sent:row.amount,received,returned,pending,completedOn:pending?null:events.map(e=>e.date).sort().at(-1)}}
function addEvent(row,event,today){validate(row);assert(day(today)&&day(event?.date)&&event.date<=today,'future/invalid event');return validate({...row,events:[...row.events,{...event}]})}
function monthView(rows,month,today){assert(/^\d{4}-(0[1-9]|1[0-2])$/.test(month)&&day(today),'invalid month');const [y,m]=month.split('-').map(Number);const end=new Date(Date.UTC(y,m,0)).toISOString().slice(0,10);const cutoff=end<today?end:today;assert(month<=today.slice(0,7),'future month');return rows.map(r=>({id:r.id,...stateAt(r,cutoff)})).filter(r=>r.status!=='outside').map(r=>({...r,completedThisMonth:r.completedOn?.startsWith(month)||false}));}
// balances = complete caller-declared asset scope with real, same-date snapshots only.
// proof is transient and explicitly bound to the actual balances and transfer state.
function reference(rows,scope,balances,date,proof=null){assert(day(date)&&Array.isArray(scope)&&scope.length&&scope.every(text)&&new Set(scope).size===scope.length,'invalid scope');assert(new Set(rows.map(r=>r.id)).size===rows.length,'duplicate transfer');const pending=rows.map(r=>({row:r,state:stateAt(r,date)})).filter(x=>x.state.pending>0);const complete=scope.every(id=>{const b=balances[id];return b&&b.date===date&&b.kind==='actual'&&nonnegative(b.value)&&text(b.snapshotId)});const base=complete?sum(scope.map(id=>balances[id].value)):null;const fingerprint=JSON.stringify([date,[...scope].sort().map(id=>[id,balances[id]?.value,balances[id]?.date,balances[id]?.kind,balances[id]?.snapshotId]),pending.map(({row,state})=>[row.id,row.from,row.to,row.amount,row.sent,row.events,state.pending]).sort((a,b)=>a[0].localeCompare(b[0]))]);const proved=pending.filter(({row,state})=>base!==null&&scope.includes(row.from)&&scope.includes(row.to)&&proof?.fingerprint===fingerprint&&Array.isArray(proof.items)&&proof.items.filter(x=>x.id===row.id).length===1&&proof.items.some(x=>x.id===row.id&&x.amount===state.pending&&x.excludedFromBoth===true));const pendingTotal=sum(pending.map(x=>x.state.pending)),verified=sum(proved.map(x=>x.state.pending));return {base,pendingTotal,verified,unverified:pendingTotal-verified,reference:base!==null&&verified===pendingTotal?sum([base,verified]):null,fingerprint};}
// Never alter existing wallet estimate. A relevant movement on/after last actual date needs review.
function walletReview(rows,snapshot,asOf,wallet='cash-wallet'){assert(day(asOf),'invalid as-of');const events=[];for(const r of rows){validate(r);if(r.sent>asOf)continue;if(r.from===wallet)events.push({id:r.id,type:'sent',date:r.sent,amount:-r.amount});for(const e of r.events){if(e.date>asOf)continue;if((e.type==='receipt'&&r.to===wallet)||(e.type==='return'&&r.from===wallet))events.push({id:r.id,type:e.type,date:e.date,amount:e.amount})}}const date=snapshot?.date;const actual=day(date)&&date<=asOf&&snapshot.kind==='actual'&&nonnegative(snapshot.value);const review=events.filter(e=>!actual||e.date>=date);return {needsReview:review.length>0,events:review,automaticAdjustment:0};}
function walletReceipts(rows,accounts,asOf,wallet='cash-wallet'){
  const banks=new Set(accounts.filter(a=>a.category==='bank').map(a=>a.id));
  return rows.filter(r=>r.to===wallet&&banks.has(r.from)).flatMap(r=>r.events
    .filter(e=>e.type==='receipt'&&e.date<=asOf)
    .map(e=>({
      key:JSON.stringify([r.id,r.from,r.to,r.sent,e.id,e.date,e.amount]),
      from:r.from, label:r.fromLabel, to:r.to, sent:r.sent, date:e.date, amount:e.amount
    })));
}

// Same-day timestamps of data entry alone cannot prove when the cash moved.
function balanceRelation(snapshot,receipt,date,localDay,monthEnd){
  if(!snapshot?.confirmed||!nonnegative(snapshot.value))return 'unknown';
  const check=snapshot.transferBalanceCheckV1;
  const savedAt=snapshot.confirmedAt||snapshot.updatedAt;
  const savedDay=savedAt&&Number.isFinite(Date.parse(savedAt))?localDay(new Date(savedAt)):null;
  const exact=check?.date===savedDay&&day(savedDay)&&savedDay.startsWith(snapshot.month+'-');
  const legacyDay=savedDay?.startsWith(snapshot.month+'-')?savedDay:null;
  const start=(exact?savedDay:legacyDay)||snapshot.month+'-01';
  const end=(exact?savedDay:legacyDay)||monthEnd(snapshot.month);
  if(date<start)return 'included';
  if(date>end)return 'after';
  if(exact&&date===savedDay&&Array.isArray(check.receipts)&&check.receipts.includes(receipt.key))return 'included';
  return 'unknown';
}

module.exports={fromR1,validate,stateAt,addEvent,monthView,reference,walletReview,walletReceipts,balanceRelation};

globalThis.TransferReconcile=module.exports;})();
