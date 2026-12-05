from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageEnhance
from pathlib import Path
import json
root=Path(__file__).parent
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
# Fixed new synthetic test cases, never used for parser/model tuning.
cases=[('cafe',['架空 Café 北店','2026/12/05 10:12','コーヒー 420円','合計 420円','現金 500円','釣銭 80円'],420,'2026-12-05','架空 Café 北店','cash'),('market',['店舗: 架空ひまわり市場','令和8年12月4日','商品 2,160円','税込合計 ¥2,160','支払方法: クレジットカード'],2160,'2026-12-04','架空ひまわり市場','credit_card'),('clinic',['領収書','店舗: 架空青空診療所','2026/12/03','お支払金額 3,680円','Suica'],3680,'2026-12-03','架空青空診療所','electronic_money'),('mixed',['架空なぎさ商店','2026/12/02','合計 680円','合計 860円','現金 1000円'],None,'2026-12-02','架空なぎさ商店','cash')]
(root/'fresh').mkdir(exist_ok=True);rows=[]
for i,(name,lines,amount,date,merchant,payment) in enumerate(cases):
 im=Image.new('RGB',(680,110+len(lines)*52),'#e9e5d9');d=ImageDraw.Draw(im);f=ImageFont.truetype(font,29 if i%2 else 32,index=0)
 for j,l in enumerate(lines):d.text((32,34+j*52),l,fill='#45423c',font=f)
 im=im.rotate((-1)**i*(2+i*.6),expand=True,resample=Image.Resampling.BICUBIC,fillcolor='#c4c0b5').filter(ImageFilter.GaussianBlur(.5+i*.12));im=ImageEnhance.Contrast(im).enhance(.85);p=root/'fresh'/f'{name}.png';im.save(p);rows.append({'file':f'r3/fresh/{name}.png','expected':{'amount':amount,'date':date,'merchant':merchant,'payment':payment},'split':'fresh'})
(root/'fresh.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
