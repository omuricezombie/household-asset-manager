"""Use the existing analysis-only memory fixture and add deliberately uneven month heights."""
from pathlib import Path
import subprocess,sys
out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path('artifacts/analysis_anchor_r1.html').resolve()
subprocess.run([sys.executable,'tests/build_analysis_swipe_standalone.py',str(out)],check=True)
s=out.read_text();old='await seedAnalysisQA();';assert s.count(old)==1
extra="""await seedAnalysisQA();const qaM=DB.currentMonth();const qaCats=['日用品','衣料費','交通費','医療','教育費','サブスク','交際費','漫画・本'];for(let j=0;j<qaCats.length;j++)await DB.put('transactions',{id:'qa-anchor-'+j,month:qaM,date:qaM+'-01',kind:'expense',amount:2000+j*100,category:qaCats[j],merchantNormalized:'確認用店舗 '+(j+1),merchantRaw:'確認用店舗 '+(j+1),sourceType:'manual',paymentMethod:'cash'});"""
s=s.replace(old,extra).replace('履歴・分析を選択して左右スワイプをお試しください。','分析を選択し、カテゴリ比較・店舗・食費・年間累計の内訳などで左右スワイプしてください。最新月だけ店舗や費目を多くした確認データです。')
out.write_text(s);print(out,out.stat().st_size)
