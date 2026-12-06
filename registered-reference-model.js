// Read-only registered-data analysis. Reuse official cashflow/evidence, never promote a month to confirmed.
(function(global){'use strict';const A=global.HAM.Analysis;
const key=(y,m)=>String(y).padStart(4,'0')+'-'+String(m).padStart(2,'0');
const idx=m=>Number(m.slice(0,4))*12+Number(m.slice(5))-1;
const from=i=>key(Math.floor(i/12),i%12+1);
const validMonth=m=>typeof m==='string'&&/^\d{4}-(0[1-9]|1[0-2])$/.test(m)&&Number(m.slice(0,4))>=1;
const sum=(rows,k)=>rows.length?rows.reduce((n,r)=>n+r[k],0):null;
function registeredModel(through,current,trends,sums){
 if(!validMonth(through)||!validMonth(current)||Number(through.slice(0,4))<2)throw Error('対象月が正しくありません');
 const year=Number(through.slice(0,4)),priorYear=year-1,end=Number(through.slice(5));const stop=Math.min(idx(through),idx(current)-1);
 const tm=new Map(trends.map(r=>[r.month,r])),sm=new Map(sums.map(r=>[r.month,r]));
 const get=m=>m<current?tm.get(m):null;
 const usable=(r,k)=>!!r&&Number.isFinite(r[k])&&(k!=='saving'||(Number.isFinite(r.income)&&Number.isFinite(r.expense)));
 const pairRows=Array.from({length:end},(_,i)=>{let a=key(year,i+1),b=key(priorYear,i+1);return {month:i+1,now:get(a),prior:get(b),eligible:idx(a)<=stop,nowMonth:a,priorMonth:b};});
 const metrics=Object.fromEntries(['income','expense','saving'].map(k=>{const pairs=pairRows.filter(p=>p.eligible&&usable(p.now,k)&&usable(p.prior,k));const now=sum(pairs.map(p=>p.now),k),prior=sum(pairs.map(p=>p.prior),k);return [k,{months:pairs.map(p=>p.month),count:pairs.length,now,prior,delta:now===null?null:now-prior,unconfirmed:pairs.filter(p=>p.now.confirmed!==true||p.prior.confirmed!==true).length}]}));
 const expensePairs=pairRows.filter(p=>p.eligible&&usable(p.now,'expense')&&usable(p.prior,'expense'));
 let n=0,o=0;const progress=pairRows.map(p=>{if(!expensePairs.includes(p))return {month:p.month,included:false,now:null,prior:null,delta:null,monthDelta:null};n+=p.now.expense;o+=p.prior.expense;return {month:p.month,included:true,now:n,prior:o,delta:n-o,monthDelta:p.now.expense-p.prior.expense,normalDelta:usable(p.now,'normal')&&usable(p.prior,'normal')?p.now.normal-p.prior.normal:null,temporaryDelta:usable(p.now,'temporary')&&usable(p.prior,'temporary')?p.now.temporary-p.prior.temporary:null}});
 const rolling=[3,6,12].map(length=>{const window=Array.from({length},(_,i)=>stop-length+1+i).filter(i=>i>=12).map(from);const rows=window.map(get).filter(r=>usable(r,'expense')&&usable(r,'normal')&&usable(r,'temporary'));return {length,start:window[0]??null,end:window.at(-1)??null,count:rows.length,complete:rows.length===length,months:rows.map(r=>r.month),unconfirmed:rows.filter(r=>r.confirmed!==true).length,...Object.fromEntries(['expense','normal','temporary'].map(k=>[k,rows.length?sum(rows,k)/rows.length:null]))}});
 const comp={year,priorYear,throughMonth:through,pairs:pairRows.map(p=>({month:p.month,included:expensePairs.includes(p)})),months:metrics.expense.months,count:metrics.expense.count};
 const validCategory=s=>s&&Number.isFinite(s.expense)&&s.categories&&typeof s.categories==='object'&&!Array.isArray(s.categories)&&Object.values(s.categories).every(Number.isFinite)&&Math.abs(Object.values(s.categories).reduce((a,b)=>a+b,0)-s.expense)<1e-6;
 const range=A.categoryHistoryMonths(through,current);const hist={...range,months:range.months.map(month=>{const t=get(month),s=sm.get(month),observed=usable(t,'expense'),valid=observed&&validCategory(s)&&Math.abs(t.expense-s.expense)<1e-6;return {month,confirmed:t?.confirmed===true,observed,valid,categories:valid?s.categories:null}})};
 const category=A.categoryTrendFromSummaries(comp,{rolling},sums);const available=category.available&&[...new Set([...expensePairs.flatMap(p=>[p.nowMonth,p.priorMonth]),...rolling.flatMap(r=>r.months)])].every(m=>{const s=sm.get(m),t=get(m);return validCategory(s)&&t&&Math.abs(t.expense-s.expense)<1e-6});
 const names=[...new Set(hist.months.filter(r=>r.valid).flatMap(r=>Object.entries(r.categories).filter(([,v])=>v!==0).map(([k])=>k)))];
 if(available){for(const categoryName of names){if(!category.rows.some(r=>r.category===categoryName))category.rows.push({category:categoryName,prior:comp.count?0:null,now:comp.count?0:null,delta:comp.count?0:null,rolling:rolling.map(r=>({length:r.length,start:r.start,end:r.end,count:r.count,complete:r.complete,mean:r.count?0:null}))});}}
 const today=tm.get(current),currentPartial=through>=current&&today?{month:current,income:usable(today,'income')?today.income:null,expense:usable(today,'expense')?today.expense:null}:null;
 return {...comp,metrics,progress,top:progress.filter(r=>r.included&&r.monthDelta!==0).sort((a,b)=>Math.abs(b.monthDelta)-Math.abs(a.monthDelta)||a.month-b.month).slice(0,3),rolling,categories:available?category:{available:false,rows:[],top:[]},history:hist,currentPartial,pairRows:pairRows.map(p=>({month:p.month,eligible:p.eligible,prior:p.prior?.state??'missing',now:p.now?.state??'missing',income:metrics.income.months.includes(p.month),expense:metrics.expense.months.includes(p.month),saving:metrics.saving.months.includes(p.month)}))};
}
function registeredHistorySeries(model,category){const adapted={...model,months:model.months.map(r=>({...r,confirmed:r.observed}))};const s=A.categoryHistorySeries(adapted,category);const byMonth=new Map(model.months.map(r=>[r.month,r]));return {annual:s.annual.map(r=>({...r,confirmedCount:model.months.filter(m=>m.month.startsWith(r.year+'-')&&m.valid&&m.confirmed).length})),monthly:s.monthly.map(r=>({...r,confirmed:byMonth.get(r.month)?.confirmed===true}))};}
async function loadRegistered(through,profileModels=new Map()){
 const DB=global.HAM.DB,current=DB.currentMonth();const [tx,statuses,imports]=await Promise.all(['transactions','monthStatus','cardImports'].map(k=>DB.getAll(k)));const range=A.categoryHistoryMonths(through,current);const y=Number(through.slice(0,4)),end=Number(through.slice(5));const months=[...new Set([...range.months,...[y-1,y].flatMap(y=>Array.from({length:end},(_,i)=>key(y,i+1))),...Array.from({length:12},(_,i)=>Math.min(idx(through),idx(current)-1)-i).filter(i=>i>=12).map(from),...(through>=current?[current]:[])])].filter(m=>m<=current);
 const groups=new Map(months.map(m=>[m,[]]));for(const t of tx)if(groups.has(t.month))groups.get(t.month).push(t);const sums=months.map(m=>A.cashflowSummary(m,groups.get(m)));const models=new Map();const closed=new Set(statuses.filter(s=>s.completedAt).map(s=>s.month));for(const m of months)if(m<current&&closed.has(m)){const p=profileModels.has(m)?profileModels.get(m):await global.HAM.ProfileClose?.model(m);if(p)models.set(m,p);}
 const trends=A.savingsTrendFromSummaries(sums,models,statuses,imports,current,DB.ymd()).map(r=>({...r,confirmed:closed.has(r.month)&&r.confirmed}));return registeredModel(through,current,trends,sums);
}
A.registeredModel=registeredModel;A.registeredHistorySeries=registeredHistorySeries;A.loadRegistered=loadRegistered;
})(window);
