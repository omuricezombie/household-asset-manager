(function(g){'use strict';
const H=g.HAM,db=H.DB,S=g.TransferStorageR2.create(db),M=g.TransferReconcile,$=id=>document.getElementById(id);
let walletEpoch=0;
let ledger=null,accounts=[],active=false,epoch=0,busy=false,draft=null,eventDraft=null,exceptionDraft=null,repair=false,dayTimer=null,monthEpoch=0,renderedDay=null,editorAnchor=null;
const today=()=>db.ymd(),yen=n=>n.toLocaleString('ja-JP')+'円',kind=t=>t==='receipt'?'着金':'返戻';
const el=(tag,t='',cls='')=>{const e=document.createElement(tag);e.textContent=t;if(cls)e.className=cls;return e;};
const btn=(t,fn)=>{const e=el('button',t);e.type='button';e.onclick=()=>{if(active&&!busy)fn(e);};return e;};
const eligible=a=>a.active!==false&&a.id!=='stock-total'&&['bank','cash','stock','other'].includes(a.category);
const row=id=>ledger?.rows.find(r=>r.id===id),isPlan=g.TransferStorageR2.isPlan;
function scheduleDay(){clearTimeout(dayTimer);if(!active||document.hidden)return;const next=new Date();next.setHours(24,0,0,50);dayTimer=setTimeout(()=>{refreshDay();},Math.max(100,next-Date.now()));}
function refreshDay(){if(active&&!document.hidden){$('trMonth').max=today().slice(0,7);if(renderedDay!==today()&&!draft&&!eventDraft&&!exceptionDraft)render();scheduleDay();}}
document.addEventListener('visibilitychange',()=>{clearTimeout(dayTimer);refreshDay();});g.addEventListener('focus',refreshDay);
function setBusy(v){busy=v;for(const id of ['trNew','trSubmit','trEventSubmit','trReuse','trReload','trFormCancel','trEventCancel','trExceptionSubmit','trExceptionCancel'])$(id).disabled=v||!ledger;for(const b of $('trPending').querySelectorAll('button'))b.disabled=v;for(const b of $('trHistory').querySelectorAll('button'))b.disabled=v;for(const b of $('trWalletReviews').querySelectorAll('button'))b.disabled=v;}
const panels=['trFormPanel','trEventPanel','trExceptionPanel'];
const homes=new Map();
function parkPanels(){for(const id of panels){const p=$(id);if(!homes.has(id)){const marker=document.createComment(id+' home');p.before(marker);homes.set(id,marker);}const marker=homes.get(id);if(p.previousSibling!==marker)marker.after(p);}}
function visibleTop(){return (document.querySelector('.app-header')?.getBoundingClientRect().bottom||0)+10;}
function reveal(target){const rect=target.getBoundingClientRect(),top=visibleTop(),bottom=(document.querySelector('.bottom-nav')?.getBoundingClientRect().top||innerHeight)-10;if(rect.top<top||rect.bottom>bottom){const delta=rect.top<top?rect.top-top:Math.min(rect.bottom-bottom,rect.top-top);g.scrollBy({top:delta,behavior:'instant'});}}
function hideForms(restore=false){const anchor=editorAnchor;editorAnchor=null;draft=eventDraft=exceptionDraft=null;for(const id of panels)$(id).hidden=true;parkPanels();$('trFormError').textContent=$('trEventError').textContent=$('trExceptionError').textContent='';if(restore===true&&anchor?.isConnected){anchor.focus({preventScroll:true});reveal(anchor);}}
function showEditor(id,anchor){
  const panel=$(id);
  editorAnchor=anchor||null;
  const actionGroup=anchor?.closest('.tr-actions');
  if(actionGroup)actionGroup.after(panel);
  else if(anchor?.closest('#trHistory .tr-item'))anchor.after(panel);
  panel.hidden=false;
  const heading=panel.querySelector('h2');
  heading.tabIndex=-1;
  heading.focus({preventScroll:true});
  reveal(heading);
}

function close(){active=false;clearTimeout(dayTimer);epoch++;monthEpoch++;walletEpoch++;hideForms();detailId=null;}
async function open(mode=repair){active=true;repair=mode===true;$('trHeading').textContent=repair?'お金の移動の修正':'お金の移動';$('trListHeading').textContent=repair?'修正する移動を選択':'移動予定';$('trNew').hidden=repair;$('trRepairLink').hidden=repair;$('trHistoryPanel').parentElement.hidden=repair;$('trMonthPanel').parentElement.hidden=repair;detailId=null;const token=++epoch;ledger=null;hideForms();$('trWalletPanel').hidden=true;$('trWalletError').textContent='';$('trPending').textContent='読み込み中…';$('trHistory').replaceChildren();$('trError').textContent=$('trNotice').textContent='';$('trReload').hidden=true;setBusy(true);try{const [l,a]=await Promise.all([S.read(),db.getAll('accounts')]);if(!active||token!==epoch)return;ledger=l;accounts=a.filter(eligible);$('trMonth').max=today().slice(0,7);$('trMonth').value=today().slice(0,7);render();scheduleDay();}catch(e){if(active&&token===epoch){$('trPending').textContent='';$('trError').textContent='読み込めません：'+e.message;$('trReload').hidden=false;}}finally{if(active&&token===epoch){setBusy(false);$('trReload').disabled=false;}}}
let detailId=null;
function closeDetail(){const d=document.querySelector('.tr-detail[open]');if(d){d.open=false;detailId=null;return true;}return false;}
function dismissDraft(){if(draft||eventDraft||exceptionDraft){hideForms(true);refreshDay();return;}closeDetail();}
function render(){if(!active||!ledger)return;void renderWalletReview();const date=today();renderedDay=date;const ordered=[...ledger.rows].sort((a,b)=>b.sent.localeCompare(a.sent)||b.id.localeCompare(a.id)),future=ordered.filter(r=>r.sent>date).reverse(),past=ordered.filter(r=>r.sent<=date),exceptions=past.filter(r=>!isPlan(r)&&M.stateAt(r,date).pending>0),completed=past.filter(r=>M.stateAt(r,date).completedOn?.slice(0,7)===date.slice(0,7));$('trOverview').textContent=repair?`登録 ${ordered.length}件 ／ 要修正 ${exceptions.length}件`:`移動予定 ${future.length}件 ／ 今月完了 ${completed.length}件${exceptions.length?' ／ 要修正 '+exceptions.length+'件':''}`;$('trCount').textContent=`${past.length}件`;$('trPending').replaceChildren();$('trHistory').replaceChildren();if(repair){if(!ordered.length)$('trPending').append(el('p','修正する移動はありません。','muted'));for(const r of [...future,...past])$('trPending').append(renderRow(r,true));return;}if(!future.length)$('trPending').append(el('p','移動予定はありません。','muted'));for(const r of future)$('trPending').append(renderRow(r,false));if(!past.length)$('trHistory').append(el('p','最近の移動はありません。','muted'));for(const r of past)$('trHistory').append(renderRow(r,false));if(exceptions.length)$('trPending').append(el('p','例外の記録があります。必要に応じて「移動予定・履歴の修正」から修正してください。','muted'));void renderMonth();}
function bankToWallet(from,to){return to==='cash-wallet'&&accounts.some(a=>a.id===from&&a.category==='bank');}
async function renderWalletReview(){
  const token=++walletEpoch;
  const base=ledger;
  try{
    const live=await H.Analysis.liveCashBalance();
    if(!active||token!==walletEpoch||base!==ledger)return;
    const pending=live.transfers?.pending||[];
    $('trWalletPanel').hidden=pending.length===0;
    $('trWalletReviews').replaceChildren(...pending.map(receipt=>{
      const item=el('div','','tr-item');
      item.append(el('p',`${receipt.date} ${receipt.label} → 財布 ${yen(receipt.amount)}`),
        el('p',`最終確認残高 ${yen(live.baseValue)} に、この出金は含まれていますか？`,'muted'));
      const actions=el('div','','tr-actions');
      const answer=included=>void mutate(l=>S.answerWallet(l,live.transfers.snapshotKey,receipt.key,included),base,'trWalletError');
      actions.append(btn('含まれている',()=>answer(true)),btn('含まれていない・加算する',()=>answer(false)));
      item.append(actions);
      return item;
    }));
  }catch(e){
    if(active&&token===walletEpoch)$('trError').textContent='財布残高を取得できません：'+e.message;
  }
}
function renderRow(r,editing){const date=today(),s=M.stateAt(r,date),plan=isPlan(r),future=r.sent>date,d=el('div','','tr-item');d.dataset.transferId=r.id;const status=future?'移動予定':s.pending?'要修正':s.returned===r.amount?'全額返戻':s.returned?'完了・返戻あり':'移動完了';d.append(el('p',status,'tr-state'),el('p',`${r.fromLabel} → ${r.toLabel}`,'tr-route'),el('p',`${r.sent} ${future?'移動予定日':'移動日'}`,'muted'),el('p',yen(r.amount),'tr-amount'));if(!plan&&(s.pending||s.returned))d.append(el('p',`移動済み ${yen(s.received)} ／ 返戻 ${yen(s.returned)}${s.pending?' ／ 残り '+yen(s.pending):''}`,'muted'));if(!editing){
  if(plan&&!future&&bankToWallet(r.from,r.to))d.append(btn('ATM出金済みを記録',anchor=>openException(r.id,anchor,r.sent)));
  return d;
}
const detail=el('details','','tr-detail');detail.open=detailId===r.id;detail.append(el('summary','詳細・修正'));detail.addEventListener('toggle',()=>{if(!detail.isConnected)return;if(detail.open){detailId=r.id;for(const other of document.querySelectorAll('.tr-detail[open]'))if(other!==detail)other.open=false;}else {if(editorAnchor&&detail.contains(editorAnchor))hideForms();if(detailId===r.id)detailId=null;}});if(r.memo)detail.append(el('p',r.memo,'muted'));if(plan)detail.append(el('p',future?'予定の登録です。':'予定日による自動完了です。実績が異なる場合だけ修正します。','muted'));const edit=el('div','','tr-actions');edit.append(btn(plan?'予定日・金額を修正':'移動を編集',anchor=>openForm(r.id,anchor)));if(plan||!r.events.length)edit.append(btn('移動を取り消す',()=>{if(confirm('この移動記録を取り消しますか？'))void mutate(l=>plan?S.cancelPlan(l,r.id):S.remove(l,r.id),ledger,'trError');}));if(plan&&!future){if(bankToWallet(r.from,r.to))edit.append(btn('ATM出金済みを記録',anchor=>openException(r.id,anchor,r.sent)));edit.append(btn('一部移動・返戻を修正',anchor=>openException(r.id,anchor)));}if(!plan&&s.pending)edit.append(btn('実際の移動額を記録',anchor=>openEvent(r.id,'receipt',null,anchor)),btn('返戻を記録',anchor=>openEvent(r.id,'return',null,anchor)));detail.append(edit);if(!plan)for(const e of [...r.events].sort((a,b)=>a.date.localeCompare(b.date))){const v=el('div','','tr-item');v.append(el('p',`${e.date} ${kind(e.type)} ${yen(e.amount)}`));const ea=el('div','','tr-actions');ea.append(btn('履歴を編集',anchor=>openEvent(r.id,e.type,e.id,anchor)),btn('履歴を取り消す',()=>{if(confirm('この着金・返戻を取り消しますか？'))void mutate(l=>S.removeEvent(l,r.id,e.id),ledger,'trError');}));v.append(ea);detail.append(v);}d.append(detail);return d;}
function openException(id,anchor,date=today()){hideForms();const r=row(id);if(!r||!isPlan(r)||r.sent>today())return;exceptionDraft={id,base:ledger};$('trExceptionRoute').textContent=`${r.fromLabel} → ${r.toLabel} ／ ${yen(r.amount)}`;$('trActualReceived').value=r.amount;$('trActualReturned').value=0;$('trActualDate').min=r.sent;$('trActualDate').max=today();$('trActualDate').value=date;showEditor('trExceptionPanel',anchor);}
function fillSelect(id,selected,oldLabel){const select=$(id);select.replaceChildren();const blank=el('option','選択してください');blank.value='';select.append(blank);for(const a of accounts){const o=el('option',a.name);o.value=a.id;select.append(o);}if(selected&&!accounts.some(a=>a.id===selected)){const o=el('option',`${oldLabel}（履歴の口座）`);o.value=selected;select.append(o);}select.value=selected||'';}
function cashCheck(){const ids=[$('trFrom').value,$('trTo').value];$('trCashConfirmWrap').hidden=!accounts.some(a=>ids.includes(a.id)&&['stock','other'].includes(a.category));$('trCashConfirm').checked=false;
  $('trAtmWrap').hidden=!!draft?.edit||!bankToWallet($('trFrom').value,$('trTo').value);
  if($('trAtmWrap').hidden)$('trAtmDone').checked=false;
  setAtmDateMode();
}
function setAtmDateMode(){
  const actual=!draft?.plan||$('trAtmDone').checked;
  $('trDateLabel').textContent=actual?'出金日':'移動予定日';
  if(actual)$('trSent').max=today();else $('trSent').removeAttribute('max');
}
function openForm(id,anchor){if(!ledger||busy)return;hideForms();const r=id?row(id):null,plan=!r||isPlan(r);draft={id:r?.id||db.uid('transfer'),edit:!!r,plan,base:ledger};$('trFormTitle').textContent=r?'移動を修正':'移動予定を登録';$('trSubmit').textContent=r?'変更を保存':'登録する';$('trReuse').hidden=!!r;fillSelect('trFrom',r?.from,r?.fromLabel);fillSelect('trTo',r?.to,r?.toLabel);$('trAmount').value=r?.amount??'';$('trSent').value=r?.sent||today();$('trAtmDone').checked=false;$('trMemo').value=r?.memo||'';$('trMemoDetails').open=!!r?.memo;cashCheck();showEditor('trFormPanel',anchor);}
function reuse(){const r=[...ledger.rows].sort((a,b)=>b.sent.localeCompare(a.sent)).find(r=>accounts.some(a=>a.id===r.from)&&accounts.some(a=>a.id===r.to));if(!r){$('trFormError').textContent='利用中の口座の移動履歴がありません。';return;}fillSelect('trFrom',r.from);fillSelect('trTo',r.to);$('trAmount').value=r.amount;$('trSent').value=today();$('trMemo').value=r.memo;cashCheck();}
function openEvent(id,type,eventId,anchor){hideForms();const r=row(id),e=r.events.find(e=>e.id===eventId),s=M.stateAt(r,today());eventDraft={id:r.id,eventId:e?.id||db.uid('settlement'),edit:!!e,base:ledger};$('trEventTitle').textContent=e?'着金・返戻を編集':kind(type)+'を記録';$('trEventRoute').textContent=`${r.fromLabel} → ${r.toLabel} ／ 残り ${yen(s.pending)}`;$('trEventType').value=e?.type||type;$('trEventDate').min=r.sent;$('trEventDate').max=today();$('trEventDate').value=e?.date||today();$('trEventAmount').value=e?.amount??s.pending;$('trEventSubmit').textContent=e?'変更を保存':'記録する';showEditor('trEventPanel',anchor);}
async function mutate(op,base,errId){if(!active||busy||!ledger)return;const token=epoch;setBusy(true);$(errId).textContent='';try{let next;try{next=await op(base,false);}catch(e){if(!['REPEAT_TRANSFER','REPEAT_EVENT'].includes(e.code))throw e;if(!active||token!==epoch||!confirm(e.message+'\n別の実績として登録しますか？'))return;next=await op(base,true);}if(!active||token!==epoch)return;const editedId=draft?.id||eventDraft?.id||exceptionDraft?.id;const anchor=editorAnchor?.closest('.tr-item[data-transfer-id]');const before=anchor?.getBoundingClientRect().top;ledger=next;hideForms();$('trNotice').textContent='保存しました。';render();if(editedId&&Number.isFinite(before)){const after=[...$('trPending').children].find(x=>x.dataset.transferId===editedId);if(after){g.scrollBy({top:after.getBoundingClientRect().top-before,behavior:'instant'});reveal(after.querySelector('.tr-route'));}}}catch(e){if(active&&token===epoch){$(errId).textContent='保存できません：'+e.message;if(e.code==='STALE_LEDGER')$('trReload').hidden=false;}}finally{if(active&&token===epoch)setBusy(false);else busy=false;}}
async function renderMonth(){const token=++monthEpoch;if(!ledger||!active)return;const month=$('trMonth').value;if(!/^\d{4}-\d{2}$/.test(month)||month>today().slice(0,7))return;const asof=month===today().slice(0,7)?today():db.monthEndDate(month);try{const review=await S.balanceReview(asof);if(token!==monthEpoch||!active)return;$('trMonthPending').textContent=`${asof} 時点の未処理額（例外のみ）：${yen(review.pendingTotal)}`;const items=M.monthView(ledger.rows,month,today());$('trMonthRows').replaceChildren(...items.filter(x=>x.pending||x.completedThisMonth).map(x=>{const r=row(x.id);return el('p',`${r.fromLabel} → ${r.toLabel}：${x.pending?'未処理 '+yen(x.pending):'この月に完了'}`);}));const labels={missing:'未入力',carried:'前月以前の繰越',unconfirmed:'未確認','monthly-confirmed':'月次確認済み'};$('trAssets').replaceChildren(...review.assets.map(a=>el('p',`${a.name}：${a.balance===null?'未確認':yen(a.balance)}（${labels[a.status]}）`,'muted')));}catch(e){if(active&&token===monthEpoch)$('trMonthPending').textContent='残高確認を取得できません：'+e.message;}}
function bind(back){$('trBack').onclick=()=>{if(busy)return;if(draft||eventDraft||exceptionDraft||document.querySelector('.tr-detail[open]'))dismissDraft();else back();};$('trReload').onclick=()=>open(repair);$('trNew').onclick=()=>openForm(null,$('trNew'));$('trReuse').onclick=reuse;$('trFormCancel').onclick=$('trEventCancel').onclick=$('trExceptionCancel').onclick=()=>{hideForms(true);refreshDay();};$('trFrom').onchange=$('trTo').onchange=cashCheck;$('trAtmDone').onchange=setAtmDateMode;$('trMonth').onchange=renderMonth;
$('trForm').onsubmit=e=>{e.preventDefault();if(!draft||busy)return;if(!$('trCashConfirmWrap').hidden&&!$('trCashConfirm').checked){$('trFormError').textContent='独立した現金残高であることを確認してください。';return;}const d=draft,input={from:$('trFrom').value,to:$('trTo').value,amount:Number($('trAmount').value),sent:$('trSent').value,memo:$('trMemo').value};const atm=!d.edit&&$('trAtmDone').checked&&bankToWallet(input.from,input.to);
  void mutate((l,confirmRepeat)=>atm
    ?S.add(l,{...input,id:d.id,received:input.sent},{confirmRepeat})
    :d.plan?S.savePlan(l,d.id,input,{edit:d.edit,confirmRepeat}):S.edit(l,d.id,input,{confirmRepeat}),d.base,'trFormError');};
$('trExceptionForm').onsubmit=e=>{e.preventDefault();if(!exceptionDraft||busy)return;const d=exceptionDraft,input={received:Number($('trActualReceived').value),returned:Number($('trActualReturned').value),date:$('trActualDate').value};void mutate(l=>S.correctPlan(l,d.id,input),d.base,'trExceptionError');};
$('trEventForm').onsubmit=e=>{e.preventDefault();if(!eventDraft||busy)return;const d=eventDraft,input={id:d.eventId,type:$('trEventType').value,date:$('trEventDate').value,amount:Number($('trEventAmount').value)};void mutate((l,confirmRepeat)=>S.saveEvent(l,d.id,input,{edit:d.edit,confirmRepeat}),d.base,'trEventError');};}
H.TransferUI={store:S,open,close,bind,isBusy:()=>busy,isEditing:()=>!!(draft||eventDraft||exceptionDraft||document.querySelector('.tr-detail[open]')),dismissDraft};})(globalThis);
