"""Human QA, memory-only artificial fixture. Reuses existing pending CSV preview."""
from pathlib import Path
import subprocess,sys,re
out=Path(sys.argv[1]);subprocess.run([sys.executable,'tests/build_pending_r3_standalone.py',str(out)],check=True)
s=out.read_text()
s,n=re.subn(r'<div class="qa-note">.*?</div>','<div class="qa-note">やりくり表示・月送り修正 r1｜架空データ入り・メモリ保存専用。本番データにはアクセスしません。注目費目と仮記録欄、ホームの左右スワイプ（12月・11月・10月の往復）をご確認ください。</div>',s,count=1);assert n==1
s=s.replace('統合確認版</','表示・月送り r1</',1)
seed='''async function seedHomeYariQA(){
 const d=HAM.DB,m=d.currentMonth(),prev=d.prevMonth(m),n=new Date(Number(m.slice(0,4)),Number(m.slice(5)),1),pay=n.getFullYear()+'-'+String(n.getMonth()+1).padStart(2,'0'),paySlash=pay.replace('-','/'),at=d.now();
 for(const [month,id,category,amount] of [[m,'book','漫画・本',1200],[m,'hobby','趣味費',800],[prev,'oldbook','漫画・本',2800],[prev,'oldhobby','娯楽費',1300]])await d.put('transactions',{id:'qa-'+id,date:month+'-01',month,kind:'expense',category,amount,paymentMethod:'cash',sourceType:'manual',createdAt:at,updatedAt:at});
 const h='ご利用年月日,利用店名,支払区分,カード利用者区分,ご利用金額,消費税金額,支払予定月,初回請求月,現地通貨額,略称,換算レート,換算日,摘要';
 const row=(date,amt)=>[date.replaceAll('-','/'),'ローソン（架空）','１回払','本人',amt,'',paySlash,paySlash,'','','','',''].join(',');
 const text=[h,row(m+'-01',500),row(prev+'-25',1500)].join('\\n');const S=DCardPendingStore,M=DCardPendingModel,im=await d.getAll('cardImports'),p=S.prepare(undefined,M.parse(text,HAM.DCard),im,M);await d.put('settings',{key:S.KEY,value:S.commit(undefined,p,im,M,{savedAt:at})});
}'''
assert s.count('await seedAdvanceQA();')==1;s=s.replace('await seedAdvanceQA();','await seedAdvanceQA();await seedHomeYariQA();',1)
assert s.count('async function seedAdvanceQA(){')==1;s=s.replace('async function seedAdvanceQA(){',seed+'\nasync function seedAdvanceQA(){',1)
out.write_text(s)
