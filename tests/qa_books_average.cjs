const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
let rows=[],imports=[];const DB={ymd:()=> '2026-12-01',getAll:async s=>s==='transactions'?rows:s==='cardImports'?imports:[]};
const ctx={window:{HAM:{DB}},console};vm.createContext(ctx);vm.runInContext(fs.readFileSync('analysis.js','utf8'),ctx);const A=ctx.window.HAM.Analysis;
let count=0;const eq=(name,a,b)=>{assert.deepEqual(JSON.parse(JSON.stringify(a)),JSON.parse(JSON.stringify(b)),name);console.log('PASS',name);count++};
const row=(month,kind,category,amount,extras={})=>({month,kind,category,amount,...extras});
(async()=>{
for(const m of ['2026-02','2026-03','2026-04','2026-05'])imports.push({paymentDate:m+'-10'});
for(const m of ['2026-01','2026-02','2026-03'])rows.push(row(m,'income','給与',200000),row(m,'expense','家賃',60000));
rows.push(row('2026-01','expense','漫画・本',4000),row('2026-01','refund','漫画・本',1000),row('2026-01','expense','漫画・本',6000,{ownShare:2000,advanceShare:4000}),row('2026-01','expense','漫画・本',3000,{ownShare:0,advanceShare:3000}),row('2026-01','expense','漫画・本',2000,{isOtherPersonExpense:true}),row('2026-01','transfer','漫画・本',9999),row('2026-01','advance_repayment','漫画・本',9999),row('2026-01','expense','仕送り',10000),row('2026-01','expense','リフレッシュ費',3000),row('2026-03','refund','漫画・本',500),row('2026-03','expense','漫画・本',2000),row('2026-04','expense','漫画・本',99999));
const report=await A.householdQualityReport('2026-04'),s=A.livingExpenseAnalysis(report);
eq('same eligible months',['2026-01','2026-02','2026-03'],s.monthsList);eq('net books with zero month and excluded month',report.rows.map(r=>r.books),[5000,0,1500,99999]);eq('books average',s.booksAverage,6500/3);eq('total average unaffected',s.average,(78000+60000+61500)/3);eq('other average includes books exactly once',s.otherAverage,(65000+60000+61500)/3);eq('median unaffected',s.median,61500);eq('other median unaffected',s.otherMedian,61500);eq('zero eligible months',A.livingExpenseAnalysis({sample:[]}).booksAverage,null);eq('zero spend month',A.livingExpenseAnalysis({sample:[report.rows[1]]}).booksAverage,0);
const ui=fs.readFileSync('app.js','utf8');eq('default books priority retained',ui.includes("priority:['家賃','仕送り','リフレッシュ費','漫画・本']"),true);eq('dynamic UI uses category average',ui.includes('avg(sample.map(r=>r.categories[c]||0))'),true);eq('non-additive explanation',ui.includes('実支出・実質貯蓄・資産集計からは除外しません'),true);
console.log('TOTAL',count);
})().catch(e=>{console.error(e);process.exitCode=1});
