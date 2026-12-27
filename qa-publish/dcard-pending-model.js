/* Independent read-only candidate. No DB, confirmed imports, or writes. */
(function(g){'use strict';
 const HEAD=['ご利用年月日','利用店名','支払区分','カード利用者区分','ご利用金額','消費税金額','支払予定月','初回請求月','現地通貨額','略称','換算レート','換算日','摘要'];
 const month=(v,D)=>{const m=D.normText(v).match(/^(20\d\d)[/-](0?[1-9]|1[0-2])$/);return m?m[1]+'-'+m[2].padStart(2,'0'):null;};
 const headers=(r,D)=>r.length===HEAD.length&&HEAD.every(h=>r.map(D.normText).filter(x=>x===D.normText(h)).length===1);
 function parse(text,D){
  const rr=D.parseCsv(text),i=rr.findIndex((r,i)=>i<15&&headers(r,D));if(i<0)throw Error('未確定CSVのヘッダー形式が異なります。');
  const ix=new Map(rr[i].map((v,j)=>[D.normText(v),j])),rows=[],occ=new Map();let pay=null;
  for(let j=i+1;j<rr.length;j++){const r=rr[j];if(!r.some(x=>D.normText(x)))continue;if(r.length!==HEAD.length)throw Error(`${j+1}行目：列数が異なります。`);
   const get=k=>D.normText(r[ix.get(D.normText(k))]);const date=D.parseDate(get('ご利用年月日')),merchant=get('利用店名'),person=get('カード利用者区分'),type=get('支払区分'),p=month(get('支払予定月'),D),initial=month(get('初回請求月'),D),a=get('ご利用金額');
   const numeric=a.replace(/,/g,'');const amount=/^[+-]?\d+$/.test(numeric)?Number(numeric):NaN;
   if(!date||!merchant||!person||!p||!initial||!Number.isSafeInteger(amount)||amount===0||!type)throw Error(`${j+1}行目：必須項目を確認できません。`);
   if(!['1回払','1回払い'].includes(type)||initial!==p)throw Error(`${j+1}行目：分割・リボ等の支払条件は未検証です。`);
   if(pay&&pay!==p)throw Error('複数の支払予定月が含まれます。');pay=p;
   const signature=JSON.stringify([date,merchant,person,type,amount,p,initial,get('摘要')]);const ordinal=(occ.get(signature)||0)+1;occ.set(signature,ordinal);
   const name=D.normalizeMerchant(merchant);rows.push({date,merchantRaw:merchant,merchantNormalized:name,cardUser:person,kind:amount<0?'refund':'expense',amount:Math.abs(amount),paymentMethod:D.inferPaymentMethod(merchant),category:D.basicCategory(name),mealType:D.basicMealType(name),paymentMonth:p,signature,ordinal});
  }
  if(!rows.length)throw Error('利用明細がありません。空CSVで既存データは消去しません。');
  const byMonth={};for(const r of rows){const m=r.date.slice(0,7);const v=byMonth[m]??={count:0,amount:0};v.count++;v.amount+=(r.kind==='refund'?-1:1)*r.amount;}
  return {format:'dcard-pending-v1',status:'provisional',paymentMonth:pay,rows,byMonth,coverageComplete:false};
 }
 function compare(prior,next){if(next?.format!=='dcard-pending-v1'||next.status!=='provisional'||!next.rows.length)throw Error('未確定明細ではありません。');if(prior&&prior.paymentMonth!==next.paymentMonth)throw Error('支払予定月が異なります。');
  const counts=xs=>{const m=new Map();for(const x of xs)m.set(x.signature,(m.get(x.signature)||0)+1);return m;};const a=counts(prior?.rows||[]),b=counts(next.rows);let added=0,removed=0,unchanged=0;for(const [k,n] of b){const old=a.get(k)||0;added+=Math.max(0,n-old);unchanged+=Math.min(n,old);}for(const [k,n] of a)removed+=Math.max(0,n-(b.get(k)||0));
  return {added,removed,unchanged,requiresConfirmation:removed>0,mode:'replace-pending-only',formalWrites:0,coverageComplete:false};
 }
 const api={parse,compare,HEAD};if(typeof module!=='undefined')module.exports=api;else g.DCardPendingModel=api;
})(typeof window==='undefined'?globalThis:window);
