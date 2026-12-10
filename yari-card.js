(function(){'use strict';
 const M=YariModel,S=YariStore,DB=HAM.DB,A=HAM.Analysis,C=HAM.DCard,$=id=>document.getElementById(id),yen=v=>v==null?'記録なし':Number(v).toLocaleString('ja-JP')+'円';
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let opt=null,renderNo=0,busy=false,last=null,shownMonth=null;
 const status=s=>$('yariStatus').textContent=s;
 const manualOpen=()=>!$('yariManualPanel').classList.contains('hidden');
 const panelOpen=()=>manualOpen()||HAM.PendingCSV.isOpen();
 const close=()=>{renderNo++;$('yariManualPanel')?.classList.add('hidden');HAM.PendingCSV.close();};
 const restorePanel=(allowed,kind='manual')=>{if(!allowed||busy||!opt?.active()||$('yariCard').classList.contains('hidden')||$('yariActions').classList.contains('hidden')){close();return;}$('yariEntryDetails').open=true;if(kind==='pending'){$('yariManualPanel').classList.add('hidden');HAM.PendingCSV.open();}else if(!$('yariManual').classList.contains('hidden')){HAM.PendingCSV.close();$('yariManualPanel').classList.remove('hidden');}else close();};
 const dismissPanel=()=>{if(!manualOpen())return;opt?.panelClosed?.();$('yariManualPanel').classList.add('hidden');};
 const dismissPending=()=>{if(!HAM.PendingCSV.isOpen())return;HAM.PendingCSV.close();opt?.panelClosed?.();};
 const metric=(label,value,n,approx=true)=>`<div class="metric"><div class="label">${esc(label)}</div><div class="value">${value==null?'記録なし':(approx?'約':'')+esc(yen(value))}</div><div class="delta muted">${n}件</div></div>`;
 const classify=m=>C.basicCategory(C.normalizeMerchant(m));
 async function render(m){if(!opt||!opt.active())return;const req=++renderNo,today=DB.ymd(),current=today.slice(0,7),valid=()=>req===renderNo&&opt.selected()===m;if(shownMonth!==m){shownMonth=m;status('');$('yariManualPanel').classList.add('hidden');HAM.PendingCSV.close();}
  try{
   const mode=await opt.mode(m);if(!valid())return;
   $('pendingHomeNote').classList.add('hidden');if(mode!=='dcard'||m>current){$('yariCard').classList.add('hidden');$('yariManualPanel').classList.add('hidden');HAM.PendingCSV.close();return;}
   let s=S.read((await DB.get('settings',S.key))?.value);
   if(!s&&m===current)s=await DB.updateYarikuri(raw=>S.start(raw,current));
   if(!valid())return;let choice=s?.focusLocks[m]||M.chooseFocus();
   const [formal,imports,pendingSetting]=await Promise.all([A.monthTransactions(m),DB.getAll('cardImports'),DB.get('settings',DCardPendingStore.KEY)]);
   if(!valid())return;
   const coverage=A.cardCoverage(m,imports,today);
   const pending=DCardPendingView.view(DCardPendingStore,pendingSetting?.value,imports,formal,m,today,A.effExpense);
   // Daily budgeting is for the current and incomplete previous month. Keep older active pending evidence, even if blocked.
   if(m<current&&(m<DB.prevMonth(current)||coverage.complete)&&!pending?.activeMonths.length){
    $('yariCard').classList.add('hidden');$('yariManualPanel').classList.add('hidden');dismissPending();return;
   }
   $('yariCard').classList.remove('hidden');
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
   const r=M.aggregate({month:m,today,rows:s?.rows||[],formal,complete:coverage.complete,effExpense:A.effExpense});
   $('yariSource').textContent=r.covered?'CSV＋現金':'カード仮＋現金';
   $('yariMetrics').innerHTML=(r.current?metric('今日',r.todayCount?r.today:null,r.todayCount)+metric('直近7日（今月分）',r.weekCount?r.week:null,r.weekCount):'')+metric(`${Number(m.slice(5))}月の${r.covered?'カード＋現金支出':'仮支出（現金含む）'}`,r.total,r.count,!r.covered);
   const cashText=`現金の自分負担支出 ${yen(r.cashCount?r.cashTotal:null)}（${r.cashCount}件）`;
   $('yariCoverage').textContent=r.covered?`カードCSV登録額 ${yen(r.officialTotal)}（${r.officialCount}件）＋${cashText}。必要な2請求期間のCSV取込済み。カード仮記録は加算しません。`:`カード仮記録 ${yen(r.sampleCount?r.sampleTotal:null)}（${r.sampleCount}件）＋${cashText}。CSV登録済み ${yen(r.officialTotal)}（${r.officialCount}件）は別集計・加算しません。`;
   $('yariActions').classList.remove('hidden');if(!r.current)$('yariManualPanel').classList.add('hidden');
   $('yariUndo').classList.toggle('hidden',!last||!r.current||!s?.rows.some(x=>x.id===last));
   $('yariFocusTitle').textContent=r.current?'今月の注目費目':`${Number(m.slice(5))}月の注目費目`;
   $('yariBreakdown').innerHTML=M.focus(r.categories,M.displayFocusGroups(choice)).map(({label,amount})=>`<div class="yari-break-row"><span>${esc(label)}${r.covered?'':'（仮）'}</span><strong>${amount==null?'記録なし':(r.covered?'':'約')+esc(yen(amount))}</strong></div>`).join('');
   $('yariFocus').querySelector('.yari-focus-note').textContent=(r.covered?'カードCSVと現金の自分負担支出の登録値。':choice.selected?'前月の確認済み支出を参考に選定。':'初期の注目費目。')+' 表示外・未分類も上の合計に含みます。';
   if(pending){
    $('yariSource').textContent=pending.blocked?'重複確認待ち':'CSV参考値';
    const intro=$('yariCard').querySelector('.yari-intro');intro.textContent='途中CSVの利用額・確定カード明細・現金の自分負担分（臨時支出を除く）から把握額を表示します。途中CSVは立替等の未調整額を含みます。';
    $('yariMetrics').innerHTML=pending.blocked?'<p class="warn">重複の可能性があるため合計を保留しています。</p>':(r.current?metric('今日（参考）',pending.today,pending.todayCount)+metric('直近7日（参考）',pending.week,pending.weekCount):'')+metric(`${Number(m.slice(5))}月の把握額（参考）`,pending.total,pending.count);
    $('yariCoverage').textContent=`途中CSV ${pending.blocked?'合算保留':yen(pending.pendingTotal)} ／ 確定カード ${yen(pending.confirmedCount?pending.confirmedTotal:null)} ／ 現金の自分負担 ${yen(pending.cashCount?pending.cashTotal:null)}。カード仮記録は加算しません。`+(pending.latestSavedAt?' 最終取込 '+new Date(pending.latestSavedAt).toLocaleDateString('ja-JP'):'');
    $('yariBreakdown').innerHTML=pending.blocked?'<p class="muted">費目別参考値も合算保留中です。</p>':M.focus(pending.categories,M.displayFocusGroups(choice)).map(({label,amount})=>`<div class="yari-break-row"><span>${esc(label)}（参考）</span><strong>${amount==null?'記録なし':esc(yen(amount))}</strong></div>`).join('');
    $('yariFocus').querySelector('.yari-focus-note').textContent='途中CSVの分類は参考値です。未分類なども合計に含みます。';
    $('yariManual').classList.add('hidden');$('yariManualPanel').classList.add('hidden');$('yariActions').classList.remove('hidden');
    $('pendingHomeNote').textContent='途中CSVを取得済みです。上のやりくり速報で参考額を確認できます。正式収支には未加算です。';$('pendingHomeNote').classList.remove('hidden');
   }else{$('yariManual').classList.toggle('hidden',!r.current);$('yariCard').querySelector('.yari-intro').textContent='dカードの仮記録と登録済みの現金の自分負担支出（臨時支出を除く）を集計します。仮記録の分類確認・修正は不要です。';}
   const recent=(s?.rows||[]).filter(x=>x.date.startsWith(m)).slice().reverse();const details=$('yariDetails');details.classList.toggle('hidden',!recent.length);if(!recent.length)details.open=false;$('yariRecent').innerHTML=recent.length?`<p class="muted">${r.covered||pending?'加算していない仮記録':'簡単入力記録'}（修正不要・取り消し任意）</p>`+recent.map(x=>`<div class="yari-break-row"><div><strong>${esc(x.merchant||'簡単入力')}</strong><div class="muted">${esc(x.date)}・${esc(x.category)}・${esc(yen(x.amount))}</div></div><button type="button" data-yari-remove="${esc(x.id)}">取消</button></div>`).join(''):'';
  }catch(e){if(valid()){$('yariCard').classList.remove('hidden');status('仮やりくりを表示できません：'+e.message);$('yariMetrics').innerHTML='';$('yariBreakdown').innerHTML='';$('yariRecent').innerHTML='';$('yariDetails').classList.add('hidden');$('yariDetails').open=false;$('yariActions').classList.add('hidden');$('yariUndo').classList.add('hidden');$('yariManualPanel').classList.add('hidden');HAM.PendingCSV.close();}console.warn('仮やりくり表示失敗',e);}
 }
 async function change(fn,message){if(busy||!opt.active())return false;busy=true;const m=opt.selected();try{if(await opt.mode(m)!=='dcard'||opt.selected()!==m||!opt.active())throw Error('画面が変更されました。');await DB.updateYarikuri(fn);status(message);dismissPanel();return true;}catch(e){status('保存できません：'+e.message);return false;}finally{busy=false;await render(opt.selected());}}
 function bind(options){opt=options; $('yariCategory').innerHTML=['未分類','食費','日用品','娯楽費'].map(x=>`<option value="${esc(x)}">${esc(x==='娯楽費'?'趣味・娯楽・交際':x)}</option>`).join('');
  $('yariPendingOpen').onclick=()=>{if(!opt.active())return;if(HAM.PendingCSV.isOpen()){dismissPending();return;}$('yariManualPanel').classList.add('hidden');opt.panelOpened?.('pending');HAM.PendingCSV.open();};
  $('yariManual').onclick=()=>{if(busy||$('yariManual').classList.contains('hidden'))return;HAM.PendingCSV.close();if(!manualOpen())opt.panelOpened?.('manual');$('yariManualPanel').classList.remove('hidden');$('yariAmount').focus();status('');};$('yariManualClose').onclick=dismissPanel;
  $('yariManualPanel').onsubmit=async e=>{e.preventDefault();if(busy)return;const today=DB.ymd(),m=opt.selected();if(m!==today.slice(0,7)){status('当月に切り替えてください。');return;}const id=DB.uid('yari'),amount=Number($('yariAmount').value),category=$('yariCategory').value;const previousLast=last;const ok=await change(raw=>{if(DB.ymd()!==today)throw Error('日付が変わりました。再入力してください。');const next=S.add(raw,{id,date:today,amount,category},today,classify);last=id;return next;},'仮保存しました：約'+yen(amount));if(ok){$('yariAmount').value='';$('yariCategory').value='未分類';}else last=previousLast;};
  $('yariUndo').onclick=()=>{if(last)change(raw=>S.remove(raw,last),'仮記録を取り消しました。');};$('yariRecent').onclick=e=>{const b=e.target.closest('[data-yari-remove]');if(b)change(raw=>S.remove(raw,b.dataset.yariRemove),'仮記録を取り消しました。');};
 }
 HAM.Yarikuri={bind,render,close,panelOpen,restorePanel,dismissPending};
})();
