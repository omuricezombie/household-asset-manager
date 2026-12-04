(function(){'use strict';
 const M=YariModel,S=YariStore,DB=HAM.DB,A=HAM.Analysis,C=HAM.DCard,$=id=>document.getElementById(id),yen=v=>v==null?'記録なし':Number(v).toLocaleString('ja-JP')+'円';
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let opt=null,renderNo=0,busy=false,last=null,shownMonth=null;
 const status=s=>$('yariStatus').textContent=s;
 const panelOpen=()=>!$('yariManualPanel').classList.contains('hidden');
 const close=()=>{renderNo++;$('yariManualPanel')?.classList.add('hidden');};
 const restorePanel=allowed=>{if(allowed&&!busy&&opt?.active()&&!$('yariCard').classList.contains('hidden')&&!$('yariActions').classList.contains('hidden'))$('yariManualPanel').classList.remove('hidden');else close();};
 const dismissPanel=()=>{if(!panelOpen())return;opt?.panelClosed?.();$('yariManualPanel').classList.add('hidden');};
 const metric=(label,value,n,approx=true)=>`<div class="metric"><div class="label">${esc(label)}</div><div class="value">${value==null?'記録なし':(approx?'約':'')+esc(yen(value))}</div><div class="delta muted">${n}件</div></div>`;
 const classify=m=>C.basicCategory(C.normalizeMerchant(m));
 async function render(m){if(!opt||!opt.active())return;const req=++renderNo,today=DB.ymd(),current=today.slice(0,7),valid=()=>req===renderNo&&opt.selected()===m;if(shownMonth!==m){shownMonth=m;status('');$('yariManualPanel').classList.add('hidden');}
  try{
   const mode=await opt.mode(m);if(!valid())return;
   $('yariCard').classList.toggle('hidden',mode!=='dcard'||m>current);if(mode!=='dcard'||m>current){$('yariManualPanel').classList.add('hidden');return;}
   let s=S.read((await DB.get('settings',S.key))?.value);
   if(!s&&m===current)s=await DB.updateYarikuri(raw=>S.start(raw,current));
   if(!valid())return;let choice=s?.focusLocks[m]||M.chooseFocus();
   const [formal,imports]=await Promise.all([A.monthTransactions(m),DB.getAll('cardImports')]);
   if(!valid())return;
   if(s&&m===current&&m>s.firstMonth&&!s.focusLocks[m]){
    const prev=DB.prevMonth(m),[pt,st]=await Promise.all([A.monthTransactions(prev),DB.getAll('monthStatus')]);
    if(st.some(x=>x.month===prev&&x.completedAt)){
     const model=await HAM.ProfileClose.model(prev),sum={month:prev,income:pt.filter(t=>t.kind==='income').reduce((a,t)=>a+Number(t.amount||0),0),transactions:pt};
     const confirmed=A.savingsTrendFromSummaries([sum],new Map([[prev,model]]),st,imports,current,today)[0]?.confirmed===true;
     if(confirmed&&valid()){choice=M.chooseFocus({confirmed,transactions:pt,effExpense:A.effExpense});s=await DB.updateYarikuri(raw=>S.lock(raw,m,choice));choice=s?.focusLocks[m]||M.chooseFocus();}
    }
   }
   if(!valid())return;
   // Keep existing billing coverage and provisional aggregate; never write formal data.
   const r=M.aggregate({month:m,today,rows:s?.rows||[],formal,complete:A.cardCoverage(m,imports,today).complete,effExpense:A.effExpense});
   $('yariSource').textContent=r.covered?'CSV＋現金':'カード仮＋現金';
   $('yariMetrics').innerHTML=(r.current?metric('今日',r.todayCount?r.today:null,r.todayCount)+metric('直近7日（今月分）',r.weekCount?r.week:null,r.weekCount):'')+metric(`${Number(m.slice(5))}月の${r.covered?'カード＋現金支出':'仮支出（現金含む）'}`,r.total,r.count,!r.covered);
   const cashText=`現金の自分負担支出 ${yen(r.cashCount?r.cashTotal:null)}（${r.cashCount}件）`;
   $('yariCoverage').textContent=r.covered?`カードCSV登録額 ${yen(r.officialTotal)}（${r.officialCount}件）＋${cashText}。必要な2請求期間のCSV取込済み。カード仮記録は加算しません。`:`カード仮記録 ${yen(r.sampleCount?r.sampleTotal:null)}（${r.sampleCount}件）＋${cashText}。CSV登録済み ${yen(r.officialTotal)}（${r.officialCount}件）は別集計・加算しません。`;
   $('yariActions').classList.toggle('hidden',!r.current);if(!r.current)$('yariManualPanel').classList.add('hidden');
   $('yariUndo').classList.toggle('hidden',!last||!r.current||!s?.rows.some(x=>x.id===last));
   $('yariFocusTitle').textContent=r.current?'今月の注目費目':`${Number(m.slice(5))}月の注目費目`;
   $('yariBreakdown').innerHTML=M.focus(r.categories,choice.groups).map(({label,amount})=>`<div class="yari-break-row"><span>${esc(label)}${r.covered?'':'（仮）'}</span><strong>${amount==null?'記録なし':(r.covered?'':'約')+esc(yen(amount))}</strong></div>`).join('');
   $('yariFocus').querySelector('.yari-focus-note').textContent=(r.covered?'カードCSVと現金の自分負担支出の登録値。':choice.selected?'前月の確認済み支出を参考に選定。':'初期の注目費目。')+' 表示外・未分類も上の合計に含みます。';
   const recent=(s?.rows||[]).filter(x=>x.date.startsWith(m)).slice().reverse();$('yariRecent').innerHTML=recent.length?`<p class="muted">${r.covered?'加算していない仮記録':'撮影・簡単入力記録'}（修正不要・取り消し任意）</p>`+recent.map(x=>`<div class="yari-break-row"><div><strong>${esc(x.merchant||'簡単入力')}</strong><div class="muted">${esc(x.date)}・${esc(x.category)}・${esc(yen(x.amount))}</div></div><button type="button" data-yari-remove="${esc(x.id)}">取消</button></div>`).join(''):'';
  }catch(e){if(valid()){status('仮やりくりを表示できません：'+e.message);$('yariMetrics').innerHTML='';$('yariBreakdown').innerHTML='';$('yariRecent').innerHTML='';$('yariActions').classList.add('hidden');$('yariUndo').classList.add('hidden');$('yariManualPanel').classList.add('hidden');}console.warn('仮やりくり表示失敗',e);}
 }
 async function change(fn,message){if(busy||!opt.active())return false;busy=true;const m=opt.selected();try{if(await opt.mode(m)!=='dcard'||opt.selected()!==m||!opt.active())throw Error('画面が変更されました。');await DB.updateYarikuri(fn);status(message);dismissPanel();return true;}catch(e){status('保存できません：'+e.message);return false;}finally{busy=false;await render(opt.selected());}}
 function bind(options){opt=options; $('yariCategory').innerHTML=['未分類','食費','日用品','娯楽費'].map(x=>`<option value="${esc(x)}">${esc(x==='娯楽費'?'趣味・娯楽・交際':x)}</option>`).join('');
  $('yariManual').onclick=()=>{if(busy)return;if(!panelOpen())opt.panelOpened?.();$('yariManualPanel').classList.remove('hidden');$('yariAmount').focus();status('');};$('yariManualClose').onclick=dismissPanel;
  $('yariManualPanel').onsubmit=async e=>{e.preventDefault();if(busy)return;const today=DB.ymd(),m=opt.selected();if(m!==today.slice(0,7)){status('当月に切り替えてください。');return;}const id=DB.uid('yari'),amount=Number($('yariAmount').value),category=$('yariCategory').value;const previousLast=last;const ok=await change(raw=>{if(DB.ymd()!==today)throw Error('日付が変わりました。再入力してください。');const next=S.add(raw,{id,date:today,amount,category},today,classify);last=id;return next;},'仮保存しました：約'+yen(amount));if(ok){$('yariAmount').value='';$('yariCategory').value='未分類';}else last=previousLast;};
  $('yariUndo').onclick=()=>{if(last)change(raw=>S.remove(raw,last),'仮記録を取り消しました。');};$('yariRecent').onclick=e=>{const b=e.target.closest('[data-yari-remove]');if(b)change(raw=>S.remove(raw,b.dataset.yariRemove),'仮記録を取り消しました。');};
 }
 HAM.Yarikuri={bind,render,close,panelOpen,restorePanel};
})();
