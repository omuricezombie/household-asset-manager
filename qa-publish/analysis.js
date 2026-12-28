(function(global){
  'use strict';
  const HAM=global.HAM=global.HAM||{};
  const DB=()=>HAM.DB;
  const num=v=>Number(v)||0;
  const effExpense=t=>t.kind==='expense'?(t.isOtherPersonExpense?0:(t.ownShare==null?num(t.amount):num(t.ownShare))):0;
  const isFullAdvance=t=>t.kind==='expense'&&t.ownShare!=null&&Number(t.ownShare)===0&&Number(t.advanceShare)>0&&Number(t.advanceShare)===Number(t.amount);
  const refundAmount=t=>t.kind==='refund'?num(t.amount):0;

  function cashMovementAmount(t){
    if(!t||t.paymentMethod!=='cash')return 0;
    if(t.kind==='expense')return -num(t.amount);
    if(['refund','income','advance_repayment'].includes(t.kind))return num(t.amount);
    if(t.kind==='transfer'){
      if(t.toAccountId==='cash-wallet')return num(t.amount);
      if(t.fromAccountId==='cash-wallet')return -num(t.amount);
    }
    return 0;
  }
  async function liveCashBalance(month=DB().currentMonth(),accountId='cash-wallet'){
    if(accountId==='cash-wallet'&&month===DB().currentMonth()&&DB().transferBalanceEvidence&&global.TransferStorageR2){
      const evidence=await DB().transferBalanceEvidence();
      const snapshot=global.TransferStorageR2.latestBalance(evidence.assetSnapshots,accountId,month);
      return calculateCashBalance(month,snapshot,evidence.transactions,walletTransfers(evidence,month,snapshot));
    }
    const snapshot=await DB().latestSnapshot(accountId,month);
    const all=snapshot&&month===DB().currentMonth()?await DB().getAll('transactions'):[];
    return calculateCashBalance(month,snapshot,all);
  }
  function walletTransfers(evidence,month,snapshot){
    return global.TransferStorageR2.create(DB()).walletProjection(evidence,month,snapshot);
  }
  function calculateCashBalance(month,snapshot,all,transfers=null){
    if(!snapshot)return {value:null,baseValue:null,movement:0,snapshot:null,movements:[],isEstimated:false,transfers};
    const baseValue=num(snapshot.value);
    const cutoff=month===DB().currentMonth()?(snapshot.updatedAt||snapshot.confirmedAt||''):'';
    // Past-month entries added today must not be deducted from the current wallet.
    // A snapshot for the current month represents cash actually confirmed on its
    // recorded day; earlier dated entries are already included in that balance.
    // For a prior-month snapshot the next month's cash activity starts afresh.
    const confirmedDate=cutoff&&snapshot.month===month?DB().ymd(new Date(cutoff)):null;
    const signature=(from,to,date,amount)=>JSON.stringify([from,to,date,amount]);
    const mirrored=new Map();
    for(const receipt of transfers?.receipts||[]){
      const key=signature(receipt.from,receipt.to,receipt.date,receipt.amount);
      mirrored.set(key,(mirrored.get(key)||0)+1);
    }
    const movements=(cutoff?all:[]).filter(t=>{
      const amount=cashMovementAmount(t);
      if(!amount||t.month!==month||!t.date)return false;
      if(!t.createdAt||t.createdAt<=cutoff)return false;
      if(confirmedDate&&t.date<confirmedDate)return false;
      if(t.kind==='transfer'&&t.toAccountId==='cash-wallet'){
        const key=signature(t.fromAccountId,t.toAccountId,t.date,amount);
        const count=mirrored.get(key)||0;
        if(count){mirrored.set(key,count-1);return false;}
      }
      return true;
    }).sort((a,b)=>(a.createdAt||'').localeCompare(b.createdAt||''));
    const cashAdjustment=movements.reduce((s,t)=>s+cashMovementAmount(t),0);
    const transferAdjustment=(transfers?.applied||[]).reduce((sum,receipt)=>sum+receipt.amount,0);
    const movement=cashAdjustment+transferAdjustment;
    return {value:baseValue+movement,baseValue,movement,snapshot,movements,cashAdjustment,transferAdjustment,
      transfers,isEstimated:cashAdjustment!==0||transferAdjustment!==0};
  }

  async function monthTransactions(month){return (await DB().getAllByIndex('transactions','month',month)).sort((a,b)=>(a.date||'').localeCompare(b.date||''));}
  function cashflowSummary(month,tx){
    let income=0,expense=0,normal=0,temporary=0,refund=0,transfer=0;
    const categories={},merchants={},meals={breakfast:0,lunch:0,dinner:0,snack:0,other:0,unclassified:0};
    for(const t of tx){
      if(t.kind==='income') income+=num(t.amount);
      if(t.kind==='expense'){
        const e=effExpense(t);expense+=e;if(t.isTemporaryExpense)temporary+=e;else normal+=e;
        const c=t.category||'未分類';categories[c]=(categories[c]||0)+e;
        const m=t.merchantNormalized||t.merchantRaw||'';if(m)Object.defineProperty(merchants,m,{value:(Object.hasOwn(merchants,m)?merchants[m]:0)+e,writable:true,enumerable:true,configurable:true});
        if(c==='食費'){const key=t.mealType||'unclassified';meals[key]=(meals[key]||0)+e;}
      }
      if(t.kind==='refund'){refund+=refundAmount(t);expense-=refundAmount(t);normal-=refundAmount(t);const c=t.category||'未分類';categories[c]=(categories[c]||0)-refundAmount(t);}
      if(t.kind==='transfer')transfer+=num(t.amount);
    }
    return {month,income,expense,normal,temporary,refund,transfer,saving:income-expense,categories,merchants,meals,transactions:tx};
  }
  async function summary(month){
    const {transactions,...s}=cashflowSummary(month,await monthTransactions(month));
    return {...s,assets:await assetSummary(month),transactions};
  }
  async function assetSummary(month){
    const store=global.TransferStorageR2;
    const evidence=month===DB().currentMonth()&&DB().transferBalanceEvidence&&store
      ?await DB().transferBalanceEvidence():null;
    const accounts=(evidence?.accounts||await DB().getAll('accounts')).filter(x=>x.active!==false);
    const walletSnapshot=evidence?store.latestBalance(evidence.assetSnapshots,'cash-wallet',month):null;
    const transfers=evidence&&accounts.some(a=>a.id==='cash-wallet')?walletTransfers(evidence,month,walletSnapshot):null;
    const represented=[...(transfers?.applied||[]),...(transfers?.included||[])];
    let total=0,liquid=0,transferHeld=0,bankTransferAdjustment=0;
    const rows=[];
    for(const a of accounts){
      const s=evidence?store.latestBalance(evidence.assetSnapshots,a.id,month):await DB().latestSnapshot(a.id,month);
      const live=a.id!=='cash-wallet'?null:evidence
        ?calculateCashBalance(month,s,evidence.transactions,transfers):await liveCashBalance(month,a.id);
      const base=live?.value??(s?num(s.value):0);
      let debit=0,hold=0;
      if(a.category==='bank'&&s){
        for(const receipt of represented){
          if(receipt.from!==a.id)continue;
          const relation=global.TransferReconcile.balanceRelation(s,receipt,receipt.sent,DB().ymd,DB().monthEndDate);
          if(relation==='after')debit+=receipt.amount;
          if(relation==='unknown')hold+=receipt.amount;
        }
      }
      // Keep the confirmed bank figure if known withdrawals exceed its recorded balance.
      // At most the bank amount still in the aggregate can duplicate the cash.
      if(debit>base&&debit>0){hold+=debit;debit=0;}
      const value=base-debit;
      transferHeld+=Math.min(hold,Math.max(0,value));
      bankTransferAdjustment-=debit;
      rows.push({account:a,snapshot:s,value,liveCash:live,bankTransferAdjustment:-debit});
      total+=value;if(['bank','cash'].includes(a.category))liquid+=value;
    }
    return {total:total-transferHeld,liquid:liquid-transferHeld,rows,transferHeld,bankTransferAdjustment};
  }


  // Historical evidence only; no writes or changes to assetSummary.
  function assetTrendFromEvidence(months,accounts,snapshots,currentMonth){
    const validMonth=m=>typeof m==='string'&&/^\d{4}-(0[1-9]|1[0-2])$/.test(m);
    const validValue=v=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;
    const accountMap=new Map(accounts.map(a=>[a.id,a]));
    const byId=new Map();
    for(const s of snapshots){if(!validMonth(s.month)||typeof s.accountId!=='string')continue;if(!byId.has(s.accountId))byId.set(s.accountId,[]);byId.get(s.accountId).push(s);}
    for(const [id,items] of byId){items.sort((a,b)=>a.month.localeCompare(b.month));if(!accountMap.has(id))accountMap.set(id,{id,name:'登録情報のない資産',category:'unknown',active:false});}
    const cats=['bank','cash','stock','dc','other'];
    const aggregate=(items,eligible)=>({value:eligible&&items.length&&items.every(r=>r.status==='confirmed')?items.reduce((s,r)=>s+r.value,0):null,known:items.filter(r=>r.status==='confirmed').reduce((s,r)=>s+r.value,0),count:items.filter(r=>r.status==='confirmed').length,expected:items.length});
    return months.map(month=>{
      const rows=[];
      for(const a of accountMap.values()){
        const items=byId.get(a.id)||[],prior=items.filter(s=>s.month<=month),exact=prior.find(s=>s.month===month),last=prior.at(-1);
        const created=String(a.createdAt||'').slice(0,7);
        // Preserve all earlier snapshots even if the account is now inactive.
        // Without a closing date, later missing values remain unknown, never zero.
        if(!prior.length&&(a.active===false||(validMonth(created)&&created>month)))continue;
        const category=cats.includes(a.category)?a.category:'unknown';
        const status=exact?.confirmed===true&&validValue(exact.value)?'confirmed':exact?'unconfirmed':last?'carried':'missing';
        rows.push({id:a.id,name:a.name||'名称未登録',category,active:a.active!==false,status,value:last&&validValue(last.value)?last.value:null,sourceMonth:last?.month||null});
      }
      const past=validMonth(month)&&month<currentMonth;
      const total=aggregate(rows,past),liquid=aggregate(rows.filter(r=>['bank','cash'].includes(r.category)),past&&!rows.some(r=>r.category==='unknown'));
      const composition=['bank','cash','stock','dc','other','unknown'].map(category=>({category,...aggregate(rows.filter(r=>r.category===category),past)})).filter(x=>x.expected);
      return {month,past,rows,total,liquid,composition};
    });
  }
  async function confirmedAssetTrend(months){
    const evidence=await DB().assetTrendEvidence();
    return assetTrendFromEvidence(months,evidence.accounts,evidence.assetSnapshots,DB().currentMonth());
  }

  // Home-only, read-only reference balances. Never modify stored snapshots or
  // use these estimates as historical balances or actual bank-to-bank comparisons.
  function receivedIncome(t,month,today){
    return t.kind==='income'&&t.month===month&&typeof t.date==='string'&&
      /^\d{4}-\d{2}-\d{2}$/.test(t.date)&&t.date.slice(0,7)===month&&t.date<=today&&
      Number.isSafeInteger(Number(t.amount))&&Number(t.amount)>0;
  }
  function hasReceivedSalary(month,transactions,today=DB().ymd()){
    return (transactions||[]).some(t=>receivedIncome(t,month,today)&&(t.subCategory||t.category)==='給与');
  }
  function bankSnapshotRelation(s,t,month){
    if(!s||s.confirmed!==true||!Number.isSafeInteger(Number(s.value))||Number(s.value)<0)return 'unknown';
    if(s.month<month)return 'before';
    if(s.month!==month)return 'unknown';
    const at=s.confirmedAt||s.updatedAt;
    if(!at||!Number.isFinite(Date.parse(at)))return 'unknown';
    const day=DB().ymd(new Date(at));
    if(day<t.date)return 'before';
    if(day>t.date)return 'included';
    // A same-day confirmation made after the entry was registered is authoritative.
    // Otherwise the deposit may already be included: do not guess or double count.
    return t.createdAt&&Number.isFinite(Date.parse(t.createdAt))&&Date.parse(at)>=Date.parse(t.createdAt)
      ?'included':'unknown';
  }
  function homeAssetSummary(month,assets,transactions,today=DB().ymd()){
    const rows=assets.rows.filter(r=>r.account.category==='bank');
    const base=rows.reduce((sum,r)=>sum+num(r.value),0);
    const hasBalance=rows.some(r=>!!r.snapshot);
    const missing=rows.length===0||rows.some(r=>!r.snapshot||r.snapshot.confirmed!==true);
    let adjustment=0,held=0;
    if(month===today.slice(0,7)){
      for(const t of transactions||[]){
        if(!receivedIncome(t,month,today)||t.paymentMethod!=='bank_transfer'||
          !['給与','賞与'].includes(t.subCategory||t.category))continue;
        const relations=rows.map(r=>bankSnapshotRelation(r.snapshot,t,month));
        if(relations.length&&relations.every(x=>x==='before'))adjustment+=Number(t.amount);
        else if(!relations.length||!relations.every(x=>x==='included'))held+=Number(t.amount);
      }
    }
    return {...assets,total:assets.total+adjustment,liquid:assets.liquid+adjustment,
      bank:{base,value:base+adjustment,adjustment,held,hasBalance,missing,
        transferAdjustment:assets.bankTransferAdjustment||0,transferHeld:assets.transferHeld||0}};
  }

  async function annualCumulative(month){
    const year=String(month||'').slice(0,4),end=Number(String(month||'').slice(5,7));
    if(!/^\d{4}$/.test(year)||!Number.isInteger(end)||end<1||end>12)throw new Error('対象月が正しくありません。');
    const months=Array.from({length:end},(_,i)=>year+'-'+String(i+1).padStart(2,'0'));
    let income=0,expense=0,normal=0,temporary=0;
    const categories={},incomeCategories={},monthRows=[];
    for(const m of months){
      const data=await monthTransactions(m);
      let monthIncome=0,monthExpense=0,hasEntries=data.some(t=>t.kind==='income'||t.kind==='expense'||t.kind==='refund');
      for(const t of data){
        if(t.kind==='income'){const amount=num(t.amount);income+=amount;monthIncome+=amount;const kind=t.subCategory||t.category||'その他';incomeCategories[kind]=(incomeCategories[kind]||0)+amount;}
        else if(t.kind==='expense'){
          const amount=effExpense(t);expense+=amount;monthExpense+=amount;
          if(t.isTemporaryExpense)temporary+=amount;else normal+=amount;
          const cat=t.category||'未分類';categories[cat]=(categories[cat]||0)+amount;
        }else if(t.kind==='refund'){
          const amount=refundAmount(t);expense-=amount;normal-=amount;monthExpense-=amount;
          const cat=t.category||'未分類';categories[cat]=(categories[cat]||0)-amount;
        }
      }
      monthRows.push({month:m,income:monthIncome,expense:monthExpense,hasEntries});
    }
    return {year,throughMonth:month,income,expense,normal,temporary,saving:income-expense,categories,incomeCategories,monthRows,
      monthsWithEntries:monthRows.filter(m=>m.hasEntries).length,monthsCount:months.length};
  }
  // A d-card billing cycle closes on the 15th, covering the prior 16th through
  // that day. Statements are identified by the actual paymentDate supplied in CSV.
  // These are coverage indicators, not proof that every individual transaction posted.
  function cardCycleForClose(closeMonth){
    const [y,m]=closeMonth.split('-').map(Number);
    const payment=new Date(y,m,10); // month after the close month, day 10
    const paymentMonth=payment.getFullYear()+'-'+String(payment.getMonth()+1).padStart(2,'0');
    return {closeMonth,paymentMonth,paymentDate:paymentMonth+'-10'};
  }
  function nextMonth(month){
    const [year,mon]=month.split('-').map(Number),d=new Date(year,mon,1);
    return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');
  }
  function cardCoverage(month,imports,today=DB().ymd()){
    const periods=[month,nextMonth(month)].map(cardCycleForClose);
    const checks=periods.map(x=>{
      const imported=(imports||[]).some(i=>String(i.paymentDate||'').slice(0,7)===x.paymentMonth);
      // Even after the 15th, the billing CSV may not yet have been issued.
      const closed=today>=x.closeMonth+'-15';
      return {...x,imported,closed,phase:imported?'imported':closed?'not-imported':'not-closed'};
    });
    return {month,checks,complete:checks.every(x=>x.imported),pending:checks.some(x=>!x.imported&&!x.closed),
      missing:checks.some(x=>!x.imported&&x.closed)};
  }
  async function profileEvidence(month){return HAM.ProfileClose?.model ? await HAM.ProfileClose.model(month) : null;}
  const validExpenseEvidence=(p,legacy)=>p?p.qualified:legacy;
  const hasExpenseEvidence=(p,legacy)=>legacy||!!(p?.past&&p.proof);
  async function householdQualityReport(throughMonth,profileModels=null){
    const year=String(throughMonth).slice(0,4),last=Number(String(throughMonth).slice(5,7));
    const all=await DB().getAll('transactions'),imports=await DB().getAll('cardImports');
    const today=DB().ymd(),results=[];
    for(let m=1;m<=last;m++){
      const month=year+'-'+String(m).padStart(2,'0'),tx=all.filter(t=>t.month===month);
      const coverage=cardCoverage(month,imports,today),p=await profileEvidence(month);
      if(profileModels)profileModels.set(month,p);
      const unclassified=tx.filter(t=>(t.kind==='refund'||(t.kind==='expense'&&!t.isOtherPersonExpense&&!isFullAdvance(t)))&&(!t.category||t.category==='未分類'));
      const income=tx.some(t=>t.kind==='income'),rent=tx.some(t=>t.kind==='expense'&&t.category==='家賃');
      const expense=tx.filter(t=>t.kind==='expense').reduce((sum,t)=>sum+effExpense(t),0)
        -tx.filter(t=>t.kind==='refund').reduce((sum,t)=>sum+refundAmount(t),0);
      const remittance=tx.filter(t=>t.kind==='expense'&&t.category==='仕送り').reduce((sum,t)=>sum+effExpense(t),0)
        -tx.filter(t=>t.kind==='refund'&&t.category==='仕送り').reduce((sum,t)=>sum+refundAmount(t),0);
      const refresh=tx.filter(t=>t.kind==='expense'&&t.category==='リフレッシュ費').reduce((sum,t)=>sum+effExpense(t),0)
        -tx.filter(t=>t.kind==='refund'&&t.category==='リフレッシュ費').reduce((sum,t)=>sum+refundAmount(t),0);
      const books=tx.filter(t=>t.kind==='expense'&&t.category==='漫画・本').reduce((sum,t)=>sum+effExpense(t),0)
        -tx.filter(t=>t.kind==='refund'&&t.category==='漫画・本').reduce((sum,t)=>sum+refundAmount(t),0);
      const rentAmount=tx.filter(t=>t.kind==='expense'&&t.category==='家賃').reduce((sum,t)=>sum+effExpense(t),0);
      const valid=p?p.qualified&&(!p.policy.required.includes('income')||income||p.proof)&&(!p.policy.required.includes('rent')||rent||p.proof):coverage.complete&&income&&rent&&!unclassified.length;
      results.push({month,coverage,unclassified:unclassified.length,income,rent,expense,remittance,refresh,rentAmount,books,
        otherExpense:expense-remittance-refresh,
        sampleEligible:valid,transactionCount:tx.length,profile:p?{mode:p.policy.mode,proof:p.proof,covered:p.covered,blockers:p.blockers,required:p.policy.required,past:p.past}:null,
        categories:tx.reduce((o,t)=>{if(t.kind==='expense'||t.kind==='refund'){const k=t.category||'未分類';o[k]=(o[k]||0)+(t.kind==='refund'?-refundAmount(t):effExpense(t));}return o;},{})});
    }
    return {throughMonth,rows:results,sample:results.filter(r=>r.sampleEligible)};
  }
  // Display-only savings analysis: use the existing summary and confirmation paths.
  function savingsTrendFromSummaries(sums,models,statuses,imports,current,today){
    const statusMap=new Map(statuses.map(s=>[s.month,s]));
    return sums.map(s=>{
      const month=s.month,tx=s.transactions||[],p=models.get(month),past=month<current;
      const proof=past&&p?.proof===true;
      const incomeKnown=proof||tx.some(t=>t.kind==='income'&&Number(t.amount)>0);
      const expenseKnown=proof||tx.some(t=>(t.kind==='expense'&&effExpense(t)>0)||(t.kind==='refund'&&refundAmount(t)>0));
      const unclassified=tx.some(t=>(t.kind==='refund'||(t.kind==='expense'&&!t.isOtherPersonExpense&&!isFullAdvance(t)))&&(!t.category||t.category==='未分類'));
      const legacyConfirmed=!!statusMap.get(month)?.completedAt&&cardCoverage(month,imports,today).complete&&tx.some(t=>t.kind==='expense'&&t.category==='家賃'&&effExpense(t)>0)&&!unclassified;
      const confirmed=past&&incomeKnown&&expenseKnown&&(p?p.completed===true&&p.qualified===true:legacyConfirmed);
      const hasValues=incomeKnown&&expenseKnown;
      const state=!incomeKnown&&!expenseKnown?'missing':!past?'current':confirmed?'confirmed':hasValues?'provisional':'partial';
      return {month,state,confirmed,income:incomeKnown?s.income:null,expense:expenseKnown?s.expense:null,
        normal:expenseKnown?s.normal:null,temporary:expenseKnown?s.temporary:null,
        saving:hasValues?s.saving:null,rate:hasValues&&s.income>0?s.saving/s.income*100:null};
    });
  }
  async function savingsTrend(sums,profileModels=new Map()){
    const [statuses,imports]=await Promise.all([DB().getAll('monthStatus'),DB().getAll('cardImports')]);
    for(const s of sums)if(!profileModels.has(s.month))profileModels.set(s.month,await profileEvidence(s.month));
    return savingsTrendFromSummaries(sums,profileModels,statuses,imports,DB().currentMonth(),DB().ymd());
  }
  // Compare only paired confirmed calendar months. Never count missing months as zero.
  function yearComparisonFromTrends(throughMonth,currentMonth,trends){
    if(!/^\d{4}-(0[1-9]|1[0-2])$/.test(throughMonth)||Number(throughMonth.slice(0,4))<2)throw new Error('対象月が正しくありません。');
    const year=Number(throughMonth.slice(0,4)),priorYear=year-1,end=Number(throughMonth.slice(5));
    const byMonth=new Map(trends.map(r=>[r.month,r])),keys=['income','expense','saving','normal','temporary'];
    const eligible=(r,month)=>month<currentMonth&&r?.confirmed===true&&keys.every(k=>Number.isFinite(r[k]));
    const pairs=Array.from({length:end},(_,i)=>{
      const suffix='-'+String(i+1).padStart(2,'0'),a=String(year).padStart(4,'0')+suffix,b=String(priorYear).padStart(4,'0')+suffix;
      const now=byMonth.get(a),prior=byMonth.get(b),ok=eligible(now,a),oldOk=eligible(prior,b);
      const state=(r,m,valid)=>valid?'confirmed':m>=currentMonth?'current':r?.state==='missing'||!r?'missing':'unconfirmed';
      return {month:i+1,current:state(now,a,ok),prior:state(prior,b,oldOk),included:ok&&oldOk,now:ok?now:null,old:oldOk?prior:null};
    });
    const sample=pairs.filter(p=>p.included);
    const totals=side=>{if(!sample.length)return Object.fromEntries([...keys,'rate'].map(k=>[k,null]));const t=Object.fromEntries(keys.map(k=>[k,sample.reduce((sum,p)=>sum+p[side][k],0)]));t.rate=t.income>0?t.saving/t.income*100:null;return t;};
    const now=totals('now'),prior=totals('old'),delta=Object.fromEntries([...keys,'rate'].map(k=>[k,now[k]===null||prior[k]===null?null:now[k]-prior[k]]));
    return {year,priorYear,throughMonth,pairs,months:sample.map(p=>p.month),count:sample.length,now,prior,delta};
  }
  // Read-only extension: paired calendar-month progress and independently confirmed rolling averages.
  function rollingComparisonMonths(throughMonth,currentMonth){
    const index=m=>Number(m.slice(0,4))*12+Number(m.slice(5))-1;
    const end=Math.min(index(throughMonth),index(currentMonth)-1);
    return Array.from({length:12},(_,i)=>end-11+i).filter(v=>v>=12).map(v=>String(Math.floor(v/12)).padStart(4,'0')+'-'+String(v%12+1).padStart(2,'0'));
  }
  function comparisonDetailFromTrends(comparison,currentMonth,trends){
    const keys=['income','expense','saving','normal','temporary'];
    let previous=0,current=0;
    const progress=comparison.pairs.map(p=>{
      if(!p.included)return {month:p.month,included:false,prior:null,now:null,delta:null,monthDelta:null,normalDelta:null,temporaryDelta:null};
      previous+=p.old.expense;current+=p.now.expense;
      return {month:p.month,included:true,prior:previous,now:current,delta:current-previous,monthDelta:p.now.expense-p.old.expense,normalDelta:p.now.normal-p.old.normal,temporaryDelta:p.now.temporary-p.old.temporary};
    });
    const top=progress.filter(r=>r.included&&r.monthDelta!==0).sort((a,b)=>Math.abs(b.monthDelta)-Math.abs(a.monthDelta)||a.month-b.month).slice(0,3);
    const months=rollingComparisonMonths(comparison.throughMonth,currentMonth),byMonth=new Map(trends.map(r=>[r.month,r]));
    const rolling=[3,6,12].map(length=>{
      const window=months.slice(-length),rows=window.map(m=>byMonth.get(m)).filter(r=>r?.confirmed===true&&r.month<currentMonth&&keys.every(k=>Number.isFinite(r[k])));
      const values=Object.fromEntries(keys.map(k=>[k,rows.length?rows.reduce((sum,r)=>sum+r[k],0)/rows.length:null]));
      return {length,start:window[0]||null,end:window.at(-1)||null,count:rows.length,months:rows.map(r=>r.month),complete:rows.length===length,...values};
    });
    return {progress,top,rolling};
  }
  // Use the exact same confirmed months and net expense category totals as the parent comparison.
  function categoryTrendFromSummaries(comparison,detail,sums){
    const byMonth=new Map(sums.map(s=>[s.month,s]));
    const monthKey=(y,m)=>String(y).padStart(4,'0')+'-'+String(m).padStart(2,'0');
    const pairs=comparison.pairs.filter(p=>p.included).map(p=>({prior:monthKey(comparison.priorYear,p.month),now:monthKey(comparison.year,p.month)}));
    const used=[...new Set([...pairs.flatMap(p=>[p.prior,p.now]),...detail.rolling.flatMap(r=>r.months)])];
    const valid=s=>s&&Number.isFinite(s.expense)&&s.categories&&typeof s.categories==='object'&&Object.values(s.categories).every(Number.isFinite)&&Math.abs(Object.values(s.categories).reduce((a,b)=>a+b,0)-s.expense)<0.000001;
    if(used.some(m=>!valid(byMonth.get(m))))return {available:false,rows:[],top:[],reason:'不整合'};
    const names=[...new Set(used.flatMap(m=>Object.entries(byMonth.get(m).categories).filter(([,v])=>v!==0).map(([k])=>k)))];
    const value=(m,k)=>{const c=byMonth.get(m).categories;return Object.hasOwn(c,k)?c[k]:0;};
    const total=(months,k)=>months.length?months.reduce((n,m)=>n+value(m,k),0):null;
    const rows=names.map(category=>{
      const prior=total(pairs.map(p=>p.prior),category),now=total(pairs.map(p=>p.now),category);
      return {category,prior,now,delta:prior===null?null:now-prior,rolling:detail.rolling.map(r=>({length:r.length,start:r.start,end:r.end,count:r.count,complete:r.complete,mean:r.count?total(r.months,category)/r.count:null}))};
    }).sort((a,b)=>Math.abs(b.delta??0)-Math.abs(a.delta??0)||Math.max(...b.rolling.map(r=>Math.abs(r.mean??0)))-Math.max(...a.rolling.map(r=>Math.abs(r.mean??0)))||a.category.localeCompare(b.category,'ja'));
    return {available:true,rows,top:rows.filter(r=>r.delta!==null&&r.delta!==0).slice(0,3)};
  }
  // Optional long-term detail, calculated only when requested. No annualization or gap filling.
  function categoryHistoryMonths(through,current){
    const valid=m=>/^\d{4}-(0[1-9]|1[0-2])$/.test(m)&&Number(m.slice(0,4))>=1;
    if(!valid(through)||!valid(current))throw new Error('対象月が正しくありません。');
    const idx=m=>Number(m.slice(0,4))*12+Number(m.slice(5))-1;
    const end=Math.min(idx(through),idx(current)-1),year=Math.floor(end/12);
    const key=i=>String(Math.floor(i/12)).padStart(4,'0')+'-'+String(i%12+1).padStart(2,'0');
    const start=Math.max(12,(year-4)*12);
    return {months:Array.from({length:Math.max(0,end-start+1)},(_,i)=>key(start+i)),end:key(end),recentStart:key(Math.max(12,end-35))};
  }
  function categoryHistoryFromSummaries(through,current,trends,sums){
    const range=categoryHistoryMonths(through,current),byMonth=new Map(sums.map(s=>[s.month,s])),byTrend=new Map(trends.map(s=>[s.month,s]));
    const valid=s=>s&&Number.isFinite(s.expense)&&s.categories&&typeof s.categories==='object'&&Object.values(s.categories).every(Number.isFinite)&&Math.abs(Object.values(s.categories).reduce((a,b)=>a+b,0)-s.expense)<0.000001;
    const months=range.months.map(month=>{const s=byMonth.get(month),confirmed=byTrend.get(month)?.confirmed===true;return {month,confirmed,valid:confirmed&&valid(s),categories:confirmed&&valid(s)?s.categories:null};});
    return {...range,months};
  }
  function categoryHistorySeries(model,category){
    const monthly=model.months.map(r=>({month:r.month,value:r.valid?(Object.hasOwn(r.categories,category)?r.categories[category]:0):null,invalid:r.confirmed&&!r.valid}));
    const byYear=new Map();for(const m of monthly){const y=m.month.slice(0,4);if(!byYear.has(y))byYear.set(y,[]);byYear.get(y).push(m);}
    const annual=[...byYear].map(([year,rows])=>{const valid=rows.filter(r=>r.value!==null);return {year,count:valid.length,elapsed:rows.length,value:valid.length?valid.reduce((n,r)=>n+r.value,0):null,complete:valid.length===12,invalid:rows.some(r=>r.invalid)};});
    return {annual,monthly:monthly.filter(r=>r.month>=model.recentStart)};
  }
  async function confirmedCategoryHistory(month,profileModels=new Map()){
    const [tx,statuses,imports]=await Promise.all([DB().getAll('transactions'),DB().getAll('monthStatus'),DB().getAll('cardImports')]);
    const current=DB().currentMonth(),range=categoryHistoryMonths(month,current),groups=new Map(range.months.map(m=>[m,[]]));
    for(const t of tx)if(groups.has(t.month))groups.get(t.month).push(t);
    const closed=new Set(statuses.filter(s=>s.completedAt).map(s=>s.month)),models=new Map();
    for(const m of range.months)if(closed.has(m))models.set(m,profileModels.has(m)?profileModels.get(m):await profileEvidence(m));
    const sums=range.months.map(m=>cashflowSummary(m,groups.get(m)));
    const trends=savingsTrendFromSummaries(sums,models,statuses,imports,current,DB().ymd());
    // As in the existing comparison, require completed status before admitting a month.
    return categoryHistoryFromSummaries(month,current,trends.map(r=>({...r,confirmed:closed.has(r.month)&&r.confirmed})),sums);
  }
  async function confirmedYearComparison(month,profileModels=new Map(),includeDetail=false){
    const [tx,statuses,imports]=await Promise.all([DB().getAll('transactions'),DB().getAll('monthStatus'),DB().getAll('cardImports')]);
    const year=Number(month.slice(0,4)),end=Number(month.slice(5)),current=DB().currentMonth();
    if(!/^\d{4}-(0[1-9]|1[0-2])$/.test(month)||year<2)throw new Error('対象月が正しくありません。');
    const pairedMonths=[year,year-1].flatMap(y=>Array.from({length:end},(_,i)=>String(y).padStart(4,'0')+'-'+String(i+1).padStart(2,'0')));
    const months=includeDetail?[...new Set([...pairedMonths,...rollingComparisonMonths(month,current)])]:pairedMonths;
    const groups=new Map(months.map(m=>[m,[]]));for(const t of tx)if(groups.has(t.month))groups.get(t.month).push(t);
    const closed=new Set(statuses.filter(s=>s.completedAt).map(s=>s.month)),models=new Map();
    // Only a completed status can qualify. Avoid expensive profile checks for empty/unclosed months.
    for(const m of months)if(m<current&&closed.has(m))models.set(m,profileModels.has(m)?profileModels.get(m):await profileEvidence(m));
    const sums=months.map(m=>cashflowSummary(m,groups.get(m)));
    const trends=savingsTrendFromSummaries(sums,models,statuses,imports,current,DB().ymd());
    const comparison=yearComparisonFromTrends(month,current,trends);
    if(!includeDetail)return comparison;
    const detail=comparisonDetailFromTrends(comparison,current,trends);
    return {...comparison,detail:{...detail,categories:categoryTrendFromSummaries(comparison,detail,sums)}};
  }
  function livingExpenseAnalysis(report){
    const sample=report.sample||[],size=sample.length;
    const mean=key=>size?sample.reduce((s,r)=>s+num(r[key]),0)/size:null;
    const median=key=>{
      if(!size)return null;
      const values=sample.map(r=>num(r[key])).sort((a,b)=>a-b);
      return size%2?values[(size-1)/2]:(values[size/2-1]+values[size/2])/2;
    };
    return {months:size,monthsList:sample.map(r=>r.month),average:mean('expense'),median:median('expense'),
      otherAverage:mean('otherExpense'),otherMedian:median('otherExpense'),
      rentAverage:mean('rentAmount'),remittanceAverage:mean('remittance'),refreshAverage:mean('refresh'),booksAverage:mean('books')};
  }

  async function bankBalanceDelta(month){
    const previous=DB().prevMonth(month);
    const accounts=(await DB().getAll('accounts')).filter(a=>a.active!==false&&a.category==='bank');
    const rows=[];
    for(const account of accounts){
      const current=await DB().get('assetSnapshots',[month,account.id]);
      const prior=await DB().get('assetSnapshots',[previous,account.id]);
      // Missing snapshots cannot be counted as zero or as a completed comparison.
      rows.push({id:account.id,name:account.name,current:current?.confirmed?num(current.value):null,previous:prior?.confirmed?num(prior.value):null});
    }
    // The same registered bank accounts must have confirmed balances at both month ends.
    // Carried-forward balances never qualify as evidence of actual savings.
    const complete=rows.length>0&&rows.every(x=>x.current!==null&&x.previous!==null);
    const current=complete?rows.reduce((v,x)=>v+x.current,0):null;
    const prior=complete?rows.reduce((v,x)=>v+x.previous,0):null;
    return {month,previous,available:complete,current,prior,delta:complete?current-prior:null,rows,
      reason:rows.length?'前月と当月の両方で銀行月末残高の確認が必要です。':'比較できる銀行の月末残高がありません。'};
  }

  async function stockYearComparison(month){
    const year=Number(month.slice(0,4)),mon=month.slice(5,7);
    const previous=String(year-1)+'-'+mon;
    const accounts=(await DB().getAll('accounts')).filter(a=>a.active!==false&&a.category==='stock');
    if(!accounts.length)return {available:false,previous,reason:'株式の資産項目がありません。'};
    let current=0,prior=0;
    for(const account of accounts){
      const now=await DB().get('assetSnapshots',[month,account.id]);
      const before=await DB().get('assetSnapshots',[previous,account.id]);
      if(!now?.confirmed||!before?.confirmed)return {available:false,previous,reason:'当月と前年同月の株式評価額の両方を確認済みにすると比較できます。'};
      current+=num(now.value);prior+=num(before.value);
    }
    return {available:true,previous,current,prior,delta:current-prior,rate:prior>0?(current-prior)/prior*100:null};
  }
  async function outstandingAdvances(){
    const all=await DB().getAll('transactions');
    const advances=all.filter(x=>['expense','advance_pending','advance_linked'].includes(x.kind)&&num(x.advanceShare)>0&&!(x.kind==='expense'&&x.advanceRecordId));
    const repayments=all.filter(x=>x.kind==='advance_repayment');
    return advances.map(a=>{const paid=repayments.filter(r=>r.linkedTransactionId===a.id).reduce((s,r)=>s+num(r.amount),0);return {...a,repaidAmount:paid,outstanding:Math.max(0,num(a.advanceShare)-paid)};}).filter(x=>x.outstanding>0);
  }
  async function pointTotal(month){const pa=(await DB().getAll('pointAccounts')).filter(x=>x.active!==false);let total=0;const rows=[];for(const p of pa){const s=await DB().latestPointSnapshot(p.id,month);const value=s?num(s.value):0;total+=value;rows.push({account:p,snapshot:s,value});}return {total,rows};}
  async function paymentPlansUpcoming(fromDate=DB().ymd()){const all=await DB().getAll('paymentPlans');return all.filter(x=>['planned','reserved'].includes(x.status)&&(!x.dueDate||x.dueDate>=fromDate)).sort((a,b)=>(a.dueDate||'9999').localeCompare(b.dueDate||'9999'));}
  function objDiff(cur,prev){const keys=new Set([...Object.keys(cur||{}),...Object.keys(prev||{})]);return [...keys].map(k=>({key:k,current:num(cur?.[k]),previous:num(prev?.[k]),delta:num(cur?.[k])-num(prev?.[k])})).sort((a,b)=>Math.abs(b.delta)-Math.abs(a.delta));}
  async function threeMonthAverage(month,field='expense'){
    const months=[];let m=DB().prevMonth(month);for(let i=0;i<3;i++){months.push(m);m=DB().prevMonth(m);}
    const sums=[];
    for(const x of months){
      const s=await summary(x);
      const hasData=['expense','normal','temporary'].includes(field)
        ? s.transactions.some(t=>t.kind==='expense'||t.kind==='refund')
        : s.transactions.length>0;
      if(hasData)sums.push(num(s[field]));
    }
    return sums.length===3?sums.reduce((a,b)=>a+b,0)/3:null;
  }
  // Forward-looking insights use comparable historical full-month data, not
  // simple day-of-month multiplication of imported card transactions.
  // CSV files can arrive weeks after purchase: never imply a green forecast
  // unless the card cycle through today is represented by an imported file.
  // Read-only retrospective. An explicit month-end completion is distinct
  // from statement coverage; historical averages use covered comparison months.
  async function monthlyReview(month){
    const current=await summary(month),previous=await summary(DB().prevMonth(month));
    const status=await DB().getMonthStatus(month);
    const today=DB().ymd(),imports=await DB().getAll('cardImports');
    const coverage=cardCoverage(month,imports,today),p=await profileEvidence(month);
    const unclassified=current.transactions.filter(t=>
      (t.kind==='refund'||(t.kind==='expense'&&!t.isOtherPersonExpense&&!isFullAdvance(t)))&&
      (!t.category||t.category==='未分類')).length;
    const sample=[];
    let cursor=DB().prevMonth(month);
    for(let i=0;i<12&&sample.length<3;i++){
      const c=cardCoverage(cursor,imports,today),pastProfile=await profileEvidence(cursor);
      const tx=await monthTransactions(cursor);
      const unclassifiedPast=tx.some(t=>
        (t.kind==='refund'||(t.kind==='expense'&&!t.isOtherPersonExpense&&!isFullAdvance(t)))&&
        (!t.category||t.category==='未分類'));
      if(validExpenseEvidence(pastProfile,c.complete&&!unclassifiedPast)&&hasExpenseEvidence(pastProfile,tx.some(t=>t.kind==='expense'&&!isFullAdvance(t)))){
        sample.push(await summary(cursor));
      }
      cursor=DB().prevMonth(cursor);
    }
    const normalAvg=sample.length===3?sample.reduce((sum,r)=>sum+r.normal,0)/3:null;
    const categoryChanges=sample.length===3?Object.entries(current.categories)
      .filter(([cat,v])=>cat!=='未分類'&&v>0)
      .map(([category,amount])=>{
        const average=sample.reduce((sum,r)=>sum+(r.categories[category]||0),0)/3;
        return {category,amount,average,diff:amount-average};
      }).sort((a,b)=>b.diff-a.diff):[];
    const topCategories=Object.entries(current.categories)
      .filter(([,v])=>v>0).sort((a,b)=>b[1]-a[1]).slice(0,4)
      .map(([category,amount])=>({category,amount,share:current.expense>0?amount/current.expense:0}));
    const assetDelta=await bankBalanceDelta(month);
    return {month,completed:p?p.completed:!!status?.completedAt,completedAt:status?.completedAt||null,
      csvComplete:coverage.complete,coverage,unclassified,provisional:p?!p.qualified:!coverage.complete||unclassified>0,
      profile:p?{mode:p.policy.mode,proof:p.proof,blockers:p.blockers,covered:p.covered}:null,
      income:current.income,expense:current.expense,normal:current.normal,temporary:current.temporary,
      saving:current.saving,previousExpense:previous.expense,previousSaving:previous.saving,
      previousAvailable:previous.transactions.some(t=>['income','expense','refund'].includes(t.kind)),
      expenseDelta:current.expense-previous.expense,savingDelta:current.saving-previous.saving,
      topCategories,sampleMonths:sample.map(x=>x.month),normalAverage:normalAvg,
      normalDelta:normalAvg===null?null:current.normal-normalAvg,
      categoryIncreases:categoryChanges.filter(x=>x.diff>=3000).slice(0,3),
      categoryDecreases:categoryChanges.filter(x=>x.diff<=-3000).sort((a,b)=>a.diff-b.diff).slice(0,2),
      bankDelta:assetDelta.available?assetDelta.delta:null,
      bankDeltaReason:assetDelta.available?null:assetDelta.reason};
  }

  async function spendingOutlook(month){
    const currentMonth=DB().currentMonth();
    const cur=await summary(month);
    const out={month,actual:cur.normal,baseline:null,forecast:null,remaining:null,
      sampleMonths:[],coveredToDate:false,reason:null,isCurrent:month===currentMonth};
    const imports=await DB().getAll('cardImports');
    const today=DB().ymd();
    const p=await profileEvidence(month);out.profileMode=p?.policy.mode||null;
    const sample=[];
    let cursor=DB().prevMonth(month);
    for(let i=0;i<12&&sample.length<3;i++){
      const m=cursor;
      const tx=await monthTransactions(m);
      const complete=cardCoverage(m,imports,today).complete,pastProfile=await profileEvidence(m);
      // Keep the existing household data-quality safeguards but do not require
      // a salary (e.g. after retirement) to compare expense patterns.
      const unclassified=tx.some(t=>t.kind==='expense'&&!t.isOtherPersonExpense&&!isFullAdvance(t)&&(!t.category||t.category==='未分類'));
      if(validExpenseEvidence(pastProfile,complete&&!unclassified)&&hasExpenseEvidence(pastProfile,tx.some(t=>t.kind==='expense'&&!isFullAdvance(t)))){
        const normal=tx.filter(t=>t.kind==='expense'&&!t.isTemporaryExpense)
          .reduce((v,t)=>v+effExpense(t),0)
          -tx.filter(t=>t.kind==='refund').reduce((v,t)=>v+refundAmount(t),0);
        sample.push({month:m,normal,tx});
      }
      cursor=DB().prevMonth(cursor);
    }
    if(sample.length<3){out.reason='比較可能な過去月が3か月未満です。';return out;}
    out.sampleMonths=sample.map(x=>x.month);
    out.baseline=sample.reduce((v,x)=>v+x.normal,0)/sample.length;
    out.remaining=out.baseline-cur.normal;
    if(!out.isCurrent)return out;
    const day=Number(today.slice(8,10));
    const lastDay=new Date(Number(month.slice(0,4)),Number(month.slice(5,7)),0).getDate();
    // No "future days" after month-end; the remaining-data issue still applies.
    const cut=Math.min(day,lastDay);
    const remainingAvg=sample.reduce((v,x)=>{
      const after=x.tx.filter(t=>Number(String(t.date||'').slice(8,10))>cut);
      const future=after.filter(t=>t.kind==='expense'&&!t.isTemporaryExpense)
        .reduce((sum,t)=>sum+effExpense(t),0)
        -after.filter(t=>t.kind==='refund').reduce((sum,t)=>sum+refundAmount(t),0);
      return v+future;
    },0)/sample.length;
    // The forecast is a *conditional* scenario, not a full-coverage total.
    out.forecast=cur.normal+remainingAvg;
    const cc=cardCoverage(month,imports,today);
    out.coveredToDate=p?.policy.mode==='manual'?false:cc.checks.slice(0,day<=15?1:2).every(x=>x.imported)&&!p?.blockers.length;
    if(!out.coveredToDate)out.reason=p?.policy.mode==='manual'?'手入力の登録漏れは月途中に自動確認できません。':p?.blockers.length?p.blockers.join('／'):'当日までのdカード利用を含む請求CSVが未登録です。';
    return out;
  }
  async function insights(month){
    const outlook=await spendingOutlook(month);
    const cur=await summary(month);
    const out=[];
    if(outlook.baseline!=null){
      const baseline=formatYen(Math.round(outlook.baseline));
      const delta=outlook.actual-outlook.baseline;
      out.push({tone:'neutral',text:`通常支出の過去3か月平均：${baseline}。`});
      if(outlook.actual>outlook.baseline){
        out.push({tone:'warn',text:`今月の通常支出は、登録済み分だけで平均を ${formatYen(Math.round(delta))} 超えています。`});
      }else{
        out.push({tone:'neutral',text:`今月の登録済み通常支出は ${formatYen(Math.round(outlook.actual))}。平均まであと ${formatYen(Math.round(-delta))} です（未登録分は含まず）。`});
      }
      if(outlook.isCurrent&&outlook.forecast!=null){
        const estimate=formatYen(Math.round(outlook.forecast));
        if(outlook.coveredToDate){
          const gap=outlook.forecast-outlook.baseline;
          const result=gap>0?`基準平均を約 ${formatYen(Math.round(gap))} 上回る`:gap<0?`基準平均を約 ${formatYen(Math.round(-gap))} 下回る`:'基準平均とほぼ同じ';
          out.push({tone:gap>0?'warn':'good',text:`月末の参考試算：${estimate}（${result}計算）。過去3か月の残りの日付の支出を加えています。`});
        }else{
          const change=outlook.forecast-outlook.baseline;
          const comparison=change>0?`平均より約 ${formatYen(Math.round(change))} 高い`:change<0?`平均より約 ${formatYen(Math.round(-change))} 低い`:'平均とほぼ同じ';
          out.push({tone:'neutral',text:`月末の参考試算：${estimate}（${comparison}計算）。${outlook.profileMode==='manual'?'手入力の登録漏れは自動確認できないため':'明細の充足が未確認のため'}、実際に平均を超えるかはまだ判断できません。`});
        }
      }else if(!outlook.isCurrent){
        out.push({tone:'neutral',text:'過去月のため予測は行わず、登録済み実績を表示しています。'});
      }
    }else{
      out.push({tone:'neutral',text:outlook.reason||'比較可能な月が不足しています。'});
    }
    // Identify what changed, not just whether the monthly total changed.
    // Compare expenses through the same calendar day; full-month comparisons
    // unfairly treat incomplete current months as spending reductions.
    const prev=await summary(DB().prevMonth(month));
    const dayOfMonth=Number(DB().ymd().slice(8,10));
    const compareCutoff=outlook.isCurrent?dayOfMonth:31;
    const fixedMonthlyCategories=new Set(['家賃','仕送り']);
    const categorisedToDay=(tx,fullFixedMonth=false)=>{
      const amounts={};
      for(const t of tx){
        if(t.kind!=='expense'&&t.kind!=='refund')continue;
        if(t.kind==='expense'&&t.isTemporaryExpense)continue;
        const category=t.category||'未分類';
        if(outlook.isCurrent&&Number(String(t.date||'').slice(8,10))>compareCutoff&&!(fullFixedMonth&&fixedMonthlyCategories.has(category)))continue;
        const value=t.kind==='refund'?-refundAmount(t):effExpense(t);
        amounts[category]=(amounts[category]||0)+value;
      }
      return amounts;
    };
    if(outlook.sampleMonths.length===3){
      const currentCategories=categorisedToDay(cur.transactions);
      const previousCategories=categorisedToDay(prev.transactions,true);
      const pastCategories=await Promise.all(outlook.sampleMonths.map(async m=>categorisedToDay(await monthTransactions(m),true)));
      const categories=new Set([...Object.keys(currentCategories),...pastCategories.flatMap(x=>Object.keys(x))]);
      const deltas=[...categories].filter(cat=>cat!=='未分類').map(cat=>{
        const current=currentCategories[cat]||0;
        const mean=pastCategories.reduce((total,byCat)=>total+(byCat[cat]||0),0)/3;
        return {cat,current,mean,diff:current-mean,comparisonMode:fixedMonthlyCategories.has(cat)?'monthly':'same-day'};
      });
      // Prioritise material increases, with a decrease as useful context if present.
      const significant=deltas.filter(x=>x.current>0&&x.diff>=3000).sort((a,b)=>b.diff-a.diff).slice(0,2);
      for(const x of significant){
        const tail=outlook.isCurrent?'（各月'+dayOfMonth+'日までの登録分）':'（月全体）';
        const prior=previousCategories[x.cat]||0;
        const priorDelta=x.current-prior;
        const priorText=prev.transactions.length?` ${x.comparisonMode==='monthly'?'前月額比':'前月同日比'} ${formatSigned(Math.round(priorDelta))}。`:'';
        out.push({tone:outlook.coveredToDate||!outlook.isCurrent?'warn':'neutral',
          type:'category-increase',category:x.cat,current:x.current,average:x.mean,delta:x.diff,comparisonMode:x.comparisonMode,previousDelta:prev.transactions.length?priorDelta:null,
          covered:outlook.coveredToDate||!outlook.isCurrent,
          text:`${x.cat}：今月 ${formatYen(Math.round(x.current))}、同時点の過去3か月平均より ${formatYen(Math.round(x.diff))} 多い登録額です。${priorText}${x.cat==='家賃'?'固定費の支払額・計上時期の違いも確認してください。':''}`});
      }
      if(!significant.length){
        const down=deltas.filter(x=>x.mean>=3000&&x.diff<=-3000).sort((a,b)=>a.diff-b.diff)[0];
        if(down)out.push({tone:'neutral',type:'category-decrease',category:down.cat,current:down.current,average:down.mean,delta:down.diff,comparisonMode:down.comparisonMode,covered:outlook.coveredToDate||!outlook.isCurrent,
          text:`${down.cat}：同時点の過去3か月平均より ${formatYen(Math.round(-down.diff))} 少ない登録額です（未取込分は反映されていません）。`});
      }
    }
    // Retain one prior-month signal as context, clearly not a projection.
    if(!outlook.isCurrent){
      const delta=cur.normal-prev.normal;
      if(prev.transactions.some(t=>t.kind==='expense'))
        out.push({tone:delta<=0?'good':'warn',text:`通常支出の前月比は ${formatSigned(delta)} です。`});
    }
    return out;
  }
  function formatYen(n){return new Intl.NumberFormat('ja-JP',{style:'currency',currency:'JPY',maximumFractionDigits:0}).format(num(n));}
  function formatSigned(n){const v=num(n);return `${v>0?'+':''}${formatYen(v)}`;}

  HAM.Analysis={cashflowSummary,yearComparisonFromTrends,comparisonDetailFromTrends,categoryTrendFromSummaries,categoryHistoryMonths,categoryHistoryFromSummaries,categoryHistorySeries,confirmedCategoryHistory,confirmedYearComparison,savingsTrendFromSummaries,savingsTrend,assetTrendFromEvidence,confirmedAssetTrend,monthTransactions,summary,annualCumulative,householdQualityReport,livingExpenseAnalysis,cardCoverage,assetSummary,homeAssetSummary,hasReceivedSalary,bankBalanceDelta,stockYearComparison,liveCashBalance,cashMovementAmount,outstandingAdvances,pointTotal,paymentPlansUpcoming,objDiff,threeMonthAverage,spendingOutlook,monthlyReview,insights,formatYen,formatSigned,effExpense};
})(window);
