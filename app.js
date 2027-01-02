(function(global){
'use strict';
const HAM=global.HAM, DB=HAM.DB, A=HAM.Analysis, DC=HAM.DCard;
const $=id=>document.getElementById(id);
const $$=sel=>[...document.querySelectorAll(sel)];
const n=v=>Number(v)||0;
/* Money is shown with separators; IndexedDB continues to store integer numbers. */
function formatAmount(value){
  if(value==null||value==='')return '';
  const raw=String(value);
  return /^\d+$/.test(raw)?raw.replace(/\B(?=(\d{3})+(?!\d))/g,','):raw;
}
function formatSignedAmount(value){
  return value<0?'-'+formatAmount(Math.abs(value)):formatAmount(value);
}
function parseAmount(value){
  const raw=String(value??'').trim();
  if(!/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(raw))return NaN;
  const result=Number(raw.replace(/,/g,''));
  return Number.isSafeInteger(result)&&result>=0?result:NaN;
}
function formatAmountInput(input){
  if(!input||input.isComposing)return;
  const raw=input.value;
  if(!/^[\d,]*$/.test(raw)||!raw)return;
  const formatted=formatAmount(raw.replace(/,/g,''));
  if(formatted===raw)return;
  const start=input.selectionStart,end=input.selectionEnd;
  const before=pos=>(raw.slice(0,pos).match(/\d/g)||[]).length;
  const locate=count=>{
    if(!count)return 0;
    let n=0;
    for(let i=0;i<formatted.length;i++){
      if(/\d/.test(formatted[i]))n++;
      if(n===count)return i+1;
    }
    return formatted.length;
  };
  input.value=formatted;
  if(start!=null&&end!=null&&typeof input.setSelectionRange==='function'){
    input.setSelectionRange(locate(before(start)),locate(before(end)));
  }
}
function setupAmountInput(input,onEdit){
  input.addEventListener('compositionstart',()=>{input.isComposing=true;});
  input.addEventListener('input',()=>{formatAmountInput(input);if(onEdit)onEdit();});
  input.addEventListener('compositionend',()=>{input.isComposing=false;formatAmountInput(input);if(onEdit)onEdit();});
}

const categories=['未分類','食費','日用品','衣料費','交通費','医療','教育費','サブスク','交際費','通信・光熱費','家電','美容費','娯楽費','趣味費','漫画・本','リフレッシュ費','仕送り','洗濯','貸本','家賃','その他'];
const mealOptions=[['','未分類'],['breakfast','朝'],['lunch','昼'],['dinner','夜'],['snack','間食・飲料'],['other','その他']];
let selectedMonth=DB.currentMonth();
let preparedCsv=null;
let csvImportInProgress=false;
let csvReviewMode='attention';
let csvReviewSearch='';
const CSV_DRAFT_KEY='dcardCsvDraft';
let csvDraftSaveChain=Promise.resolve();
let csvDraftGeneration=0;
let csvDraftSaveTimer=null;
let toastTimer=null;
let currentScreen='home';
let currentPanel=null;
let historyReady=false;
const ACTIVE_TAB_SESSION_KEY='ham-active-tab-v1';
const MAIN_TABS=new Set(['home','input','monthend','history','correction','data','pet','profile','transfer']);
let monthEndWriteQueue=Promise.resolve();
let assetBreakdownMode='compact';
let assetBreakdownRequestId=0;
let activeAssetBreakdownKind=null;
const BREAKDOWN_MODE_KEY='ham-asset-breakdown-mode-v1';
const LOCK_KEY='ham-app-lock-v1';
const LOCK_ITERATIONS=150000;
const LOCK_SESSION_KEY='ham-lock-session-v1';
const LOCK_IDLE_MS=15*60*1000;
let unlockFailures=0,unlockDelayUntil=0,lockIdleTimer=null,lastRecordedActivity=0;

function toast(msg){const t=$('toast');t.textContent=msg;t.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('show'),2200);}
function formatYen(v){return A.formatYen(v);}
function dateForSelected(){const today=DB.ymd();return today.startsWith(selectedMonth)?today:DB.monthEndDate(selectedMonth);}
function resetInputToCurrentMonth(){
  selectedMonth=DB.currentMonth();
  $('globalMonth').value=selectedMonth;
  const today=DB.ymd();
  for(const id of ['cashDate','incomeDate','rentDate','advanceDate'])$(id).value=today;
}
function confirmNonCurrentEntry(date){
  const month=DB.monthOfDate(date);
  if(month===DB.currentMonth())return true;
  return confirm(`入力日が当月ではありません（${monthLabel(month)}）。\nこの日付で登録しますか？`);
}
function monthLabel(m){const [y,mo]=m.split('-');return `${y}年${Number(mo)}月`;}
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function selectOptions(values,current=''){return values.map(v=>{const [value,label]=Array.isArray(v)?v:[v,v];return `<option value="${esc(value)}" ${String(value)===String(current)?'selected':''}>${esc(label)}</option>`}).join('');}

// Keep the active main tab across a same-tab reload without altering the household DB.
function rememberActiveTab(name){
  if(!MAIN_TABS.has(name))return;
  try{sessionStorage.setItem(ACTIVE_TAB_SESSION_KEY,name);}catch(err){/* storage may be blocked */ }
}
function readRefreshTab(){
  let name=history.state?.hamNav==='screen'?history.state.screen:null;
  if(!MAIN_TABS.has(name)){
    try{name=sessionStorage.getItem(ACTIVE_TAB_SESSION_KEY);}catch(err){name=null;}
  }
  if(!MAIN_TABS.has(name)||(name==='pet'&&!HAM.PetGame?.isEnabled()))return 'home';
  return name;
}
async function showScreen(name,{push=true,panel=null,replace=false,correctionReturn=null}={}){
  if(name==='pet'&&!HAM.PetGame?.isEnabled())name='home';
  if(currentScreen==='correction'&&!confirmDiscardCorrection()){
    if(!push&&historyReady)history.pushState({hamNav:'screen',screen:'correction',panel:null,repairNav:RepairUI.snapshot()},'',location.href);
    return false;
  }
  if(currentScreen==='monthend' && !(await flushMonthEndEdits())){
    if(!push&&historyReady)history.pushState({hamNav:'screen',screen:currentScreen,panel:currentPanel},'',location.href);
    return false;
  }
  if(replace&&(!history.state?.manageMenu||document.body.classList.contains('app-locked')))return false;
  if($('receiptOCRDialog').open&&(name!=='input'||panel!=='cash'))dismissReceiptOCR();
  if(name==='input'&&currentScreen!=='input'&&push)resetInputToCurrentMonth();
  const replacingYari=push&&history.state?.yariPanel===true;
  if(name!=='home'||replacingYari){HAM.Yarikuri.close();assetBreakdownRequestId++;closeInlineBreakdown();if($('assetBreakdownDialog').open)$('assetBreakdownDialog').close();}
  if(currentScreen==='transfer'&&(name!=='transfer'||(panel||null)!==currentPanel)){if(HAM.TransferUI.isBusy()){if(!push&&historyReady)history.pushState({hamNav:'screen',screen:'transfer',panel:currentPanel},'',location.href);return false;}HAM.TransferUI.close();}
  if(currentScreen==='data'&&name!=='data'){if(transferRestoreBusy){if(!push&&historyReady)history.pushState({hamNav:'screen',screen:'data',panel:null},'',location.href);return false;}clearTransferRestore();}
  const correctionTransition=currentScreen!==name&&(currentScreen==='correction'||name==='correction');
  const enteringCorrection=correctionTransition&&name==='correction';
  if(enteringCorrection){
    if(push&&historyReady&&history.state?.screen===currentScreen){
      history.replaceState({...history.state,correctionReturn:{month:selectedMonth,y:window.scrollY}},'',location.href);
    }
    RepairUI.reset();
  }
  if(currentScreen!==name)cancelSwipeAnchor();
  if(currentScreen==='history'&&name!=='history'&&pendingAnalysisMonth)$('globalMonth').value=selectedMonth;
  // Transfer mode switches start at the heading before asynchronous reads or layout changes.
  if(name==='transfer'&&(currentScreen!==name||(panel||null)!==currentPanel))window.scrollTo({top:0,behavior:'instant'});
  currentScreen=name;
  rememberActiveTab(name);
  currentPanel=name==='input'?panel:name==='transfer'&&panel==='transfer-repair'?panel:null;
  $$('.screen').forEach(x=>x.classList.toggle('active',x.dataset.screen===name));
  updateNavSelection(name);
  $$('.input-panel').forEach(x=>x.classList.add('hidden'));
  if(currentPanel){
    const p=$(`input-${currentPanel}`);
    if(p)p.classList.remove('hidden');
  }
  if(name!=='data'&&$('lockRecoveryNotice')&&!$('lockRecoveryNotice').classList.contains('hidden'))clearVisibleRecovery();
  if(correctionTransition&&name!=='transfer'&&(push||enteringCorrection)){
    window.scrollTo({top:0,behavior:'instant'});
  }
  const returningToOrigin=correctionTransition&&name!=='transfer'&&correctionReturn?.month===selectedMonth;
  if(returningToOrigin)window.scrollTo({top:correctionReturn.y,behavior:'instant'});
  if(currentPanel==='cash'){$('manualExpenseError').textContent='';await applyManualPaymentDefault();$('cashAmount').focus();}
  if(currentPanel==='cash-presets')await openCashPresetEditor();
  if(currentPanel==='advance')renderOutstanding();
  let screenRender;
  if(name==='home')screenRender=renderHome();
  if(name==='monthend')screenRender=renderMonthEnd();
  if(name==='history'&&pendingAnalysisMonth?.target!==selectedMonth)screenRender=renderHistory();
  if(name==='correction')await renderCorrections();
  if(name==='data')screenRender=renderData();
  if(name==='profile'){ $('profileSaved').textContent='';await openHouseholdProfile();window.scrollTo(0,0);}
  if(name==='transfer'){await HAM.TransferUI.open(currentPanel==='transfer-repair');}
  if(returningToOrigin){
    await screenRender;
    // Reapply after the browser's history restoration if render changed the scrollable height.
    await new Promise(resolve=>requestAnimationFrame(resolve));
    if(currentScreen===name&&history.state?.screen===name&&selectedMonth===correctionReturn.month&&
        Math.abs(window.scrollY-correctionReturn.y)>1){
      window.scrollTo({top:correctionReturn.y,behavior:'instant'});
    }
  }
  HAM.PetGame?.onScreen(name);
  if(push&&historyReady) history[(replace||replacingYari)?'replaceState':'pushState']({hamNav:'screen',screen:currentScreen,panel:currentPanel},'',location.href);
  return true;
}
function openInputPanel(name,{push=true}={}){
  const panel=$(`input-${name}`)?name:null;
  showScreen('input',{push,panel});
}
let manageMenuBusy=false,manageMenuDismissed=false;
function updateNavSelection(name){
  $$('[data-nav]').forEach(x=>{const active=x.dataset.nav===name;x.classList.toggle('active',active);if(active)x.setAttribute('aria-current','page');else x.removeAttribute('aria-current');});
  const button=$('manageNav');const active=name==='monthend'||name==='data'||name==='profile';button.classList.toggle('active',active);if(active)button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');
}
function displayManageMenu(){
  if(document.body.classList.contains('app-locked')||$('manageMenu').open)return;
  cancelSwipeAnchor();
  $('manageMenu').showModal();$('manageNav').setAttribute('aria-expanded','true');
}
function hideManageMenu(){
  if($('manageMenu').open)$('manageMenu').close();
  $('manageNav').setAttribute('aria-expanded','false');
}
function openManageMenu(){
  if(manageMenuBusy||manageMenuDismissed||!historyReady||history.state?.manageMenu||$('manageMenu').open||document.body.classList.contains('app-locked'))return;
  const replacingYari=history.state?.yariPanel===true;if(replacingYari)HAM.Yarikuri.close();
  history[replacingYari?'replaceState':'pushState']({hamNav:'screen',screen:currentScreen,panel:currentPanel,manageMenu:true,...(currentScreen==='correction'?{repairNav:RepairUI.snapshot()}: {})},'',location.href);
  displayManageMenu();
}
function dismissManageMenu(){
  if(!$('manageMenu').open||manageMenuBusy)return;
  manageMenuDismissed=true;hideManageMenu();
  if(history.state?.manageMenu)history.back();else manageMenuDismissed=false;
}
async function navigateManageMenu(name){
  if(manageMenuBusy||!$('manageMenu').open||document.body.classList.contains('app-locked'))return;
  if(name===currentScreen){dismissManageMenu();return;}
  manageMenuBusy=true;
  try{
    const ok=await showScreen(name,{replace:true});
    if(ok)hideManageMenu();
  }finally{manageMenuBusy=false;}
}
function setupNavigationHistory(initialScreen='home'){
  // Reload preserves the existing history entry, so Android Back still reaches
  // the actual previous in-app screen rather than an extra exit confirmation.
  if(history.state?.hamNav==='screen'){
    history.replaceState({hamNav:'screen',screen:initialScreen,panel:null,...(history.state.manageMenu?{manageMenu:true}:{})},'',location.href);
  }else{
    history.replaceState({hamNav:'exit-guard'},'',location.href);
    history.pushState({hamNav:'screen',screen:initialScreen,panel:null},'',location.href);
  }
  historyReady=true;
  window.addEventListener('popstate',async e=>{
    resetReceiptOCRClose();
    const st=e.state;
    if(st?.screen==='input'&&st.panel==='cash'&&currentScreen==='input'&&currentPanel==='cash'){
      if(st.receiptOCR){openReceiptOCR(false);return;}
      if($('receiptOCRDialog').open){dismissReceiptOCR();return;}
    }
    if(currentScreen==='transfer'&&st?.hamNav==='screen'&&(st.screen!=='transfer'||(st.panel||null)!==currentPanel)&&HAM.TransferUI.isEditing()&&!HAM.TransferUI.isBusy()){HAM.TransferUI.dismissDraft();history.pushState({hamNav:'screen',screen:'transfer',panel:currentPanel},'',location.href);return;}
    if(st?.hamNav==='screen'){
      if(st.screen==='home'&&currentScreen==='home'&&!st.manageMenu&&!$('manageMenu').open){
        if(st.yariPanel){HAM.Yarikuri.restorePanel(st.yariMonth===selectedMonth,st.yariPanelKind);return;}
        if(HAM.Yarikuri.panelOpen()){HAM.Yarikuri.close();return;}
      }
      const wasMenu=$('manageMenu').open||$('manageNav').getAttribute('aria-expanded')==='true';
      hideManageMenu();
      if(st.screen===currentScreen&&(st.panel||null)===currentPanel&&(wasMenu||st.manageMenu||manageMenuDismissed)){
        manageMenuDismissed=false;if(st.manageMenu)displayManageMenu();return;
      }
      manageMenuDismissed=false;
      const correctionReturn=currentScreen==='correction'&&st.screen!=='correction'?st.correctionReturn:null;
      const ok=await showScreen(st.screen||'home',{push:false,panel:st.panel||null,correctionReturn});
      if(ok&&st.screen==='correction')await RepairUI.select(st.repairNav||{mode:'menu'},{restore:true,scroll:false});if(ok&&st.manageMenu)displayManageMenu();
      return;
    }
    if(st?.hamNav==='exit-guard'){
      if(currentScreen==='monthend'&&!(await flushMonthEndEdits())){
        history.pushState({hamNav:'screen',screen:currentScreen,panel:currentPanel},'',location.href);
        return;
      }
      if(currentScreen==='correction'&&!confirmDiscardCorrection()){history.pushState({hamNav:'screen',screen:'correction',panel:null,repairNav:RepairUI.snapshot()},'',location.href);return;}
      const exit=confirm('家計・資産管理を終了しますか？');
      if(exit){
        historyReady=false;
        history.back();
      }else{
        showScreen('home',{push:false});
        history.pushState({hamNav:'screen',screen:'home',panel:null},'',location.href);
      }
    }
  });
}
function fillCategorySelect(el,current='未分類'){el.innerHTML=selectOptions(categories,current);}
function fillMealSelect(el,current=''){el.innerHTML=selectOptions(mealOptions,current);}

async function renderHomeBankDelta(summary){
  const info=await A.bankBalanceDelta(selectedMonth);
  const el=$('homeBankDelta');
  if(!info.available){el.innerHTML='<p class="muted">'+esc(info.reason)+'</p>';return;}
  const balanceDiff=info.delta-summary.saving;
  el.innerHTML='<div class="metric-grid">'+
    metric('銀行預金の増減',info.delta,'',info.delta>=0?'good':'warn')+
    metric('登録済み家計収支',summary.saving,'')+
    '</div><p class="muted">差額（銀行増減 − 家計収支）：'+esc(A.formatSigned(balanceDiff))+'。口座間・証券への移動、現金引き出し、未登録の入出金などが影響します。</p>';
}
function bankReferenceNote(bank){
  const notes=[];
  if(bank.adjustment)notes.push('給与・賞与 '+A.formatSigned(bank.adjustment)+' を参考加算。引き落とし等は月末の実残高確認時に反映します。');
  if(bank.held)notes.push('給与・賞与 '+formatYen(bank.held)+' は入金先・確認時点が特定できないため二重計上防止のため加算保留中です。');
  if(bank.transferAdjustment)notes.push('確認後のATM出金 '+A.formatSigned(bank.transferAdjustment)+' を銀行の参考残高に反映しています。');
  if(bank.transferHeld)notes.push('銀行残高との重複を避けるため、ATM出金 '+formatYen(bank.transferHeld)+' を総資産・流動資産の合計から一時的に差し引いています。');
  if(bank.missing)notes.push('未確認の銀行残高があります。');
  return notes.join(' ');
}
// Read-only reference: coherent evidence, no writes or changes to official cashflow/targets.
async function pendingMonthlyMarkup(month){
  try{
    if(month>DB.currentMonth()||!await DB.get('settings',DCardPendingStore.KEY))return '';
    const evidence=await DB.householdEvidence(),setting=evidence.settings.find(x=>x.key===DCardPendingStore.KEY);
    if(!setting||month>DB.currentMonth()||profilePolicyAt(profileNormalize(evidence.settings.find(x=>x.key===PROFILE_KEY)?.value),month).mode!=='dcard')return '';
    const r=DCardPendingView.monthlyReference(DCardPendingStore,setting.value,evidence.cardImports,evidence.transactions.filter(t=>t.month===month),month,DB.ymd(),A.effExpense);
    if(!r)return '';
    const msg=r.blocked?(r.ambiguous?'カード系手入力明細との重複の可能性があるため、参考合算を保留しています。':'重複候補・請求月不明の明細があるため、参考合算を保留しています。'):'途中CSVは立替・臨時支出等の区分が未調整です。未取得明細もあります。';
    return `<div class="alert" data-pending-month="${esc(month)}"><h3>${esc(monthLabel(month))}の支出把握額（参考）</h3><div class="status-row"><span>登録済み実支出</span><strong>${formatYen(r.registered)}</strong></div><div class="status-row"><span>途中CSV利用額</span><strong>${r.pending==null?'合算保留':formatYen(r.pending)}</strong></div><div class="status-row"><strong>支出把握額（参考）</strong><strong>${r.total==null?'算定保留':formatYen(r.total)}</strong></div><p class="finance-note">${esc(msg)} 登録済み実支出には家賃なども含むため、やりくり速報とは集計範囲が異なります。正式収支・貯蓄・生活費目標・月末確定には加算しません。</p></div>`;
  }catch(e){console.warn('途中CSV参考表示失敗',e);return '<p class="finance-note">途中CSVの参考値を確認できません。正式集計には影響ありません。</p>';}
}
let pendingHomeRequest=0;
async function renderPendingMonthlyHome(month){const req=++pendingHomeRequest;$('pendingMonthlyHome').replaceChildren();const html=await pendingMonthlyMarkup(month);if(req===pendingHomeRequest&&currentScreen==='home'&&selectedMonth===month)$('pendingMonthlyHome').innerHTML=html;}
async function renderHome(){
  const referenceMonth=selectedMonth;await renderPendingMonthlyHome(referenceMonth);
  await renderHomeAlerts();
  await HAM.Yarikuri.render(selectedMonth);
  const cur=await A.summary(selectedMonth),prev=await A.summary(DB.prevMonth(selectedMonth));
  const monthStatus=await DB.getMonthStatus(selectedMonth);
  const isCurrent=selectedMonth===DB.currentMonth()&&!monthStatus?.completedAt;
  const awaitingSalary=isCurrent&&!A.hasReceivedSalary(selectedMonth,cur.transactions);
  $('homeMonthlySummary').classList.toggle('home-current-metrics',awaitingSalary);
  if(awaitingSalary){
    // The comparison is historical spending, NOT a manually approved budget.
    const outlook=await A.spendingOutlook(selectedMonth);
    const hasBaseline=outlook.baseline!=null;
    const remaining=hasBaseline?Math.round(outlook.baseline-cur.normal):null;
    const remainingLabel=remaining==null?'比較可能な過去3か月平均が不足':remaining<0?'過去3か月平均を'+formatYen(-remaining)+'超過':'過去3か月平均まで'+formatYen(remaining);
    $('homeMonthlySummary').innerHTML=[
      metric('通常支出（登録済み）',cur.normal,''),
      metric('臨時支出（登録済み）',cur.temporary,''),
      metric('実収入（登録済み）',cur.income,''),
      '<div class="metric home-benchmark"><div class="label">通常支出の比較目安</div>'+
        '<div class="value '+(remaining!=null&&remaining<0?'warn':'')+'">'+esc(remainingLabel)+'</div>'+
        '<div class="home-benchmark-note">過去3か月の実績平均との比較。予算上限や使える残高ではありません。</div></div>'
    ].join('');
    $('homeBalanceNote').innerHTML='<span class="home-net-label">登録済みの家計収支</span> <strong class="home-net-value">'+esc(formatYen(cur.saving))+'</strong>'+
      '<span class="home-net-explain">収入の入金・登録前はマイナスになり得ます。月途中の家計評価ではなく、入金後や月末に改めて確認してください。'+
      (cur.income===0?' 現時点で収入の登録はありません。':'')+
      'カードの未取込期間がある場合、支出も途中集計です。</span>';
  }else{
    $('homeMonthlySummary').innerHTML=[
      metric('実収入',cur.income,A.formatSigned(cur.income-prev.income)),
      metric('通常支出',cur.normal,A.formatSigned(cur.normal-prev.normal),cur.normal<=prev.normal?'good':'warn'),
      metric('臨時支出',cur.temporary,''),
      metric('対象月の収支',cur.saving,A.formatSigned(cur.saving-prev.saving),cur.saving>=prev.saving?'good':'warn')
    ].join('');
    $('homeBalanceNote').textContent=monthStatus?.completedAt?'登録済みの収入・支出による集計（更新完了月）':isCurrent?'暫定（給与登録済み・支出は途中集計。前月比は前月全体との差です）':'暫定（登録済みの収入・支出による集計）';
  }
  await renderProfileGoalComparison(cur,monthStatus);
  renderExpenseDonut(cur.categories);
  await renderHomeBankDelta(cur);
  const points=await A.pointTotal(selectedMonth),adv=(await A.outstandingAdvances()).reduce((s,x)=>s+x.outstanding,0);const plans=await A.paymentPlansUpcoming();const reserved=plans.reduce((s,x)=>s+n(x.reservedAmount),0);
  const wallet=cur.assets.rows.find(x=>x.account.id==='cash-wallet');
  const walletValue=wallet?.liveCash?.value??(wallet?.snapshot?wallet.value:null);
  const walletText=walletValue==null?'未登録':formatYen(walletValue);
  const walletDetail=walletValue==null?'月末更新で残高を登録':wallet?.liveCash?.transferAdjustment
    ?'推定残高・ATM出金 '+A.formatSigned(wallet.liveCash.transferAdjustment)
    :wallet?.liveCash?.isEstimated?'推定残高・現金取引を反映':'最終確認残高';
  const pointText=points.rows.some(x=>x.snapshot)?points.total.toLocaleString('ja-JP')+' pt':'未登録';
  const homeAssets=A.homeAssetSummary(selectedMonth,cur.assets,cur.transactions),bank=homeAssets.bank;
  const assetNotes=[bankReferenceNote(bank),wallet?.liveCash?.transfers?.unavailable
    ?'移動記録を読み込めないため、ATM出金の推定反映を保留しています。':''].filter(Boolean).join(' ');
  const estimatedBank=!!(bank.adjustment||bank.transferAdjustment);
  const estimated=!!(estimatedBank||bank.transferHeld||wallet?.liveCash?.transferAdjustment);
  const bankLabel=estimatedBank?'銀行預金（参考）':bank.missing?'銀行預金（登録分）':'銀行預金';
  const bankDetail=bank.transferAdjustment?'ATM出金 '+A.formatSigned(bank.transferAdjustment)
    :bank.adjustment?'給与・賞与 '+A.formatSigned(bank.adjustment):bank.held?'自動加算保留':'最終確認残高';
  const totalDetail=bank.transferHeld?'ATM出金の重複分を調整'
    :estimated?(bank.adjustment?'給与・賞与を反映':'ATM出金を反映'):A.formatSigned(cur.assets.total-prev.assets.total);
  const pendingTransfers=wallet?.liveCash?.transfers?.pending.length||0;
  $('homeAssetSummary').innerHTML=[metric('財布現金',walletText,walletDetail,'','wallet'),metric('ポイント合計',pointText,points.rows.some(x=>!x.snapshot)?'未登録のポイントあり':'','','points'),metric(bankLabel,bank.hasBalance?bank.value:'未登録',bankDetail,'','bank'),metric(estimated?'総資産（参考）':'総資産',homeAssets.total,totalDetail,estimated?'':cur.assets.total>=prev.assets.total?'good':'warn','total'),metric(estimated?'流動資産（参考）':'流動資産',homeAssets.liquid,'','','liquid'),metric('支払確保済',reserved,'','','reserved')].join('')+(adv?'<p class="muted">未回収立替 '+formatYen(adv)+'</p>':'')+(assetNotes?'<p class="muted" style="grid-column:1/-1">'+esc(assetNotes)+'</p>':'')+(pendingTransfers?'<button type="button" data-wallet-transfer-review style="grid-column:1/-1">財布へのATM出金を確認（'+pendingTransfers+'件）</button>':'');
  if(newStartMonth&&!cur.assets.rows.some(r=>r.snapshot)){for(const id of ['total','liquid']){const node=$('homeAssetSummary').querySelector(`[data-asset-breakdown="${id}"] .value`);if(node){node.textContent='未登録';node.parentElement.querySelector('.delta')?.remove();}}}
  await renderHomeReviewOrInsights();
  const up=plans.slice(0,4);$('homePayments').innerHTML=up.length?up.map(p=>`<div class="status-row"><div><strong>${esc(p.name)}</strong><div class="status-meta">${esc(p.dueDate||'日付未設定')}</div></div><div>${formatYen(p.amount)}</div></div>`).join(''):'<p class="muted">登録済みの支払予定はありません。</p>';
}
/* Read-only SVG/HTML summaries. All money values come from existing Analysis.summary. */
const CHART_PALETTE=['#60a5fa','#fbbf24','#34d399','#a78bfa','#fb7185','#94a3b8'];
function chartColor(index){return CHART_PALETTE[index%CHART_PALETTE.length];}
function renderExpenseDonut(categories){
  const rows=Object.entries(categories||{}).filter(([,v])=>Number.isFinite(v)&&v>0).sort((a,b)=>b[1]-a[1]);
  const total=rows.reduce((sum,[,v])=>sum+v,0);
  if(!total){
    $('homeExpenseDonut').innerHTML='<p class="muted">この月の支出内訳データはありません。</p>';
    return;
  }
  const top=rows.slice(0,5);
  const other=rows.slice(5).reduce((sum,[,v])=>sum+v,0);
  if(other>0)top.push(['その他（複数カテゴリ）',other]);
  let cumulative=0;
  const circles=top.map(([label,value],i)=>{
    const share=value/total;
    const circle=`<circle r="42" cx="50" cy="50" fill="none" stroke="${chartColor(i)}" stroke-width="16" stroke-dasharray="${share*263.8938} 263.8938" stroke-dashoffset="${-cumulative*263.8938}" transform="rotate(-90 50 50)"><title>${esc(label)} ${formatYen(value)}</title></circle>`;
    cumulative+=share;
    return circle;
  }).join('');
  const legend=top.map(([label,value],i)=>`<div class="donut-legend-row"><i style="background:${chartColor(i)}" aria-hidden="true"></i><span>${esc(label)}</span><strong>${formatYen(value)}</strong><span class="donut-percent">${(100*value/total).toFixed(1)}%</span></div>`).join('');
  const hasNegative=Object.values(categories||{}).some(v=>v<0);
  $('homeExpenseDonut').innerHTML=`<div class="donut-layout"><div class="donut-figure"><svg viewBox="0 0 100 100" role="img" aria-label="支出カテゴリの構成比。合計 ${esc(formatYen(total))}"><circle r="42" cx="50" cy="50" fill="none" stroke="var(--line)" stroke-width="16"></circle>${circles}<text x="50" y="47" text-anchor="middle" class="donut-center-label">カテゴリ別</text><text x="50" y="60" text-anchor="middle" class="donut-center-total">100%</text></svg></div><div class="donut-legend">${legend}</div></div>${hasNegative?'<p class="finance-note">返金などで差引がマイナスとなったカテゴリは構成比の対象外です。</p>':''}<p class="finance-note">登録済みのプラスの支出をカテゴリ別に表示しています。立替の他人負担分は含みません。</p>`;
}
function renderMonthlyCashflow(summaries,lookup=$){
  const rows=[...summaries].reverse();
  const max=Math.max(1,...rows.flatMap(x=>[x.income,x.expense]).filter(Number.isFinite));
  const html=rows.map(x=>`<div class="cashflow-month"><div class="cashflow-month-label">${esc(monthLabel(x.month))}</div><div class="cashflow-bar-row"><span>収入</span><div class="cashflow-track"><div class="cashflow-fill income" style="width:${Math.max(0,Math.min(100,x.income/max*100))}%"></div></div><strong>${formatYen(x.income)}</strong></div><div class="cashflow-bar-row"><span>支出</span><div class="cashflow-track"><div class="cashflow-fill expense" style="width:${Math.max(0,Math.min(100,x.expense/max*100))}%"></div></div><strong>${formatYen(x.expense)}</strong></div></div>`).join('');
  lookup('historyCashflowChart').innerHTML=html+'<p class="finance-note">選択月を含む直近6か月。収入・支出は同じ尺度で比較しています（登録済みデータ）。</p>';
}
function metric(label,value,delta='',tone='',breakdown=''){
  const tag=breakdown?'button':'div';
  const attrs=breakdown?` type="button" class="metric metric-tappable" data-asset-breakdown="${esc(breakdown)}" aria-label="${esc(label)}の内訳を表示"`:' class="metric"';
  return `<${tag}${attrs}><div class="label">${esc(label)}</div><div class="value">${typeof value==='number'?formatYen(value):esc(value)}</div>${delta?`<div class="delta ${tone}">${esc(delta)}</div>`:''}</${tag}>`;
}
function closeInlineBreakdown(){
  activeAssetBreakdownKind=null;
  $('assetBreakdownInline').classList.add('hidden');
  $('assetBreakdownInlineRows').innerHTML='';
}
function readBreakdownMode(){
  try{
    const saved=localStorage.getItem(BREAKDOWN_MODE_KEY);
    return saved==='dialog'?'dialog':'compact';
  }catch(e){console.warn('内訳表示設定を読み込めませんでした。',e);return 'compact';}
}
function saveBreakdownMode(mode){
  try{localStorage.setItem(BREAKDOWN_MODE_KEY,mode);}
  catch(e){console.warn('内訳表示設定を保存できませんでした。',e);}
}
function selectBreakdownMode(mode,{remember=false}={}){

  if(!['compact','dialog'].includes(mode))return;
  assetBreakdownMode=mode;
  if(remember)saveBreakdownMode(mode);
  assetBreakdownRequestId++;
  closeInlineBreakdown();
  if($('assetBreakdownDialog').open)$('assetBreakdownDialog').close();
  $$('[data-breakdown-mode]').forEach(button=>{
    const selected=button.dataset.breakdownMode===mode;
    button.classList.toggle('active',selected);
    button.setAttribute('aria-pressed',String(selected));
  });
}
function breakdownRow(label,value,note='',unit='yen'){
  const amount=unit==='pt'?n(value).toLocaleString('ja-JP')+' pt':formatYen(value);
  return `<div class="breakdown-row"><div><strong>${esc(label)}</strong>${note?`<div class="muted">${esc(note)}</div>`:''}</div><strong class="breakdown-amount">${esc(amount)}</strong></div>`;
}
async function openAssetBreakdown(kind){
  const month=selectedMonth;
  const names={wallet:'財布現金',points:'ポイント合計',bank:'銀行預金',total:'総資産',liquid:'流動資産',reserved:'支払確保済'};
  if(!names[kind])return;
  const requestId=++assetBreakdownRequestId;
  const compact=assetBreakdownMode==='compact';
  const dialog=$('assetBreakdownDialog');
  const title=names[kind]+'の内訳';
  if(compact){
    if(dialog.open)dialog.close();
    $('assetBreakdownInlineTitle').textContent=title;
    $('assetBreakdownInlineMonth').textContent=monthLabel(month);
    $('assetBreakdownInlineRows').innerHTML='<p class="muted">読み込み中...</p>';
    $('assetBreakdownInline').classList.remove('hidden');
  }else{
    closeInlineBreakdown();
    $('assetBreakdownTitle').textContent=title;
    $('assetBreakdownMonth').textContent=monthLabel(month);
    $('assetBreakdownRows').innerHTML='<p class="muted">読み込み中...</p>';
    if(!dialog.open)dialog.showModal();
  }
  activeAssetBreakdownKind=kind;
  updateBreakdownMonthButtons();
  try{
    let rows=[],total=0,unit='yen',foot='',showFoot=false;
    if(kind==='points'){
      const data=await A.pointTotal(month);
      total=data.total;unit='pt';
      rows=data.rows.map(r=>breakdownRow(r.account.name,r.value,r.snapshot?'':'残高未登録','pt'));
      foot='各ポイントの登録残高を合計しています。';
    }else if(kind==='reserved'){
      const plans=await A.paymentPlansUpcoming();
      total=plans.reduce((sum,p)=>sum+n(p.reservedAmount),0);
      rows=plans.filter(p=>n(p.reservedAmount)!==0).map(p=>breakdownRow(p.name,n(p.reservedAmount),p.dueDate||'支払日未設定'));
      foot='支払予定に登録された確保済み金額です。';
    }else{
      const data=A.homeAssetSummary(month,await A.assetSummary(month),await A.monthTransactions(month));
      if(kind==='wallet'){
        const wallet=data.rows.find(r=>r.account.id==='cash-wallet');
        const live=wallet?.liveCash;
        total=wallet?.value||0;
        if(wallet?.snapshot){
          rows=[breakdownRow('最終確認残高',live?.baseValue??wallet.snapshot.value)];
          if(live?.cashAdjustment)rows.push(breakdownRow('確認後の現金取引',live.cashAdjustment));
          if(live?.transferAdjustment)rows.push(breakdownRow('確認後のATM出金',live.transferAdjustment));
        }else rows=[`<p class="muted">財布現金の残高は未登録です。</p>`];
        foot='最終確認残高を基準に、確認後の現金取引とATM出金を反映します。';
      }else{
        const source=kind==='bank'?data.rows.filter(r=>r.account.category==='bank'):kind==='liquid'?data.rows.filter(r=>['bank','cash'].includes(r.account.category)):data.rows;
        total=kind==='bank'?data.bank.value:kind==='liquid'?data.liquid:data.total;
        rows=source.map(r=>breakdownRow(r.account.name,r.value,
          r.bankTransferAdjustment?'確認時 '+formatYen(r.snapshot.value)+' / ATM出金 '+A.formatSigned(r.bankTransferAdjustment)
            :r.snapshot?'':'残高未登録'));
        if(data.bank.adjustment)rows.push(breakdownRow('給与・賞与の参考加算',data.bank.adjustment,'入金先未指定・銀行合計にのみ反映'));
        if(kind!=='bank'&&data.bank.transferHeld)rows.push(breakdownRow('ATM出金の重複防止調整',-data.bank.transferHeld,'銀行残高との前後関係が不明'));
        const note=bankReferenceNote(data.bank);
        showFoot=!!note||kind==='bank';
        foot=(kind==='bank'?'銀行残高は最終確認額を基準に表示します。':kind==='liquid'?'銀行・現金の残高合計です。株式・DC・ポイントは含みません。':'登録された資産残高の合計です。ポイントは含みません。')+(note?' '+note:'');
      }
    }
    if(requestId!==assetBreakdownRequestId||selectedMonth!==month)return;
    if(compact?$('assetBreakdownInline').classList.contains('hidden'):!dialog.open)return;
    const sum=unit==='pt'?total.toLocaleString('ja-JP')+' pt':formatYen(total);
    const body=(rows.length?rows.join(''):'<p class="muted">内訳は登録されていません。</p>')+
      `<div class="breakdown-total"><strong>合計</strong><strong>${esc(sum)}</strong></div>`+
      (compact&&!showFoot?'':`<p class="muted">${esc(foot)}</p>`);
    $(compact?'assetBreakdownInlineRows':'assetBreakdownRows').innerHTML=body;
  }catch(e){
    console.error(e);
    if(requestId===assetBreakdownRequestId)$((compact?'assetBreakdownInlineRows':'assetBreakdownRows')).innerHTML='<p class="muted">内訳を読み込めませんでした。再度お試しください。</p>';
  }
}
async function renderHomeReviewOrInsights(){
  const status=await DB.getMonthStatus(selectedMonth);
  // Past calendar months can be reviewed even when historical month-end
  // completion timestamps were never written. The review marks these provisional.
  const reviewable=selectedMonth<DB.currentMonth()||!!status?.completedAt;
  $('homeReviewCard').classList.toggle('hidden',!reviewable);
  $('homeInsightCard').classList.toggle('hidden',reviewable);
  if(reviewable){await renderHomeMonthlyReview();return;}
  $('homeInsightHeading').textContent=selectedMonth===DB.currentMonth()?'月途中の参考情報・月末見通し':'対象月の途中経過';
  await renderHomeSpendingInsights();
}
async function renderHomeMonthlyReview(){
  const r=await A.monthlyReview(selectedMonth);
  const yen=n=>formatYen(Math.round(n));
  const signed=n=>A.formatSigned(Math.round(n));
  const trend=(label,value)=>`<div class="review-compare"><span>${esc(label)}</span><strong>${esc(signed(value))}</strong></div>`;
  const categories=r.topCategories.map(x=>`<div class="review-category">
    <span>${esc(x.category)}</span><strong>${yen(x.amount)} <small>${(x.share*100).toFixed(1)}%</small></strong>
  </div>`).join('');
  const comparison=r.normalAverage===null
    ?'<p class="muted">比較できる過去月が3か月未満のため、平均比較は表示しません。</p>'
    :`<div class="review-compare"><span>通常支出：過去3か月平均</span><strong>${yen(r.normalAverage)}</strong></div>
    ${trend('通常支出の平均との差',r.normalDelta)}
    <p class="outlook-small">比較対象：${esc(r.sampleMonths.map(monthLabel).join('・'))}</p>`;
  const changes=[
    ...r.categoryIncreases.map(x=>`<div class="review-category"><span>${esc(x.category)}：過去平均より増加</span><strong>+${yen(x.diff)}</strong></div>`),
    ...r.categoryDecreases.map(x=>`<div class="review-category"><span>${esc(x.category)}：過去平均より減少</span><strong>−${yen(-x.diff)}</strong></div>`)
  ].join('');
  const leadingCategory=r.topCategories[0];
  const overview=`<p class="review-overview">${r.saving>=0
    ?'登録済みの家計収支は'+yen(r.saving)+'のプラスです。'
    :'登録済みの家計収支は'+yen(-r.saving)+'のマイナスです。'}
    ${leadingCategory?'支出で最も大きいのは'+esc(leadingCategory.category)+'（'+yen(leadingCategory.amount)+'）です。':''}
    ${r.normalDelta===null?'':'通常支出は過去3比較月の平均より'+(r.normalDelta>0?yen(r.normalDelta)+'多い':r.normalDelta<0?yen(-r.normalDelta)+'少ない':'同水準')+'登録額です。'}</p>`;
  const qualityWarnings=[
    r.profile?.mode==='manual'?(!r.profile.proof?'月の登録内容が未確認です':null):!r.csvComplete?'dカードの必要な請求期間が揃っていません':null,
    ...(r.profile?.blockers||[]),
    r.unclassified?'自己負担の未分類が'+r.unclassified+'件あります':null
  ].filter(Boolean);
  const quality=r.provisional
    ?`<p class="review-quality"><strong>暫定振り返り</strong>：${esc(qualityWarnings.join('／'))}。登録済みデータによる集計です。</p>`
    :!r.completed
      ?'<p class="outlook-small">月末更新の完了操作は未完了です。対象月の充足条件と分類を確認できた登録データから振り返ります。未登録の支出までは保証しません。</p>'
      :`<p class="outlook-small">月末更新済み・${r.profile?.mode==='manual'?'登録内容を確認済み':'カードの必要な請求期間を確認済み'}。登録されていない支出まで保証するものではありません。</p>`;
  $('homeReviewContent').innerHTML=quality+overview+
    `<div class="review-metrics">
      <div><span>収入</span><strong>${yen(r.income)}</strong></div>
      <div><span>支出</span><strong>${yen(r.expense)}</strong></div>
      <div><span>収支</span><strong>${signed(r.saving)}</strong></div>
    </div>
    <div class="review-section">
      <h3>家計全体</h3>
      <div class="review-compare"><span>通常支出</span><strong>${yen(r.normal)}</strong></div>
      <div class="review-compare"><span>臨時支出</span><strong>${yen(r.temporary)}</strong></div>
      ${r.previousAvailable?trend('前月比：支出',r.expenseDelta)+trend('前月比：収支',r.savingDelta):'<p class="outlook-small">前月の家計取引がないため、前月比は表示しません。</p>'}
      ${comparison}
    </div>
    <div class="review-section">
      <h3>支出の主な内訳</h3>${categories||'<p class="muted">支出の登録がありません。</p>'}
    </div>
    ${changes?`<div class="review-section"><h3>前の月々と比べて変わった費目</h3>${changes}
      <p class="outlook-small">登録済みの月額と過去3比較月の月額平均による差です。支払日では判定せず、必要性や使いすぎを自動判断しません。</p></div>`:''}
    <div class="review-section"><h3>資産との関係</h3>
      ${r.bankDelta===null?`<p class="muted">${esc(r.bankDeltaReason||'銀行残高を比較できません。')}</p>`
      :`<div class="review-compare"><span>銀行預金の前月比</span><strong>${signed(r.bankDelta)}</strong></div>
       ${trend('銀行増減 − 家計収支',r.bankDelta-r.saving)}`}
      <p class="outlook-small">銀行増減には内部資金移動も含まれます。評価額の変動や総資産の増減と、家計収支を混同しないでください。</p>
    </div>`;
}
async function renderHomeSpendingInsights(){
  const outlook=await A.spendingOutlook(selectedMonth);
  const findings=await A.insights(selectedMonth);
  const root=$('homeInsights');
  if(outlook.baseline==null){
    root.innerHTML='<p class="muted">'+esc(outlook.reason||'比較できる過去のデータが不足しています。')+'</p>';
    return;
  }
  const yen=n=>formatYen(Math.round(n));
  const gap=outlook.actual-outlook.baseline;
  const alreadyOver=gap>0;
  const hasForecast=outlook.isCurrent&&outlook.forecast!=null;
  const estimateGap=hasForecast?outlook.forecast-outlook.baseline:null;
  const estimateTone=outlook.coveredToDate&&estimateGap>0?'warn':'neutral';
  const direction=estimateGap>0?'高い':estimateGap<0?'低い':'ほぼ同じ';
  const difference=estimateGap===0?'平均とほぼ同じ':('平均より約'+yen(Math.abs(estimateGap))+' '+direction);
  const baselineCard=`<div class="outlook-metrics">
      <div class="outlook-metric"><div class="outlook-label">過去3か月平均</div><strong>${yen(outlook.baseline)}</strong></div>
      <div class="outlook-metric"><div class="outlook-label">${outlook.isCurrent?'今月':'対象月'}の登録額</div><strong>${yen(outlook.actual)}</strong></div>
    </div>`;
  const currentNote=`<p class="outlook-current-note ${alreadyOver?'warn':'neutral'}">${alreadyOver
    ?'登録済みの支出だけで平均を'+yen(gap)+'超過'
    :'登録済みの支出は平均まであと'+yen(-gap)}<span class="outlook-small">（未登録分を含みません）</span></p>`;
  const forecastCard=hasForecast?`<div class="outlook-forecast">
      <div class="outlook-label">月末の参考試算</div>
      <strong class="outlook-main-amount">${yen(outlook.forecast)}</strong>
      <div class="outlook-direction ${estimateTone}">${esc(difference)}${outlook.coveredToDate?'見込み':'計算'}</div>
      <p class="outlook-small">${outlook.coveredToDate
        ?'過去3か月の残りの日付の支出から算出した参考値です。'
        :(outlook.reason||'明細の充足は未確認です。')+' 平均を超えるかどうかは未確定です。'}</p>
    </div>`:'<p class="outlook-small">過去月のため月末試算は行いません。</p>';
  const categories=findings.filter(x=>x.type==='category-increase'||x.type==='category-decrease');
  const categoryHtml=categories.length?`<section class="outlook-drivers">
    <h3>支出が変化している項目</h3>
    ${categories.map(x=>{
      const increase=x.type==='category-increase';
      const covered=x.covered;
      const cls=increase&&covered?'warn':'neutral';
      const comparison=increase?'増加':'減少';
      const monthly=x.comparisonMode==='monthly';
      const sign=increase?'+':'−';
      return `<div class="outlook-driver">
        <div class="outlook-driver-head"><strong>${esc(x.category)}</strong>
          <span class="outlook-driver-delta ${cls}">${sign}${yen(Math.abs(x.delta))}</span></div>
        <div class="outlook-small">${monthly?'過去3か月の月額平均':'同じ日付までの過去3か月平均'}との差（${comparison}）</div>
        ${x.previousDelta==null?'':`<div class="outlook-small">${monthly?'前月額比':'前月同日比'} ${esc(A.formatSigned(Math.round(x.previousDelta)))}</div>`}
        ${x.category==='家賃'?'<div class="outlook-small">固定費の金額や計上時期の違いも確認してください。</div>':''}
      </div>`;
    }).join('')}
  </section>`:'';
  const note=outlook.coveredToDate?'':'<p class="outlook-small">登録内容の充足が未確認のためカテゴリ別の増減も暫定比較です。</p>';
  const sampleMonths=outlook.sampleMonths.map(m=>monthLabel(m)).join('・');
  const goalOwnsNormal= $('homeGoalCompare').dataset.goalBasis==='normal'&&!$('homeGoalCompare').classList.contains('hidden');
  const detail=baselineCard+currentNote+forecastCard;
  root.innerHTML=(goalOwnsNormal?`<details class="outlook-detail"><summary>通常支出の詳しい見通し（従来の比較）</summary>${detail}</details>`:detail)+categoryHtml+(categories.length?note:'')+
    `<details class="outlook-detail"><summary>計算方法と比較対象月</summary>
      <p>比較した月：${esc(sampleMonths)}</p>
      <p>通常支出は臨時支出を除いた自己負担額です。月末の参考試算は今月の登録済み額に、過去3か月で今日以降に発生した支出の平均を加えます。未来の確定金額ではありません。</p>
    </details>`;
}

async function renderHomeAlerts(){
  const alerts=[];const today=new Date(),day=today.getDate(),reminder=(await profileReadDisplay()).reminderDay??((await DB.get('settings','reminderDay'))?.value||10);const pm=DB.prevMonth(DB.currentMonth());
  if(day>=reminder&&(!newStartMonth||pm>=newStartMonth)){const st=await recomputeMonthStatus(pm,false);if(st.completionRate<100||!st.completedAt||st.r7?.changed){const missing=Object.entries(st.completionItems).filter(([,v])=>!v).map(([k])=>r7Label(k));const message=missing.length?'未確認：'+missing.join(' / '):st.r7?.blockers.length?st.r7.blockers.join(' / '):st.r7?.changed?'登録内容の再確認が必要です':'全項目確認済み・完了操作待ち';alerts.push(`<div class="alert warn"><strong>${monthLabel(pm)}分の更新が残っています</strong><div class="muted">${esc(message)}</div><button data-reminder-month="${pm}">月末更新を開く</button></div>`);}}
  const adv=(await A.outstandingAdvances()).reduce((s,x)=>s+x.outstanding,0);if(adv>0)alerts.push(`<div class="alert"><strong>未回収立替 ${formatYen(adv)}</strong><div class="muted">返金を受け取ったら「入力 → 立替・返金」から登録できます。</div></div>`);
  const wallet=await A.liveCashBalance(DB.currentMonth());if(wallet.value!=null&&wallet.value<0)alerts.push(`<div class="alert warn"><strong>財布現金の推定残高がマイナスです</strong><div class="muted">未登録の現金補充や入力漏れの可能性があります。月末更新で実残高を確認してください。</div></div>`);
  $('homeAlerts').innerHTML=alerts.join('');$$('[data-reminder-month]').forEach(b=>b.onclick=()=>{$('globalMonth').value=b.dataset.reminderMonth;selectedMonth=b.dataset.reminderMonth;showScreen('monthend');});
}

async function readCashPresets(){
  const setting=await DB.get('settings','cashPresets');
  return Array.isArray(setting?.value)?setting.value:DB.defaultCashPresets();
}
async function renderCashPresets(p){p??=await readCashPresets();$('cashPresets').innerHTML=p.map((x,i)=>`<button type="button" data-preset="${i}">${esc(x.label)}</button>`).join('');$$('[data-preset]').forEach(b=>b.onclick=()=>{$$('[data-preset]').forEach(x=>x.classList.remove('active'));b.classList.add('active');const x=p[+b.dataset.preset];$('cashCategory').value=x.category;$('cashMealWrap').classList.toggle('hidden',x.category!=='食費');$('cashMerchant').value=x.label==='その他'?'':x.label;});}
let cashPresetDraft=[],cashPresetSaving=false,cashPresetLoadId=0;
async function openCashPresetEditor(){
  const token=++cashPresetLoadId;
  $('cashPresetEditorRows').textContent='読み込み中…';$('cashPresetEditorError').textContent='';
  for(const id of ['cashPresetAdd','cashPresetReset','cashPresetEditorSave'])$(id).disabled=true;
  try{
    const rows=await readCashPresets();
    if(token!==cashPresetLoadId||currentPanel!=='cash-presets')return;
    cashPresetDraft=rows.map(x=>({label:String(x?.label??''),category:String(x?.category??'未分類')}));
    renderCashPresetEditor();
  }catch(e){if(token===cashPresetLoadId&&currentPanel==='cash-presets')$('cashPresetEditorError').textContent='設定を読み込めません: '+e.message;}
}
function renderCashPresetEditor(){
  const rows=$('cashPresetEditorRows');
  rows.innerHTML=cashPresetDraft.length?cashPresetDraft.map((x,i)=>`<div class="cash-preset-editor-row" data-preset-row="${i}">
    <div class="cash-preset-editor-fields"><label>表示名<input type="text" data-preset-label value="${esc(x.label)}" autocomplete="off"></label><label>カテゴリ<select data-preset-category>${selectOptions(categories.includes(x.category)?categories:[x.category,...categories],x.category)}</select></label></div>
    <div class="cash-preset-editor-buttons"><button type="button" data-preset-action="up" ${i===0?'disabled':''} aria-label="${i+1}番目を上へ">↑ 上へ</button><button type="button" data-preset-action="down" ${i===cashPresetDraft.length-1?'disabled':''} aria-label="${i+1}番目を下へ">↓ 下へ</button><button type="button" class="danger" data-preset-action="delete" aria-label="${i+1}番目を削除">削除</button></div></div>`).join(''):'<p class="muted">優先項目はありません。必要な項目を追加できます。</p>';
  for(const id of ['cashPresetAdd','cashPresetReset','cashPresetEditorSave'])$(id).disabled=cashPresetSaving;
}
async function saveCashPresetEditor(){
  if(cashPresetSaving)return;
  const value=cashPresetDraft.map(x=>({label:x.label.trim(),category:x.category}));
  const error=$('cashPresetEditorError');
  if(value.some(x=>!x.label||!categories.includes(x.category))){error.textContent='空欄の表示名や無効なカテゴリを確認してください。';return;}
  if(new Set(value.map(x=>x.label)).size!==value.length){error.textContent='同じ表示名が重複しています。';return;}
  cashPresetSaving=true;error.textContent='';
  for(const el of $('input-cash-presets').querySelectorAll('input,select,button'))if(!el.hasAttribute('data-close-panel'))el.disabled=true;
  try{
    await DB.put('settings',{key:'cashPresets',value});
    await renderCashPresets(value);toast('優先項目を保存しました。');
    if(currentScreen==='input'&&currentPanel==='cash-presets')history.back();
  }catch(e){error.textContent='設定の保存に失敗しました: '+e.message;}
  finally{cashPresetSaving=false;if(currentPanel==='cash-presets')renderCashPresetEditor();}
}
function bindCashPresetEditor(){
  const rows=$('cashPresetEditorRows');
  const update=e=>{const row=e.target.closest('[data-preset-row]');if(!row||cashPresetSaving)return;const item=cashPresetDraft[+row.dataset.presetRow];if(e.target.matches('[data-preset-label]'))item.label=e.target.value;if(e.target.matches('[data-preset-category]'))item.category=e.target.value;};
  rows.addEventListener('input',update);rows.addEventListener('change',update);
  rows.onclick=e=>{const b=e.target.closest('[data-preset-action]');if(!b||cashPresetSaving)return;const i=+b.closest('[data-preset-row]').dataset.presetRow;const action=b.dataset.presetAction;if(action==='delete')cashPresetDraft.splice(i,1);else{const j=i+(action==='up'?-1:1);if(j<0||j>=cashPresetDraft.length)return;[cashPresetDraft[i],cashPresetDraft[j]]=[cashPresetDraft[j],cashPresetDraft[i]];}renderCashPresetEditor();};
  $('cashPresetAdd').onclick=()=>{if(cashPresetSaving)return;cashPresetDraft.push({label:'',category:'未分類'});renderCashPresetEditor();rows.querySelector('[data-preset-row]:last-child [data-preset-label]')?.focus();};
  $('cashPresetReset').onclick=()=>{if(cashPresetSaving)return;cashPresetDraft=newStartMonth?NEW_PRESETS.map(x=>({...x})):DB.defaultCashPresets();renderCashPresetEditor();};
  $('cashPresetEditorSave').onclick=saveCashPresetEditor;
}
async function saveCash(){const amount=parseAmount($('cashAmount').value);if(!Number.isSafeInteger(amount)||amount<=0)return toast('金額を入力してください。');const category=$('cashCategory').value||'未分類';const date=$('cashDate').value||dateForSelected();if(!confirmNonCurrentEntry(date))return;await DB.put('transactions',{id:DB.uid('tx'),date,month:DB.monthOfDate(date),kind:'expense',amount,paymentMethod:'cash',merchantRaw:$('cashMerchant').value.trim(),merchantNormalized:$('cashMerchant').value.trim(),category,mealType:category==='食費'?($('cashMealType').value||null):null,isTemporaryExpense:$('cashTemporary').checked,sourceType:'manual',createdAt:DB.now(),updatedAt:DB.now()});$('cashAmount').value='';$('cashMerchant').value='';$('cashTemporary').checked=false;$$('[data-preset]').forEach(x=>x.classList.remove('active'));toast('現金支出を保存しました。');await renderHome();}
async function saveIncome(){const amount=parseAmount($('incomeAmount').value);if(!Number.isSafeInteger(amount)||amount<=0)return toast('金額を入力してください。');const date=$('incomeDate').value||dateForSelected();if(!confirmNonCurrentEntry(date))return;await DB.put('transactions',{id:DB.uid('tx'),date,month:DB.monthOfDate(date),kind:'income',amount,paymentMethod:'bank_transfer',category:$('incomeType').value,subCategory:$('incomeType').value,sourceType:'manual',createdAt:DB.now(),updatedAt:DB.now()});const st=await DB.getMonthStatus(DB.monthOfDate(date));st.completionItems.income=true;await DB.saveMonthStatus(st);$('incomeAmount').value='';toast('収入を保存しました。');}
async function saveRent(){const amount=parseAmount($('rentAmount').value);if(!Number.isSafeInteger(amount)||amount<=0)return toast('家賃を入力してください。');const date=$('rentDate').value||dateForSelected();if(!confirmNonCurrentEntry(date))return;const accountId=$('rentAccount').value;await DB.put('transactions',{id:DB.uid('tx'),date,month:DB.monthOfDate(date),kind:'expense',amount,paymentMethod:'bank_transfer',category:'家賃',merchantRaw:'家賃',merchantNormalized:'家賃',isTemporaryExpense:false,sourceType:'manual',accountId,createdAt:DB.now(),updatedAt:DB.now()});await DB.put('settings',{key:'rentLast',value:{amount,accountId}});await DB.put('paymentPlans',{id:`rent:${DB.monthOfDate(date)}`,name:'家賃',dueDate:date,amount,type:'rent',status:'paid',paymentSource:accountId,paidAt:date,createdAt:DB.now(),updatedAt:DB.now()});const st=await DB.getMonthStatus(DB.monthOfDate(date));st.completionItems.rent=true;await DB.saveMonthStatus(st);toast('家賃を登録しました。');}
async function renderRentDefaults(){const ac=(await DB.getAll('accounts')).filter(x=>x.active!==false&&x.category==='bank');$('rentAccount').innerHTML=`<option value="">未指定</option>`+ac.map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join('');const last=(await DB.get('settings','rentLast'))?.value;if(last){$('rentAmount').value=last.amount?formatAmount(last.amount):'';$('rentAccount').value=last.accountId||'';}}

async function renderAdvanceCardTransactions(){
  const all=(await DB.getAll('transactions')).filter(x=>x.kind==='expense'&&x.sourceType==='dcard_csv');
  const outstanding=(await A.outstandingAdvances()).filter(x=>x.sourceType==='dcard_csv');
  const labels={dbarai:'d払い',id:'iD',dcard:'dカード'};

  const configuredHtml=outstanding.length
    ? '<h4>設定済みのカード立替</h4>'+outstanding
        .sort((a,b)=>(b.date||'').localeCompare(a.date||''))
        .map(x=>`<div class="status-row"><div><strong>${esc(x.merchantNormalized||x.merchantRaw||'カード利用')}</strong><div class="status-meta">${esc(x.date)} / ${esc(labels[x.paymentMethod]||'カード')} / 支払 ${formatYen(x.amount)} / 未回収 ${formatYen(x.outstanding)}</div></div><button data-card-advance="${x.id}">変更</button></div>`).join('')
    : '<p class="muted">現在、カード明細から設定した未回収の立替はありません。</p>';

  const months=[];let m=selectedMonth;for(let i=0;i<3;i++){months.push(m);m=DB.prevMonth(m);}
  const candidates=all.filter(x=>!n(x.advanceShare));
  const groups=months.map(month=>({
    month,
    rows:candidates.filter(x=>x.month===month).sort((a,b)=>(b.date||'').localeCompare(a.date||''))
  })).filter(g=>g.rows.length);

  const candidateHtml=groups.length
    ? `<details><summary>カード明細から立替を追加</summary><p class="muted">以下は立替ではなく通常のカード利用明細です。家族分を立て替えた明細だけ「立替設定」を押してください。</p>${groups.map(g=>`<details><summary>${esc(monthLabel(g.month))}のカード利用明細（${g.rows.length}件）</summary><div class="advance-card-group">${g.rows.map(x=>`<div class="status-row"><div><strong>${esc(x.merchantNormalized||x.merchantRaw||'カード利用')}</strong><div class="status-meta">${esc(x.date)} / ${esc(labels[x.paymentMethod]||'カード')} / ${formatYen(x.amount)}</div></div><button data-card-advance="${x.id}">立替設定</button></div>`).join('')}</div></details>`).join('')}</details>`
    : '<p class="muted">直近3か月に立替設定できるカード明細はありません。</p>';

  $('advanceCardList').innerHTML=configuredHtml+candidateHtml;
  $$('[data-card-advance]').forEach(b=>b.onclick=()=>setCardAdvance(b.dataset.cardAdvance));
}
async function setCardAdvance(id,expected=null){
  if(!confirmDiscardCorrection())return;
  const all=await DB.getAll('transactions'),t=all.find(row=>row.id===id);
  if(!t)return toast('対象明細が見つかりません。');
  if(expected&&(!isOtherExpenseRow(t,selectedMonth)||!otherExpenseEditable(t,all)||
    t.isOtherPersonExpense||DB.stableStringify(t)!==DB.stableStringify(expected))){
    return toast('明細の内容が更新されました。画面を開き直して確認してください。');
  }
  if(t.advanceRecordId)return toast('事前立替と紐づいたCSV明細の立替額は変更できません。');if(all.some(x=>x.kind==='advance_repayment'&&x.linkedTransactionId===id))return toast('返金登録済みの立替は変更できません。');
  const current=n(t.advanceShare);
  const v=prompt(`支払総額 ${formatYen(t.amount)}\n立替額（家族分）を入力してください。\n全額が家族分なら ${formatAmount(n(t.amount))} を入力します。`,current>0?formatAmount(current):'');
  if(v==null)return;
  const raw=String(v).trim();if(raw==='')return toast('立替額（家族分）を入力してください。');const advance=parseAmount(raw);
  if(!Number.isSafeInteger(advance)||advance<0||advance>n(t.amount))return toast('立替額（家族分）を確認してください。');
  const own=n(t.amount)-advance;
  const updated={...t,ownShare:own,advanceShare:advance,advanceStatus:advance>0?'unpaid':null,...(own===0&&t.isTemporaryExpense?{isTemporaryExpense:false}:{}),updatedAt:DB.now()};
  try{await DB.atomicChanges({transactions:[updated]},{},null,{transactions:all});}
  catch(e){toast('立替額を保存できませんでした。'+e.message);return;}
  toast(advance>0?`立替 ${formatYen(advance)}（自分負担 ${formatYen(own)}）を設定しました。`:'立替設定を解除しました。');
  await renderCorrections();await renderOutstanding();await renderHome();
}
function isCardAdvanceMethod(method){return ['dbarai','id','dcard'].includes(method);}
function isManualAdvanceCandidate(t){return t.sourceType==='manual'&&n(t.advanceShare)>0&&isCardAdvanceMethod(t.paymentMethod)&&!t.linkedCsvTransactionId&&['expense','advance_pending'].includes(t.kind);}
function updateAdvanceCalc(){
  const total=parseAmount($('advanceTotal').value),own=$('advanceOwn').value.trim()===''?0:parseAmount($('advanceOwn').value),partial=Number.isSafeInteger(own)&&own>0;
  $('advanceOther').value=Number.isSafeInteger(total)&&Number.isSafeInteger(own)&&total>=own?formatAmount(total-own):'';
  $('advanceCategoryLabel').textContent=partial?'自分負担分の費目（任意）':'立替の目的（任意）';
  $('advanceCategoryNote').textContent=partial?'自分負担分のみ家計支出に反映します。':'全額立替の費目は記録用です。家計の支出には加算しません。';
  $('advanceMealWrap').classList.toggle('hidden',!partial||$('advanceCategory').value!=='食費');
  $('advanceTemporaryWrap')?.classList.toggle('hidden',!partial);
  if(!partial&&$('advanceTemporary'))$('advanceTemporary').checked=false;
}
let advanceSaving=false;
async function saveAdvance(){
  if(advanceSaving)return;
  const total=parseAmount($('advanceTotal').value),own=$('advanceOwn').value.trim()===''?0:parseAmount($('advanceOwn').value);
  if(!Number.isSafeInteger(total)||!Number.isSafeInteger(own)||total<=0||own<0||own>total)return toast('金額を確認してください。');
  if(own===total)return toast('立替額が0円です。通常支出として登録してください。');
  const date=$('advanceDate').value||dateForSelected();if(!confirmNonCurrentEntry(date))return;
  const category=$('advanceCategory').value||'未分類',method=$('advancePayment').value,at=DB.now(),id=DB.uid('tx');
  const row={id,date,month:DB.monthOfDate(date),kind:isCardAdvanceMethod(method)?'advance_pending':'expense',amount:total,ownShare:own,advanceShare:total-own,advanceStatus:'unpaid',paymentMethod:method,merchantRaw:$('advanceMerchant').value.trim(),merchantNormalized:$('advanceMerchant').value.trim(),category:own>0?category:'未分類',mealType:own>0&&category==='食費'?$('advanceMealType').value||null:null,isTemporaryExpense:own>0?Boolean($('advanceTemporary')?.checked):false,sourceType:'manual',createdAt:at,updatedAt:at};
  const purpose=own===0&&category!=='未分類'?{key:ADV_HISTORY_PREFIX+id,value:{version:1,category,memo:'',updatedAt:at}}:null;
  advanceSaving=true;$('advanceSave').disabled=true;
  try{
    await DB.atomicChanges(purpose?{transactions:[row],settings:[purpose]}:{transactions:[row]});
  }catch(e){toast('立替を保存できません：'+e.message);return;}
  finally{advanceSaving=false;$('advanceSave').disabled=false;}
  $('advanceTotal').value='';$('advanceOwn').value='';$('advanceOther').value='';$('advanceMerchant').value='';$('advanceCategory').value='未分類';$('advanceMealType').value='';if($('advanceTemporary'))$('advanceTemporary').checked=false;updateAdvanceCalc();
  toast(isCardAdvanceMethod(method)?'カード立替をCSV照合待ちで保存しました。':'立替を登録しました。');
  await renderOutstanding();
}

const advancePaymentOptions=[['cash','現金'],['bank_transfer','銀行振込'],['dbarai','d払い'],['id','iD'],['dcard','dカード'],['other','その他']];
async function renderManualAdvancePaymentEdits(){
  const holder=$('manualAdvancePaymentEditList');if(!holder)return;
  const transactions=await DB.getAll('transactions');
  const all=transactions.filter(t=>['expense','advance_pending'].includes(t.kind)&&t.sourceType==='manual'&&t.month===selectedMonth&&t.paymentMethod!=='cash'&&t.ownShare!=null&&n(t.advanceShare)>0&&!t.advanceRecordId&&!t.linkedCsvTransactionId&&!t.isOtherPersonExpense)
    .sort((a,b)=>(b.date||'').localeCompare(a.date||'')||(b.createdAt||'').localeCompare(a.createdAt||''));
  holder.innerHTML=all.length?all.map(t=>`
    <div class="review-row" data-manual-advance-payment="${esc(t.id)}">
      <div class="review-main"><div><strong>${esc(fullAdvanceHistory(t)?advanceHistoryTitle(t):t.merchantNormalized||t.merchantRaw||'手動立替')}</strong><span class="muted">${esc(t.date)} / ${formatYen(t.amount)} / 家族分 ${formatYen(t.advanceShare)} / ${esc(advancePaymentOptions.find(x=>x[0]===t.paymentMethod)?.[1]||t.paymentMethod)}</span></div></div>
      ${revisionEditor(t,revisionLocked(t,transactions),t.paymentMethod==='cash')}
    </div>`).join(''):'<p class="muted">修正できる手動立替はありません。</p>';
  bindRevisionEditors(holder,all);
}

async function renderOutstanding(){
  const rows=await A.outstandingAdvances();
  const labels={dbarai:'d払い',id:'iD',dcard:'dカード',cash:'現金',bank_transfer:'銀行振込',other:'その他'};
  $('advanceOutstanding').innerHTML=rows.length?rows.map(x=>{
    const source=x.sourceType==='dcard_csv'?'カード立替':x.kind==='advance_pending'?'CSV照合待ち立替':x.kind==='advance_linked'?'CSV照合済み立替':'手動立替';
    const method=labels[x.paymentMethod]||x.paymentMethod||'';
    return `<div class="review-row"><div class="review-main"><div><strong>${esc(x.merchantNormalized||x.merchantRaw||'立替')}</strong><span class="muted">${esc(x.date)} / ${esc(source)}${method?` / ${esc(method)}`:''}</span></div><strong>${formatYen(x.outstanding)}</strong></div><button data-repay-id="${x.id}" data-repay-max="${x.outstanding}">現金で返金を受けた</button></div>`;
  }).join(''):'<p class="muted">未回収の立替はありません。</p>';
  $$('[data-repay-id]').forEach(b=>b.onclick=async()=>{const max=n(b.dataset.repayMax);const v=prompt('返金額',formatAmount(max));if(v==null)return;const amount=parseAmount(v);if(!Number.isSafeInteger(amount)||amount<=0||amount>max)return toast('返金額を確認してください。');b.disabled=true;try{await DB.registerAdvanceRepayment({id:DB.uid('tx'),date:DB.ymd(),month:DB.monthOfDate(DB.ymd()),kind:'advance_repayment',amount,paymentMethod:'cash',linkedTransactionId:b.dataset.repayId,sourceType:'manual',createdAt:DB.now(),updatedAt:DB.now()});toast('返金を登録しました。');await renderOutstanding();await renderHome();}catch(e){toast('返金を登録できません: '+e.message);await renderOutstanding();}finally{b.disabled=false;}});
}

/* CSV draft uses the existing settings store, so schemaVersion and backup format stay unchanged.
   Draft rows are excluded from all normal transactions / monthly summaries. */
function csvDraftMessage(message){const el=$('csvDraftSaveStatus');el.textContent=message;el.classList.toggle('hidden',!message);}
function draftRecordFromPrepared(p){
  return {key:CSV_DRAFT_KEY,draftVersion:1,fileHash:p.fileHash,fileName:p.fileName,fileSize:p.fileSize,
    savedAt:DB.now(),payload:{rows:p.rows,matchIds:p.matchIds||{},ordinaryMatchIds:p.ordinaryMatchIds||{},excludedRows:p.excludedRows||[],statementAmount:p.statementAmount,
      paymentDate:p.paymentDate,headerRow:p.headerRow,fileHash:p.fileHash,fileName:p.fileName,fileSize:p.fileSize}};
}
function scheduleCsvDraftSave({immediate=false}={}){
  if(!preparedCsv)return csvDraftSaveChain;
  clearTimeout(csvDraftSaveTimer);
  csvDraftMessage('下書きを保存中…');
  if(!immediate){
    csvDraftSaveTimer=setTimeout(()=>{csvDraftSaveTimer=null;void scheduleCsvDraftSave({immediate:true});},350);
    return csvDraftSaveChain;
  }
  const snapshot=draftRecordFromPrepared(preparedCsv);
  const generation=csvDraftGeneration;
  csvDraftSaveChain=csvDraftSaveChain.catch(()=>{}).then(async()=>{
    if(generation!==csvDraftGeneration)return;
    await DB.put('settings',snapshot);
    if(generation===csvDraftGeneration)csvDraftMessage('下書き保存済み（正式な収支には未反映）');
  }).catch(error=>{
    console.error('CSV下書き保存失敗',error);
    csvDraftMessage('下書き保存に失敗しました。更新・終了前に再試行してください。');
  });
  return csvDraftSaveChain;
}
async function flushCsvDraftSave(){
  if(csvDraftSaveTimer){clearTimeout(csvDraftSaveTimer);csvDraftSaveTimer=null;await scheduleCsvDraftSave({immediate:true});}
  await csvDraftSaveChain;
}
async function refreshCsvDraftControls(){
  const draft=await DB.get('settings',CSV_DRAFT_KEY);
  const valid=!!(draft?.draftVersion===1&&draft.payload?.fileHash===draft.fileHash&&Array.isArray(draft.payload.rows));
  $('csvDraftControls').classList.toggle('hidden',!valid);
  $('csvDraftNotice').classList.toggle('hidden',!valid);
  $('csvDraftNotice').textContent=valid?`編集中のCSV下書き：${draft.fileName||'名称未設定'}（${draft.savedAt?new Date(draft.savedAt).toLocaleString('ja-JP'):'保存日時不明'}）。正式な家計収支には未反映です。`:'';
  return valid?draft:null;
}
async function discardCsvDraft(){
  clearTimeout(csvDraftSaveTimer);csvDraftSaveTimer=null;
  ++csvDraftGeneration;
  await csvDraftSaveChain.catch(()=>{});
  await DB.del('settings',CSV_DRAFT_KEY);
  preparedCsv=null;
  csvReviewMode='attention';csvReviewSearch='';
  $('dcardFile').value='';
  $('csvPreview').classList.add('hidden');
  $('csvReview').classList.add('hidden');
  $('csvMeals').classList.add('hidden');
  $('csvMerchantEditWrap').classList.add('hidden');
  $('csvImportButton').classList.add('hidden');
  csvDraftMessage('');
  await refreshCsvDraftControls();
}
async function reconcileCsvDraftRows(p){
  const old=await DB.getByIndex('cardImports','fileHash',p.fileHash);
  if(old)return {alreadyImported:true};
  const allTx=await DB.getAll('transactions');
  const keys=new Set(allTx.map(x=>x.sourceRowKey).filter(Boolean));
  for(const r of p.rows)r.isDuplicate=!!r.sourceRowKey&&keys.has(r.sourceRowKey);
  p.newRows=p.rows.filter(r=>!r.invalid&&!r.isDuplicate);
  p.invalidRows=p.rows.filter(r=>r.invalid);
  p.duplicateRows=p.rows.filter(r=>r.isDuplicate);
  return {alreadyImported:false};
}
async function resumeCsvDraft(){
  await flushCsvDraftSave();
  const draft=await refreshCsvDraftControls();
  if(!draft)return toast('保存済みのCSV下書きがありません。');
  const p=draft.payload;
  if(!p||p.fileHash!==draft.fileHash||!Array.isArray(p.rows))return toast('下書きの内容を確認できません。');
  const result=await reconcileCsvDraftRows(p);
  if(result.alreadyImported){
    csvDraftMessage('このCSVはすでに正式登録済みです。下書きは破棄できます。');
    return toast('このCSVはすでに取込済みです。');
  }
  ++csvDraftGeneration;
  preparedCsv=p;
  csvReviewMode='attention';csvReviewSearch='';
  $('csvPreview').classList.remove('hidden');
  $('csvMerchantEditWrap').open=false;
  renderCsvPrepared();
  csvDraftMessage('保存済みの下書きを再開しました（正式な収支には未反映）');
}
async function handleCsvFile(file){
  try{
    await flushCsvDraftSave();
    $('csvPreview').classList.remove('hidden');
    $('csvPreview').innerHTML='<p>解析中...</p>';
    const rules=await DB.getAll('categoryRules');
    const p=await DC.prepareFile(file,rules);
    if((await reconcileCsvDraftRows(p)).alreadyImported){
      $('csvPreview').innerHTML='<div class="alert">このCSVは取込済みです。</div>';
      if(preparedCsv)renderCsvPrepared();
      return;
    }
    const currentDraft=await refreshCsvDraftControls();
    if(currentDraft?.fileHash===p.fileHash){
      await resumeCsvDraft();
      return;
    }
    if(currentDraft&&!confirm(`保存済みの下書き「${currentDraft.fileName}」があります。新しいCSVを読み込むと下書きが置き換わります。続けますか？`)){
      if(preparedCsv)renderCsvPrepared();
      else $('csvPreview').innerHTML='<p class="muted">下書きは保持しています。「保存済み下書きを再開」を選んでください。</p>';
      $('dcardFile').value='';
      return;
    }
    ++csvDraftGeneration;
    preparedCsv=p;
    csvReviewMode='attention';csvReviewSearch='';
    $('csvMerchantEditWrap').open=false;
    renderCsvPrepared();
    await scheduleCsvDraftSave({immediate:true});
    await refreshCsvDraftControls();
  }catch(e){
    console.error('CSV準備失敗',e);
    $('csvPreview').innerHTML=`<div class="alert warn"><strong>CSVを解析できませんでした</strong><div class="muted">${esc(e.message)}。途中CSVはホームのやりくり速報から取り込んでください。</div></div>`;
    if(preparedCsv){renderCsvPrepared();toast('CSVを読み込めません。既存の下書きは保持しています。');}
    $('dcardFile').value='';
  }
}
function applyCsvMerchantName(input,{final=false}={}){
  if(!preparedCsv)return;
  const holder=input.closest('[data-review-key], [data-csv-merchant-row]');
  const key=holder?.getAttribute('data-review-key')||holder?.getAttribute('data-csv-merchant-row');
  const entry=preparedCsv.newRows.find(r=>r.sourceRowKey===key);
  if(!entry)return;
  const next=cleanMerchantDisplayName(input.value);
  if(!next||next.length>120){
    if(final){toast('店名を1〜120文字で入力してください。');input.value=entry.merchantNormalized;}
    return;
  }
  entry.merchantNormalized=next;
  const review=$('csvReview').querySelector('[data-review-key="'+CSS.escape(key)+'"]');
  const heading=review?.querySelector('.review-main strong');
  if(heading)heading.textContent=next;
  for(const peer of [
    review?.querySelector('[data-review-merchant-name]'),
    $('csvMerchantEditList').querySelector('[data-csv-merchant-row="'+CSS.escape(key)+'"] [data-csv-merchant-name]')
  ]){if(peer&&peer!==input)peer.value=next;}
  if(final){input.value=next;scheduleCsvDraftSave({immediate:true});}
  else scheduleCsvDraftSave();
}
function cleanMerchantDisplayName(value){
  return String(value??'').normalize('NFKC').replace(/\\s+/g,' ').trim();
}
function renderCsvMerchantEdits(){
  const rows=preparedCsv?.newRows||[];
  const wrap=$('csvMerchantEditWrap');
  wrap.classList.toggle('hidden',rows.length===0);
  $('csvMerchantEditList').innerHTML=rows.map(r=>`
    <div class="merchant-edit-row" data-csv-merchant-row="${esc(r.sourceRowKey)}">
      <div class="merchant-edit-label"><strong>${esc(r.date)}</strong><span>${formatYen(r.amount)}</span></div>
      <div class="muted">元のCSV店名：${esc(r.merchantRaw)}</div>
      <label>表示用の店名<input type="text" maxlength="120" autocomplete="off" value="${esc(r.merchantNormalized)}" data-csv-merchant-name></label>
    </div>`).join('');
}
async function renderHistoryMerchantEdits(){
  const filter=$('historyMerchantFilter').value.trim().toLowerCase();
  const transactions=(await A.monthTransactions(selectedMonth)).filter(t=>t.sourceType==='dcard_csv');
  const rows=transactions.filter(t=>!filter||[t.date,t.merchantRaw,t.merchantNormalized,t.category||'未分類',String(t.amount),t.isTemporaryExpense?'臨時支出':''].some(x=>String(x||'').toLowerCase().includes(filter)));
  $('historyMerchantEditList').innerHTML=rows.slice().reverse().map(t=>{
    const tempEditable=t.kind==='expense'&&!fullAdvanceHistory(t)&&!t.isOtherPersonExpense;
    return `
    <div class="merchant-edit-row" data-history-merchant-row="${esc(t.id)}">
      <div class="merchant-edit-label"><strong>${esc(t.date)}</strong><span>${formatYen(t.amount)}</span></div>
      <div class="muted">元のCSV店名：${esc(t.merchantRaw)}</div>
      <div class="merchant-edit-actions">
        <input type="text" maxlength="120" autocomplete="off" aria-label="表示用の店名" value="${esc(t.merchantNormalized||DC.normalizeMerchant(t.merchantRaw))}" data-history-merchant-name>
        <button type="button" data-history-merchant-save>店名を保存</button>
      </div>
      <div class="merchant-edit-actions">
        <select aria-label="カテゴリ" data-history-category>${selectOptions(categories,t.category||'未分類')}</select>
        <button type="button" data-history-category-save>分類を保存</button>
      </div>
      ${tempEditable?`<div class="merchant-edit-actions"><label class="checkbox-row"><input type="checkbox" data-history-temporary ${t.isTemporaryExpense?'checked':''}> 臨時支出として扱う</label><button type="button" data-history-temporary-save>臨時区分を保存</button></div>`:''}
    </div>`;
  }).join('')||'<p class="muted">対象明細がありません。</p>';
}
async function saveHistoryTemporary(button){
  if(button.disabled)return false;
  const row=button.closest('[data-history-merchant-row]');
  const id=row?.getAttribute('data-history-merchant-row');
  const box=row?.querySelector('[data-history-temporary]');
  if(!confirmDiscardCorrection(box))return false;
  if(!id||!box)return false;
  const tx=await DB.get('transactions',id);
  if(!tx||tx.sourceType!=='dcard_csv'||tx.kind!=='expense'||tx.month!==selectedMonth){toast('対象のdカード明細が見つかりません。');return false;}
  if(fullAdvanceHistory(tx)||tx.isOtherPersonExpense){toast('全額立替・他人負担の明細は臨時支出にできません。');return false;}
  const nextTemp=Boolean(box.checked);
  if(Boolean(tx.isTemporaryExpense)===nextTemp){toast('臨時区分は変更されていません。');return false;}
  button.disabled=true;box.disabled=true;
  try{
    const next={...tx,isTemporaryExpense:nextTemp,updatedAt:DB.now()};
    await DB.put('transactions',next);
    const stored=await DB.get('transactions',id);
    if(!stored||Boolean(stored.isTemporaryExpense)!==nextTemp)throw new Error('保存結果を確認できませんでした。');
    await renderCorrections();await renderHistory();await renderHome();
    toast(nextTemp?'臨時支出として保存しました。':'通常支出へ戻しました。');
    return true;
  }catch(e){console.error(e);toast('臨時区分を保存できません: '+e.message);return false;}
  finally{button.disabled=false;box.disabled=false;}
}
async function saveHistoryMerchantName(button){
  if(button.disabled)return false;
  const row=button.closest('[data-history-merchant-row]');
  const id=row?.getAttribute('data-history-merchant-row');
  const input=row?.querySelector('[data-history-merchant-name]');
  const name=cleanMerchantDisplayName(input?.value);
  if(!confirmDiscardCorrection(input))return false;
  if(!id||!name||name.length>120){toast('店名を1〜120文字で入力してください。');return false;}
  const tx=await DB.get('transactions',id);
  if(!tx||tx.sourceType!=='dcard_csv'||tx.month!==selectedMonth){toast('対象のdカード明細が見つかりません。');return false;}
  if(name===(tx.merchantNormalized||DC.normalizeMerchant(tx.merchantRaw))){toast('店名は変更されていません。');return false;}
  button.disabled=true;
  try{
    await DB.put('transactions',{...tx,merchantNormalized:name,updatedAt:DB.now()});
    const stored=await DB.get('transactions',id);
    if(stored?.merchantNormalized!==name)throw new Error('保存結果を確認できませんでした。');
    await renderCorrections();await renderHistory();
    await renderHome();
    toast('表示用の店名を更新しました。');
    return true;
  }catch(error){
    console.error(error);
    toast('店名を保存できません: '+error.message);
    return false;
  }finally{button.disabled=false;}
}

async function saveHistoryCategory(button){
  if(button.disabled)return false;
  const row=button.closest('[data-history-merchant-row]');
  const id=row?.getAttribute('data-history-merchant-row');
  const select=row?.querySelector('[data-history-category]');
  const category=select?.value;
  if(!confirmDiscardCorrection(select))return false;
  if(!id||!categories.includes(category)){toast('正しいカテゴリを選択してください。');return false;}
  const tx=await DB.get('transactions',id);
  if(!tx||tx.sourceType!=='dcard_csv'||!['expense','refund'].includes(tx.kind)||tx.month!==selectedMonth){
    toast('対象のdカード明細が見つかりません。');return false;
  }
  if((tx.category||'未分類')===category){toast('カテゴリは変更されていません。');return false;}
  button.disabled=true;select.disabled=true;
  try{
    // Only the selected transaction changes; merchant classification rules are not rewritten.
    const next={...tx,category,mealType:category==='食費'?tx.mealType||null:null,updatedAt:DB.now()};
    await DB.put('transactions',next);
    const stored=await DB.get('transactions',id);
    if(!stored||stored.category!==category||stored.mealType!==next.mealType)throw new Error('保存結果を確認できませんでした。');
    await renderCorrections();await renderHistory();await renderHome();
    toast('カテゴリを更新しました。');
    return true;
  }catch(e){
    console.error(e);toast('カテゴリを保存できません: '+e.message);return false;
  }finally{button.disabled=false;select.disabled=false;}
}

async function renderCsvAdvanceMatches(){
  const p=preparedCsv,el=$('csvAdvanceMatches');if(!p||!el)return;
  p.matchIds=p.matchIds||{};
  const all=await DB.getAll('transactions'),candidates=all.filter(isManualAdvanceCandidate);
  const rows=p.newRows.filter(r=>r.kind==='expense'&&!r.isOtherPersonExpense&&isCardAdvanceMethod(r.paymentMethod)),html=[];
  for(const r of rows){
    const choices=candidates.filter(t=>t.paymentMethod===r.paymentMethod&&n(t.amount)===n(r.amount)&&
      Math.abs((Date.parse(t.date+'T00:00:00')-Date.parse(r.date+'T00:00:00'))/86400000)<=31);
    if(!choices.length&&!p.matchIds[r.sourceRowKey])continue;
    html.push(`<div class="review-row"><div class="review-main"><div><strong>${esc(r.merchantNormalized||r.merchantRaw)}</strong><span class="muted">${esc(r.date)} / ${formatYen(r.amount)}</span></div></div>
    <label>事前立替との照合<select data-advance-match="${esc(r.sourceRowKey)}">
      <option value="">紐づけしない</option>
      ${p.matchIds[r.sourceRowKey]&&!choices.some(t=>t.id===p.matchIds[r.sourceRowKey])?'<option value="INVALID" selected disabled>前回の照合候補が見つかりません。別の候補か「紐づけしない」を選択してください。</option>':''}
      ${choices.map(t=>`<option value="${esc(t.id)}" ${p.matchIds[r.sourceRowKey]===t.id?'selected':''}>${esc(t.date)} / ${esc(t.merchantNormalized||t.merchantRaw||'立替')} / 家族分 ${formatYen(t.advanceShare)}${n(t.ownShare)>0&&t.category&&t.category!=='未分類'?' / 自分負担の分類 '+esc(t.category):''}${t.kind==='expense'?'（旧登録）':''}</option>`).join('')}
    </select></label></div>`);
  }
  el.classList.toggle('hidden',html.length===0);
  el.innerHTML=html.length?'<h3>事前立替との照合候補</h3><p class="muted">金額・支払方法・日付前後31日の候補です。自動確定はしません。実際に同じ利用か確認してください。自分負担分の分類はCSVで手動確定した分類を優先し、それ以外は事前立替で指定した分類を引き継ぎます。</p>'+html.join(''):'';
  el.querySelectorAll('[data-advance-match]').forEach(select=>select.onchange=()=>{
    if(select.value)p.matchIds[select.dataset.advanceMatch]=select.value;
    else delete p.matchIds[select.dataset.advanceMatch];
    scheduleCsvDraftSave();
  });
}
function validateAdvanceMatches(p,all){
  const candidates=new Map(all.filter(isManualAdvanceCandidate).map(t=>[t.id,t]));
  const seen=new Set(),out=new Map();
  for(const r of p.newRows){
    const id=(p.matchIds||{})[r.sourceRowKey];if(!id)continue;
    const t=candidates.get(id),delta=t?Math.abs((Date.parse(t.date+'T00:00:00')-Date.parse(r.date+'T00:00:00'))/86400000):Infinity;
    if(!t||r.isOtherPersonExpense||r.kind!=='expense'||t.paymentMethod!==r.paymentMethod||n(t.amount)!==n(r.amount)||delta>31||seen.has(id))
      throw new Error('立替照合が無効です。同じ取引を二重選択していないか確認してください。');
    seen.add(id);out.set(r.sourceRowKey,t);
  }
  return out;
}

function renderCsvReviewRows(){
  const p=preparedCsv,el=$('csvReviewRows');
  if(!p||!el)return;
  const all=csvReviewMode==='all';
  const rows=all?p.newRows:p.newRows.filter(r=>r.category==='未分類'||r.kind==='refund');
  const query=csvReviewSearch.trim().normalize('NFKC').toLowerCase();
  const matching=query?rows.filter(r=>{
    const target=[r.date,r.merchantNormalized,r.merchantRaw,r.category,String(r.amount),formatAmount(r.amount)]
      .map(x=>String(x??'').normalize('NFKC').toLowerCase());
    return target.some(x=>x.includes(query))||target.some(x=>x.replace(/,/g,'').includes(query.replace(/,/g,'')));
  }):rows;
  const invalid=all?[]:p.invalidRows;
  const validHtml=matching.map(r=>`<div class="review-row" data-review-key="${esc(r.sourceRowKey)}">
    <div class="review-main"><div><strong>${esc(r.merchantNormalized||r.merchantRaw||'カード利用')}</strong>
    <span class="muted">${esc(r.date)} / ${r.kind==='refund'?'返金候補':r.category==='未分類'?'カテゴリ未分類':esc(r.category)}</span></div>
    <strong>${formatYen(r.amount)}</strong></div>
    <select aria-label="カテゴリ" data-review-category="${esc(r.sourceRowKey)}">${selectOptions(categories,r.category)}</select>
    ${r.kind==='expense'?`<label class="checkbox-row csv-other-choice"><input type="checkbox" data-review-other="${esc(r.sourceRowKey)}" ${r.isOtherPersonExpense?'checked':''}><span>全額を他人負担（自分の支出から除外）</span></label>`:''}
    <details class="review-merchant-edit"><summary>店名も修正（必要な場合のみ）</summary>
    <label>表示用の店舗名<input type="text" maxlength="120" autocomplete="off" value="${esc(r.merchantNormalized)}" data-review-merchant-name></label>
    <div class="muted">元のCSV店名：${esc(r.merchantRaw)}</div></details>
    </div>`).join('');
  const invalidHtml=invalid.map(r=>`<div class="review-row warn"><strong>${esc(r.reason)}</strong><div class="muted">CSV ${r.sourceLine}行目</div></div>`).join('');
  el.innerHTML=validHtml+invalidHtml||'<p class="muted">該当する明細はありません。</p>';
  $('csvReviewResultCount').textContent=all?`表示 ${matching.length} / ${rows.length}件`:`要確認 ${rows.length+invalid.length}件`;
  el.querySelectorAll('[data-review-category]').forEach(select=>select.onchange=()=>{
    const r=p.newRows.find(x=>x.sourceRowKey===select.dataset.reviewCategory);
    if(!r)return;
    r.category=select.value;r.categoryConfirmed=true;
    if(r.category!=='食費')r.mealType=null;
    renderCsvMeals();scheduleCsvDraftSave();
    // Keep the current row visible while editing; the filter updates on tab/search changes.
    const meta=select.closest('[data-review-key]')?.querySelector('.review-main .muted');
    if(meta)meta.textContent=r.date+' / '+(r.kind==='refund'?'返金候補':r.category==='未分類'?'カテゴリ未分類':r.category);
  });
  el.querySelectorAll('[data-review-other]').forEach(box=>box.onchange=()=>{
    const r=p.newRows.find(x=>x.sourceRowKey===box.dataset.reviewOther);
    if(!r||r.kind!=='expense')return;
    r.isOtherPersonExpense=box.checked;
    if(box.checked&&p.matchIds)delete p.matchIds[r.sourceRowKey];
    scheduleCsvDraftSave();
    void renderCsvAdvanceMatches();
  });
}
function renderCsvOtherExpenses(){
  const p=preparedCsv,review=$('csvReview');
  if(!p||!review)return;
  review.classList.toggle('hidden',!p.newRows.length&&!p.invalidRows.length);
  if(review.classList.contains('hidden'))return;
  const attention=p.newRows.filter(r=>r.category==='未分類'||r.kind==='refund').length+p.invalidRows.length;
  review.innerHTML=`<h3>明細確認</h3>
    <div class="csv-review-tabs" role="group" aria-label="明細の表示切替">
      <button type="button" data-csv-review-mode="attention" aria-pressed="${csvReviewMode==='attention'}" class="${csvReviewMode==='attention'?'active':''}">要確認（${attention}）</button>
      <button type="button" data-csv-review-mode="all" aria-pressed="${csvReviewMode==='all'}" class="${csvReviewMode==='all'?'active':''}">全明細（${p.newRows.length}）</button>
    </div>
    <div id="csvReviewSearchWrap" class="${csvReviewMode==='all'?'':'hidden'}">
      <label>明細を検索<input type="search" id="csvReviewSearch" autocomplete="off" placeholder="店名・日付・金額・カテゴリ" value="${esc(csvReviewSearch)}"></label>
    </div>
    <div id="csvReviewResultCount" class="muted" aria-live="polite"></div>
    <div id="csvReviewRows"></div>`;
  review.querySelectorAll('[data-csv-review-mode]').forEach(button=>button.onclick=()=>{
    const mode=button.dataset.csvReviewMode;
    if(mode===csvReviewMode)return;
    csvReviewMode=mode;renderCsvOtherExpenses();
  });
  const input=$('csvReviewSearch');
  if(input)input.oninput=()=>{csvReviewSearch=input.value;renderCsvReviewRows();};
  renderCsvReviewRows();
}
function isOtherExpenseRow(row,month){
  return row.sourceType==='dcard_csv'&&row.kind==='expense'&&row.month===month;
}
function otherExpenseEditable(row,all){
  return Number.isSafeInteger(row.amount)&&row.amount>0&&!n(row.advanceShare)&&
    (row.ownShare==null||Number(row.ownShare)===row.amount)&&!revisionLocked(row,all);
}
function prepareOtherExpenseChanges(all,changes,month,at){
  const byId=new Map(all.map(row=>[row.id,row]));
  return Array.from(changes,([id,{before,checked}])=>{
    const row=byId.get(id);
    if(!row||!isOtherExpenseRow(row,month)||DB.stableStringify(row)!==DB.stableStringify(before)||
      !otherExpenseEditable(row,all)||Boolean(row.isOtherPersonExpense)===checked){
      throw new Error('明細の内容が更新されました。画面を開き直して確認してください。');
    }
    return {...row,isOtherPersonExpense:checked,...(checked&&row.isTemporaryExpense?{isTemporaryExpense:false}:{}),updatedAt:at};
  });
}

const OtherExpenseBatch=(()=>{
  const normalize=value=>String(value??'').normalize('NFKC').toLowerCase().replace(/[,，]/g,'');
  const displayCategory=row=>row.category||'未分類';
  let rows=new Map(),totals={},month=null,renderRequest=0,busy=false,targetedId=null,visibleCount=24;
  const pending=new Map();
  const filters=['otherExpenseCategory','otherExpenseQuery','otherExpenseMinimum','otherExpenseStatus'];

  function reviewInfo(){
    const categories=new Map();
    let exclude=0,restore=0,total=0;
    for(const {before,checked} of pending.values()){
      const delta=A.effExpense({...before,isOtherPersonExpense:checked})-A.effExpense(before);
      const category=displayCategory(before);
      categories.set(category,(categories.get(category)||0)+delta);
      total+=delta;
      if(checked)exclude++;else restore++;
    }
    return {exclude,restore,total,categories};
  }
  function changeLabel(info){
    return [info.exclude?'除外 '+info.exclude+'件':'',info.restore?'自分の支出に戻す '+info.restore+'件':'']
      .filter(Boolean).join(' ／ ');
  }
  function selectableVisible(){
    return [...$('historyOtherExpenseList').querySelectorAll('[data-other-expense-row]')]
      .filter(item=>!item.hidden).map(item=>item.querySelector('[data-history-other-id]'))
      .filter(box=>!box.disabled&&!box.checked);
  }
  function rememberChoice(box){
    const before=rows.get(box.dataset.historyOtherId);
    if(box.checked===Boolean(before.isOtherPersonExpense))pending.delete(before.id);
    else pending.set(before.id,{before,checked:box.checked});
  }
  function update(){
    const category=$('otherExpenseCategory').value,query=normalize($('otherExpenseQuery').value).trim();
    const minimumInput=$('otherExpenseMinimum');
    const rawMinimum=minimumInput.value.normalize('NFKC').trim();
    const minimum=rawMinimum?parseAmount(rawMinimum):0;
    minimumInput.setAttribute('aria-invalid',String(Number.isNaN(minimum)));
    const status=$('otherExpenseStatus').value,form=$('otherExpenseFilters');
    let matched=0,hiddenPending=0;
    form.hidden=targetedId!==null;
    for(const item of $('historyOtherExpenseList').querySelectorAll('[data-other-expense-row]')){
      const box=item.querySelector('[data-history-other-id]'),row=rows.get(box.dataset.historyOtherId);
      const matches=targetedId!==null?row.id===targetedId:(!category||displayCategory(row)===category)&&
        row.amount>=minimum&&(!query||[row.merchantNormalized,row.merchantRaw,row.date,row.amount,displayCategory(row)]
          .some(field=>normalize(field).includes(query)))&&
        (status==='all'||status==='changes'&&pending.has(row.id)||
          status==='excluded'&&row.isOtherPersonExpense||status==='included'&&!row.isOtherPersonExpense);
      item.hidden=!matches||matched>=visibleCount;
      if(matches)matched++;
      if(item.hidden&&pending.has(row.id))hiddenPending++;
      box.disabled=busy||item.dataset.editable==='false';
      const advance=item.querySelector('[data-other-expense-advance]');
      if(advance){
        advance.disabled=busy||pending.size>0;
        advance.title=pending.size?'変更を保存または取り消してから入力できます。':'';
      }
    }
    const info=reviewInfo();
    $('otherExpenseCount').textContent=Number.isNaN(minimum)?'最低金額は0以上の整数を入力してください。':
      matched?matched+'件・高い金額順':'条件に合う明細がありません。';
    $('otherExpenseCount').hidden=targetedId!==null;
    $('otherExpenseMore').hidden=targetedId!==null||matched<=visibleCount;
    const selectVisible=$('otherExpenseSelectVisible');
    const selectable=!busy&&targetedId===null&&query&&status!=='changes'?selectableVisible().length:0;
    selectVisible.hidden=selectable<2;
    if(selectable>=2)selectVisible.textContent='表示中の候補 '+selectable+'件を選択';
    const total=$('otherExpenseCategoryTotal');
    total.hidden=!category||targetedId!==null;
    if(category){
      const current=Object.hasOwn(totals,category)?totals[category]:0;
      const delta=info.categories.get(category)||0;
      total.textContent=category+'の登録済み自己負担 '+formatYen(current)+(delta?' → '+formatYen(current+delta):'');
    }
    $('otherExpenseSave').disabled=busy||!pending.size;
    $('otherExpenseReset').disabled=busy||!pending.size;
    $('otherExpenseImpact').textContent=pending.size?
      changeLabel(info)+' ／ 自己負担の増減 '+A.formatSigned(info.total)+
      (hiddenPending?'（一覧に表示されていない変更 '+hiddenPending+'件を含む）':''):
      '全額が他人負担の明細にチェックを付けてください。';
    const impacts=$('otherExpenseCategories');
    impacts.replaceChildren();
    for(const [category,delta] of info.categories){
      const item=document.createElement('li');
      item.textContent=category+' '+A.formatSigned(delta);
      impacts.append(item);
    }
    impacts.hidden=!pending.size;
  }
  function focusTarget(id){
    targetedId=id;
    update();
  }
  function resetSelection(){
    pending.clear();
    for(const box of $('historyOtherExpenseList').querySelectorAll('[data-history-other-id]')){
      box.checked=Boolean(rows.get(box.dataset.historyOtherId).isOtherPersonExpense);
    }
    $('otherExpenseMessage').textContent='';
    update();
  }
  async function save(){
    const panel=$('historyOtherExpenseWrap');
    if(busy||!pending.size||month!==selectedMonth||currentScreen!=='correction'||
      !confirmDiscardCorrection(panel))return;
    const targetMonth=month,info=reviewInfo(),changes=new Map(pending);
    if(!confirm(monthLabel(targetMonth)+'のカード明細を更新します。\n'+changeLabel(info)+
      '\n自己負担の増減 '+A.formatSigned(info.total)+'\n保存しますか？'))return;
    $('otherExpenseMessage').textContent='';
    busy=true;update();
    try{
      const all=await DB.getAll('transactions');
      const updated=prepareOtherExpenseChanges(all,changes,targetMonth,DB.now());
      await DB.atomicChanges({transactions:updated},{},null,{transactions:all});
      if(currentScreen==='correction'&&selectedMonth===targetMonth){
        try{
          await renderCorrections();
          $('otherExpenseMessage').textContent=updatedMessage(changes.size);
        }catch(error){
          for(const row of updated)rows.set(row.id,row);
          resetSelection();
          captureCorrectionBaseline(panel);
          $('otherExpenseMessage').textContent=updatedMessage(changes.size)+' 表示の更新に失敗しました。画面を開き直してください。';
          console.error(error);
        }
      }
      toast(updatedMessage(changes.size));
    }catch(error){
      if(selectedMonth===targetMonth)$('otherExpenseMessage').textContent='保存できませんでした。'+error.message;
    }finally{busy=false;update();}
  }
  function updatedMessage(count){return count+'件の自己負担設定を保存しました。';}
  async function render(){
    const request=++renderRequest,targetMonth=selectedMonth,all=await DB.getAll('transactions');
    if(request!==renderRequest||targetMonth!==selectedMonth)return;
    const monthChanged=month!==targetMonth;
    month=targetMonth;pending.clear();
    if(monthChanged){
      visibleCount=24;
      $('otherExpenseCategory').value='';$('otherExpenseQuery').value='';$('otherExpenseMinimum').value='';
      $('otherExpenseStatus').value='all';$('otherExpenseMessage').textContent='';
    }
    const items=all.filter(row=>isOtherExpenseRow(row,month)).sort((a,b)=>
      b.amount-a.amount||String(b.date).localeCompare(String(a.date))||String(a.id).localeCompare(String(b.id)));
    rows=new Map(items.map(row=>[row.id,row]));
    totals=A.cashflowSummary(month,all.filter(row=>row.month===month)).categories;
    const category=$('otherExpenseCategory'),categoryValues=new Set(items.map(displayCategory));
    const previous=category.value;
    category.innerHTML='<option value="">すべて</option>'+[...categoryValues].sort((a,b)=>a.localeCompare(b,'ja'))
      .map(name=>'<option value="'+esc(name)+'">'+esc(name)+'</option>').join('');
    category.value=categoryValues.has(previous)?previous:'';
    $('historyOtherExpenseList').innerHTML=items.map(row=>{
      const category=displayCategory(row),editable=otherExpenseEditable(row,all);
      const name=row.merchantNormalized||row.merchantRaw||'カード利用';
      return `<div class="review-row other-expense-row" data-other-expense-row data-editable="${editable}">
        <div class="review-main"><div><strong>${esc(name)}</strong><span class="muted">${esc(row.date)} ／ ${esc(category)}</span></div><strong>${formatYen(row.amount)}</strong></div>
        <div class="other-expense-options"><label class="checkbox-row"><input type="checkbox" data-history-other-id="${esc(row.id)}" aria-label="${esc(name)} ${formatYen(row.amount)}を全額他人負担にする" ${row.isOtherPersonExpense?'checked':''} ${editable?'':'disabled'}> 全額が他人負担</label>
        ${!editable?'<small class="muted">立替・精算などの設定あり</small>':
          !row.isOtherPersonExpense?`<button type="button" class="text-btn" data-other-expense-advance="${esc(row.id)}">立替額を入力</button>`:''}</div></div>`;
    }).join('');
    update();
  }
  function bind(){
    for(const id of filters){
      const el=$(id);
      el.addEventListener(el.tagName==='SELECT'?'change':'input',()=>{visibleCount=24;update();});
    }
    const list=$('historyOtherExpenseList');
    list.addEventListener('change',event=>{
      const box=event.target.closest('[data-history-other-id]');
      if(!box||box.disabled||busy)return;
      rememberChoice(box);
      $('otherExpenseMessage').textContent='';update();
    });
    list.addEventListener('click',event=>{
      const button=event.target.closest('[data-other-expense-advance]');
      if(button&&!button.disabled&&!busy){
        const id=button.dataset.otherExpenseAdvance;
        void setCardAdvance(id,rows.get(id));
      }
    });
    $('otherExpenseSelectVisible').onclick=()=>{
      if(busy||$('otherExpenseSelectVisible').hidden)return;
      for(const box of selectableVisible()){box.checked=true;rememberChoice(box);}
      $('otherExpenseMessage').textContent='';update();
    };
    $('otherExpenseMore').onclick=()=>{visibleCount+=24;update();};
    $('otherExpenseReset').onclick=resetSelection;
    $('otherExpenseSave').onclick=()=>void save();
  }
  return {render,bind,focusTarget};
})();
function renderCsvPrepared(){const p=preparedCsv;if(!p)return;const excludedRows=p.excludedRows||[],excluded=excludedRows.length,invalid=p.invalidRows.length;const review=p.newRows.filter(r=>r.category==='未分類'||r.kind==='refund').concat(p.invalidRows);const suggestions=p.newRows.filter(r=>r.category!=='未分類'&&(r.categorySource==='rule'||r.categorySource==='heuristic')).length;const excludedSummary=excluded?`<div class="muted">対象外：${esc(excludedRows[0]?.reason||'対象外行')} ${excluded}件</div>`:'';$('csvPreview').innerHTML=`<div class="summary-strip"><div>新規<b>${p.newRows.length}</b></div><div>重複<b>${p.duplicateRows.length}</b></div><div>除外・不正<b>${invalid}</b></div><div>要確認<b>${review.length}</b></div></div><p class="muted">対象期間：${esc(rangeText(p.newRows))}${p.statementAmount!=null?` / 請求合計候補 ${formatYen(p.statementAmount)}`:''}${p.paymentDate?` / 支払日候補 ${esc(p.paymentDate)}`:''}</p><p class="muted">自動分類候補：${suggestions}件（店舗名による推定です。商品内容が異なる場合は分類を変更してください）</p>${excludedSummary}`;
  void renderCsvAdvanceMatches();void r10RenderIncoming();renderCsvOtherExpenses();renderCsvMerchantEdits();renderCsvMeals();$('csvImportButton').classList.toggle('hidden',p.newRows.length===0);
}
function renderCsvMeals(){const p=preparedCsv;if(!p)return;const food=p.newRows.filter(r=>r.category==='食費');if(!food.length){$('csvMeals').classList.add('hidden');return;}$('csvMeals').classList.remove('hidden');$('csvMeals').innerHTML='<h3>食費だけ確認</h3><p class="muted">未分類のままでも登録できます。</p>'+food.map(r=>`<div class="review-row"><div class="review-main"><div><strong>${esc(r.merchantNormalized)}</strong><span class="muted">${esc(r.date)}${r.time?` ${esc(r.time)}`:''}</span></div><strong>${formatYen(r.amount)}</strong></div><div class="meal-buttons">${mealOptions.slice(1).map(([v,l])=>`<button type="button" data-meal-key="${esc(r.sourceRowKey)}" data-meal="${v}" class="${r.mealType===v?'active':''}">${l}</button>`).join('')}<button type="button" data-meal-key="${esc(r.sourceRowKey)}" data-meal="none" class="${!r.mealType?'active':''}">後で</button><button type="button" data-food-off="${esc(r.sourceRowKey)}">食費ではない</button></div></div>`).join('');$$('[data-meal-key]').forEach(b=>b.onclick=()=>{const r=p.newRows.find(x=>x.sourceRowKey===b.dataset.mealKey);if(r){r.mealType=b.dataset.meal==='none'?null:b.dataset.meal;if(b.dataset.meal!=='none')r.categoryConfirmed=true;renderCsvMeals();scheduleCsvDraftSave();}});$$('[data-food-off]').forEach(b=>b.onclick=()=>{const r=p.newRows.find(x=>x.sourceRowKey===b.dataset.foodOff);if(r){r.category='未分類';r.mealType=null;r.categoryConfirmed=true;renderCsvPrepared();scheduleCsvDraftSave();}});}
function rangeText(rows){const ds=rows.map(x=>x.date).filter(Boolean).sort();return ds.length?`${ds[0]}〜${ds[ds.length-1]}`:'—';}
async function importPreparedCsv(){
  if(csvImportInProgress||manualExpenseBusy)return;
  const p=preparedCsv;if(!p||!p.newRows.length)return;
  csvImportInProgress=true;$('csvImportButton').disabled=true;
  try{
    await flushCsvDraftSave();
    if((await reconcileCsvDraftRows(p)).alreadyImported)throw new Error('このCSVはすでに取込済みです。');
    if(!p.newRows.length){renderCsvPrepared();throw new Error('未登録の明細はありません。');}
    const guard=await DB.householdEvidence(),advanceBefore=guard.transactions;
    const ordinaryMatches=r10ValidateIncoming(p,advanceBefore);if(ordinaryMatches.size&&!confirm(ordinaryMatches.size+'件の手入力支出を同じ取引としてCSV明細に統合します。元の手入力は照合記録に保存します。\n'+[...ordinaryMatches].map(([k,t])=>{const r=p.newRows.find(x=>x.sourceRowKey===k);return t.date+' '+formatYen(t.amount)+' '+(t.merchantNormalized||t.category)+' → '+(r.merchantNormalized||r.merchantRaw);}).join('\n')+'\nよろしいですか？'))return;
    const matches=validateAdvanceMatches(p,advanceBefore);
    if(matches.size&&!confirm(matches.size+'件のCSVと事前立替を紐づけます。同じ取引であることを確認しましたか？'))return;
    const at=DB.now(),importId=DB.uid('dcard'),manualUpdates=[];
    const txs=p.newRows.map(r=>{
      let t={id:DB.uid('tx'),date:r.date,time:r.time||null,month:DB.monthOfDate(r.date),kind:r.kind,
        amount:r.amount,paymentMethod:r.paymentMethod,merchantRaw:r.merchantRaw,merchantNormalized:r.merchantNormalized,
        category:r.category,mealType:r.mealType||null,isTemporaryExpense:false,sourceType:'dcard_csv',sourceImportId:importId,
        sourceRowKey:r.sourceRowKey,sourceLine:r.sourceLine,paymentType:r.paymentType,note:r.note,isOtherPersonExpense:!!r.isOtherPersonExpense,createdAt:at,updatedAt:at};
      const manual=matches.get(r.sourceRowKey);
      if(manual){t.ownShare=n(manual.ownShare);t.advanceShare=n(manual.advanceShare);t.advanceRecordId=manual.id;
        if(t.ownShare>0&&!r.categoryConfirmed&&manual.category&&manual.category!=='未分類'){t.category=manual.category;t.mealType=t.category==='食費'?manual.mealType||null:null;}
        manualUpdates.push({...manual,kind:'advance_linked',linkedCsvTransactionId:t.id,updatedAt:at});}
      const ordinary=ordinaryMatches.get(r.sourceRowKey);if(ordinary){t=r10Evidence(t,ordinary,at);if(!r.categoryConfirmed&&ordinary.category&&ordinary.category!=='未分類'){t.category=ordinary.category;t.mealType=t.category==='食費'?ordinary.mealType||null:null;}t.isTemporaryExpense=!!ordinary.isTemporaryExpense;}return t;
    });
    const cardImport={id:importId,importedAt:at,fileName:p.fileName,fileSize:p.fileSize,fileHash:p.fileHash,
      rowCount:p.rows.length+(p.excludedRows||[]).length,importedCount:txs.length,
      skippedCount:p.invalidRows.length+(p.excludedRows||[]).length,duplicateCount:p.duplicateRows.length,
      targetRange:rangeText(p.newRows),paymentDate:p.paymentDate||null,statementAmount:p.statementAmount,createdAt:at};
    const plans=p.statementAmount!=null?[{id:`dcard:${p.paymentDate||p.fileHash.slice(0,12)}`,
      name:'dカード引落',dueDate:p.paymentDate||null,amount:p.statementAmount,type:'card',status:'planned',
      reservedAmount:0,sourceImportId:importId,createdAt:at,updatedAt:at}]:[];
    const months=[...new Set(txs.map(t=>t.month))],statuses=[];
    for(const m of months){const st=await DB.getMonthStatus(m);
      if(st.completedAt){st.postCompletionUpdatedAt=at;st.postCompletionChangeCount=n(st.postCompletionChangeCount)+txs.filter(t=>t.month===m).length;}
      st.completionItems.dcard=true;st.cardCsvUpdatedAt=at;
      const vals=Object.values(st.completionItems||{});st.completionRate=vals.length?Math.round(vals.filter(Boolean).length/vals.length*100):0;
      st.updatedAt=at;statuses.push(st);
    }
    const oldRules=(await DB.getAll('categoryRules')).filter(x=>x.matchType==='merchant_exact'),confirmed=new Map(),rules=[];
    for(const r of p.newRows)if(r.categoryConfirmed&&r.category&&r.category!=='未分類'&&r.merchantRaw)confirmed.set(DC.normalizeMerchant(r.merchantRaw),r);
    for(const [pattern,r] of confirmed){
      const prior=oldRules.find(x=>x.pattern===pattern);
      if(prior)rules.push({...prior,category:r.category,mealType:r.category==='食費'?(r.mealType||null):null,enabled:true,updatedAt:at});
      else rules.push({id:DB.uid('rule'),matchType:'merchant_exact',pattern,category:r.category,mealType:r.category==='食費'?(r.mealType||null):null,enabled:true,createdAt:at});
    }
    await DB.atomicChanges({transactions:[...txs,...manualUpdates],cardImports:[cardImport],
      paymentPlans:plans,monthStatus:statuses,categoryRules:rules},{settings:[CSV_DRAFT_KEY],transactions:[...ordinaryMatches.values()].map(t=>t.id)},{rows:txs,expected:DB.advanceImportCandidates(advanceBefore,txs)},guard);
    clearTimeout(csvDraftSaveTimer);csvDraftSaveTimer=null;++csvDraftGeneration;
    await csvDraftSaveChain.catch(()=>{});await refreshCsvDraftControls();csvDraftMessage('');
    $('csvMerchantEditWrap').classList.add('hidden');$('csvMerchantEditList').innerHTML='';
    $('csvPreview').innerHTML=`<div class="alert good"><strong>${txs.length}件を登録しました</strong><div class="muted">事前立替との紐づけ ${matches.size}件 / 手入力との照合 ${ordinaryMatches.size}件 / ${months.map(monthLabel).join(' / ')}</div>${months.map(m=>`<button type="button" class="text-btn" data-other-expense-month="${esc(m)}">${esc(monthLabel(m))}の他人負担を修正</button>`).join('')}</div>`;
    $('csvPreview').querySelectorAll('[data-other-expense-month]').forEach(button=>button.onclick=async()=>{
      const month=button.dataset.otherExpenseMonth;
      if(!await showScreen('correction'))return;
      if(month!==selectedMonth){$('globalMonth').value=month;await $('globalMonth').onchange();}
      RepairUI.legacyOpen('historyOtherExpenseWrap');
    });
    for(const id of ['csvReview','csvMeals','csvAdvanceMatches','csvOrdinaryMatches','csvImportButton'])$(id).classList.add('hidden');
    $('dcardFile').value='';preparedCsv=null;toast('dカードCSVを取り込みました。');await renderHome();
  }catch(e){console.error(e);if(e.message?.includes('CSV照合候補を再確認'))void renderCsvAdvanceMatches();toast('取込に失敗しました: '+e.message);}
  finally{csvImportInProgress=false;$('csvImportButton').disabled=false;}
}
function renderWalletMovementNotice(walletLive){
  const walletDirty=!!walletLive.isEstimated;
  $('walletMovementNotice').classList.toggle('hidden',!walletDirty);
  if(walletDirty)$('walletMovementNotice').innerHTML=`<div class="alert warn"><strong>財布の推定残高 ${formatYen(walletLive.value)}</strong><div class="muted">最終確認 ${formatYen(walletLive.baseValue)} / 確認後の増減 ${A.formatSigned(walletLive.movement)}。実残高を確認して月末残高を更新できます。</div></div>`;
}
async function renderMonthEnd(){
  const walletLive=await A.liveCashBalance(selectedMonth);
  renderWalletMovementNotice(walletLive);
  const accounts=(await DB.getAll('accounts')).filter(x=>x.active!==false).sort((a,b)=>n(a.sortOrder)-n(b.sortOrder));const rows=[];
  $('monthEndBankPrompt').classList.toggle('hidden',accounts.some(x=>x.category==='bank'));
  for(const a of accounts){
    const cur=await DB.get('assetSnapshots',[selectedMonth,a.id]),prev=await DB.latestSnapshot(a.id,DB.prevMonth(selectedMonth));
    const live=a.id==='cash-wallet'?walletLive:null;
    const liveDirty=!!live?.isEstimated;
    const val=live&&live.value!=null?live.value:(cur?cur.value:(prev?prev.value:''));
    const diff=prev&&val!==''?n(val)-n(prev.value):'';
    const meta=liveDirty?`確認時 ${formatYen(live.baseValue)} / 自動反映 ${A.formatSigned(live.movement)}`:`前回 ${prev?formatYen(prev.value):'—'}`;
    const badge=liveDirty?'推定残高':(cur?.confirmed?'確認済':'未確認');
    const sameDisabled=!prev||liveDirty?'disabled':'';
    const confirmWallet=a.id==='cash-wallet'&&selectedMonth===DB.currentMonth()&&(liveDirty||live?.transfers?.pending.length)
      ?'<button type="button" id="confirmWalletActual">この金額で実残高を確認</button>':'';
    rows.push(`<div class="asset-row" data-asset="${a.id}"><div class="asset-head"><div><strong>${esc(a.name)}</strong><div class="status-meta">${meta}</div></div><span class="badge">${badge}</span></div><div class="asset-values"><label>今月値<input data-asset-value="${a.id}" type="text" inputmode="numeric" autocomplete="off" value="${formatAmount(val)}"></label><label>差額<input type="text" value="${diff===''?'':formatSignedAmount(diff)}" readonly></label></div><div class="inline-actions"><button data-asset-same="${a.id}" ${sameDisabled}>変更なし</button>${confirmWallet}</div></div>`);
  }
  $('monthEndAccounts').innerHTML=rows.join('');bindMonthEndAutoSave('asset');$$('[data-asset-same]').forEach(b=>b.onclick=()=>saveAsset(b.dataset.assetSame,true));
  const confirmWallet=$('confirmWalletActual');
  if(confirmWallet)confirmWallet.onclick=()=>saveAsset('cash-wallet',false);
  const points=(await DB.getAll('pointAccounts')).filter(x=>x.active!==false).sort((a,b)=>n(a.sortOrder)-n(b.sortOrder));const prows=[];for(const p of points){const cur=await DB.get('pointSnapshots',[selectedMonth,p.id]),prev=await DB.latestPointSnapshot(p.id,DB.prevMonth(selectedMonth));const val=cur?cur.value:(prev?prev.value:'');const diff=prev&&val!==''?n(val)-n(prev.value):'';prows.push(`<div class="asset-row"><div class="asset-head"><div><strong>${esc(p.name)}</strong><div class="status-meta">前回 ${prev?n(prev.value).toLocaleString('ja-JP')+' pt':'—'}</div></div><span class="badge">${cur?.confirmed?'確認済':'未確認'}</span></div><div class="asset-values"><label>今月<input data-point-value="${p.id}" type="text" inputmode="numeric" autocomplete="off" value="${formatAmount(val)}"></label><label>差額<input type="text" value="${diff===''?'':formatSignedAmount(diff)}" readonly></label></div><div class="inline-actions"><button data-point-same="${p.id}" ${prev?'':'disabled'}>変更なし</button></div></div>`);}
  $('monthEndPoints').innerHTML=prows.join('');bindMonthEndAutoSave('point');$$('[data-point-same]').forEach(b=>b.onclick=()=>savePoint(b.dataset.pointSame,true));await renderChecklist();
}

function monthEndInputs(){return $$('[data-asset-value],[data-point-value]');}
function markMonthEndDirty(input){
  input.dataset.dirty='true';
  const badge=input.closest('.asset-row')?.querySelector('.asset-head .badge');
  if(badge)badge.textContent='未保存';
}
function markMonthEndStatus(input,status){
  const badge=input.closest('.asset-row')?.querySelector('.asset-head .badge');
  if(badge)badge.textContent=status;
}
function bindMonthEndAutoSave(type){
  const attr=type==='asset'?'data-asset-value':'data-point-value';
  $$('['+attr+']').forEach(input=>{
    input.dataset.dirty='false';
    input.oncompositionstart=()=>{input.isComposing=true;};
    input.oninput=()=>{formatAmountInput(input);markMonthEndDirty(input);};
    input.oncompositionend=()=>{input.isComposing=false;formatAmountInput(input);markMonthEndDirty(input);};
    input.onchange=()=>{if(input.dataset.dirty==='true')void persistMonthEndInput(input);};
    input.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();input.blur();}};
  });
}
function persistMonthEndInput(input,same=false){
  if(!input)return Promise.resolve(false);
  if(input._monthEndSave){
    return input._monthEndSave.then(ok=>{
      if(!ok)return false;
      if(same||input.dataset.dirty==='true')return persistMonthEndInput(input,same);
      return true;
    });
  }
  const isAsset=input.hasAttribute('data-asset-value');
  const id=input.getAttribute(isAsset?'data-asset-value':'data-point-value');
  const month=selectedMonth,raw=input.value.trim();
  const task=monthEndWriteQueue.catch(()=>{}).then(async()=>{
    try{
      const previous=isAsset?await DB.latestSnapshot(id,DB.prevMonth(month)):await DB.latestPointSnapshot(id,DB.prevMonth(month));
      if(same&&!previous)throw new Error('前月値がありません。');
      if(isAsset&&same&&id==='cash-wallet'&&month===DB.currentMonth()){
        const live=await A.liveCashBalance(month,id);
        if(live.isEstimated)throw new Error('現金移動が反映されています。現在残高を確認してください。');
      }
      if(!same&&raw==='')throw new Error('残高を入力してください。');
      const value=same?Number(previous.value):parseAmount(raw);
      if(!Number.isSafeInteger(value)||value<0)throw new Error('0以上の整数で入力してください。');
      const at=DB.now();
      if(isAsset){
        await HAM.TransferUI.store.saveBalanceSnapshot({month,accountId:id,value,confirmed:true,confirmedAt:at,updatedAt:at});
      }else{
        await DB.put('pointSnapshots',{month,pointAccountId:id,value,confirmed:true,updatedAt:at});
      }
      if(same)input.value=formatAmount(value);
      if(same||input.value.trim()===raw){
        input.dataset.dirty='false';
        markMonthEndStatus(input,'保存済・確認済');
      }else{
        input.dataset.dirty='true';
        markMonthEndStatus(input,'未保存');
      }
      const delta=input.closest('.asset-row')?.querySelector('input[readonly]');
      if(delta)delta.value=previous?formatSignedAmount(value-Number(previous.value)):'';
      if(isAsset&&id==='cash-wallet'&&month===selectedMonth&&input.isConnected){
        const live=await A.liveCashBalance(month,id);
        renderWalletMovementNotice(live);
        if(!live.isEstimated&&!live.transfers?.pending.length)$('confirmWalletActual')?.remove();
      }
      await renderChecklist();
      return true;
    }catch(err){
      input.dataset.dirty='true';
      markMonthEndStatus(input,'保存失敗');
      toast('保存できません: '+err.message);
      return false;
    }
  });
  monthEndWriteQueue=task.catch(()=>{});
  input._monthEndSave=task;
  void task.finally(()=>{if(input._monthEndSave===task)input._monthEndSave=null;});
  return task;
}
async function flushMonthEndEdits(){
  for(let i=0;i<3;i++){
    const pending=monthEndInputs().filter(input=>input.dataset.dirty==='true'||input._monthEndSave);
    if(!pending.length)return true;
    const completed=await Promise.all(pending.map(input=>persistMonthEndInput(input)));
    if(completed.some(ok=>!ok)){
      toast('未保存の項目があります。入力を確認してください。');
      return false;
    }
  }
  const clean=!monthEndInputs().some(input=>input.dataset.dirty==='true'||input._monthEndSave);
  if(!clean)toast('保存中です。少ししてから操作してください。');
  return clean;
}
async function saveAsset(id,same){
  const input=document.querySelector(`[data-asset-value="${CSS.escape(id)}"]`);
  const ok=await persistMonthEndInput(input,same);
  if(ok)toast('資産残高を保存しました。');
}
async function savePoint(id,same){
  const input=document.querySelector(`[data-point-value="${CSS.escape(id)}"]`);
  const ok=await persistMonthEndInput(input,same);
  if(ok)toast('ポイント残高を保存しました。');
}
function itemLabel(k){return ({dcard:'dカードCSV',bank:'銀行',cash:'現金',stock:'株式',dc:'DC',points:'ポイント',rent:'家賃',income:'主要収入'})[k]||k;}
async function recomputeMonthStatus(month,save=true){const st=await DB.getMonthStatus(month);const builtins=new Set(['cash-wallet','stock-total','dc-total','dpoint']);const allAccounts=(await DB.getAll('accounts')).filter(x=>x.active!==false);const ac=[];for(const x of allAccounts){if(builtins.has(x.id)||!x.createdAt||String(x.createdAt).slice(0,7)<=month||await DB.get('assetSnapshots',[month,x.id]))ac.push(x);}for(const cat of ['bank','cash','stock','dc']){const list=ac.filter(x=>x.category===cat);if(!list.length){st.completionItems[cat]=true;continue;}const checks=[];for(const x of list){const snap=await DB.get('assetSnapshots',[month,x.id]);let ok=!!snap?.confirmed;if(ok&&x.id==='cash-wallet'&&month===DB.currentMonth()){const live=await A.liveCashBalance(month,x.id);if(live.isEstimated)ok=false;}checks.push(ok);}st.completionItems[cat]=checks.every(Boolean);}const pts=(await DB.getAll('pointAccounts')).filter(x=>x.active!==false&&(x.id==='dpoint'||!x.createdAt||String(x.createdAt).slice(0,7)<=month));st.completionItems.points=pts.length?(await Promise.all(pts.map(x=>DB.get('pointSnapshots',[month,x.id])))).every(x=>x?.confirmed):true;const tx=await A.monthTransactions(month);if(tx.some(x=>x.kind==='income'))st.completionItems.income=true;if(tx.some(x=>x.kind==='expense'&&x.category==='家賃'))st.completionItems.rent=true;return save?await DB.saveMonthStatus(st):({...st,completionRate:Math.round(Object.values(st.completionItems).filter(Boolean).length/Object.values(st.completionItems).length*100)});}
async function renderChecklist(){const st=await recomputeMonthStatus(selectedMonth);const bankAccounts=[];for(const x of (await DB.getAll('accounts')).filter(x=>x.active!==false&&x.category==='bank')){if(!x.createdAt||String(x.createdAt).slice(0,7)<=selectedMonth||await DB.get('assetSnapshots',[selectedMonth,x.id]))bankAccounts.push(x);}$('monthEndProgress').textContent=`${st.completionRate}%`;const keys=['dcard','bank','cash','stock','dc','points','rent','income'];$('monthEndChecklist').innerHTML=keys.map(k=>`<div class="status-row"><div><strong>${itemLabel(k)}</strong>${k==='dcard'&&st.cardCsvUpdatedAt?`<div class="status-meta">最終取込 ${new Date(st.cardCsvUpdatedAt).toLocaleString('ja-JP')}</div>`:''}</div><div>${k==='bank'&&!bankAccounts.length?'<span class="badge">対象なし</span>':st.completionItems[k]?'<span class="badge">確認済</span>':(['dcard','rent','income'].includes(k)?`<button data-check-item="${k}">確認済みにする</button>`:'<span class="badge">未確認</span>')}</div></div>`).join('');$$('[data-check-item]').forEach(b=>b.onclick=async()=>{const s=await DB.getMonthStatus(selectedMonth);s.completionItems[b.dataset.checkItem]=true;await DB.saveMonthStatus(s);await renderChecklist();});$('completeMonthButton').disabled=st.completionRate<100;$('completeMonthButton').title=st.completionRate<100?'未確認項目があります':'';}
async function completeMonth(){if(!(await flushMonthEndEdits()))return;const st=await recomputeMonthStatus(selectedMonth);if(st.completionRate<100)return toast('未確認項目があります。');st.completedAt=DB.now();await DB.saveMonthStatus(st);toast(`${monthLabel(selectedMonth)}の更新を完了しました。`);await renderHome();}


async function renderHouseholdQuality(month,lookup,profileModels){
  const report=await A.householdQualityReport(month,profileModels);
  const stats=A.livingExpenseAnalysis(report);
  const eligible=report.rows.filter(r=>r.sampleEligible).length;
  lookup('householdQualitySummary').textContent=
    report.rows.length+'か月中、分析対象 '+eligible+'か月。各月に適用される入力方式と確認条件で判定します。実際の収支は変更しません。';
  lookup('householdQualityRows').innerHTML=report.rows.map(r=>{
    const card=r.coverage.complete?'カード明細あり':
      r.coverage.pending?'カード締め待ち／一部未取込':'カード明細未取込（発行前を含む）';
    const months=r.coverage.checks.filter(x=>!x.imported).map(x=>x.paymentMonth+'月支払分').join('、');
    const flags=[!r.income&&(!r.profile||r.profile.required.includes('income'))?(r.profile?.proof?'収入0円（確認済）':'収入未登録'):null,!r.rent&&(!r.profile||r.profile.required.includes('rent'))?(r.profile?.proof?'家賃0円（確認済）':'家賃未登録'):null,...(r.profile?.blockers||[]),
      r.unclassified?'未分類 '+r.unclassified+'件':null].filter(Boolean);
    const manual=r.profile?.mode==='manual';const label=r.sampleEligible?'分析対象':manual?'分析条件未充足':card;
    return `<div class="quality-month-row"><div class="quality-month-title"><strong>${esc(monthLabel(r.month))}</strong><span class="badge">${esc(label)}</span></div>
       <div class="muted">${esc(manual?(r.profile.proof?'手入力：登録内容確認済み':'手入力：登録内容未確認'):(r.coverage.complete?'dカード：必要な2請求期間を取込済み':'dカード：'+card+(months?'（'+months+'）':'')))}</div>
       <div class="muted">${esc(flags.length?flags.join('／'):'対象月の基本確認項目・分類に問題なし')}</div></div>`;
  }).join('');
  if(!stats.months){
    lookup('livingCostMetrics').innerHTML='<p class="muted">分析対象月がありません。対象月の入力方式・必要な登録内容・分類を確認してください。</p>';
    lookup('livingCostBreakdown').textContent='';
    return;
  }
  const display=await profileReadDisplay(),sample=report.sample;
  const reference=sample.map(r=>r.expense-display.exclude.reduce((sum,c)=>sum+(r.categories[c]||0),0));
  const sorted=reference.slice().sort((a,b)=>a-b),mid=Math.floor(sorted.length/2);
  const avg=xs=>xs.reduce((a,b)=>a+b,0)/xs.length;
  const refLabel=display.exclude.length?display.exclude.join('・')+'を除く':'全支出';
  lookup('livingCostMetrics').innerHTML=[
    metric('月平均支出',stats.average,'対象 '+stats.months+'か月'),
    metric('支出中央値',stats.median,'対象月のみ'),
    ...(display.exclude.length?[metric(refLabel+'参考平均',avg(reference),'実支出とは別の参考値'),metric('同じ条件の中央値',sorted.length%2?sorted[mid]:(sorted[mid-1]+sorted[mid])/2,'対象月のみ')]:[])
  ].join('');
  lookup('livingCostBreakdown').innerHTML=`<p class="muted">対象月：${esc(stats.monthsList.map(m=>String(Number(m.slice(5,7)))+'月').join('、'))}</p><div class="quality-average-rows">${display.priority.map(c=>`<div><span>${esc(c)}（月平均）</span><strong>${formatYen(avg(sample.map(r=>r.categories[c]||0)))}</strong></div>`).join('')}</div><p class="muted">優先費目と参考除外は表示用の設定です。実支出・実質貯蓄・資産集計からは除外しません。</p>`;
}

async function renderAnnualExpense(month,lookup){
  const report=await A.annualCumulative(month);
  const quality=await A.householdQualityReport(month);
  const incomplete=quality.rows.some(row=>!row.sampleEligible);
  const average=value=>formatYen(Math.round(value/report.monthsCount));
  lookup('annualExpenseTitle').textContent=report.year+'年 '+(report.monthsCount===12?'年間合計':'1〜'+Number(month.slice(5,7))+'月累計');
  lookup('annualExpenseTotals').innerHTML=[
    metric('収入累計',report.income,'月平均 '+average(report.income)),
    metric('支出累計',report.expense,'月平均 '+average(report.expense)),
    metric('収支累計',report.saving,'月平均 '+average(report.saving))
  ].join('');
  lookup('annualExpenseNote').textContent='月平均は1〜'+Number(month.slice(5,7))+'月の'+report.monthsCount+'か月で累計を割った単純平均（円未満四捨五入）です。'+
    (incomplete?'データ充足条件を満たさない月があるため、累計・平均とも暫定値です。':'データ充足の基本条件は満たしていますが、現金支出等の未登録までは検知できません。')+
    ' 収支取引がある月は'+report.monthsWithEntries+'/'+report.monthsCount+'か月。未登録月は0円として計算します。分析対象月だけの平均・中央値は上の「生活費の実力分析」で確認してください。';
  const incomeRows=Object.entries(report.incomeCategories).filter(([,v])=>v!==0).sort((a,b)=>b[1]-a[1]);
  lookup('annualIncomeCategories').innerHTML=incomeRows.length?incomeRows.map(([kind,amount])=>'<tr><td>'+esc(kind)+'</td><td><span class="annual-cumulative">'+formatYen(amount)+'</span><span class="annual-average">月平均 '+average(amount)+'</span></td><td>'+(report.income>0?(amount/report.income*100).toFixed(1)+'%':'—')+'</td></tr>').join(''):'<tr><td colspan="3">収入の登録がありません。</td></tr>';
  const rows=Object.entries(report.categories).filter(([,value])=>value!==0).sort((a,b)=>b[1]-a[1]);
  lookup('annualExpenseCategories').innerHTML=rows.length?rows.map(([category,amount])=>
    '<tr><td>'+esc(category)+'</td><td><span class="annual-cumulative">'+formatYen(amount)+'</span><span class="annual-average">月平均 '+average(amount)+'</span></td><td>'+
    (report.expense>0?(amount/report.expense*100).toFixed(1)+'%':'—')+'</td></tr>').join(''):
    '<tr><td colspan="3">登録済みの支出がありません。</td></tr>';
}

async function renderStockYearComparison(month,lookup){
  const x=await A.stockYearComparison(month);
  lookup('historyStockYoY').innerHTML=x.available?
    '<div class="metric-grid">'+metric('前年同月比',x.delta,'前年差（'+esc(x.previous)+'）')+
    metric('当月株式評価額',x.current,'前年 '+formatYen(x.prior))+'</div>'+
    '<p class="muted">前年差率：'+(x.rate===null?'算定不可':x.rate.toFixed(1)+'%')+'</p>':
    '<p class="muted">'+esc(x.reason)+'</p>';
}
// Read-only asset analysis; staged together with the other analysis cards.
function renderConfirmedAssetTrend(data,lookup=$){
  const rows=[...data].reverse(),selected=data[0];
  const max=Math.max(10000,...rows.flatMap(r=>[r.total.value,r.liquid.value]).filter(v=>v!==null));
  const top=Math.max(1,Math.ceil(max/Math.pow(10,Math.floor(Math.log10(max))))*Math.pow(10,Math.floor(Math.log10(max))));
  const x=i=>52+i*46,y=v=>126-v/top*104;
  const series=(key,cls)=>rows.map((r,i)=>{
    const v=r[key].value;if(v===null)return '';
    const prev=rows[i-1],pv=prev?.[key].value;
    const scope=q=>JSON.stringify(q.rows.filter(a=>key==='total'||['bank','cash'].includes(a.category)).map(a=>a.id).sort());
    return (pv!=null&&scope(prev)===scope(r)?`<line class="${cls}" x1="${x(i-1)}" y1="${y(pv)}" x2="${x(i)}" y2="${y(v)}"/>`:'')+`<circle class="${cls}" cx="${x(i)}" cy="${y(v)}" r="3.3"><title>${esc(r.month)} ${esc(formatYen(v))}</title></circle>`;
  }).join('');
  const axis=[0,.5,1].map(f=>`<line class="asset-axis" x1="48" x2="290" y1="${y(top*f)}" y2="${y(top*f)}"/><text x="44" y="${y(top*f)+3}" text-anchor="end">${(top*f/10000).toLocaleString('ja-JP',{maximumFractionDigits:2})}</text>`).join('');
  const labels=rows.map((r,i)=>`<text x="${x(i)}" y="143" text-anchor="middle">${esc(r.month.slice(2).replace('-','/'))}</text>`).join('');
  const chart=`<svg viewBox="0 0 302 153" class="asset-chart" role="img" aria-label="確認済み総資産と流動資産の6か月推移。欠損月では線を切断。縦軸万円"><text x="4" y="10">万円</text>${axis}${series('total','asset-total-line')}${series('liquid','asset-liquid-line')}${labels}</svg>`;
  const amount=v=>v===null?'—':formatYen(v);
  const states=r=>!r.past?'月途中':!r.total.expected?'対象なし':r.total.value!==null?'確認済み':`未確認あり（${r.total.count}/${r.total.expected}）`;
  lookup('historyAssetTrend').innerHTML=`<div class="asset-chart-key"><span><i class="asset-total-key"></i>総資産</span><span><i class="asset-liquid-key"></i>流動資産（銀行・現金）</span></div>${rows.some(r=>r.total.value!==null||r.liquid.value!==null)?chart:'<p class="muted">グラフに表示できる確認済みの過去月残高がありません。</p>'}<div class="asset-trend-table"><table><thead><tr><th>月</th><th>総資産</th><th>流動資産</th></tr></thead><tbody>${rows.map(r=>`<tr data-asset-month="${esc(r.month)}"><td>${esc(r.month.slice(2).replace('-','/'))}<small>${states(r)}</small></td><td>${amount(r.total.value)}</td><td>${amount(r.liquid.value)}</td></tr>`).join('')}</tbody></table></div><p class="finance-note">— は未確認・対象なし・当月途中。0円は確認済みの0円です。口座構成が変わる月は線をつなぎません。資産増減は運用損益・貯蓄額とは異なります。</p>`;
  const labels2={bank:'銀行預金',cash:'現金',stock:'株式',dc:'DC',other:'その他資産',unknown:'種別不明'};
  const c=selected.composition,known=selected.total.known,complete=selected.total.value!==null;
  const denom=known||1;
  const caption=complete?'確認済み総資産':selected.past?'確認済み分のみ（総資産未確定）':'当月の確認登録分（途中・推計未反映）';
  const segments=c.filter(r=>r.known>0).map(r=>`<span style="background:${chartColor(['bank','cash','stock','dc','other','unknown'].indexOf(r.category))};width:${r.known/denom*100}%" title="${esc(labels2[r.category])}"></span>`).join('');
  const catRows=c.map(r=>`<div class="asset-category"><i style="background:${chartColor(['bank','cash','stock','dc','other','unknown'].indexOf(r.category))}"></i><span>${esc(labels2[r.category])}<small>${r.count}/${r.expected}件確認</small></span><strong>${r.count?formatYen(r.known):'—'}</strong><small>${known>0&&r.count?(r.known/denom*100).toFixed(1)+'%':'—'}</small></div>`).join('');
  const details=selected.rows.map(r=>`<div class="asset-detail-row"><span>${esc(r.name)}${!r.active?'（現在非管理・終了時期不明）':''}<small>${r.status==='confirmed'?'確認登録済':r.status==='carried'?'繰越参考 '+esc(r.sourceMonth):r.status==='unconfirmed'?'未確認登録':'未登録'}</small></span><strong>${amount(r.value)}</strong></div>`).join('');
  lookup('historyAssetComposition').innerHTML=selected.rows.length?`<div class="asset-summary-value"><small>${caption}</small><strong>${selected.total.count?formatYen(known):'—'}</strong></div>${known>0?`<div class="asset-composition-bar" aria-label="確認登録分の資産構成比">${segments}</div>`:''}${catRows}<p class="finance-note">割合は確認登録分のみ。未確認・繰越は合計・割合に加算しません。ポイントは対象外。</p><details class="asset-evidence"><summary>口座・資産ごとの確認状況</summary>${details}</details>`:'<p class="muted">対象月の資産登録がありません。</p>';
}
function renderSavingsTrend(data,lookup=$){
  const rows=[...data].reverse(),selected=data[0];
  const amount=v=>v===null?'—':formatYen(v),rate=v=>v===null?'—':`${(Math.abs(v)<0.05?0:v).toFixed(1)}%`;
  const label=r=>({confirmed:'確認済み',current:'当月途中',provisional:'暫定',partial:'一部未登録',missing:'未登録'})[r.state];
  const max=Math.max(10000,...rows.map(r=>Math.abs(r.saving??0)));
  const maxExpense=Math.max(10000,...rows.flatMap(r=>[Math.abs(r.normal??0),Math.abs(r.temporary??0)]));
  const width=(v,scale)=>Math.min(50,Math.abs(v)/scale*50);
  const bar=(v,scale,cls)=>v===null?'':`<i class="saving-bar ${cls}" style="left:${v<0?50-width(v,scale):50}%;width:${width(v,scale)}%"></i>${v===0?'<i class="saving-zero"></i>':''}`;
  const savingRows=rows.map(r=>`<div class="saving-month" data-saving-month="${esc(r.month)}"><div class="saving-month-label"><strong>${esc(r.month.slice(2).replace('-','/'))}</strong><small>${label(r)}</small></div><div class="saving-track" aria-hidden="true">${bar(r.saving,max,(r.confirmed?'confirmed':'provisional')+(r.saving<0?' deficit':''))}</div><div class="saving-value"><strong>${amount(r.saving)}</strong><small>${rate(r.rate)}</small></div></div>`).join('');
  const expenseRows=rows.map(r=>`<div class="saving-expense-month" data-expense-month="${esc(r.month)}"><div class="saving-month-label"><strong>${esc(r.month.slice(2).replace('-','/'))}</strong><small>${label(r)}</small></div><div class="saving-expense-series"><div><span>通常</span><div class="saving-track" aria-hidden="true">${bar(r.normal,maxExpense,'normal'+(r.confirmed?'':' provisional'))}</div><strong>${amount(r.normal)}</strong></div><div><span>臨時</span><div class="saving-track" aria-hidden="true">${bar(r.temporary,maxExpense,'temporary'+(r.confirmed?'':' provisional'))}</div><strong>${amount(r.temporary)}</strong></div></div></div>`).join('');
  lookup('historySavingsTrend').innerHTML=`<h3>実質貯蓄額・貯蓄率</h3><div class="metric-grid saving-selected">${metric('選択月の実質貯蓄',amount(selected.saving),label(selected))}${metric('選択月の貯蓄率',rate(selected.rate),label(selected))}</div><p class="finance-note">実収入－実支出。左が赤字、右が黒字です。薄い棒は暫定値。収入・支出のどちらかが未登録の場合は — と表示し、収入が0円の場合は貯蓄率を算出しません。</p>${savingRows}<h3>通常支出・臨時支出の推移</h3><p class="finance-note">登録済みの実支出を内訳別に表示。左は返金等によるマイナス、右は支出です。</p>${expenseRows}<p class="finance-note">確認済みは過去月で月末確認と入力・分類条件を満たす月です。暫定値は登録済みデータであり、実際の収支と異なる場合があります。内部資金移動・立替返金・他人負担は含めません。</p>`;
}
function renderComparisonDetail(data){
  if(!data.detail)return '';
  const {progress,top,rolling}=data.detail;
  const money=v=>v==null?'—':formatYen(v);
  const signed=v=>v==null?'—':A.formatSigned(v);
  const averageRows=rolling.map(r=>`<tr data-trend-window="${r.length}"><th>${r.length}か月<small>${r.count}/${r.length}か月確認${r.count&&!r.complete?'・参考':''}</small></th><td>${money(r.expense)}</td><td>${money(r.normal)}</td><td>${money(r.temporary)}</td></tr>`).join('');
  const spans=rolling.map(r=>`<p class="trend-period">${r.length}か月：${esc(r.start||'—')}〜${esc(r.end||'—')}<br>確認月：${r.months.length?r.months.map(esc).join('、'):'なし'}</p>`).join('');
  const monthRows=progress.map(r=>`<tr data-trend-month="${r.month}" data-included="${r.included}"><th>${r.month}月${r.included?'':'<small>対象外</small>'}</th><td>${money(r.prior)}</td><td>${money(r.now)}</td><td>${signed(r.delta)}${r.included?`<small>月差 ${signed(r.monthDelta)}</small>`:''}</td></tr>`).join('');
  const factors=top.length?top.map(r=>`<div class="trend-factor"><strong>${r.month}月</strong><strong>${signed(r.monthDelta)}</strong><small>通常 ${signed(r.normalDelta)} ／ 臨時 ${signed(r.temporaryDelta)}</small></div>`).join(''):`<p class="muted">${data.count?'比較対象月の実支出差はありません。':'比較可能な月がありません。'}</p>`;
  return `<section class="trend-extension" aria-label="消費傾向の詳細"><h3>最近の支出ペース</h3><p class="finance-note">選択月までの過去12か月（当月・未来を除く）。確認済み月のみの月平均です。全月未確認なら —、一部未確認なら参考表示。</p><div class="trend-table-wrap"><table class="trend-table"><thead><tr><th>期間</th><th>実支出</th><th>通常</th><th>臨時</th></tr></thead><tbody>${averageRows}</tbody></table></div><details><summary>平均の対象期間・確認月</summary>${spans}</details><h3>前年差が大きい月</h3><p class="finance-note">実支出の月別前年差（絶対額の大きい順・最大3件）。増減理由の確定ではありません。</p>${factors}<details><summary>実支出の累計推移・月別前年差</summary><p class="finance-note">比較対象の同じ確認済み暦月だけを順次加算。対象外の月は — とし、次の対象月で累計を再開します。</p><div class="trend-table-wrap"><table class="trend-table trend-progress"><thead><tr><th>月</th><th>${data.priorYear}年累計</th><th>${data.year}年累計</th><th>累計差</th></tr></thead><tbody>${monthRows}</tbody></table></div></details></section>`;
}
function renderCategoryTrend(data){
  const model=data.detail?.categories;if(!model)return '';
  if(!model.available)return '<details class="category-trend"><summary>費目別の消費傾向</summary><p class="finance-note">費目合計と実支出の整合を確認できないため、表示を保留します。</p></details>';
  if(!model.rows.length)return '<details class="category-trend"><summary>費目別の消費傾向</summary><p class="finance-note">対象の確認済み月に金額のある費目がありません。</p></details>';
  const top=model.top.map(r=>`<div class="category-factor"><strong>${esc(r.category)}</strong><strong>${A.formatSigned(r.delta)}</strong></div>`).join('');
  return `<details class="category-trend"><summary>費目別の消費傾向</summary><p class="finance-note">同じ確認済み月の実支出（返金控除後）で比較します。費目のない確認済み月は0円、未確認月は除外します。</p><h3>前年差が大きい費目</h3>${top||'<p class="muted">比較可能な差額がありません。</p>'}<label class="category-trend-label">詳しく見る費目<select data-category-trend-select>${model.rows.map((r,i)=>`<option value="${i}">${esc(r.category)}</option>`).join('')}</select></label><div data-category-trend-output></div><details class="long-history" data-long-history><summary>数年の推移（グラフ）</summary><div data-long-history-output></div></details><p class="finance-note">分類の変更があった場合は、その影響も含まれます。外部購入履歴や予算は加算しません。</p></details>`;
}
function renderLongHistoryChart(rows,isAnnual){
  const valid=rows.filter(r=>r.value!==null);if(!valid.length)return '<p class="muted">グラフに表示できる確認済みデータがありません。</p>';
  const W=320,H=156,L=49,R=12,T=12,B=31,lo=Math.min(0,...valid.map(r=>r.value)),hi=Math.max(0,...valid.map(r=>r.value)),span=hi-lo||1;
  const x=i=>L+(W-L-R)*(rows.length===1?0.5:i/(rows.length-1)),y=v=>T+(H-T-B)*(hi-v)/span;
  const fmt=v=>Math.abs(v)>=10000?(v/10000).toLocaleString('ja-JP',{maximumFractionDigits:1})+'万':Math.round(v).toLocaleString('ja-JP');
  let grid='',lines='',points='',labels='';const ticks=[...new Set([lo,hi,(lo+hi)/2,0])].sort((a,b)=>a-b).filter((v,i,all)=>i===0||Math.abs(y(v)-y(all[i-1]))>=13);
  for(const v of ticks)grid+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" class="long-grid"/><text x="${L-4}" y="${y(v)+3}" text-anchor="end">${esc(fmt(v))}</text>`;
  const linked=r=>r.value!==null&&(!isAnnual||r.complete);
  rows.forEach((r,i)=>{if(i&&linked(r)&&linked(rows[i-1]))lines+=`<line class="long-line" x1="${x(i-1)}" y1="${y(rows[i-1].value)}" x2="${x(i)}" y2="${y(r.value)}"/>`;
    if(r.value!==null)points+=`<circle class="${isAnnual&&!r.complete?'long-partial':'long-dot'}" cx="${x(i)}" cy="${y(r.value)}" r="${isAnnual?4:2.4}"><title>${esc(isAnnual?r.year:r.month)} ${esc(formatYen(r.value))}${isAnnual?' '+r.count+'/12か月':''}</title></circle>`;
    if(isAnnual||i===0||i===rows.length-1||i%12===0)labels+=`<text x="${x(i)}" y="${H-10}" text-anchor="${i===0?'start':i===rows.length-1?'end':'middle'}">${esc(isAnnual?r.year:r.month.slice(2).replace('-','/'))}</text>`;
  });
  return `<svg class="long-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${isAnnual?'年次支出推移（円）':'月次支出推移（円）'}">${grid}${lines}${points}${labels}</svg>`;
}
function renderCategoryHistory(model,category){
  const s=A.categoryHistorySeries(model,category),money=v=>v===null?'—':formatYen(v);
  return `<h3>年次推移（最大5年）</h3><p class="finance-note">● 全12か月確認済み　○ 一部確認の参考合計（線でつなぎません）。</p>${renderLongHistoryChart(s.annual,true)}<div class="long-year-values">${s.annual.map(r=>`<div data-long-year="${r.year}"><span>${r.year}年</span><strong>${money(r.value)}</strong><small>${r.count}/12か月${r.count&&!r.complete?'・参考':''}${r.invalid?'・不整合除外':''}</small></div>`).join('')}</div><h3>直近36か月の月次推移</h3><p class="finance-note">未確認月・集計不整合の月は空白。確認済みの0円は表示します。分類変更の影響に注意。</p>${renderLongHistoryChart(s.monthly,false)}<details class="long-month-details"><summary>月別金額を確認</summary><div class="long-month-values">${s.monthly.map(r=>`<div data-long-month="${r.month}"><span>${r.month}</span><strong>${money(r.value)}</strong>${r.invalid?'<small>不整合</small>':r.value===null?'<small>未確認</small>':''}</div>`).join('')}</div></details>`;
}
function bindLongHistory(holder,data,loader,select){
  const section=holder.querySelector('[data-long-history]'),out=holder.querySelector('[data-long-history-output]');if(!section||!out||!loader)return;
  let model=null,busy=false;
  const draw=()=>{const r=data.detail.categories.rows[Number(select.value)];if(model&&r)out.innerHTML=renderCategoryHistory(model,r.category);};
  const load=async()=>{if(!section.open||busy)return;if(model){draw();return;}busy=true;out.textContent='確認済み月を集計中…';try{model=await loader();draw();}catch(e){out.textContent='集計できませんでした。閉じて開き直すと再試行できます。';}finally{busy=false;}};
  section.addEventListener('toggle',load);select.addEventListener('change',()=>{if(section.open&&model)draw();});
}
function bindCategoryTrend(holder,data,loader){
  const select=holder.querySelector('[data-category-trend-select]'),out=holder.querySelector('[data-category-trend-output]');if(!select||!out)return;
  const money=v=>v==null?'—':formatYen(v),signed=v=>v==null?'—':A.formatSigned(v);
  const draw=()=>{const r=data.detail.categories.rows[Number(select.value)];if(!r){out.textContent='';return;}
    out.innerHTML=`<h3>月平均</h3><div class="trend-table-wrap"><table class="trend-table category-average"><thead><tr><th>期間</th><th>確認月</th><th>月平均</th></tr></thead><tbody>${r.rolling.map(x=>`<tr><th>${x.length}か月</th><td>${x.count}/${x.length}${x.count&&!x.complete?'・参考':''}<small>${esc(x.start||'—')}〜${esc(x.end||'—')}</small></td><td>${money(x.mean)}</td></tr>`).join('')}</tbody></table></div><h3>前年同期間累計</h3><p class="finance-note">比較対象：${data.count}か月${data.count?'（'+esc(data.months.map(m=>m+'月').join('、'))+'）':''}</p><div class="yoy-values category-values"><div><small>${data.priorYear}年</small><strong>${money(r.prior)}</strong></div><div><small>${data.year}年</small><strong>${money(r.now)}</strong></div></div><div class="category-factor"><strong>前年差</strong><strong>${signed(r.delta)}</strong></div>`;
  };select.addEventListener('change',draw);draw();bindLongHistory(holder,data,loader,select);
}
function renderYearComparison(data,lookup=$,loadHistory=null){
  const labels={income:'実収入',expense:'実支出',saving:'実質貯蓄額',rate:'貯蓄率',normal:'通常支出',temporary:'臨時支出'};
  const pct=v=>v===null?'—':`${(Math.abs(v)<0.05?0:v).toFixed(1)}%`;
  const amount=(k,v)=>v===null?'—':k==='rate'?pct(v):formatYen(v);
  const diff=(k,v)=>v===null?'—':k==='rate'?`${v>0?'+':''}${(Math.abs(v)<0.05?0:v).toFixed(1)}pt`:A.formatSigned(v);
  const state=s=>({confirmed:'確認済み',current:'月途中・未来',missing:'未登録',unconfirmed:'未確認'})[s];
  const monthList=data.months.map(m=>m+'月').join('、');
  const rows=Object.keys(labels).map(k=>`<div class="yoy-row" data-yoy-key="${k}"><div class="yoy-row-title"><strong>${labels[k]}</strong><span class="yoy-delta">前年差 ${diff(k,data.delta[k])}</span></div><div class="yoy-values"><div><small>${data.priorYear}年</small><strong>${amount(k,data.prior[k])}</strong></div><div><small>${data.year}年</small><strong>${amount(k,data.now[k])}</strong></div></div></div>`).join('');
  const details=data.pairs.map(p=>`<div class="yoy-month" data-yoy-month="${p.month}" data-included="${p.included}"><strong>${p.month}月</strong><span>${state(p.prior)}</span><span>${state(p.current)}</span><span>${p.included?'対象':'対象外'}</span></div>`).join('');
  lookup('historyYearComparison').innerHTML=`<h3>前年同期間比較（確認済み月）</h3><p class="yoy-coverage"><strong>${data.count} / ${data.pairs.length}か月</strong> 比較対象<br><small>${data.count?'対象：'+esc(monthList):'比較できる確認済み月がありません。'}</small></p><p class="finance-note">${data.priorYear}年と${data.year}年の1〜${data.pairs.length}月のうち、両年とも確認済みの同じ月だけを集計します。上の年間累計とは対象月が異なる場合があります。</p>${data.count?rows:'<p class="muted">前年または今年の確認が不足しているため、前年差は算出しません。</p>'}<details class="yoy-details"><summary>比較対象月・対象外の理由</summary><div class="yoy-month yoy-header"><strong>月</strong><span>${data.priorYear}年</span><span>${data.year}年</span><span>比較</span></div>${details}</details><p class="finance-note">貯蓄率＝対象月の実質貯蓄合計 ÷ 実収入合計。収入が0円以下なら —、率の差はpt（パーセントポイント）です。欠損・暫定値・当月途中は含めません。</p>${renderComparisonDetail(data)}${renderCategoryTrend(data)}`;
  bindCategoryTrend(lookup('historyYearComparison'),data,loadHistory);
}
// Independent presentation preference; normal display settings are not edited.
function renderRegisteredReference(data,holder){
 const money=v=>v==null?'—':formatYen(v),signed=v=>v==null?'—':A.formatSigned(v);
 const safeMonths=ms=>esc(ms.map(m=>m+'月').join('、'));
 const rows=Object.entries({income:'登録収入',expense:'登録支出',saving:'登録収支差（参考）'}).map(([k,label])=>{const r=data.metrics[k];return `<div class="yoy-row" data-ref-key="${k}"><div class="yoy-row-title"><strong>${label}</strong><span class="yoy-delta">前年差 ${signed(r.delta)}</span></div><p class="finance-note">${r.count}か月比較${r.count?'（'+safeMonths(r.months)+'）':''}・未確定を含む組 ${r.unconfirmed}か月</p><div class="yoy-values"><div><small>${data.priorYear}年</small><strong>${money(r.prior)}</strong></div><div><small>${data.year}年</small><strong>${money(r.now)}</strong></div></div></div>`}).join('');
 const rolling=data.rolling.map(r=>`<tr><th>${r.length}か月<small>${r.count}/${r.length}か月登録</small></th><td>${money(r.expense)}</td><td>${money(r.normal)}</td><td>${money(r.temporary)}</td></tr>`).join('');
 const p=data.currentPartial;
 const category=data.categories;
 holder.innerHTML=`<h3>前年同期間比較（登録済みデータ・参考）</h3><p class="reference-note">未確定の入力を含む参考値です。月末確認やカード明細の不足を補ったものではありません。収入・支出・収支差はそれぞれ両年の同じ登録月で比較し、対象月が異なる場合があります。</p>${rows}<details><summary>比較対象月の詳細</summary><div class="ref-months"><div><strong>月</strong><span>収入</span><span>支出</span><span>収支差</span></div>${data.pairRows.map(r=>`<div><strong>${r.month}月</strong>${['income','expense','saving'].map(k=>`<span>${r[k]?'対象':'—'}</span>`).join('')}</div>`).join('')}</div><p class="finance-note">未登録や当月・未来は対象外。収支差は収入・支出双方がある月だけです。確定貯蓄額・貯蓄率とは区別します。</p></details>${p&&(p.income!==null||p.expense!==null)?`<details><summary>当月途中の登録額（比較対象外）</summary><p>${esc(p.month)}　収入 ${money(p.income)} ／ 支出 ${money(p.expense)}</p></details>`:''}<section class="trend-extension"><h3>最近の支出ペース（参考）</h3><p class="finance-note">完了暦月の登録支出を対象に集計。未登録月は平均に含めません。</p><div class="trend-table-wrap"><table class="trend-table"><thead><tr><th>期間</th><th>登録支出</th><th>通常</th><th>臨時</th></tr></thead><tbody>${rolling}</tbody></table></div><details><summary>平均の対象期間・登録月</summary>${data.rolling.map(r=>`<p class="trend-period">${r.length}か月：${esc(r.start||'—')}〜${esc(r.end||'—')}<br>登録月：${r.months.length?r.months.map(esc).join('、'):'なし'}<br>未確定 ${r.unconfirmed}か月</p>`).join('')}</details><h3>前年差が大きい月</h3>${data.top.map(r=>`<div class="trend-factor"><strong>${r.month}月</strong><strong>${signed(r.monthDelta)}</strong><small>通常 ${signed(r.normalDelta)} ／ 臨時 ${signed(r.temporaryDelta)}</small></div>`).join('')||'<p class="muted">比較できる差額がありません。</p>'}<details><summary>登録支出の累計推移・月別前年差</summary><div class="trend-table-wrap"><table class="trend-table trend-progress"><thead><tr><th>月</th><th>${data.priorYear}年累計</th><th>${data.year}年累計</th><th>累計差</th></tr></thead><tbody>${data.progress.map(r=>`<tr><th>${r.month}月</th><td>${money(r.prior)}</td><td>${money(r.now)}</td><td>${signed(r.delta)}${r.included?`<small>月差 ${signed(r.monthDelta)}</small>`:''}</td></tr>`).join('')}</tbody></table></div></details></section><details class="category-trend" data-ref-category><summary>費目別の消費傾向（参考）</summary>${!category.available?'<p class="finance-note">費目集計に不整合があるため表示を保留します。</p>':!category.rows.length?'<p class="muted">登録された費目がありません。</p>':`<p class="finance-note">支出登録がある月のみ集計。費目の記録がない月は登録額0円であり、実際の支出ゼロとは限りません。</p><h3>前年差が大きい費目</h3>${category.top.map(r=>`<div class="category-factor"><strong>${esc(r.category)}</strong><strong>${signed(r.delta)}</strong></div>`).join('')||'<p class="muted">比較できる差額がありません。</p>'}<label>詳しく見る費目<select data-ref-select>${category.rows.map((r,i)=>`<option value="${i}">${esc(r.category)}</option>`).join('')}</select></label><div data-ref-category-out></div><details class="long-history" data-ref-history><summary>数年の推移（グラフ）</summary><div data-ref-history-out></div></details>`}</details>`;
 const sel=holder.querySelector('[data-ref-select]');if(!sel)return;const out=holder.querySelector('[data-ref-category-out]'),hist=holder.querySelector('[data-ref-history]'),ho=holder.querySelector('[data-ref-history-out]');
 const drawHistory=()=>{if(!hist.open)return;const r=category.rows[Number(sel.value)];if(!r)return;const s=A.registeredHistorySeries(data.history,r.category);const chart=(rows,annual)=>rows.some(r=>r.value!==null)?renderLongHistoryChart(rows,annual):'<p class="muted">表示できる登録データがありません。</p>';ho.innerHTML=`<h3>年次推移（最大5年・参考）</h3><p class="finance-note">● 12か月登録あり　○ 一部月の参考合計。月末確認済みとは限りません。</p>${chart(s.annual,true)}<div class="long-year-values">${s.annual.map(r=>`<div data-ref-year="${r.year}"><span>${r.year}年</span><strong>${money(r.value)}</strong><small>登録 ${r.count}/12・確定 ${r.confirmedCount}/12${r.invalid?'・不整合除外':''}</small></div>`).join('')}</div><h3>直近36か月の月次推移（参考）</h3><p class="finance-note">未登録・不整合月は空白。0円は登録額です。</p>${chart(s.monthly,false)}<details class="long-month-details"><summary>月別金額を確認</summary><div class="long-month-values">${s.monthly.map(r=>`<div><span>${r.month}</span><strong>${money(r.value)}</strong><small>${r.invalid?'不整合':r.value===null?'未登録':r.confirmed?'確認済み':'未確定・参考'}</small></div>`).join('')}</div></details>`;};
 const draw=()=>{const r=category.rows[Number(sel.value)];if(!r)return;out.innerHTML=`<h3>月平均（参考）</h3><div class="trend-table-wrap"><table class="trend-table category-average"><thead><tr><th>期間</th><th>登録月</th><th>月平均</th></tr></thead><tbody>${r.rolling.map(x=>`<tr><th>${x.length}か月</th><td>${x.count}/${x.length}</td><td>${money(x.mean)}</td></tr>`).join('')}</tbody></table></div><h3>前年同期間累計（参考）</h3><p class="finance-note">支出比較 ${data.count}か月</p><div class="yoy-values"><div><small>${data.priorYear}年</small><strong>${money(r.prior)}</strong></div><div><small>${data.year}年</small><strong>${money(r.now)}</strong></div></div><div class="category-factor"><strong>前年差</strong><strong>${signed(r.delta)}</strong></div>`;drawHistory();};sel.addEventListener('change',draw);hist.addEventListener('toggle',drawHistory);draw();
}


const ANALYSIS_MODE_KEY='analysisModeV1';
let analysisModeBusy=false;
async function readAnalysisMode(){return (await DB.get('settings',ANALYSIS_MODE_KEY))?.value==='simple'?'simple':'normal';}
function applyAnalysisMode(mode,month){
  const simple=mode==='simple';
  document.querySelector('[data-screen=history]').classList.toggle('analysis-simple-mode',simple);
  $('analysisSimpleContent').classList.toggle('hidden',!simple);
  $('analysisModeNormal').setAttribute('aria-pressed',String(!simple));$('analysisModeSimple').setAttribute('aria-pressed',String(simple));
  $('analysisModeNote').textContent=simple?'主要な数値だけ表示。通常の表示設定はそのままです。':'設定した表示項目を表示します。';
  if(simple)$('simpleMonthTitle').textContent=monthLabel(month)+'の家計';
}
function bindAnalysisMode(){
  for(const [id,mode] of [['analysisModeNormal','normal'],['analysisModeSimple','simple']])$(id).onclick=async()=>{
    if(analysisModeBusy||swipeBusy||$(id).getAttribute('aria-pressed')==='true')return;
    analysisModeBusy=true;$('analysisModeNormal').disabled=$('analysisModeSimple').disabled=true;
    let previous,written=false;
    try{previous=await DB.get('settings',ANALYSIS_MODE_KEY);await DB.put('settings',{key:ANALYSIS_MODE_KEY,value:mode});written=true;await renderHistory();}
    catch(e){console.warn('分析モードを変更できません',e);try{if(written){if(previous)await DB.put('settings',previous);else await DB.del('settings',ANALYSIS_MODE_KEY);}}catch(restoreError){console.warn('分析モードの復元に失敗',restoreError);}toast('表示を切り替えられませんでした。再度お試しください。');}
    finally{analysisModeBusy=false;$('analysisModeNormal').disabled=$('analysisModeSimple').disabled=false;}
  };
}
async function renderSimpleAnalysis(month,lookup){
  const previous=DB.prevMonth(month),months=[month,previous],profileModels=new Map();
  const sums=await Promise.all(months.map(async m=>A.cashflowSummary(m,await A.monthTransactions(m))));
  const quality=await A.householdQualityReport(month,profileModels),stats=A.livingExpenseAnalysis(quality);
  const trend=await A.savingsTrend(sums,profileModels);
  const [assets,yoy,profileRow]=await Promise.all([A.confirmedAssetTrend(months),A.confirmedYearComparison(month,profileModels),DB.get('settings',PROFILE_KEY)]);
  const [cur,prev]=trend,[asset,oldAsset]=assets;
  const amount=v=>v==null?'—':formatYen(v),pct=v=>v==null?'—':`${(Math.abs(v)<0.05?0:v).toFixed(1)}%`,state=r=>({confirmed:'確認済み',current:'当月途中',provisional:'暫定',partial:'一部未登録',missing:'未登録'})[r.state];
  const metrics=[['income','実収入'],['expense','実支出'],['saving','実質貯蓄額'],['rate','貯蓄率'],['normal','通常支出'],['temporary','臨時支出']];
  const miniMetric=(k,l)=>metric(l,k==='rate'?pct(cur[k]):amount(cur[k]),'前月 '+(k==='rate'?pct(prev[k]):amount(prev[k])));
  lookup('simpleCashflow').innerHTML=`<p class="simple-status"><span class="badge">${state(cur)}</span> <span class="muted">前月：${state(prev)}</span></p><div class="metric-grid">${metrics.map(([k,l])=>miniMetric(k,l)).join('')}</div><p class="finance-note">— は未登録・算定不可。貯蓄額＝実収入−実支出。内部移動・立替返金・他人負担は除外。暫定・途中の登録額は確定値ではありません。</p>`;
  const profile=profileNormalize(profileRow?.value),g=profilePolicyAt(profile,month).goals;
  const expenseActual=g&&cur.expense!==null?profileGoalActual(sums[0],g):null;
  const row=(l,v,detail='')=>`<div class="simple-compare"><span>${esc(l)}${detail?`<small>${esc(detail)}</small>`:''}</span><strong>${esc(v)}</strong></div>`;
  lookup('simpleLiving').innerHTML=`<div class="metric-grid">${metric('月平均実支出',amount(stats.average),stats.months?'対象 '+stats.months+'か月':'分析対象なし')}${metric('月間生活費目標',amount(g?.expense),g?.expense?profileGoalBasisLabel(g):'未設定')}</div>${stats.months?`<p class="finance-note">平均対象：${esc(stats.monthsList.map(m=>Number(m.slice(5))+'月').join('、'))}（全実支出）。目標の対象費目が異なる場合は直接比較しません。</p>`:'<p class="finance-note">分析条件を満たす月がありません。通常モードで充足状況を確認できます。</p>'}${g?.expense?row('目標対象の登録済み支出',amount(expenseActual),state(cur)) :''}${g?.saving?row('月間貯蓄目標',amount(g.saving)):''}<p class="finance-note">目標との差額は使える残高ではありません。未登録支出は検知できません。</p>`;
  const assetState=(r,key)=>!r.past?'当月途中':!r[key].expected?'対象なし':r[key].value===null?'未確認 '+r[key].count+'/'+r[key].expected:'確認済み';
  lookup('simpleAssets').innerHTML=`<div class="metric-grid">${metric('総資産',amount(asset.total.value),assetState(asset,'total'))}${metric('流動資産',amount(asset.liquid.value),assetState(asset,'liquid'))}</div>${row('前月の総資産',amount(oldAsset.total.value),assetState(oldAsset,'total'))}${row('前月の流動資産',amount(oldAsset.liquid.value),assetState(oldAsset,'liquid'))}<p class="finance-note">銀行・現金が流動資産。確認済み過去月のみ。— は未確認・途中・対象なし。資産増減は運用損益や貯蓄額とは異なります。</p>`;
  const delta=(k,v)=>v==null?'—':k==='rate'?`${v>0?'+':''}${(Math.abs(v)<0.05?0:v).toFixed(1)}pt`:A.formatSigned(v);
  lookup('simpleYear').innerHTML=`<p class="simple-status"><strong>${yoy.count} / ${yoy.pairs.length}か月</strong> 比較対象<br><span class="muted">${yoy.count?'対象：'+esc(yoy.months.map(m=>m+'月').join('、')):'比較できる確認済み月がありません。'}</span></p>${yoy.count?`<table class="simple-yoy-table"><thead><tr><th>項目</th><th>${yoy.priorYear}年</th><th>${yoy.year}年</th><th>前年差</th></tr></thead><tbody>${metrics.map(([k,l])=>`<tr data-simple-yoy="${k}"><td>${l}</td><td>${k==='rate'?pct(yoy.prior[k]):amount(yoy.prior[k])}</td><td>${k==='rate'?pct(yoy.now[k]):amount(yoy.now[k])}</td><td>${delta(k,yoy.delta[k])}</td></tr>`).join('')}</tbody></table>`:''}<p class="finance-note">両年とも確認済みの同じ暦月だけを比較。欠損・暫定・当月途中は除外。貯蓄率は合計から計算、差はpt。対象外の理由は通常モードで確認できます。</p>`;
}

// Prepare analysis content off-DOM; only the latest request can publish.
let analysisRenderRequest=0;
async function renderHistory(){
  const month=selectedMonth, request=++analysisRenderRequest, staged=new Map();let profileDisplay,mode;
  const lookup=id=>{if(!staged.has(id))staged.set(id,$(id).cloneNode(false));return staged.get(id);};
  try{
  mode=await readAnalysisMode();
  lookup('pendingMonthlyAnalysis').innerHTML=await pendingMonthlyMarkup(month);
  if(mode==='simple'){await renderSimpleAnalysis(month,lookup);}else{
  const months=[];let m=month;for(let i=0;i<6;i++){months.push(m);m=DB.prevMonth(m);}const sums=[];for(const x of months)sums.push(await A.summary(x));lookup('historyMonthly').innerHTML=sums.map(s=>`<tr><td>${esc(s.month)}</td><td>${formatYen(s.income)}</td><td>${formatYen(s.expense)}</td><td>${formatYen(s.saving)}</td><td>${formatYen(s.assets.total)}</td></tr>`).join('');const cur=sums[0],prev=sums[1];renderMonthlyCashflow(sums,lookup);const bankDeltas=await Promise.all(months.map(m=>A.bankBalanceDelta(m)));lookup('historyBankDelta').innerHTML=bankDeltas.map((b,i)=>'<tr><td>'+esc(b.month.slice(2).replace('-', '/'))+'</td><td>'+(b.available?esc(A.formatSigned(b.delta)):'—')+'</td><td>'+formatYen(sums[i].saving)+'</td></tr>').join('');renderBars('historyCategories',A.objDiff(cur.categories,prev.categories).slice(0,8),true,lookup);const merch=Object.entries(cur.merchants).map(([key,value])=>({key,current:value,delta:value-(prev.merchants[key]||0)})).sort((a,b)=>b.current-a.current).slice(0,8);renderBars('historyMerchants',merch,false,lookup);const ml={breakfast:'朝',lunch:'昼',dinner:'夜',snack:'間食・飲料',other:'その他',unclassified:'未分類'};const meal=Object.entries(cur.meals).map(([k,v])=>({key:ml[k]||k,current:v,delta:v-(prev.meals[k]||0)})).filter(x=>x.current||x.delta);renderBars('historyMeals',meal,false,lookup);await renderAnnualExpense(month,lookup);const profileModels=new Map();await renderHouseholdQuality(month,lookup,profileModels);await renderStockYearComparison(month,lookup);profileDisplay=await profileReadDisplay();if(!(profileDisplay.hiddenCards||[]).includes('annualExpenseCard')){
    const confirmed=await A.confirmedYearComparison(month,profileModels,true);
    renderYearComparison(confirmed,lookup,()=>A.confirmedCategoryHistory(month,profileModels));
    renderRegisteredReference(await A.loadRegistered(month,profileModels),lookup('registeredReference'));
    HAM.SpendingReferenceView.organizeHousehold(lookup('historyYearComparison'),false);
    HAM.SpendingReferenceView.organizeHousehold(lookup('registeredReference'),true);
  }if(!(profileDisplay.hiddenCards||[]).includes('historyCashflowChart'))renderSavingsTrend(await A.savingsTrend(sums,profileModels),lookup);profileDisplay.assetTrendHidden=assetTrendHidden(await DB.get('settings',ASSET_TREND_DISPLAY_KEY));if(!profileDisplay.assetTrendHidden)renderConfirmedAssetTrend(await A.confirmedAssetTrend(months),lookup);}
  }catch(err){if(request!==analysisRenderRequest||selectedMonth!==month)return false;throw err;}
  if(request!==analysisRenderRequest||selectedMonth!==month)return false;
  // A single synchronous DOM commit and scroll correction, before the next paint.
  for(const [id,node] of staged)$(id).replaceChildren(...node.childNodes);if(profileDisplay)profileApplyAnalysisDisplay(profileDisplay);applyAnalysisMode(mode,month);
  if(mode==='normal')HAM.SpendingReferenceView.sync();
  if(pendingAnalysisMonth?.target===month&&!pendingAnalysisMonth.committed){
    $('globalMonth').value=month;
    pendingAnalysisMonth.committed=true;
    restoreAnalysisSwipeAnchor(analysisSwipeAnchor);
  }
  return true;
}
const revisionRows=new WeakMap();
function revisionEditor(t,locked,allowAmount){
  const own=t.ownShare==null?n(t.amount):n(t.ownShare),total=n(t.amount);
  return `<details class="cash-revision" data-revision><summary>立替・分類・支払方法を修正</summary>
    ${allowAmount&&!locked?`<label>自分負担額<input type="text" inputmode="numeric" data-revision-own value="${formatAmount(own)}"></label><p class="muted">支払総額 ${formatYen(total)} ／ 家族分 <strong data-revision-other>${formatYen(total-own)}</strong>。全額自分負担なら通常支出、0円なら全額立替。</p>`:`<p class="muted">自分負担 ${formatYen(own)} ／ 家族分 ${formatYen(total-own)}。${locked?'返金・照合済みのため金額は変更できません。':'現金以外の立替額は変更できません。現金へ修正した後に金額を訂正できます。'}</p><input type="hidden" data-revision-own value="${own}">`}
    <label>支払方法<select data-revision-payment ${locked?'disabled':''}>${selectOptions(advancePaymentOptions,t.paymentMethod)}</select></label>
    <p class="muted" data-revision-payment-note></p>
    <div data-revision-category-wrap ${own===0?'hidden':''}><label>自分負担分のカテゴリ<select data-revision-category>${selectOptions(categories,t.category||'未分類')}</select></label><label data-revision-meal-wrap ${t.category==='食費'?'':'hidden'}>食事区分<select data-revision-meal>${selectOptions(mealOptions,t.mealType||'')}</select></label><label class="checkbox-row" data-revision-temp-wrap><input type="checkbox" data-revision-temporary ${t.isTemporaryExpense?'checked':''}> 臨時支出として扱う</label></div>
    ${own===0?'<p class="muted">全額立替の目的・店名・メモは上の「全額立替の目的・メモを修正」から変更できます。</p>':''}<button type="button" data-revision-save>修正を保存</button></details>`;
}
function revisionLocked(t,all){return !!(t.advanceRecordId||t.linkedCsvTransactionId||all.some(x=>x.id!==t.id&&(x.advanceRecordId===t.id||x.linkedCsvTransactionId===t.id||(x.kind==='advance_repayment'&&x.linkedTransactionId===t.id))));}
function bindRevisionEditors(holder,rows){
  const map=new Map(rows.map(t=>[t.id,t]));
  holder.querySelectorAll('[data-revision]').forEach(el=>{
    const id=el.closest('[data-cash-edit-row],[data-manual-advance-payment]')?.getAttribute('data-cash-edit-row')||el.closest('[data-manual-advance-payment]')?.dataset.manualAdvancePayment;
    const t=map.get(id);if(!t)return;revisionRows.set(el,t);
    const own=el.querySelector('[data-revision-own]'),cat=el.querySelector('[data-revision-category]'),payment=el.querySelector('[data-revision-payment]'),temp=el.querySelector('[data-revision-temporary]');
    function update(){const a=parseAmount(own.value),valid=Number.isSafeInteger(a)&&a<=n(t.amount);const other=el.querySelector('[data-revision-other]');if(other)other.textContent=valid?formatYen(n(t.amount)-a):'—';el.querySelector('[data-revision-category-wrap]').hidden=!valid||a===0;if(temp&&(!valid||a===0))temp.checked=false;el.querySelector('[data-revision-meal-wrap]').hidden=cat.value!=='食費';
      const normal=valid&&a===n(t.amount);for(const o of payment.options)o.disabled=normal&&o.value!=='cash';if(normal&&payment.value!=='cash')payment.value='cash';
      const method=payment.value,changed=method!==t.paymentMethod;
      el.querySelector('[data-revision-payment-note]').textContent=payment.disabled?'返金・照合済みのため支払方法は変更できません。':normal?'通常支出への変更は現金のみ対応しています。':changed?((method==='cash'||t.paymentMethod==='cash'?'財布の推計残高が変わります。 ':'')+(isCardAdvanceMethod(method)?'カードはCSV照合待ちになります。取込済みの同じ明細がないか確認してください。':'確定済み残高は変更しません。')):'';
    }
    if(own.type!=='hidden')setupAmountInput(own,update);cat.onchange=update;payment.onchange=update;update();
    el.querySelector('[data-revision-save]').onclick=e=>void saveManualExpenseRevision(e.currentTarget,el);
  });
}
async function saveManualExpenseRevision(button,el){
  if(button.disabled||!confirmDiscardCorrection(el))return;const expected=revisionRows.get(el);if(!expected)return;
  const own=parseAmount(el.querySelector('[data-revision-own]').value),total=n(expected.amount),category=el.querySelector('[data-revision-category]').value,mealType=category==='食費'?el.querySelector('[data-revision-meal]').value||null:null,paymentMethod=el.querySelector('[data-revision-payment]').value,isTemporaryExpense=own>0?Boolean(el.querySelector('[data-revision-temporary]')?.checked):false;
  if(!Number.isSafeInteger(own)||own>total||!categories.includes(category)||!advancePaymentOptions.some(x=>x[0]===paymentMethod))return toast('自分負担額・分類・支払方法を確認してください。');
  const paymentChanged=paymentMethod!==expected.paymentMethod;
  const paymentNote=paymentChanged?'\n支払方法：'+advancePaymentOptions.find(x=>x[0]===expected.paymentMethod)?.[1]+' → '+advancePaymentOptions.find(x=>x[0]===paymentMethod)?.[1]+(paymentMethod==='cash'||expected.paymentMethod==='cash'?'\n財布の推計残高が変わります。':'')+(isCardAdvanceMethod(paymentMethod)?'\nCSV照合待ちとなり、自分負担分は照合後に家計支出へ反映されます。取込済みの同じ明細がないことを確認してください。':''):'';
  if(!confirm(`${expected.merchantNormalized||expected.category||'支出'}：支払総額 ${formatYen(total)} は変えず、自分負担 ${formatYen(own)} ／ 家族分 ${formatYen(total-own)} に修正しますか？\n月次収支を再集計します。確定済み残高・返金履歴は変更しません。${paymentNote}`))return;
  button.disabled=true;
  try{const next=await DB.reviseManualExpense(expected,{own,category,mealType,paymentMethod,isTemporaryExpense});if(!next)return toast('変更はありません。');await renderAll();if(currentPanel==='advance')await renderOutstanding();toast(next.kind==='advance_pending'?'カード立替をCSV照合待ちに修正しました。':'支出・立替を修正しました。');}
  catch(e){console.error(e);toast('修正できません: '+e.message);}finally{button.disabled=false;}
}
async function renderManualCashDateEdits(){
  const all=await DB.getAll('transactions');
  const closedStatus=await DB.getMonthStatus(selectedMonth),completed=!!closedStatus.completedAt;const transactions=all.filter(t=>t.month===selectedMonth&&t.kind==='expense'&&t.paymentMethod==='cash'&&t.sourceType==='manual'&&!t.manualExpenseV1&&!t.isOtherPersonExpense&&!t.advanceRecordId&&!t.linkedCsvTransactionId&&((completed&&!closedStatus.profileCloseV1)||!ordinaryEditable(t,all))).sort((a,b)=>(b.date||'').localeCompare(a.date||''));
  $('historyCashEditList').innerHTML=transactions.length?transactions.map(t=>`
    <div class="cash-date-edit-row" data-cash-edit-row="${esc(t.id)}">
      <div class="cash-date-edit-meta"><strong>${esc(fullAdvanceHistory(t)?advanceHistoryTitle(t):t.merchantNormalized||t.merchantRaw||t.category||'現金支出')}</strong><span>${formatYen(t.amount)}</span></div>
      <div class="muted">${esc(fullAdvanceHistory(t)?advanceHistoryCategoryLabel(t):t.category||'未分類')} / 登録月 ${esc(t.month)}${n(t.advanceShare)>0?' / 立替 '+formatYen(t.advanceShare):''}</div>
      ${t.ownShare==null&&!revisionLocked(t,all)?`<div class="cash-date-edit-actions">
        <input type="date" aria-label="${esc(t.merchantNormalized||t.category||'現金支出')}の日付" value="${esc(t.date||'')}" data-cash-edit-date>
        <button type="button" data-cash-edit-save>日付を修正</button>
      </div>`:`<div class="muted">${esc(t.date||'')}</div>`}
      ${revisionEditor(t,revisionLocked(t,all),true)}
    </div>`).join(''):'<p class="muted">この月に修正できる手入力の現金支出はありません。</p>';
  bindRevisionEditors($('historyCashEditList'),transactions);
}
function isValidCashEditDate(value){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(value))return false;
  const d=new Date(value+'T00:00:00Z');
  return Number.isFinite(d.getTime())&&d.toISOString().slice(0,10)===value;
}
async function saveManualCashDateEdit(button){
  if(button.disabled)return false;
  const row=button.closest('[data-cash-edit-row]');
  const id=row?.getAttribute('data-cash-edit-row');
  const input=row?.querySelector('[data-cash-edit-date]');
  const newDate=input?.value||'';
  if(!confirmDiscardCorrection(input))return false;
  if(!id||!isValidCashEditDate(newDate))return toast('正しい日付を指定してください。'),false;
  const t=revisionRows.get(row?.querySelector('[data-revision]'));
  if(!t||t.id!==id||t.month!==selectedMonth||t.kind!=='expense'||t.paymentMethod!=='cash'||t.sourceType!=='manual'||n(t.advanceShare)>0||t.ownShare!=null){
    toast('対象取引が変更されています。再読み込みしてください。');return false;
  }
  if(newDate===t.date){toast('日付は変更されていません。');return false;}
  const oldMonth=t.month,newMonth=DB.monthOfDate(newDate);
  if(!confirm(`${formatYen(t.amount)}（${t.merchantNormalized||t.merchantRaw||t.category||'現金支出'}）の取引日を ${t.date} から ${newDate} へ修正しますか？\n月次収支は ${oldMonth} から ${newMonth} に移動します。残高確認済みの資産スナップショットは変更しません。`))return false;
  button.disabled=true;
  try{
    await DB.reviseManualCashDate(t,newDate);
    const verified=await DB.get('transactions',id);
    if(!verified||verified.date!==newDate||verified.month!==newMonth)throw new Error('保存内容の確認に失敗しました');
    if(oldMonth!==newMonth){
      selectedMonth=newMonth;
      $('globalMonth').value=newMonth;
      $('cashDate').value=dateForSelected();
      $('incomeDate').value=dateForSelected();
      $('rentDate').value=dateForSelected();
      $('advanceDate').value=dateForSelected();
    }
    await renderAll();
    toast('取引日を修正しました。');
    return true;
  }catch(e){
    console.error(e);
    toast('日付の修正に失敗しました: '+e.message);
    return false;
  }finally{button.disabled=false;}
}
function renderBars(id,rows,showDelta,lookup=$){const max=Math.max(1,...rows.map(x=>Math.abs(x.current)));lookup(id).innerHTML=rows.length?`<div class="bar-list">${rows.map(x=>`<div class="bar-item"><span>${id==='historyMeals'&&x.key==='未分類'&&x.current>0?`<button type="button" class="meal-revise-link" data-meal-revise aria-label="食費の未分類明細を修正">未分類 ›</button>`:( ['historyCategories','historyMerchants'].includes(id)&&x.current>0?`<button type="button" class="meal-revise-link" data-repair-analysis="${esc(x.key)}">${esc(x.key)} ›</button>`:esc(x.key))}</span><span class="bar-track"><span class="bar-fill" style="width:${Math.min(100,Math.abs(x.current)/max*100)}%"></span></span><span>${formatYen(x.current)}${showDelta?`<small class="${x.delta<=0?'good':'warn'}"> ${A.formatSigned(x.delta)}</small>`:''}</span></div>`).join('')}</div>`:'<p class="muted">表示できるデータがありません。</p>';}


let historicalRemitPlan=null;
let historicalBankPlan=null;
let historicalSaveBusy=false;
function historicalMonths(from,to){
  if(!/^\d{4}-(0[1-9]|1[0-2])$/.test(from)||!/^\d{4}-(0[1-9]|1[0-2])$/.test(to)||from>to||to>=DB.currentMonth())throw new Error('過去月の開始・終了を正しく指定してください。');
  const months=[];
  let m=from;
  while(m<=to&&months.length<=36){months.push(m);const [y,mon]=m.split('-').map(Number);m=String(y+Math.floor(mon/12)).padStart(4,'0')+'-'+String(mon%12+1).padStart(2,'0');}
  if(months.length>36)throw new Error('一度に指定できるのは最大36か月です。');
  return months;
}
function historicalDefaults(){
  const thisMonth=DB.currentMonth(),last=DB.prevMonth(thisMonth);
  const from=thisMonth.slice(0,4)+'-01';
  for(const id of ['bulkRemitFrom','bulkBankFrom','bulkStatusFrom','bulkRentFrom'])$(id).value=from;
  for(const id of ['bulkRemitTo','bulkBankTo','bulkStatusTo','bulkRentTo'])$(id).value=last;
}

async function renderHistoricalStatus(){
  const el=$('bulkStatusRows');
  try{
    const months=historicalMonths($('bulkStatusFrom').value,$('bulkStatusTo').value);
    const txs=await DB.getAll('transactions');
    const accounts=(await DB.getAll('accounts')).filter(a=>a.active!==false);
    const snapshots=await DB.getAll('assetSnapshots');
    const count=(m,kind)=>txs.filter(t=>t.month===m&&t.kind===kind).length;
    const balanceCount=(m,category)=>snapshots.filter(s=>s.month===m&&s.confirmed&&accounts.some(a=>a.id===s.accountId&&a.category===category)).length;
    el.innerHTML=months.slice().reverse().map(m=>
      '<div class="historical-status-row"><button type="button" data-historical-go="'+esc(m)+'">'+esc(m)+' を開く</button>'+
      '<span class="muted">収入 '+count(m,'income')+'件 / 支出 '+count(m,'expense')+'件 / 銀行 '+balanceCount(m,'bank')+
      '件 / 株式 '+balanceCount(m,'stock')+'件 / DC '+balanceCount(m,'dc')+'件</span></div>'
    ).join('');
    el.querySelectorAll('[data-historical-go]').forEach(button=>button.onclick=()=>{
      const month=button.dataset.historicalGo;
      selectedMonth=month;$('globalMonth').value=month;
      for(const id of ['cashDate','incomeDate','rentDate','advanceDate'])$(id).value=dateForSelected();
      void showScreen('monthend');
    });
  }catch(e){el.textContent=e.message;}
}
function updateRecurringCategory(){
  const kind=$('bulkRecurringKind').value;
  const options=kind==='income'?['給与','賞与','配当','利息','その他']:categories.filter(x=>x!=='家賃');
  const current=$('bulkRecurringCategory').value;
  $('bulkRecurringCategory').innerHTML=options.map(x=>'<option value="'+esc(x)+'">'+esc(x)+'</option>').join('');
  $('bulkRecurringCategory').value=options.includes(current)?current:(kind==='income'?'給与':'仕送り');
  historicalRemitPlan=null;$('bulkRemitSave').classList.add('hidden');
}
async function prepareHistoricalRemittance(){
  historicalRemitPlan=null;$('bulkRemitSave').classList.add('hidden');
  const el=$('bulkRemitReview');
  try{
    const from=$('bulkRemitFrom').value,to=$('bulkRemitTo').value;
    const kind=$('bulkRecurringKind').value,category=$('bulkRecurringCategory').value;
    if(!['expense','income'].includes(kind))throw new Error('収支の種類が正しくありません。');
    if(kind==='expense'&&!categories.filter(x=>x!=='家賃').includes(category))throw new Error('支出分類が正しくありません。');
    if(kind==='income'&&!['給与','賞与','配当','利息','その他'].includes(category))throw new Error('収入分類が正しくありません。');
    const amount=parseAmount($('bulkRemitAmount').value);
    const day=Number($('bulkRemitDay').value);
    if(!Number.isSafeInteger(amount)||amount<=0)throw new Error('毎月の金額を1円以上の整数で入力してください。');
    if(!Number.isInteger(day)||day<1||day>28)throw new Error('日付は1〜28日を指定してください。');
    const months=historicalMonths(from,to);
    const transactions=await DB.getAll('transactions');
    const existing=new Set(transactions.filter(t=>t.kind===kind&&(t.subCategory||t.category)===category).map(t=>t.month));
    const available=months.filter(m=>!existing.has(m));
    historicalRemitPlan={months,amount,day,available,kind,category};
    el.innerHTML='<p class="muted">対象 '+months.length+'か月 / 登録予定 <strong>'+available.length+'件</strong> / 既存の同分類があるためスキップ '+(months.length-available.length)+'件</p>'+
      '<div class="historical-rows">'+months.map(m=>'<div class="historical-month-row"><strong>'+esc(m)+'</strong><span class="muted">'+(existing.has(m)?'既存あり・追加なし':formatYen(amount)+' を登録')+'</span></div>').join('')+'</div>';
    $('bulkRemitSave').classList.toggle('hidden',available.length===0);
  }catch(e){el.textContent=e.message;}
}
async function saveHistoricalRemittance(){
  if(historicalSaveBusy||!historicalRemitPlan)return;
  historicalSaveBusy=true;$('bulkRemitSave').disabled=true;
  try{
    const plan=historicalRemitPlan;
    if($('bulkRemitFrom').value!==plan.months[0]||$('bulkRemitTo').value!==plan.months.at(-1)||parseAmount($('bulkRemitAmount').value)!==plan.amount||Number($('bulkRemitDay').value)!==plan.day||$('bulkRecurringKind').value!==plan.kind||$('bulkRecurringCategory').value!==plan.category)throw new Error('入力条件が変わっています。先に登録予定を確認してください。');
    const existing=new Set((await DB.getAll('transactions')).filter(t=>t.kind===plan.kind&&(t.subCategory||t.category)===plan.category).map(t=>t.month));
    const at=DB.now();
    const txs=plan.available.filter(m=>!existing.has(m)).map(month=>({
      id:DB.uid('tx'),date:month+'-'+String(plan.day).padStart(2,'0'),month,kind:plan.kind,amount:plan.amount,
      paymentMethod:'bank_transfer',category:plan.category,subCategory:plan.kind==='income'?plan.category:null,
      merchantRaw:plan.kind==='expense'?plan.category:'',merchantNormalized:plan.kind==='expense'?plan.category:'',
      isTemporaryExpense:false,sourceType:'historical_bulk',note:'過去月の定額収支一括登録',createdAt:at,updatedAt:at
    }));
    if(!txs.length)throw new Error('追加できる月はありません。すべて登録済みです。');
    if(!confirm(txs.length+'か月分の'+plan.category+'（各 '+formatYen(plan.amount)+'）を登録します。既存データは変更しません。よろしいですか？'))return;
    await DB.atomicChanges({transactions:txs});
    historicalRemitPlan=null;await prepareHistoricalRemittance();await renderHome();await renderHistory();
    toast(txs.length+'件の過去の定額収支を登録しました。');void renderHistoricalStatus();
  }catch(e){toast('定額収支の一括登録に失敗: '+e.message);}
  finally{historicalSaveBusy=false;$('bulkRemitSave').disabled=false;}
}

let historicalRentPlan=null;
function invalidateHistoricalRent(){
  historicalRentPlan=null;
  $('bulkRentSave').classList.add('hidden');
}
async function renderHistoricalRentAccounts(){
  const select=$('bulkRentAccount'),current=select.value;
  const accounts=(await DB.getAll('accounts')).filter(a=>a.active!==false&&a.category==='bank');
  select.innerHTML='<option value="">未指定</option>'+accounts.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.name)+'</option>').join('');
  if(accounts.some(a=>a.id===current))select.value=current;
}
function historicalRentExisting(transactions,plans){
  const months=new Set(transactions.filter(t=>t.kind==='expense'&&t.category==='家賃').map(t=>t.month));
  for(const p of plans)if(p.type==='rent'&&/^\d{4}-(0[1-9]|1[0-2])$/.test(String(p.dueDate||'' ).slice(0,7)))months.add(p.dueDate.slice(0,7));
  for(const p of plans)if(String(p.id||'').startsWith('rent:'))months.add(String(p.id).slice(5,12));
  return months;
}
async function prepareHistoricalRent(){
  invalidateHistoricalRent();
  const el=$('bulkRentReview');
  try{
    const months=historicalMonths($('bulkRentFrom').value,$('bulkRentTo').value);
    const amount=parseAmount($('bulkRentAmount').value),day=Number($('bulkRentDay').value);
    if(!Number.isSafeInteger(amount)||amount<=0)throw new Error('家賃は1円以上の整数で入力してください。');
    if(!Number.isInteger(day)||day<1||day>28)throw new Error('振込日は1〜28日を指定してください。');
    const accountId=$('bulkRentAccount').value;
    if(accountId){const account=await DB.get('accounts',accountId);if(!account||account.active===false||account.category!=='bank')throw new Error('有効な銀行口座を選んでください。');}
    const existing=historicalRentExisting(await DB.getAll('transactions'),await DB.getAll('paymentPlans'));
    const available=months.filter(month=>!existing.has(month));
    historicalRentPlan={months,amount,day,accountId,available};
    el.innerHTML='<p class="muted">対象 '+months.length+'か月 / 登録予定 <strong>'+available.length+'件</strong> / 既存の家賃支出・予定があるためスキップ '+(months.length-available.length)+'件</p>'+
      '<div class="historical-rows">'+months.map(month=>'<div class="historical-month-row"><strong>'+esc(month)+'</strong><span class="muted">'+(existing.has(month)?'登録済・追加なし':formatYen(amount)+' を登録')+'</span></div>').join('')+'</div>';
    $('bulkRentSave').classList.toggle('hidden',!available.length);
  }catch(e){el.textContent=e.message;}
}
async function saveHistoricalRent(){
  if(historicalSaveBusy||!historicalRentPlan)return;
  historicalSaveBusy=true;$('bulkRentSave').disabled=true;
  try{
    const plan=historicalRentPlan;
    if($('bulkRentFrom').value!==plan.months[0]||$('bulkRentTo').value!==plan.months.at(-1)||
       parseAmount($('bulkRentAmount').value)!==plan.amount||Number($('bulkRentDay').value)!==plan.day||
       $('bulkRentAccount').value!==plan.accountId)throw new Error('入力条件が変わっています。登録予定を再確認してください。');
    if(plan.accountId){const account=await DB.get('accounts',plan.accountId);if(!account||account.category!=='bank'||account.active===false)throw new Error('支払元の銀行口座を確認できません。');}
    const existing=historicalRentExisting(await DB.getAll('transactions'),await DB.getAll('paymentPlans'));
    const months=plan.available.filter(month=>!existing.has(month));
    if(!months.length)throw new Error('追加する月がありません。すべて登録済みです。');
    if(!confirm(months.length+'か月分の家賃（毎月 '+formatYen(plan.amount)+'）を支払済みとして登録します。既存の家賃記録や予定は変更しません。よろしいですか？'))return;
    // Recheck immediately before building the atomic transaction; never modify existing records.
    const finalExisting=historicalRentExisting(await DB.getAll('transactions'),await DB.getAll('paymentPlans'));
    const targets=months.filter(month=>!finalExisting.has(month));
    if(!targets.length)throw new Error('保存直前に登録済みとなったため、今回は保存しません。');
    const at=DB.now(),transactions=[],paymentPlans=[],monthStatus=[];
    for(const month of targets){
      const date=month+'-'+String(plan.day).padStart(2,'0');
      transactions.push({id:DB.uid('tx'),date,month,kind:'expense',amount:plan.amount,paymentMethod:'bank_transfer',
        category:'家賃',merchantRaw:'家賃',merchantNormalized:'家賃',isTemporaryExpense:false,
        sourceType:'historical_bulk',accountId:plan.accountId,createdAt:at,updatedAt:at});
      paymentPlans.push({id:'rent:'+month,name:'家賃',dueDate:date,amount:plan.amount,type:'rent',status:'paid',
        paymentSource:plan.accountId,paidAt:date,createdAt:at,updatedAt:at});
      const st=await DB.getMonthStatus(month);
      st.completionItems={...st.completionItems,rent:true};
      const vals=Object.values(st.completionItems);
      st.completionRate=vals.length?Math.round(vals.filter(Boolean).length/vals.length*100):0;
      st.updatedAt=at;
      monthStatus.push(st);
    }
    await DB.atomicChanges({transactions,paymentPlans,monthStatus});
    invalidateHistoricalRent();
    await prepareHistoricalRent();
    await renderHome();await renderHistory();
    toast(targets.length+'か月分の家賃を登録しました。');
    void renderHistoricalStatus();
  }catch(e){toast('家賃の一括登録に失敗: '+e.message);}
  finally{historicalSaveBusy=false;$('bulkRentSave').disabled=false;}
}
async function renderHistoricalBankAccounts(){
  const selected=$('bulkBankAccount').value;
  const accounts=(await DB.getAll('accounts')).filter(a=>a.active!==false);
  $('bulkBankAccount').innerHTML='<option value="">銀行口座を選択</option>'+accounts.map(a=>'<option value="'+esc(a.id)+'">'+esc(a.name)+'</option>').join('');
  if(accounts.some(a=>a.id===selected))$('bulkBankAccount').value=selected;
}
async function loadHistoricalBank(){
  historicalBankPlan=null;
  $('bulkBankSave').classList.add('hidden');
  const target=$('bulkBankRows'),info=$('bulkBankStatus');
  target.innerHTML='';info.textContent='';
  try{
    const accountId=$('bulkBankAccount').value;
    const account=await DB.get('accounts',accountId);
    if(!account||account.active===false)throw new Error('資産項目を選んでください。');
    const months=historicalMonths($('bulkBankFrom').value,$('bulkBankTo').value);
    const entries=await Promise.all(months.map(m=>DB.get('assetSnapshots',[m,accountId])));
    historicalBankPlan={accountId,months};
    target.innerHTML=months.map((month,i)=>'<div class="historical-month-row"><strong>'+esc(month)+'</strong>'+
      (entries[i]?'<span class="muted">登録済 '+formatYen(entries[i].value)+(entries[i].confirmed?'・確認済':'・未確認')+'</span>':
      '<label><input data-historical-bank-month="'+esc(month)+'" type="text" inputmode="numeric" placeholder="未登録・空欄は保存しない" aria-label="'+esc(month)+'の月末預金残高"></label>')+'</div>').join('');
    info.textContent='対象 '+months.length+'か月 / 登録済 '+entries.filter(Boolean).length+'か月 / 未登録 '+entries.filter(e=>!e).length+'か月';
    $('bulkBankSave').classList.toggle('hidden',entries.every(Boolean));
  }catch(e){info.textContent=e.message;}
}
async function saveHistoricalBank(){
  if(historicalSaveBusy||!historicalBankPlan)return;
  historicalSaveBusy=true;$('bulkBankSave').disabled=true;
  try{
    const plan=historicalBankPlan;
    if($('bulkBankAccount').value!==plan.accountId||$('bulkBankFrom').value!==plan.months[0]||$('bulkBankTo').value!==plan.months.at(-1))throw new Error('対象を変更したため、一覧を再表示してください。');
    const account=await DB.get('accounts',plan.accountId);
    if(!account||account.active===false)throw new Error('資産項目が見つかりません。');
    const inputs=[...document.querySelectorAll('[data-historical-bank-month]')];
    const toWrite=[];
    for(const input of inputs){
      const month=input.dataset.historicalBankMonth,raw=input.value.trim();
      if(!raw)continue;
      const value=parseAmount(raw);
      if(!Number.isSafeInteger(value)||value<0)throw new Error(month+'の残高は0以上の整数で入力してください。');
      // Never overwrite an existing month. A new snapshot must be deliberately filled in.
      if(await DB.get('assetSnapshots',[month,plan.accountId]))continue;
      toWrite.push({month,accountId:plan.accountId,value,confirmed:true,confirmedAt:DB.now(),updatedAt:DB.now()});
    }
    if(!toWrite.length)throw new Error('新たに登録する残高がありません。');
    if(!confirm(account.name+'の月末残高を'+toWrite.length+'か月分登録します。既存の月は変更しません。よろしいですか？'))return;
    await DB.atomicChanges({assetSnapshots:toWrite});
    historicalBankPlan=null;await loadHistoricalBank();await renderHome();await renderHistory();
    toast(toWrite.length+'か月分の資産残高を登録しました。');void renderHistoricalStatus();
  }catch(e){toast('資産残高の一括保存に失敗: '+e.message);}
  finally{historicalSaveBusy=false;$('bulkBankSave').disabled=false;}
}
async function renderData(){await renderHistoricalBankAccounts();await renderHistoricalRentAccounts();const im=(await DB.getAll('cardImports')).sort((a,b)=>(b.importedAt||'').localeCompare(a.importedAt||''));$('importHistory').innerHTML=im.length?im.slice(0,10).map(x=>`<div class="status-row"><div><strong>${esc(x.fileName)}</strong><div class="status-meta">${new Date(x.importedAt).toLocaleString('ja-JP')} / ${esc(x.targetRange||'')}</div></div><div>${esc(x.importedCount)}件</div></div>`).join(''):'<p class="muted">取込履歴はありません。</p>';$('appInfo').innerHTML=`<p>App ${DB.APP_VERSION}<br>schemaVersion ${DB.SCHEMA_VERSION}<br>DB ${DB.DB_NAME}</p>`;let info='';try{if(navigator.storage?.estimate){const e=await navigator.storage.estimate();info=`使用量 約${Math.round((e.usage||0)/1024)} KB / 利用可能枠 約${Math.round((e.quota||0)/1024/1024)} MB`;}}catch{}$('storageInfo').textContent=info;}
async function exportBackup(){try{await HAM.PetGame.flushPendingSave();const p=await DB.buildBackup();const blob=new Blob([JSON.stringify(p,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`household_asset_backup_v2_${DB.ymd()}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);toast('バックアップを作成しました。');}catch(e){toast('バックアップ失敗: '+e.message);}}
let transferRestorePreview=null,transferRestoreBusy=false,transferRestoreEpoch=0;
function clearTransferRestore(){transferRestoreEpoch++;transferRestorePreview=null;$('transferRestorePanel').hidden=true;$('transferRestoreConsent').checked=false;$('transferRestoreCommit').disabled=true;$('transferRestoreStatus').textContent='';$('backupImport').value='';}
async function importBackup(file){if(transferRestoreBusy)return;clearTransferRestore();const epoch=transferRestoreEpoch;try{const p=JSON.parse(await file.text());const preview=await HAM.TransferUI.store.previewRestore(p);if(epoch!==transferRestoreEpoch||currentScreen!=='data')return;transferRestorePreview=preview;$('transferRestoreWarning').textContent=preview.warning||`お金の移動：復元後 ${preview.incomingCount}件。${preview.oldFormat?'移動履歴がない旧形式です。':''}`;$('transferRestorePanel').hidden=false;$('transferRestoreConsent').checked=false;$('transferRestoreCommit').disabled=true;}catch(e){if(epoch===transferRestoreEpoch)toast('復元できません: '+e.message);}finally{$('backupImport').value='';}}
async function commitTransferRestore(){if(transferRestoreBusy||!transferRestorePreview||!$('transferRestoreConsent').checked)return;const preview=transferRestorePreview;transferRestoreBusy=true;for(const id of ['transferRestoreCommit','transferRestoreCancel','transferRestoreBackup','transferRestoreConsent','backupImport','backupExport'])$(id).disabled=true;try{await HAM.PetGame.replaceStoredData(()=>preview.commit({confirmLoss:true}));clearTransferRestore();newStartMonth=(await DB.get('settings',NEW_START_KEY))?.value?.month||null;toast('復元しました。');await renderCashPresets();await renderAll();}catch(e){clearTransferRestore();toast('復元できません: '+e.message);}finally{transferRestoreBusy=false;for(const id of ['transferRestoreCancel','transferRestoreBackup','transferRestoreConsent','backupImport','backupExport'])$(id).disabled=false;}}


function openAccountDialog(category='bank'){$('accountCategory').value=category;$('accountDialog').showModal();}
async function addAccountFromDialog(e){e.preventDefault();if(!(await flushMonthEndEdits()))return;const name=$('accountName').value.trim();if(!name)return;const cat=$('accountCategory').value;const all=await DB.getAll('accounts');await DB.put('accounts',{id:DB.uid('acct'),name,category:cat,active:true,sortOrder:Math.max(0,...all.map(x=>n(x.sortOrder)))+10,createdAt:DB.now()});$('accountDialog').close();$('accountName').value='';await renderMonthEnd();await renderHome();}
async function addPointFromDialog(e){e.preventDefault();if(!(await flushMonthEndEdits()))return;const name=$('pointName').value.trim();if(!name)return toast('ポイント名を入力してください。');const all=await DB.getAll('pointAccounts');if(all.some(x=>x.active!==false&&x.name===name))return toast('同じ名前のポイント項目があります。');await DB.put('pointAccounts',{id:DB.uid('point'),name,active:true,sortOrder:Math.max(0,...all.map(x=>n(x.sortOrder)))+10,createdAt:DB.now()});$('pointDialog').close();$('pointName').value='';toast('ポイント項目を追加しました。');await renderMonthEnd();}
async function clearAll(){if(transferRestoreBusy)return;clearTransferRestore();if(!confirm('v0.2の家計・資産データを全削除します。v0.1旧DBは削除しません。実行しますか？'))return;if(!confirm('元に戻せません。JSONバックアップは保存しましたか？'))return;await HAM.PetGame.replaceStoredData(async()=>{for(const s of DB.STORES)await DB.clear(s);await DB.seed();});newStartMonth=(await DB.get('settings',NEW_START_KEY))?.value?.month||null;toast('v0.2データを削除しました。');await renderCashPresets();await renderAll();}

function updateBreakdownMonthButtons(){
  const prev=monthShift(selectedMonth,-1),next=monthShift(selectedMonth,1);
  $$('[data-breakdown-month]').forEach(button=>{
    const target=button.dataset.breakdownMonth==='prev'?prev:next;
    button.disabled=target<'2000-01'||target>DB.currentMonth();
  });
}
function refreshVisibleBreakdown(){
  if(currentScreen!=='home'||!activeAssetBreakdownKind)return;
  const inline=!$('assetBreakdownInline').classList.contains('hidden');
  const modal=$('assetBreakdownDialog').open;
  if(inline||modal)return openAssetBreakdown(activeAssetBreakdownKind);
}

// Classification corrections: meal allocation follows actual household expense;
// full-advance labels are separate optional history metadata, never expense categories.
const ADV_HISTORY_PREFIX='advanceHistoryV1:';
const advanceHistoryRows=new WeakMap(), mealCorrectionRows=new WeakMap();
let advanceHistoryValues=new Map(), classificationBusy=false;
function fullAdvanceHistory(t){return !!t&&['expense','advance_pending','advance_linked'].includes(t.kind)&&!t.isOtherPersonExpense&&t.ownShare!=null&&Number(t.ownShare)===0&&Number(t.advanceShare)>0&&Number(t.amount)===Number(t.advanceShare)&&!(t.kind==='expense'&&t.advanceRecordId);}
function mealCorrectionEligible(t){return !!t&&t.kind==='expense'&&t.category==='食費'&&A.effExpense(t)>0;}
function advanceHistoryValue(row){const v=row?.value;return v?.version===1?{category:categories.includes(v.category)&&v.category!=='未分類'?v.category:'',memo:typeof v.memo==='string'?v.memo.slice(0,120):''}:{category:'',memo:''};}
function advanceHistoryTitle(t){return advanceHistoryValues.get(t.id)?.memo||t.merchantNormalized||t.merchantRaw||'全額立替';}
function advanceHistoryCategoryLabel(t){const c=advanceHistoryValues.get(t.id)?.category;return c?'全額立替（'+c+'）':'全額立替';}
async function renderMealCorrectionRows(){
  const month=selectedMonth,rows=(await A.monthTransactions(month)).filter(mealCorrectionEligible).sort((a,b)=>String(b.date||'').localeCompare(String(a.date||'')));
  if(month!==selectedMonth)return;
  const holder=$('mealCorrectionRows'),pending=rows.filter(t=>!t.mealType||t.mealType==='unclassified'),all=$('mealCorrectionAll').checked,shown=all?rows:pending;
  $('mealCorrectionCount').textContent=`未分類 ${pending.length}件 / ${formatYen(pending.reduce((sum,t)=>sum+A.effExpense(t),0))}（自己負担分）`;
  holder.innerHTML=shown.length?shown.map(t=>`<div class="review-row" data-meal-correction-row="${esc(t.id)}"><div class="review-main"><div><strong>${esc(t.merchantNormalized||t.merchantRaw||'食費')}</strong><span class="muted">${esc(t.date)} / ${t.sourceType==='dcard_csv'?'dカードCSV':'手入力'}${Number(t.advanceShare)>0?' / 自己負担分':''}</span></div><strong>${formatYen(A.effExpense(t))}</strong></div><div class="merchant-edit-actions"><select aria-label="食事区分" data-meal-correction>${selectOptions(mealOptions,t.mealType==='unclassified'?'':t.mealType||'')}</select><button type="button" data-meal-correction-save>保存</button></div></div>`).join(''):'<p class="muted">'+(all?'対象の食費はありません。':'食事区分の未分類はありません。')+'</p>';
  for(const el of holder.querySelectorAll('[data-meal-correction-row]'))mealCorrectionRows.set(el,shown.find(t=>t.id===el.dataset.mealCorrectionRow));
  captureCorrectionBaseline(holder);
}
async function renderAdvanceHistoryEdits(){
  const month=selectedMonth,[all,settings]=await Promise.all([DB.getAll('transactions'),DB.getAll('settings')]);if(month!==selectedMonth)return;
  const byKey=new Map(settings.filter(x=>typeof x.key==='string'&&x.key.startsWith(ADV_HISTORY_PREFIX)).map(x=>[x.key,x]));
  advanceHistoryValues=new Map([...byKey].map(([key,row])=>[key.slice(ADV_HISTORY_PREFIX.length),advanceHistoryValue(row)]));
  const rows=all.filter(t=>t.month===month&&fullAdvanceHistory(t)).sort((a,b)=>String(b.date||'').localeCompare(String(a.date||'')));
  const holder=$('advanceHistoryRows');
  holder.innerHTML=rows.length?rows.map(t=>{const v=advanceHistoryValues.get(t.id)||{category:'',memo:''},paid=all.filter(x=>x.kind==='advance_repayment'&&x.linkedTransactionId===t.id).reduce((sum,x)=>sum+n(x.amount),0);return `<details class="cash-revision" data-advance-history-row="${esc(t.id)}"><summary>${esc(t.date)} ${esc(advanceHistoryTitle(t))} ${formatYen(t.amount)}</summary><p class="muted">${esc(advanceHistoryCategoryLabel(t))} / ${paid>=n(t.advanceShare)?'返金済み':paid>0?'一部返金済み':'未回収'}${t.kind==='advance_linked'?' / CSV照合済み':t.kind==='advance_pending'?' / CSV照合待ち':''}</p><label>立替の目的（任意）<select data-advance-history-category>${selectOptions([['','指定なし'],...categories.filter(c=>c!=='未分類')],v.category)}</select></label><label>店名・メモ（表示用）<input type="text" maxlength="120" data-advance-history-memo value="${esc(v.memo)}" placeholder="${esc(t.merchantNormalized||t.merchantRaw||'例：家族分の食事')}"></label><p class="muted">元の取引・返金履歴は変更しません。</p><button type="button" data-advance-history-save>修正を保存</button></details>`;}).join(''):'<p class="muted">この月に全額立替はありません。</p>';
  for(const el of holder.querySelectorAll('[data-advance-history-row]')){const t=rows.find(x=>x.id===el.dataset.advanceHistoryRow);advanceHistoryRows.set(el,{t,prior:byKey.get(ADV_HISTORY_PREFIX+t.id)});}
  captureCorrectionBaseline(holder);
}
async function renderClassificationEdits(){await renderMealCorrectionRows();await renderAdvanceHistoryEdits();}
async function saveMealCorrection(el){
  if(classificationBusy||currentScreen!=='correction'||!confirmDiscardCorrection(el))return;
  const expected=mealCorrectionRows.get(el),meal=el.querySelector('[data-meal-correction]').value||null;
  if(!expected||expected.month!==selectedMonth||!mealOptions.some(([v])=>(v||null)===meal))return;
  if((expected.mealType==='unclassified'?null:expected.mealType||null)===meal)return toast('食事区分は変更されていません。');
  const button=el.querySelector('[data-meal-correction-save]');classificationBusy=true;button.disabled=true;let saved=false;
  try{const rows=await DB.getAll('transactions'),actual=rows.find(t=>t.id===expected.id);if(!mealCorrectionEligible(actual)||DB.stableStringify(actual)!==DB.stableStringify(expected))throw Error('明細が変更されています。開き直してください。');
    await DB.atomicChanges({transactions:[{...actual,mealType:meal,updatedAt:DB.now()}]},{},null,{transactions:rows});saved=true;await renderAll();toast('食事区分を保存しました。');
  }catch(e){toast(saved?'保存済みです。画面を開き直してください。':'修正できません：'+e.message);}finally{classificationBusy=false;button.disabled=false;}
}
async function saveAdvanceHistoryEdit(el){
  if(classificationBusy||currentScreen!=='correction'||!confirmDiscardCorrection(el))return;
  const entry=advanceHistoryRows.get(el);if(!entry||entry.t.month!==selectedMonth)return;
  const category=el.querySelector('[data-advance-history-category]').value,memo=el.querySelector('[data-advance-history-memo]').value.trim();
  if(category&&(!categories.includes(category)||category==='未分類')||memo.length>120)return toast('目的・メモを確認してください。');
  const prior=advanceHistoryValue(entry.prior);if(prior.category===category&&prior.memo===memo)return toast('変更はありません。');
  const button=el.querySelector('[data-advance-history-save]');classificationBusy=true;button.disabled=true;let saved=false;
  try{const [transactions,settings]=await Promise.all([DB.getAll('transactions'),DB.getAll('settings')]),actual=transactions.find(t=>t.id===entry.t.id),key=ADV_HISTORY_PREFIX+entry.t.id,stored=settings.find(x=>x.key===key);
    if(!fullAdvanceHistory(actual)||DB.stableStringify(actual)!==DB.stableStringify(entry.t)||DB.stableStringify(stored)!==DB.stableStringify(entry.prior))throw Error('立替情報が変更されています。開き直してください。');
    await DB.atomicChanges(category||memo?{settings:[{key,value:{version:1,category,memo,updatedAt:DB.now()}}]}:{},category||memo?{}:{settings:[key]},null,{transactions,settings});saved=true;await renderCorrections();toast('立替の目的・メモを保存しました。');
  }catch(e){toast(saved?'保存済みです。画面を開き直してください。':'修正できません：'+e.message);}finally{classificationBusy=false;button.disabled=false;}
}
function bindClassificationEdits(){
  $('historyMeals').addEventListener('click',async e=>{if(!e.target.closest('[data-meal-revise]')||currentScreen!=='history'||pendingAnalysisMonth||swipeBusy)return;$('mealCorrectionAll').checked=false;if(await showScreen('correction'))RepairUI.legacyOpen('mealCorrectionDetails');});
  $('mealCorrectionAll').onchange=async e=>{if(classificationBusy||correctionDirty(null,$('mealCorrectionRows'))&&!confirm('未保存の食事区分があります。破棄して表示を変更しますか？')){e.target.checked=!e.target.checked;return;}await renderMealCorrectionRows();};
  $('mealCorrectionRows').onclick=e=>{const b=e.target.closest('[data-meal-correction-save]');if(b)void saveMealCorrection(b.closest('[data-meal-correction-row]'));};
  $('advanceHistoryRows').onclick=e=>{const b=e.target.closest('[data-advance-history-save]');if(b)void saveAdvanceHistoryEdit(b.closest('[data-advance-history-row]'));};
}

const correctionSelector='[data-revision-own]:not([type=hidden]),[data-revision-payment],[data-revision-category],[data-revision-meal],[data-revision-temporary],[data-cash-edit-date],[data-history-merchant-name],[data-history-category],[data-history-temporary],[data-ordinary-edit],[data-r10-choice],[data-meal-correction],[data-advance-history-category],[data-advance-history-memo],[data-history-other-id]';
const correctionBaseline=new WeakMap();
function captureCorrectionBaseline(holder=document.querySelector('[data-screen="correction"]')){holder.querySelectorAll(correctionSelector).forEach(el=>correctionBaseline.set(el,el.type==='checkbox'?el.checked:el.value));}
function correctionDirty(exclude=null,holder=document.querySelector('[data-screen="correction"]')){return [...holder.querySelectorAll(correctionSelector)].some(el=>!el.disabled&&!(exclude&&exclude.contains(el))&&correctionBaseline.has(el)&&(el.type==='checkbox'?el.checked:el.value)!==correctionBaseline.get(el));}
function confirmDiscardCorrection(exclude=null){return !correctionDirty(exclude)||confirm('未保存の修正があります。破棄して移動・更新しますか？');}
// Correction navigation layer; existing transaction editors and writes remain authoritative.
const RepairUI=(()=>{
 const specs=[
  ['mealCorrectionDetails','data-meal-correction-row','食事区分','category'],
  ['advanceHistoryDetails','data-advance-history-row','全額立替の目的・メモ','advance'],
  ['manualOrdinaryDetails','data-manual-ordinary-id','支出の内容・金額・日付・支払方法','manual'],
  ['cashCorrectionDetails','data-cash-edit-row','現金支出・立替の修正','advance'],
  ['manualAdvanceEditDetails','data-manual-advance-payment','非現金立替の内容','advance'],
  ['cardAdvanceCorrectionDetails','data-card-advance','カード明細の立替設定','advance'],
  ['historyMerchantEditWrap','data-history-merchant-row','カテゴリ・店名・臨時支出','category'],
  ['historyOtherExpenseWrap','data-history-other-id','他人負担の設定','advance']
 ];
 const groups={category:['mealCorrectionDetails','manualOrdinaryDetails','historyMerchantEditWrap','cashCorrectionDetails','manualAdvanceEditDetails'],advance:['advanceHistoryDetails','manualOrdinaryDetails','cashCorrectionDetails','manualAdvanceEditDetails','cardAdvanceCorrectionDetails','historyOtherExpenseWrap'],manual:['manualOrdinaryDetails','cashCorrectionDetails']};
 let state={mode:'menu'},entries=[],repaidByTx=new Map(),request=0, busy=false,parent=false;
 const card=id=>$(id).closest('.card');
 const target=(id,attr,tx)=>Array.from($(id).querySelectorAll('['+attr+']')).find(e=>e.getAttribute(attr)===tx);
 function rowNode(el){return el.matches('button,input')?el.closest('.status-row,.review-row')||el:el;}
 function clean(){for(const [id,attr] of specs){card(id).classList.remove('repair-hide');$(id).querySelectorAll('.repair-hide,.repair-hit').forEach(el=>el.classList.remove('repair-hide','repair-hit'));}}
 function renderList(){
  const q=$('repairQuery').value.trim().normalize('NFKC').toLowerCase().replace(/,/g,''),f=$('repairFilter').value;const norm=v=>String(v??'').normalize('NFKC').toLowerCase().replace(/,/g,'');
  const rows=entries.filter(e=>{
    const t=e.t,isFull=fullAdvanceHistory(t),isOther=!!t.isOtherPersonExpense,cat=t.category||'未分類';
    const filterOk=f==='all'||f==='unclassified'&&(!isFull&&!isOther&&cat==='未分類')||f==='advance'&&(Number(t.advanceShare)>0||t.advanceRecordId||t.kind==='advance_pending'||t.kind==='advance_linked')||f==='cash'&&t.paymentMethod==='cash'||f==='card'&&t.sourceType==='dcard_csv'||f==='manual'&&t.sourceType==='manual';
    if(!filterOk)return false;
    if(!q)return true;
    if(state.queryKind==='category')return !isFull&&!isOther&&norm(cat)===q;
    if(state.queryKind==='merchant')return norm(t.merchantNormalized||t.merchantRaw)===q;
    const advInfo=isFull?advanceHistoryValues.get(t.id):null;
    const searchable=[t.merchantNormalized,t.merchantRaw,t.date,t.amount,isFull?'全額立替':cat,advInfo?.category,advInfo?.memo,t.isTemporaryExpense&&!isFull&&!isOther?'臨時支出':'',Number(t.advanceShare)>0?'立替':'',isOther?'他人負担':'' ];
    return searchable.some(v=>norm(v).includes(q));
  });
  $('repairCount').textContent=`${rows.length}件（対象月の修正可能な取引）`+(state.queryKind?'・分析の'+(state.queryKind==='category'?'カテゴリ':'店舗')+'で絞り込み中。検索欄を変更すると通常検索に戻ります。':'');
  $('repairResults').replaceChildren();
  for(const {t,actions} of rows.slice(0,100)){
    const isFull=fullAdvanceHistory(t),isOther=!!t.isOtherPersonExpense,isPartial=!isFull&&!isOther&&Number(t.advanceShare)>0;
    const methodLabel=t.sourceType==='dcard_csv'?'取込カード':t.paymentMethod==='cash'?'現金':'手入力';
    const d=document.createElement('details');d.className='repair-result';d.dataset.repairResult=t.id;const sum=document.createElement('summary');const a=document.createElement('span');
    a.textContent=(isFull?advanceHistoryTitle(t):(t.merchantNormalized||t.merchantRaw||t.category||'名称なし'))+'　'+formatYen(t.amount);
    const meta=document.createElement('small');
    if(isFull){
      const purpose=advanceHistoryValues.get(t.id)?.category;
      const paid=repaidByTx.get(t.id)||0;
      const repayLabel=paid>=n(t.advanceShare)?'返金済み':paid>0?'一部返金済み':'未回収';
      const csvLabel=t.kind==='advance_linked'?'CSV照合済み':t.kind==='advance_pending'?'CSV照合待ち':'';
      meta.textContent=[t.date,purpose?`全額立替（${purpose}）`:'全額立替（目的未設定）',methodLabel,repayLabel,csvLabel].filter(Boolean).join(' / ');
    }else if(isOther){
      meta.textContent=[t.date,'他人負担',methodLabel].filter(Boolean).join(' / ');
    }else if(isPartial){
      meta.textContent=[t.date,'自己負担：'+(t.category||'未分類'),methodLabel,'立替あり',t.isTemporaryExpense?'臨時支出':''].filter(Boolean).join(' / ');
    }else{
      meta.textContent=[t.date,t.category||'未分類',methodLabel,t.isTemporaryExpense?'臨時支出':''].filter(Boolean).join(' / ');
    }
    sum.append(a,meta);d.append(sum);for(const spec of actions){const b=document.createElement('button');b.type='button';b.textContent=spec[2]+' ›';b.onclick=()=>void select({mode:'target',id:spec[0],tx:t.id},{resultAnchor:{tx:t.id,month:selectedMonth,y:sum.getBoundingClientRect().top}});d.append(b);} $('repairResults').append(d);
  }
  if(!rows.length)$('repairResults').textContent='該当する修正可能な取引がありません。検索条件を変えるか、従来の個別メニューを確認してください。';else if(rows.length>100){const p=document.createElement('p');p.className='muted';p.textContent='先頭100件を表示。検索で絞り込んでください。';$('repairResults').append(p);}
 }
 function reveal(el){
  if(currentScreen!=='correction'||!el.getClientRects().length)return;
  const top=document.querySelector('.app-header')?.getBoundingClientRect().bottom??0;
  const bottom=document.querySelector('.bottom-nav')?.getBoundingClientRect().top??innerHeight;
  const rect=el.getBoundingClientRect();
  const bottomOfHeading=rect.top+Math.min(rect.height,44);
  const delta=rect.top<top?rect.top-top-8:bottomOfHeading>bottom?bottomOfHeading-bottom+8:0;
  if(Math.abs(delta)>1)window.scrollTo({top:window.scrollY+delta,behavior:'instant'});
 }
 function restoreResult(anchor){
  if(anchor.month!==selectedMonth)return;
  const result=[...$('repairResults').children].find(el=>el.dataset.repairResult===anchor.tx);
  if(!result){reveal($('repairTitle'));return;}
  result.open=true;
  const summary=result.firstElementChild;
  window.scrollTo({top:window.scrollY+summary.getBoundingClientRect().top-anchor.y,behavior:'instant'});
  reveal(summary);
 }
 function apply({scroll=false,resultAnchor=null}={}){
  OtherExpenseBatch.focusTarget(state.mode==='target'&&state.id==='historyOtherExpenseWrap'?state.tx:null);
  clean();$('repairSearch').hidden=state.mode!=='search';$('repairBack').hidden=state.mode==='menu';$('repairMenu').hidden=state.mode!=='menu';$('repairTitle').textContent=({menu:'修正したい内容を選ぶ',search:'取引を探して修正',category:'カテゴリ・食事区分',advance:'立替・他人負担',manual:'金額・日付・支払方法',legacy:'従来の個別修正メニュー',target:'選んだ取引を修正'})[state.mode]||'取引修正';
  const visible=state.mode==='legacy'?specs.map(x=>x[0]):state.mode==='target'?[state.id]:groups[state.mode]||[];
  for(const [id] of specs)card(id).classList.toggle('repair-hide',!visible.includes(id));
  if(state.mode==='search'){
    renderList();
    // Wait for the default browser scroll restoration before bringing back the selected result.
    if(resultAnchor)requestAnimationFrame(()=>{
      const saved=history.state?.repairNav?.resultAnchor;
      if(currentScreen==='correction'&&state.mode==='search'&&saved?.tx===resultAnchor.tx){
        restoreResult(resultAnchor);
      }
    });
  }
  if(state.mode==='legacy'&&state.id){
    const details=$(state.id);
    details.open=true;
    if(scroll)reveal(details.querySelector('summary'));
    return;
  }
  if(state.mode==='target'){
    const spec=specs.find(s=>s[0]===state.id),el=spec&&target(spec[0],spec[1],state.tx);
    if(!el){state={mode:'search',queryKind:state.queryKind};apply();$('repairNotice').textContent='対象の修正項目がなくなりました。修正可能な取引を選び直してください。';return;}
    const row=rowNode(el);for(const other of $(spec[0]).querySelectorAll('['+spec[1]+']'))if(other!==el)rowNode(other).classList.add('repair-hide');
    for(let p=row;p&&p!==card(spec[0]);p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;
    row.classList.add('repair-hit');
    if(scroll)reveal(row.querySelector(':scope > summary')||row);
  }else if(scroll)reveal($('repairTitle'));
 }
 async function refresh(options){const token=++request,month=selectedMonth;const [rows,settings]=await Promise.all([DB.getAll('transactions'),DB.getAll('settings')]);if(token!==request||month!==selectedMonth)return;advanceHistoryValues=new Map(settings.filter(x=>typeof x.key==='string'&&x.key.startsWith(ADV_HISTORY_PREFIX)).map(x=>[x.key.slice(ADV_HISTORY_PREFIX.length),advanceHistoryValue(x)]));repaidByTx=new Map();for(const x of rows){if(x.kind==='advance_repayment'&&x.linkedTransactionId)repaidByTx.set(x.linkedTransactionId,(repaidByTx.get(x.linkedTransactionId)||0)+n(x.amount));}entries=rows.filter(t=>t.month===month).map(t=>({t,actions:specs.filter(s=>{const el=target(s[0],s[1],t.id);return el&&!el.disabled;})})).filter(e=>e.actions.length).sort((a,b)=>String(b.t.date).localeCompare(String(a.t.date))||String(a.t.id).localeCompare(String(b.t.id)));apply(options);}
 function snapshot(){return {...state,hasParent:parent,query:$('repairQuery').value,filter:$('repairFilter').value};}
 function remember(replace=false,keepParent=false){if(!keepParent)parent=!replace;if(historyReady)history[replace?'replaceState':'pushState']({...history.state,hamNav:'screen',screen:'correction',panel:null,repairNav:snapshot()},'',location.href);}
 async function select(next,{replace=false,restore=false,scroll=true,resultAnchor=null}={}){
  if(busy||(!restore&&!confirmDiscardCorrection()))return false;
  if(resultAnchor&&historyReady&&history.state?.screen==='correction'){
    history.replaceState({...history.state,repairNav:{...snapshot(),resultAnchor}},'',location.href);
  }
  busy=true;
  try{
    $('repairNotice').textContent='';
    if(correctionDirty())await renderCorrections();
    if(next.mode==='search'){
      if(next.query!==undefined)$('repairQuery').value=next.query;
      if(next.filter!==undefined)$('repairFilter').value=next.filter;
      if(!$('mealCorrectionAll').checked){
        $('mealCorrectionAll').checked=true;
        await renderMealCorrectionRows();
      }
      if($('historyMerchantFilter').value){
        $('historyMerchantFilter').value='';
        $('historyMerchantFilter').dataset.previousFilter='';
        await renderHistoryMerchantEdits();
        captureCorrectionBaseline($('historyMerchantEditList'));
      }
    }
    const preserveQuery=next.mode==='target'||(next.mode==='search'&&next.query===undefined);
    state={mode:next.mode,id:next.id,tx:next.tx,queryKind:next.queryKind??(preserveQuery?state.queryKind:undefined)};
    await refresh({scroll,resultAnchor:restore?next.resultAnchor:null});
    if(currentScreen!=='correction')return false;
    if(!restore)remember(replace);else parent=!!next.hasParent;
    return true;
  }finally{busy=false;}
 }
 function reset(){request++;parent=false;state={mode:'menu'};entries=[];$('repairQuery').value='';$('repairFilter').value='all';$('repairNotice').textContent='';apply();}
 function bind(){document.querySelectorAll('[data-repair-mode]').forEach(b=>b.onclick=()=>void select({mode:b.dataset.repairMode,query:'',filter:'all'}));$('repairBack').onclick=()=>{if(history.state?.repairNav?.hasParent){history.back();return;}void select({mode:state.mode==='target'?'search':'menu'},{replace:true});};$('repairQuery').oninput=()=>{state.queryKind=undefined;renderList();remember(true,true);};$('repairFilter').onchange=()=>{renderList();remember(true,true);};}
 async function analysisLink(query,filter='all',queryKind){if(currentScreen!=='history'||pendingAnalysisMonth||swipeBusy)return;if(await showScreen('correction'))await select({mode:'search',query,filter,queryKind},{replace:true});}
 function legacyOpen(id){state={mode:'legacy',id};apply({scroll:true});remember(true);}
 return {refresh,reset,bind,select,analysisLink,legacyOpen,snapshot};
})();

async function renderCorrections(){await renderClassificationEdits();await renderOrdinaryNonCashEdits();await renderManualCashDateEdits();await renderManualAdvancePaymentEdits();await renderAdvanceCardTransactions();await renderHistoryMerchantEdits();await OtherExpenseBatch.render();captureCorrectionBaseline();if(currentScreen==='correction')await RepairUI.refresh();}
async function renderAll(){await renderHome();await renderMonthEnd();await renderHistory();if(currentScreen==='correction')await renderCorrections();await renderData();}

let swipeTouchStart=null;
let swipeBusy=false;
let swipeMetricClickGuard=null;
function monthShift(month,direction){
  const [year,mon]=month.split('-').map(Number);
  const d=new Date(year,mon-1+direction,1);
  return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');
}
// Preserve a stable analysis block, not the absolute document scroll coordinate.
let analysisSwipeAnchor=null;
let homeSwipeAnchor=null;
const activeSwipeAnchor=()=>analysisSwipeAnchor||homeSwipeAnchor;
function cancelSwipeAnchor(){const a=activeSwipeAnchor();if(a)a.cancelled=true;}
let pendingAnalysisMonth=null;
function captureAnalysisSwipeAnchor(target,y){
  const screen=target?.closest('[data-screen="history"]');
  if(!screen||!screen.classList.contains('active'))return null;
  const card=target.closest('.card');
  // Direct children of each card survive renderHistory's innerHTML updates.
  // This also distinguishes income and expense tables in the annual card.
  let block=card||target.closest('.history-swipe-hint,.analysis-group-heading');
  if(card){let node=target;while(node&&node!==card&&node.parentElement!==card)node=node.parentElement;if(node&&node!==card)block=node;}
  if(!block)return null;
  const rect=block.getBoundingClientRect();
  const offset=Math.max(0,Math.min(rect.height,y-rect.top));
  return {block,card,offset,viewportY:rect.top+offset,cancelled:false};
}
function restoreAnalysisSwipeAnchor(anchor){
  if(!anchor||anchor.cancelled||currentScreen!=='history'||document.hidden||document.body.classList.contains('app-locked')||$('manageMenu')?.open)return;
  let block=anchor.block,rect=block.getBoundingClientRect(),offset=anchor.offset;
  if(!block.isConnected||rect.height<1){block=anchor.card?.querySelector('h2')||anchor.card;if(!block?.isConnected)return;rect=block.getBoundingClientRect();offset=0;}
  if(rect.height<1)return;
  // A shorter or empty section cannot preserve a point that no longer exists.
  // Keep the comparison within that section rather than jumping into the next one.
  offset=Math.min(offset,Math.max(0,rect.height-1));
  window.scrollTo({top:window.scrollY+rect.top+offset-anchor.viewportY,behavior:'instant'});
}
// Home cards can appear, disappear or change height while awaiting IndexedDB reads.
// Keep a stable block at the touched viewport position; if the block disappears,
// use the next visible home card. At the top, stay at the top.
function captureHomeSwipeAnchor(target,y){
  const screen=target?.closest('[data-screen="home"]');
  if(!screen||!screen.classList.contains('active'))return null;
  let card=target;while(card&&card.parentElement!==screen)card=card.parentElement;
  if(!card||card===screen)return null;
  let block=target;while(block!==card&&block.parentElement!==card)block=block.parentElement;
  const rect=block.getBoundingClientRect(),offset=Math.max(0,Math.min(rect.height,y-rect.top));
  return {screen,card,block,offset,viewportY:rect.top+offset,atTop:window.scrollY<=1&&['homeAlerts','yariCard'].includes(card.id),cancelled:false};
}
function restoreHomeSwipeAnchor(anchor){
  if(!anchor||anchor.cancelled||currentScreen!=='home'||document.hidden||document.body.classList.contains('app-locked')||$('manageMenu')?.open||$('assetBreakdownDialog')?.open)return;
  if(anchor.atTop){if(window.scrollY>1)window.scrollTo({top:0,behavior:'instant'});return;}
  let block=anchor.block,rect=block.getBoundingClientRect(),offset=anchor.offset;
  if(!block.isConnected||rect.height<1){
    block=anchor.card;offset=0;rect=block.getBoundingClientRect();
    if(!block.isConnected||rect.height<1){
      const siblings=[...anchor.screen.children],i=siblings.indexOf(anchor.card);
      block=[...siblings.slice(i+1),...siblings.slice(0,i).reverse()].find(x=>x.getBoundingClientRect().height>0);
      if(!block)return;rect=block.getBoundingClientRect();
    }
  }
  offset=Math.min(offset,Math.max(0,rect.height-1));
  const top=window.scrollY+rect.top+offset-anchor.viewportY;
  if(Math.abs(top-window.scrollY)>1)window.scrollTo({top,behavior:'instant'});
}
async function changeSelectedMonth(target,anchor=null){
  if(swipeBusy||target===selectedMonth||target>DB.currentMonth()||target<'2000-01')return false;
  swipeBusy=true;
  const previousMonth=selectedMonth, fromAnalysis=currentScreen==='history';
  if(fromAnalysis)pendingAnalysisMonth={target,committed:false};
  if(fromAnalysis&&anchor){analysisSwipeAnchor=anchor;document.documentElement.classList.add('analysis-swipe-restoring');}
  let homeObserver=null;
  if(currentScreen==='home'&&anchor){
    homeSwipeAnchor=anchor;document.documentElement.classList.add('analysis-swipe-restoring');
    homeObserver=new MutationObserver(()=>restoreHomeSwipeAnchor(homeSwipeAnchor));
    homeObserver.observe(anchor.screen,{subtree:true,childList:true,attributes:true,characterData:true});
  }
  try{
    selectedMonth=target;
    if(!fromAnalysis)$('globalMonth').value=target;
    for(const id of ['cashDate','incomeDate','rentDate','advanceDate'])$(id).value=dateForSelected();
    if(currentScreen==='home'){await renderHome();await refreshVisibleBreakdown();restoreHomeSwipeAnchor(homeSwipeAnchor);}
    if(fromAnalysis)await renderHistory();
    return true;
  }catch(err){
    if(!fromAnalysis)throw err;
    console.warn('Analysis month preparation failed',err);
    if(pendingAnalysisMonth&&!pendingAnalysisMonth.committed&&selectedMonth===target&&currentScreen==='history'){
      selectedMonth=previousMonth;$('globalMonth').value=previousMonth;analysisRenderRequest++;
      for(const id of ['cashDate','incomeDate','rentDate','advanceDate'])$(id).value=dateForSelected();
    }
    toast('分析を更新できませんでした。再度お試しください。');return false;
  }finally{if(pendingAnalysisMonth&&!pendingAnalysisMonth.committed&&selectedMonth===target)$('globalMonth').value=target;pendingAnalysisMonth=null;analysisSwipeAnchor=null;homeObserver?.disconnect();homeSwipeAnchor=null;document.documentElement.classList.remove('analysis-swipe-restoring');swipeBusy=false;}
}

function bindBreakdownSwipe(){
  // In both layouts the breakdown is its own gesture surface. Prevent the
  // Home swipe handler from handling the same touch twice.
  for(const id of ['assetBreakdownInline','assetBreakdownDialog']){
    const surface=$(id);
    let start=null;
    surface.addEventListener('touchstart',e=>{
      start=null;
      e.stopPropagation();
      if(currentScreen!=='home'||!activeAssetBreakdownKind||e.touches.length!==1)return;
      if(id==='assetBreakdownInline'&&surface.classList.contains('hidden'))return;
      if(id==='assetBreakdownDialog'&&!surface.open)return;
      if(e.target.closest('button,input,select,textarea,a,summary,[role="button"]'))return;
      const t=e.touches[0];
      start={x:t.clientX,y:t.clientY,time:Date.now()};
    },{passive:true});
    surface.addEventListener('touchend',e=>{
      e.stopPropagation();
      const origin=start;start=null;
      if(!origin||currentScreen!=='home'||!activeAssetBreakdownKind||e.changedTouches.length!==1)return;
      const touch=e.changedTouches[0],dx=touch.clientX-origin.x,dy=touch.clientY-origin.y;
      if(Math.abs(dx)<90||Math.abs(dx)<Math.abs(dy)*1.6||Date.now()-origin.time>1300)return;
      void changeSelectedMonth(monthShift(selectedMonth,dx<0?1:-1));
    },{passive:true});
    surface.addEventListener('touchcancel',e=>{start=null;e.stopPropagation();},{passive:true});
  }
}
function bindMonthSwipe(){
  const main=$('appMain');
  if(!main)return;
  let pendingAnchorTouch=null;
  main.addEventListener('touchmove',e=>{
    if(!activeSwipeAnchor()||!pendingAnchorTouch)return;
    const t=e.touches[0];if(e.touches.length!==1||!t||Math.abs(t.clientY-pendingAnchorTouch.y)>16&&Math.abs(t.clientY-pendingAnchorTouch.y)>Math.abs(t.clientX-pendingAnchorTouch.x))cancelSwipeAnchor();
  },{passive:true});
  main.addEventListener('wheel',e=>{if(e.deltaY)cancelSwipeAnchor();},{passive:true});
  main.addEventListener('touchstart',e=>{
    pendingAnchorTouch=activeSwipeAnchor()&&e.touches.length===1?{x:e.touches[0].clientX,y:e.touches[0].clientY}:null;
    if(e.touches.length>1)cancelSwipeAnchor();
    swipeTouchStart=null;
    if(currentScreen!=='home'&&currentScreen!=='history')return;
    if(document.body.classList.contains('app-locked')||e.touches.length!==1)return;
    const target=e.target;
    // All analysis surfaces share month navigation except interactive controls
    // and tables that actually require native horizontal scrolling.
    const inAnalysis=currentScreen==='history';
    if(inAnalysis&&!target.closest('[data-screen="history"]'))return;
    if(inAnalysis&&document.activeElement?.closest('[data-screen="history"]')&&document.activeElement.matches('input,select,textarea,[contenteditable]'))return;
    // Asset cards are buttons, but a horizontal gesture on them must still
    // navigate months. Other controls remain excluded as before.
    const metric=target.closest('#homeAssetSummary button[data-asset-breakdown]');
    if(target.closest('button,input,select,textarea,a,summary,dialog,[role="button"],[contenteditable],.month-picker')&&!metric)return;
    const table=target.closest('.table-wrap');
    if(table&&!metric&&(!inAnalysis||table.scrollWidth>table.clientWidth+1))return;
    if(!inAnalysis&&target.closest('.bar-list')&&!metric)return;
    const touch=e.touches[0];
    if(touch.clientX<26||touch.clientX>window.innerWidth-26)return;
    swipeTouchStart={x:touch.clientX,y:touch.clientY,time:Date.now(),metric,screen:currentScreen,id:touch.identifier,target};
  },{passive:true});
  main.addEventListener('touchend',e=>{
    pendingAnchorTouch=null;
    const start=swipeTouchStart;swipeTouchStart=null;
    if(!start||e.changedTouches.length!==1||e.touches.length!==0)return;
    if(currentScreen!==start.screen||document.body.classList.contains('app-locked'))return;
    const touch=e.changedTouches[0];
    if(touch.identifier!==start.id)return;
    if(start.screen==='history'&&window.getSelection()?.toString())return;
    const dx=touch.clientX-start.x,dy=touch.clientY-start.y;
    if(Math.abs(dx)<90||Math.abs(dx)<Math.abs(dy)*1.6||Date.now()-start.time>1300)return;
    if(start.metric)swipeMetricClickGuard={metric:start.metric,time:Date.now()};
    const anchor=start.screen==='history'?captureAnalysisSwipeAnchor(start.target,start.y):captureHomeSwipeAnchor(start.target,start.y);
    void changeSelectedMonth(monthShift(selectedMonth,dx<0?1:-1),anchor);
  },{passive:true});
  // An asset card's synthetic click after a swipe must not open its details.
  main.addEventListener('click',e=>{
    const guard=swipeMetricClickGuard;
    if(!guard)return;
    swipeMetricClickGuard=null;
    if(Date.now()-guard.time<700&&guard.metric.contains(e.target)){
      e.preventDefault();
      e.stopImmediatePropagation();
    }
  },true);
  main.addEventListener('touchcancel',()=>{if(pendingAnchorTouch)cancelSwipeAnchor();pendingAnchorTouch=null;swipeTouchStart=null;},{passive:true});
}
// Household profile: settings, input, analysis and month-end integration.
const PROFILE_KEY='householdProfileV1';
// Keep new card preference separate: v0.2.69 rejects unfamiliar hiddenCards IDs.
const ASSET_TREND_DISPLAY_KEY='analysisAssetTrendHiddenV1';
const assetTrendHidden=row=>row?.value===true;
let profileAssetTrendBase=false;
function profileAnalysisCount(){return PROFILE_ANALYSIS.length+1-(profileDraft.display.hiddenCards||[]).length-(profileDraft.assetTrendHidden?1:0);}
// New-user defaults and ordinary manual expenses. No automatic CSV matching.
const NEW_START_KEY='householdStartV1';
const MANUAL_PAYMENT=[['cash','現金'],['credit_card','クレジットカード'],['electronic_money','電子マネー（iD等）'],['qr','QRコード決済（d払い等）'],['bank_transfer','銀行振込・引落し'],['other','その他']];
const MANUAL_FUND=[['','選択してください'],['dcard','dカード'],['other_card','dカード以外のクレジットカード'],['bank','銀行口座'],['stored_balance','チャージ残高'],['other','その他（dカード以外）'],['unknown','不明・確認待ち']];
const NEW_PRESETS=[{label:'食費',category:'食費'},{label:'日用品',category:'日用品'},{label:'交通費',category:'交通費'},{label:'その他',category:'未分類'}];
let manualExpenseBusy=false, receiptOCRDraft=false, profileInitialEdit=false, newStartMonth=null;
async function noHouseholdRecords(){
  const data=await Promise.all(['transactions','cardImports','assetSnapshots','pointSnapshots','paymentPlans'].map(k=>DB.getAll(k)));
  return data.every(rows=>!rows.length)&&!(await DB.getAll('monthStatus')).some(r=>r.completedAt);
}
async function canEditInitialProfile(){const x=(await DB.get('settings',NEW_START_KEY))?.value;return !!x&&!x.locked&&x.month===DB.currentMonth()&&await noHouseholdRecords();}
async function persistManualOrdinary(row,guard){const st=guard.settings.find(x=>x.key===NEW_START_KEY);const puts={transactions:[row]};if(st?.value&&!st.value.locked)puts.settings=[{...st,value:{...st.value,locked:true}}];await DB.atomicChanges(puts,{},null,guard);}
function buildInitialProfileSave(base,draft,today){const b=profileNormalize(base);return profileNormalize({version:1,policies:[...b.policies.filter(p=>p.from!==today&&p.from!==profileNextMonth(today)),{from:today,...profileCleanPolicy(draft.policy)}],display:draft.display});}
function ordinaryEditable(t,all){return !!t&&t.kind==='expense'&&t.sourceType==='manual'&&!t.isOtherPersonExpense&&!t.ownShare&&!n(t.advanceShare)&&t.ownShare==null&&!t.advanceRecordId&&!t.linkedCsvTransactionId&&!revisionLocked(t,all)&&(t.paymentMethod==='cash'||t.manualExpenseV1===true);}
function cleanPaymentDefault(p){if(!p||!MANUAL_PAYMENT.some(([k])=>k===p.method))throw Error('普段使う支払方法が不正です。');const source=manualFunding(p.method,p.funding);if(source==='unknown')throw Error('支払元が不明な決済は初期値にできません。');return {method:p.method,funding:source};}
function updatePaymentDefaultFields(){const m=$('profilePaymentMethod'),f=$('profilePaymentFunding');renderManualFunding(m,f,$('profilePaymentFundingWrap'),$('profilePaymentNote'));$('profilePaymentSummary').textContent=MANUAL_PAYMENT.find(x=>x[0]===m.value)?.[1]||'現金';}
function renderPaymentDefault(){const p=profileDraft.display.paymentDefault||{method:'cash',funding:'wallet_cash'};$('profilePaymentMethod').innerHTML=selectOptions(MANUAL_PAYMENT,p.method);$('profilePaymentFunding').innerHTML=selectOptions(manualFundingOptions(p.method),p.funding);updatePaymentDefaultFields();}
function collectPaymentDefault(){const p=cleanPaymentDefault({method:$('profilePaymentMethod').value,funding:$('profilePaymentFunding').value});if(profileDraft.policy.mode==='dcard'&&p.funding==='dcard')throw Error('dカードCSV併用の設定では、dカード請求分を手入力の初期値にできません。');if(p.method==='cash')delete profileDraft.display.paymentDefault;else profileDraft.display.paymentDefault=p;}

function manualFundingOptions(method){return method==='credit_card'?MANUAL_FUND.filter(([k])=>['','dcard','other_card','unknown'].includes(k)):MANUAL_FUND;}
function manualFunding(method,funding){
  if(!MANUAL_PAYMENT.some(([k])=>k===method))throw Error('支払方法を確認してください。');
  if(method==='cash')return 'wallet_cash';if(method==='bank_transfer')return 'bank';
  if(!funding||!manualFundingOptions(method).some(([k])=>k===funding))throw Error('支払元を選択してください。不明の場合は「不明・確認待ち」を選べます。');
  return funding;
}
function possibleDcard(r){return r.manualExpenseV1===true&&r.kind==='expense'&&['dcard','unknown'].includes(r.fundingSource);}
// r10: keep CSV as the single accounting record; retain the original manual evidence.
function r10CsvEligible(t,all){return t&&t.kind==='expense'&&!t.isOtherPersonExpense&&t.ownShare==null&&!n(t.advanceShare)&&!t.advanceRecordId&&!t.linkedCsvTransactionId&&!t.ordinaryManualMatchV1&&!revisionLocked(t,all);}
function r10MatchCandidates(row,all){return all.filter(t=>t.sourceType==='dcard_csv'&&r10CsvEligible(t,all)&&t.date===row.date&&t.amount===row.amount);}
function r10IncomingChoices(t,p,all){return p.newRows.filter(r=>r.kind==='expense'&&!r.isOtherPersonExpense&&!p.matchIds?.[r.sourceRowKey]&&r.date===t.date&&r.amount===t.amount&&!all.some(x=>x.sourceRowKey===r.sourceRowKey));}
function r10Risks(p,all){const months=new Set(p.newRows.map(r=>DB.monthOfDate(r.date)));return all.filter(t=>possibleDcard(t)&&months.has(t.month));}
function r10ValidateIncoming(p,all){const out=new Map();for(const t of r10Risks(p,all)){const k=p.ordinaryMatchIds?.[t.id];if(!ordinaryEditable(t,all)||!k||out.has(k)||!r10IncomingChoices(t,p,all).some(r=>r.sourceRowKey===k))throw Error('手入力明細とCSVの照合が未確定です。候補を明示選択するか、修正画面で支払元を確認してください。');out.set(k,t);}return out;}
function r10Evidence(csv,manual,at,declared=null){return {...csv,ordinaryManualMatchV1:{version:1,manual:{...manual},declared:declared?{paymentMethod:declared.paymentMethod,fundingSource:declared.fundingSource,date:declared.date,amount:declared.amount}:null,confirmedAt:at},updatedAt:at};}
async function r10StatusChanges(months,at){const out=[];for(const month of new Set(months)){const st=await DB.get('monthStatus',month);if(st?.completedAt)out.push({...st,postCompletionUpdatedAt:at,postCompletionChangeCount:n(st.postCompletionChangeCount)+1,updatedAt:at});}return out;}
async function r10Commit(puts,deletes,expected){await DB.atomicChanges(puts,deletes,null,expected);}
async function r10RenderIncoming(){const p=preparedCsv,el=$('csvOrdinaryMatches');if(!p)return;const all=await DB.getAll('transactions');if(preparedCsv!==p)return;const risks=r10Risks(p,all);p.ordinaryMatchIds=p.ordinaryMatchIds||{};el.classList.toggle('hidden',!risks.length);el.innerHTML=risks.length?'<h3>手入力支出との照合</h3><p class="muted">同じ日・同じ金額の候補です。同一取引と確認したものだけ選択してください。CSV明細を残し、元の手入力は照合記録に保存します。別取引や候補なしの場合は支払元・明細を修正してください。</p>'+risks.map(t=>`<label>${esc(t.date)} / ${esc(t.merchantNormalized||t.category)} / ${formatYen(t.amount)}<select data-ordinary-import="${esc(t.id)}"><option value="">未確認</option>${r10IncomingChoices(t,p,all).map(r=>`<option value="${esc(r.sourceRowKey)}" ${p.ordinaryMatchIds[t.id]===r.sourceRowKey?'selected':''}>${esc(r.merchantNormalized||r.merchantRaw)} / ${esc(r.date)} / ${formatYen(r.amount)}</option>`).join('')}</select></label>`).join(''):'';el.querySelectorAll('[data-ordinary-import]').forEach(x=>x.onchange=()=>{p.ordinaryMatchIds[x.dataset.ordinaryImport]=x.value;scheduleCsvDraftSave();});}
function csvRiskMonths(rows,manuals){const months=new Set(rows.map(r=>r.month||DB.monthOfDate(r.date)));return [...new Set(manuals.filter(r=>possibleDcard(r)&&months.has(r.month)).map(r=>r.month))].sort();}
async function validateManualOrdinary(row,old=null){
  if(!Number.isSafeInteger(row.amount)||row.amount<=0||!isValidCashEditDate(row.date)||!categories.includes(row.category))throw Error('金額・日付・費目を確認してください。');
  const method=row.paymentMethod,source=manualFunding(method,row.fundingSource),month=DB.monthOfDate(row.date);
  if(!old&&(method!=='cash')&&(await DB.getMonthStatus(month)).completedAt)throw Error('月末更新済みの月への新規非現金支出の追加は対象外です。修正画面から既存明細を修正してください。');if(old&&old.month!==month&&(await DB.getMonthStatus(month)).completedAt)throw Error('更新済みの月へ明細を移動できません。');
  if(old&&old.month!==month&&(await DB.getMonthStatus(old.month)).completedAt)throw Error('元の月は更新済みです。');
  if(['dcard','unknown'].includes(source)){
    const profile=profileNormalize((await DB.get('settings',PROFILE_KEY))?.value);
    if(profilePolicyAt(profile,month).mode==='dcard')throw Error('この月はdカードCSV併用です。dカード支払分はCSVで登録します。重複防止のため今回の変更は保存していません。CSVとの照合機能を整備するまで、不明な支払元は確認してください。');
    const imports=await DB.getAll('cardImports'),all=await DB.getAll('transactions');
    if(A.cardCoverage(month,imports).checks.some(x=>x.imported)||all.some(t=>t.month===month&&t.sourceType==='dcard_csv'))throw Error('この月にはdカードCSVの取込記録があります。重複を防ぐため支払元の確認・照合が必要です。');
  }
  return source;
}
function renderManualFunding(methodEl,fundEl,wrap,note){const method=methodEl.value;const selected=fundEl.value;fundEl.innerHTML=selectOptions(manualFundingOptions(method),selected);wrap.classList.toggle('hidden',['cash','bank_transfer'].includes(method));note.textContent=method==='cash'?'財布の現金残高を管理している場合は、現金の増減にも反映します。':method==='bank_transfer'?'銀行口座からの支出として登録します。確認済み残高は変更しません。':'決済方法と支払元は別です。例：d払いでdカードを使った場合は、支払元にdカードを選択します。dカードCSVを使う月は同じ支払を手入力しないでください。';}
function updateManualPaymentFields(){const m=$('manualPaymentMethod'),f=$('manualFundingSource');renderManualFunding(m,f,$('manualFundingWrap'),$('manualPaymentNote'));const method=MANUAL_PAYMENT.find(x=>x[0]===m.value)?.[1]||'選択してください';const fund=MANUAL_FUND.find(x=>x[0]===f.value)?.[1];$('manualPaySummary').textContent=method+(!['cash','bank_transfer'].includes(m.value)&&fund&&f.value?' ／ '+fund:'');}
function bindManualOrdinary(){const m=$('manualPaymentMethod'),f=$('manualFundingSource');m.innerHTML=selectOptions(MANUAL_PAYMENT,'cash');f.innerHTML=selectOptions(MANUAL_FUND,'');m.onchange=()=>{f.value='';updateManualPaymentFields();};f.onchange=updateManualPaymentFields;updateManualPaymentFields();}
async function applyManualPaymentDefault(){const p=profileNormalize((await DB.get('settings',PROFILE_KEY))?.value);const date=$('cashDate').value||dateForSelected();const policy=profilePolicyAt(p,DB.monthOfDate(date));let d=p.display.paymentDefault||{method:'cash',funding:'wallet_cash'};if(policy.mode==='dcard'&&d.funding==='dcard')d={method:'cash',funding:'wallet_cash'};if(receiptOCRDraft){requireReceiptPayment();return;}$('manualPaymentMethod').querySelector('option[value=""]')?.remove();$('manualPaymentMethod').value=d.method;$('manualFundingSource').innerHTML=selectOptions(manualFundingOptions(d.method),d.funding);updateManualPaymentFields();$('manualPaymentDetails').open=false;$('manualCsvHint').classList.toggle('hidden',policy.mode!=='dcard');}

function requireReceiptPayment(){
  const method=$('manualPaymentMethod');
  if(!method.querySelector('option[value=""]'))method.prepend(new Option('選択してください',''));
  method.value='';
  $('manualFundingSource').value='';
  updateManualPaymentFields();
  $('manualPaymentDetails').open=true;
  $('manualCsvHint').classList.remove('hidden');
}

let receiptOCRLoadTimer=0, receiptOCRCloseTimer=0, receiptOCRSession=0;

function resetReceiptOCRClose(){
  clearTimeout(receiptOCRCloseTimer);
  receiptOCRCloseTimer=0;
}

function resetReceiptOCRPicker(){
  const picker=$('receiptOCRParentPicker');
  picker.classList.add('hidden');
  picker.replaceChildren();
}

function readyReceiptOCRDocument(frame){
  const doc=frame?.contentDocument;
  return doc?.documentElement?.dataset.receiptOcrReady==='0284' ? doc : null;
}

function releaseReceiptOCRFrame(frame){
  frame.hidden=true;
  const doc=readyReceiptOCRDocument(frame);
  if(!doc?.documentElement.dataset.receiptOcrSession)return;
  delete doc.documentElement.dataset.receiptOcrSession;
  // Release the image, OCR job and results while preserving the loaded document.
  doc.dispatchEvent(new Event('household-receipt-ocr:dispose'));
}

function destroyReceiptOCRFrame(){
  resetReceiptOCRPicker();
  clearTimeout(receiptOCRLoadTimer);
  receiptOCRLoadTimer=0;
  const frame=$('receiptOCRView').firstElementChild;
  if(!frame)return;
  frame.onload=null;
  releaseReceiptOCRFrame(frame);
  frame.remove();
}

function revealReceiptOCR(frame){
  if(!$('receiptOCRDialog').open||$('receiptOCRView').firstElementChild!==frame)return;
  const doc=readyReceiptOCRDocument(frame);
  if(!doc)return;
  clearTimeout(receiptOCRLoadTimer);
  receiptOCRLoadTimer=0;
  doc.documentElement.dataset.receiptOcrSession=String(receiptOCRSession);
  $('receiptOCRLoading').classList.add('hidden');
  frame.hidden=false;
  $('receiptOCRParentPicker').classList.remove('hidden');
}

function showReceiptOCRLoadError(){
  destroyReceiptOCRFrame();
  $('receiptOCRLoading').classList.add('hidden');
  $('receiptOCRLoadError').classList.remove('hidden');
}

function loadReceiptOCR(){
  const view=$('receiptOCRView');
  let frame=view.firstElementChild;
  const reuse=Boolean(readyReceiptOCRDocument(frame));
  if(!reuse){
    destroyReceiptOCRFrame();
    let readerHTML;
    try{
      readerHTML=JSON.parse($('receiptOCRDocument').textContent);
    }catch(_){
      showReceiptOCRLoadError();
      return;
    }
    frame=document.createElement('iframe');
    frame.title='レシートの画像と読み取り結果';
    frame.srcdoc=readerHTML;
    frame.hidden=true;
    frame.onload=()=>revealReceiptOCR(frame);
  }
  const session=String(++receiptOCRSession);
  const picker=$('receiptOCRParentPickerTemplate').content.cloneNode(true);
  for(const input of picker.querySelectorAll('input[type="file"]')){
    input.addEventListener('change',()=>{
      const file=input.files[0];
      input.value='';
      if(!file||view.firstElementChild!==frame||frame.hidden||!$('receiptOCRDialog').open||
         session!==String(receiptOCRSession))return;
      frame.contentWindow?.postMessage({type:'household-receipt-ocr:select-file',file,session},location.origin);
    });
  }
  $('receiptOCRParentPicker').replaceChildren(picker);
  $('receiptOCRLoadError').classList.add('hidden');
  if(reuse){
    revealReceiptOCR(frame);
    return;
  }
  $('receiptOCRLoading').classList.remove('hidden');
  view.append(frame);
  receiptOCRLoadTimer=setTimeout(()=>{
    if(view.firstElementChild!==frame||!frame.hidden)return;
    showReceiptOCRLoadError();
  },8000);
}

function openReceiptOCR(push=true){
  const dialog=$('receiptOCRDialog');
  if(dialog.open||receiptOCRCloseTimer||document.body.classList.contains('app-locked')||currentScreen!=='input'||currentPanel!=='cash')return;
  dialog.showModal();
  if(push&&historyReady&&!history.state?.receiptOCR)history.pushState({...history.state,receiptOCR:true},'',location.href);
  loadReceiptOCR();
}

function dismissReceiptOCR(){
  const frame=$('receiptOCRView').firstElementChild;
  if(readyReceiptOCRDocument(frame)){
    resetReceiptOCRPicker();
    releaseReceiptOCRFrame(frame);
  }else{
    destroyReceiptOCRFrame();
  }
  if($('receiptOCRDialog').open)$('receiptOCRDialog').close();
}

function closeReceiptOCR(){
  if(receiptOCRCloseTimer)return;
  dismissReceiptOCR();
  if(historyReady&&history.state?.receiptOCR){
    // Reuse the current overlay entry on reopen if Back produces no popstate.
    receiptOCRCloseTimer=setTimeout(resetReceiptOCRClose,1000);
    history.back();
  }
}

function bindReceiptOCR(){
  $('openReceiptOCR').onclick=()=>openReceiptOCR();
  $('retryReceiptOCR').onclick=()=>{if($('receiptOCRDialog').open&&!receiptOCRCloseTimer)loadReceiptOCR();};
  $('closeReceiptOCR').onclick=closeReceiptOCR;
  $('receiptOCRDialog').addEventListener('cancel',e=>{
    if(e.target!==e.currentTarget)return; // A native file-picker cancellation bubbles to the dialog.
    e.preventDefault();
    closeReceiptOCR();
  });
  window.addEventListener('pagehide',()=>{
    resetReceiptOCRClose();
    dismissReceiptOCR();
    destroyReceiptOCRFrame();
  });
  window.addEventListener('message',e=>{
    const frame=$('receiptOCRView').firstElementChild;
    if(!$('receiptOCRDialog').open||!frame||e.source!==frame.contentWindow||e.origin!==location.origin||!e.data)return;
    if(e.data.type==='household-receipt-ocr:ready'){
      revealReceiptOCR(frame);
      return;
    }
    const {type,amount,date,merchant,session}=e.data;
    if(type!=='household-receipt-ocr:transfer'||session!==String(receiptOCRSession)||frame.hidden||receiptOCRCloseTimer||manualExpenseBusy||csvImportInProgress||document.body.classList.contains('app-locked')||
      !Number.isSafeInteger(amount)||amount<=0||typeof date!=='string'||!isValidCashEditDate(date)||typeof merchant!=='string'||merchant.length>120)return;
    const amountField=$('cashAmount'),dateField=$('cashDate'),merchantField=$('cashMerchant');
    const changesAmount=amountField.value&&parseAmount(amountField.value)!==amount;
    const changesDate=dateField.value&&dateField.value!==date;
    const changesStore=merchant&&merchantField.value&&merchantField.value!==merchant;
    if((changesAmount||changesDate||changesStore)&&!confirm('入力済みの項目を読み取り結果で上書きしますか？'))return;
    amountField.value=String(amount);
    formatAmountInput(amountField);
    dateField.value=date;
    if(merchant)merchantField.value=merchant;
    dateField.closest('details').open=true;
    receiptOCRDraft=true;
    requireReceiptPayment();
    $('manualExpenseError').textContent='';
    closeReceiptOCR();
    toast('支出フォームに転記しました。支払方法を選んでください。');
  });
}

async function saveManualOrdinary(){
  if(manualExpenseBusy||csvImportInProgress)return toast('保存・CSV取込処理中です。');
  const amount=parseAmount($('cashAmount').value),category=$('cashCategory').value||'未分類',date=$('cashDate').value||dateForSelected(),method=$('manualPaymentMethod').value;
  if(!Number.isSafeInteger(amount)||amount<=0)return toast('金額を入力してください。');
  if(receiptOCRDraft&&(!$('cashDate').value||!method))return toast('日付と支払方法を確認してください。');
  if(!confirmNonCurrentEntry(date))return;
  manualExpenseBusy=true;$('cashSave').disabled=true;$('manualExpenseError').textContent='';let saved=false;
  try{
    const at=DB.now(),row={id:DB.uid('tx'),date,month:DB.monthOfDate(date),kind:'expense',amount,paymentMethod:method,merchantRaw:$('cashMerchant').value.trim(),merchantNormalized:$('cashMerchant').value.trim(),category,mealType:category==='食費'?($('cashMealType').value||null):null,isTemporaryExpense:$('cashTemporary').checked,sourceType:'manual',createdAt:at,updatedAt:at,fundingSource:$('manualFundingSource').value};
    const guard=await DB.householdEvidence(),source=await validateManualOrdinary(row);
    if(method==='cash')delete row.fundingSource;else Object.assign(row,{fundingSource:source,manualExpenseV1:true});
    await persistManualOrdinary(row,guard);saved=true;receiptOCRDraft=false;
    $('cashAmount').value='';$('cashMerchant').value='';$('cashTemporary').checked=false;$$('[data-preset]').forEach(x=>x.classList.remove('active'));await applyManualPaymentDefault();
    toast(method==='cash'?'現金支出を保存しました。':'支出を保存しました。');await renderHome();
  }catch(e){$('manualExpenseError').textContent=(saved?'支出は保存済みです。画面の更新に失敗しました：':'保存できません：')+e.message;toast(saved?'保存済みです。画面を開き直してください。':e.message);}finally{manualExpenseBusy=false;$('cashSave').disabled=false;}
}
async function renderOrdinaryNonCashEdits(){
  const holder=$('manualOrdinaryRows');const all=await DB.getAll('transactions');const closedStatus=await DB.getMonthStatus(selectedMonth),completed=!!closedStatus.completedAt;const rows=all.filter(t=>t.month===selectedMonth&&ordinaryEditable(t,all)&&(!completed||t.manualExpenseV1||!!closedStatus.profileCloseV1)).sort((a,b)=>(b.date||'').localeCompare(a.date||''));
  holder.innerHTML=rows.length?rows.map(t=>`<details class="cash-revision" data-manual-ordinary-id="${esc(t.id)}" ${t.paymentMethod==='cash'&&!t.manualExpenseV1?`data-cash-edit-row="${esc(t.id)}"`: ''}><summary>${esc(t.date)} ${esc(t.merchantNormalized||t.category)} ${formatYen(t.amount)}（${esc(MANUAL_PAYMENT.find(x=>x[0]===t.paymentMethod)?.[1]||t.paymentMethod)}）</summary><fieldset><label>金額<input type="text" inputmode="numeric" data-ordinary-edit="amount" value="${esc(t.amount)}"></label><label>日付<input type="date" data-ordinary-edit="date" value="${esc(t.date)}"></label><label>店舗・メモ<input type="text" data-ordinary-edit="merchant" value="${esc(t.merchantNormalized||'')}"></label><label>費目<select data-ordinary-edit="category">${selectOptions(categories,t.category)}</select></label><label>食事区分<select data-ordinary-edit="meal">${selectOptions(mealOptions,t.mealType||'')}</select></label><label>支払方法<select data-ordinary-edit="method">${selectOptions(MANUAL_PAYMENT,t.paymentMethod)}</select></label><label data-ordinary-fund>支払元<select data-ordinary-edit="fund">${selectOptions(MANUAL_FUND,t.fundingSource||'')}</select></label><p class="muted" data-ordinary-note></p><div data-r10-match class="hidden"><label>同じCSV明細を選択<select data-r10-choice></select></label><p class="muted">同じ取引と確認した場合だけ、CSV明細に統合します。CSVの分類は保持します。</p></div><label class="checkbox-row"><input type="checkbox" data-ordinary-edit="temporary" ${t.isTemporaryExpense?'checked':''}> 臨時支出として扱う</label><div class="button-grid two"><button type="button" data-ordinary-save>修正を保存</button><button type="button" class="danger" data-ordinary-delete>削除</button></div></fieldset>${completed?'<p class="muted">月末更新済み。修正後は必要に応じて月末を再確認してください。確認済み残高・付与済み報酬は自動変更しません。</p>':''}<p class="warn" data-ordinary-error role="status"></p>${t.paymentMethod==='cash'&&!t.manualExpenseV1?revisionEditor(t,false,true).replace('立替・分類・支払方法を修正','立替に変更（自分負担額を変更）'):''}</details>`).join(''):'<p class="muted">この月に修正できる手入力の通常支出はありません。</p>';
  for(const el of holder.querySelectorAll('[data-manual-ordinary-id]')){
    const old=rows.find(t=>t.id===el.dataset.manualOrdinaryId),get=k=>el.querySelector(`[data-ordinary-edit="${k}"]`),err=el.querySelector('[data-ordinary-error]');
    const update=()=>renderManualFunding(get('method'),get('fund'),el.querySelector('[data-ordinary-fund]'),el.querySelector('[data-ordinary-note]'));const matchBox=el.querySelector('[data-r10-match]'),choice=el.querySelector('[data-r10-choice]');
    const refreshMatch=()=>{const wants=get('fund').value==='dcard'&&!['cash','bank_transfer'].includes(get('method').value),prior=choice.value;matchBox.classList.toggle('hidden',!wants);const candidates=wants?r10MatchCandidates({date:get('date').value,amount:parseAmount(get('amount').value)},all):[];choice.innerHTML='<option value="">'+(candidates.length?'選択してください':'同じ日・金額のCSV候補なし')+'</option>'+candidates.map(t=>`<option value="${esc(t.id)}">${esc(t.date)} / ${esc(t.merchantNormalized||t.merchantRaw)} / ${formatYen(t.amount)}</option>`).join('');if(candidates.some(t=>t.id===prior))choice.value=prior;};
    get('method').onchange=()=>{get('fund').value='';update();refreshMatch();};get('fund').onchange=refreshMatch;get('date').oninput=refreshMatch;get('amount').oninput=refreshMatch;update();refreshMatch();
    const change=async remove=>{if(manualExpenseBusy||csvImportInProgress||!confirmDiscardCorrection(el))return;manualExpenseBusy=true;err.textContent='';let saved=false;try{
      const guard=await DB.householdEvidence(),current=guard.transactions,latest=current.find(t=>t.id===old.id);if(DB.stableStringify(latest)!==DB.stableStringify(old)||!ordinaryEditable(latest,current))throw Error('明細が変更されています。開き直してください。');
      const st=await DB.getMonthStatus(old.month),at=DB.now();
      const notice=st.completedAt?'\n月末確認が必要になる場合があります。付与済み報酬は自動変更しません。':'';
      if(remove){if(!confirm('この支出を削除しますか？確認済み資産残高は変更しません。'+notice))return;await r10Commit({monthStatus:await r10StatusChanges([old.month],at)},{transactions:[old.id]},guard);}
      else {const date=get('date').value,method=get('method').value,category=get('category').value,merchant=get('merchant').value.trim();const row={...old,amount:parseAmount(get('amount').value),date,month:DB.monthOfDate(date),category,merchantRaw:merchant,merchantNormalized:merchant,mealType:category==='食費'?get('meal').value||null:null,paymentMethod:method,fundingSource:get('fund').value,isTemporaryExpense:get('temporary').checked,updatedAt:at};
        if(st.completedAt&&row.month!==old.month)throw Error('更新済みの月から別の月への移動はできません。');
        if(choice.value){if(row.fundingSource!=='dcard'||['cash','bank_transfer'].includes(method)||row.month!==old.month)throw Error('照合条件を確認してください。');const csv=r10MatchCandidates(row,current).find(t=>t.id===choice.value);if(!csv)throw Error('照合候補が変更されています。開き直してください。');if(!confirm('同じ取引としてCSV明細「'+(csv.merchantNormalized||csv.merchantRaw)+'」 '+formatYen(csv.amount)+' に統合しますか？手入力分の二重計上を解消します。CSVの分類・金額を保持し、元明細を照合記録に保存します。'+notice))return;await r10Commit({transactions:[r10Evidence(csv,old,at,row)],monthStatus:await r10StatusChanges([old.month],at)},{transactions:[old.id]},guard);}
        else{const source=await validateManualOrdinary(row,old);if(method==='cash'){delete row.fundingSource;delete row.manualExpenseV1;}else Object.assign(row,{fundingSource:source,manualExpenseV1:true});const comparable={...row,updatedAt:old.updatedAt};if(DB.stableStringify(comparable)===DB.stableStringify(old))return toast('変更はありません。');if(!confirm('この明細の修正を保存しますか？ '+(old.paymentMethod!==method&&(old.paymentMethod==='cash'||method==='cash')?'財布の推計残高が変わります。':'')+'確認済みの資産残高は変更しません。'+notice))return;await r10Commit({transactions:[row],monthStatus:await r10StatusChanges([old.month,row.month],at)},{},guard);}}
      saved=true;await renderAll();toast(remove?'削除しました。':'修正しました。');
    }catch(e){err.textContent=(saved?'変更は保存済みです。画面を開き直してください：':'')+e.message;if(saved)toast('変更は保存済みです。画面を開き直してください。');}finally{manualExpenseBusy=false;}};
    el.querySelector('[data-ordinary-save]').onclick=()=>void change(false);el.querySelector('[data-ordinary-delete]').onclick=()=>void change(true);
  }
  bindRevisionEditors(holder,rows.filter(t=>t.paymentMethod==='cash'&&!t.manualExpenseV1));
}

const PROFILE_ITEMS=[['bank','銀行預金'],['cash','財布現金'],['stock','株式・投資信託'],['dc','企業型DC'],['points','ポイント'],['rent','家賃'],['income','主要収入']];
const PROFILE_HELP={bank:'例：利用している銀行口座の残高を確認。',cash:'例：財布の現金を月末に数える。現金を管理しない場合はOFF。',stock:'例：株式や投資信託を持っていなければOFF。',dc:'例：企業型確定拠出年金を利用していなければOFF。',points:'例：dポイントなどの残高を管理しなければOFF。',rent:'例：家賃の支払いがない持ち家・実家暮らしならOFF。',income:'例：給与・年金などの主な収入を確認する。定例収入がなければOFF。'};
const PROFILE_CATEGORIES=categories.filter(x=>x!=='未分類');
const PROFILE_ANALYSIS=[['historyCashflowChart','収入・支出の推移'],['livingCostCard','生活費の実力分析'],['historyCategories','カテゴリ比較'],['historyMeals','食費（朝・昼・夜）'],['historyMerchants','店舗'],['annualExpenseCard','年間累計'],['historyBankDeltaCard','銀行預金の前月比'],['historyStockYoY','株式評価額の前年同月比'],['historyMonthly','月次推移（表）']];
function profileCleanGoals(g){if(g===undefined)return undefined;if(!g||typeof g!=='object'||Array.isArray(g))throw Error('目標設定が不正です。');const amount=x=>{if(x==null)return null;if(!Number.isSafeInteger(x)||x<=0)throw Error('目標は正の整数で入力してください。');return x;};const expense=amount(g.expense),saving=amount(g.saving);if(expense===null&&saving===null)return undefined;const basis=expense===null?'all':g.basis;if(!['all','normal','selected'].includes(basis))throw Error('生活費の範囲を選んでください。');const selected=basis==='selected'?profileCleanCategories(g.categories):[];if(basis==='selected'&&!selected.length)throw Error('生活費の対象費目を選んでください。');return {expense,saving,basis,categories:selected};}
function profileCleanDisplay(d){const result={priority:profileCleanCategories(d.priority),exclude:profileCleanCategories(d.exclude)};if(d.hiddenCards!==undefined){if(!Array.isArray(d.hiddenCards)||new Set(d.hiddenCards).size!==d.hiddenCards.length||d.hiddenCards.some(k=>!PROFILE_ANALYSIS.some(x=>x[0]===k)))throw Error('分析表示設定が不正です。');if(d.hiddenCards.length)result.hiddenCards=PROFILE_ANALYSIS.map(x=>x[0]).filter(k=>d.hiddenCards.includes(k));}if(d.reminderDay!==undefined){if(!Number.isInteger(d.reminderDay)||d.reminderDay<1||d.reminderDay>28)throw Error('前月分の更新案内日が不正です。');result.reminderDay=d.reminderDay;}if(d.paymentDefault!==undefined){const p=cleanPaymentDefault(d.paymentDefault);if(p.method!=='cash')result.paymentDefault=p;}return result;}
function profileDraftGoals(){return profileDraft.policy.goals||{expense:null,saving:null,basis:'all',categories:[]};}
function profileGoalInput(id){const input=$(id).value.trim();if(input==='')return null;const raw=input.replace(/,/g,'');if(!/^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(input)||!Number.isSafeInteger(Number(raw))||Number(raw)<=0)throw Error('目標は正の整数で入力してください。空欄なら未設定です。');return Number(raw);}
function profileCollectOptional(){collectPaymentDefault();const expense=profileGoalInput('profileExpenseGoal'),saving=profileGoalInput('profileSavingGoal');const basis=$('profileGoalBasis').value;const categories=$$('[data-profile-goal-category]:checked').map(x=>x.value);const goal=profileCleanGoals({expense,saving,basis,categories});if(goal)profileDraft.policy.goals=goal;else delete profileDraft.policy.goals;}
function profileRenderOptional(){renderPaymentDefault();const p=profileDraft.policy.goals||{expense:null,saving:null,basis:'all',categories:[]},d=profileDraft.display;$('profileExpenseGoal').value=p.expense??'';$('profileSavingGoal').value=p.saving??'';$('profileGoalBasis').value=p.basis;$('profileGoalCategories').classList.toggle('hidden',p.basis!=='selected');$('profileGoalCategoryRows').innerHTML=PROFILE_CATEGORIES.map(c=>`<label class="profile-check"><span>${esc(c)}</span><input type="checkbox" data-profile-goal-category value="${esc(c)}" ${p.categories.includes(c)?'checked':''}></label>`).join('');$('profileGoalSummary').textContent=p.expense||p.saving?'設定あり':'未設定';$('profileAnalysisChecks').innerHTML=PROFILE_ANALYSIS.map(([k,l])=>`<label class="profile-check"><span>${esc(l)}</span><input type="checkbox" data-profile-analysis="${k}" ${!(d.hiddenCards||[]).includes(k)?'checked':''}></label>`).join('')+`<label class="profile-check"><span>総資産・流動資産の推移</span><input type="checkbox" id="profileAssetTrendVisible" ${profileDraft.assetTrendHidden?'':'checked'}></label>`;$('profileAnalysisSummary').textContent=profileAnalysisCount()+'項目表示';$('profileReminderDay').innerHTML='<option value="">従来の設定を使用</option>'+Array.from({length:28},(_,i)=>`<option value="${i+1}">${i+1}日</option>`).join('');$('profileReminderDay').value=d.reminderDay??'';$('profileReminderSummary').textContent=d.reminderDay?d.reminderDay+'日':'従来の設定';}
// Read-only comparison using the existing summary semantics. No writes or reward decisions.
function profileGoalBasisLabel(g){return g.basis==='all'?'すべての実支出（臨時支出を含む）':g.basis==='normal'?'通常支出（臨時支出を除く）':g.categories.join('・')+'（臨時支出を含む）';}
function profileGoalActual(s,g){return g.basis==='all'?s.expense:g.basis==='normal'?s.normal:g.categories.reduce((sum,c)=>sum+(s.categories[c]||0),0);}
function profileGoalExpenseRows(tx,g){return tx.reduce((sum,t)=>{
  if(g.basis==='selected'&&!g.categories.includes(t.category||'未分類'))return sum;
  if(t.kind==='expense')return sum+(g.basis==='normal'&&t.isTemporaryExpense?0:A.effExpense(t));
  return sum-(t.kind==='refund'?Number(t.amount)||0:0);
},0);}
function profileGoalHasExpense(tx){return tx.some(t=>t.kind==='expense'&&!t.isOtherPersonExpense&&A.effExpense(t)>0)||tx.some(t=>t.kind==='refund'&&Number(t.amount)>0);}
function profileGoalUnclassified(tx){return tx.some(t=>(t.kind==='refund'||(t.kind==='expense'&&!t.isOtherPersonExpense&&!(t.ownShare!=null&&Number(t.ownShare)===0&&Number(t.advanceShare)>0&&Number(t.advanceShare)===Number(t.amount))))&&(!t.category||t.category==='未分類'));}
function profileGoalHasIncome(tx){return tx.some(t=>t.kind==='income'&&Number(t.amount)>0);}
async function profileGoalComparison(month,cur,status,profile,policy){
  const g=policy.goals;if(!g)return null;
  const imports=await DB.getAll('cardImports'),today=DB.ymd(),current=month===DB.currentMonth();
  const covered=m=>profilePolicyAt(profile,m).mode==='dcard'&&A.cardCoverage(m,imports,today).complete;
  const expenseSample=[],savingSample=[];
  let m=DB.prevMonth(month);
  for(let i=0;i<12&&((g.expense&&expenseSample.length<3)||(g.saving&&savingSample.length<3));i++,m=DB.prevMonth(m)){
    if(m>=DB.currentMonth())continue;
    const p=await r7Model(m);if(p?!p.qualified:!covered(m))continue;
    const tx=await A.monthTransactions(m);if(profileGoalUnclassified(tx)||(!profileGoalHasExpense(tx)&&!p?.proof))continue;
    const expense=profileGoalExpenseRows(tx,g);
    if(g.expense&&expenseSample.length<3)expenseSample.push({month:m,expense,tx});
    if(g.saving&&savingSample.length<3&&(profileGoalHasIncome(tx)||p?.proof)){
      // A previous month's registered income and expense are both necessary for a savings comparison.
      const s=await A.summary(m);savingSample.push({month:m,saving:s.saving});
    }
  }
  const p=await r7Model(month);
  const hasExpense=profileGoalHasExpense(cur.transactions)||!!p?.proof,hasIncome=profileGoalHasIncome(cur.transactions)||!!p?.proof;
  const confirmed=month<DB.currentMonth()&&(p?p.completed&&p.qualified:!!status?.completedAt&&policy.mode==='dcard'&&covered(month)&&!profileGoalUnclassified(cur.transactions))&&hasExpense;
  const avg=(rows,key)=>rows.length===3?rows.reduce((sum,r)=>sum+r[key],0)/3:null;
  const expenseActual=hasExpense?profileGoalActual(cur,g):null;
  const savingActual=hasExpense||hasIncome?cur.saving:null;
  let forecast=null,forecastReason='';
  if(current&&g.expense&&expenseActual!==null&&expenseSample.length===3){
    const futureRegistered=cur.transactions.some(t=>String(t.date||'')>today&&profileGoalExpenseRows([t],g)!==0);
    if(futureRegistered)forecastReason='先の日付で登録済みの支出・返金があるため、重複した試算を避けて月末見通しは表示しません。';
    else {const day=Number(today.slice(8,10));forecast=expenseActual+expenseSample.reduce((sum,r)=>sum+profileGoalExpenseRows(r.tx.filter(t=>Number(String(t.date||'').slice(8,10))>day),g),0)/3;}
  }
  return {g,expenseActual,savingActual,expenseAverage:avg(expenseSample,'expense'),savingAverage:avg(savingSample,'saving'),expenseMonths:expenseSample.map(r=>r.month),savingMonths:savingSample.map(r=>r.month),forecast,forecastReason,confirmed,hasIncome,hasExpense,manual:policy.mode==='manual'};
}
function profileGoalMetric(label,actual,target,average,months,confirmed,isSaving,forecast,basis,forecastReason=''){
  const yen=x=>formatYen(Math.round(x));
  const amount=actual===null?'未登録':yen(actual),diff=actual===null?null:(isSaving?actual-target:target-actual);
  const width=actual===null?0:Math.max(0,Math.min(100,actual/target*100));
  const gap=diff===null?'登録後に比較':isSaving?(diff<0?'目標額まで '+yen(-diff):diff>0?'目標額を '+yen(diff)+' 上回る':'目標額と同額'):(diff<0?'目標額を '+yen(-diff)+' 超過':diff>0?'目標額までの差 '+yen(diff):'目標額と同額');
  return `<section class="goal-metric" data-goal-kind="${isSaving?'saving':'expense'}"><h3>${esc(label)}</h3>${basis?`<p class="muted goal-basis">対象：${esc(basis)}</p>`:''}<div class="goal-main"><div><span>登録済み${isSaving?'実質貯蓄額':'支出'}</span><strong data-goal-actual>${esc(amount)}</strong></div><div><span>月間目標</span><strong data-goal-target>${yen(target)}</strong></div></div>${actual===null?'':`<div class="goal-track" aria-hidden="true"><span style="width:${width}%"></span></div>`}<p class="goal-gap" data-goal-gap>${esc(gap)}${!confirmed&&diff!==null?'（暫定）':''}</p><div class="goal-compare"><span>比較可能な過去3か月平均</span><strong data-goal-average>${average===null?'比較月不足':yen(average)}</strong></div>${average===null?'':`<div class="goal-compare"><span>平均額との差（登録額 − 平均）</span><strong data-goal-average-gap>${actual===null?'—':esc(A.formatSigned(Math.round(actual-average)))}</strong></div><p class="muted goal-months">比較対象：${esc(months.map(monthLabel).join('・'))}</p>`}${forecast===null?(forecastReason?`<p class="muted" data-goal-forecast-reason>${esc(forecastReason)}</p>`:''):`<div class="goal-compare"><span>月末の支出見通し（参考）</span><strong data-goal-forecast>${yen(forecast)}</strong></div><p class="muted">今月の登録額に、比較月の同日より後の支出平均を加えた条件付き試算です。未取込・臨時支出などで変わります。</p>`}</section>`;
}
let profileGoalRenderRequest=0;
async function renderProfileGoalComparison(cur,status){
  const req=++profileGoalRenderRequest,month=cur.month,root=$('homeGoalCompare');
  // Keep the legacy home display when no applicable goal exists.
  try{
    const profile=profileNormalize((await DB.get('settings',PROFILE_KEY))?.value);
    const policy=profilePolicyAt(profile,month);
    const result=policy.goals?await profileGoalComparison(month,cur,status,profile,policy):null;
    if(req!==profileGoalRenderRequest||selectedMonth!==month)return;
    if(!result){root.innerHTML='';root.classList.add('hidden');delete root.dataset.goalBasis;return;}
    const {g,expenseActual,savingActual,expenseAverage,savingAverage,expenseMonths,savingMonths,forecast,forecastReason,confirmed,hasIncome,manual}=result;
    const complete=confirmed;
    root.innerHTML=`<h3 class="goal-heading">目標と実績</h3>${g.expense?profileGoalMetric('生活費',expenseActual,g.expense,expenseAverage,expenseMonths,complete,false,forecast,profileGoalBasisLabel(g),forecastReason):''}${g.saving?profileGoalMetric('実質貯蓄',savingActual,g.saving,savingAverage,savingMonths,complete&&hasIncome,true,null,'実収入 − 実支出'):''}<p class="muted goal-quality">${complete?'月末更新・対象月の登録内容または必要なカード明細・分類を確認済みのデータです。':'暫定：月途中・未確認・未入力・未取込のデータがある可能性があります。'}${g.saving&&!hasIncome?' 収入が未登録です。貯蓄目標の達成は判断できません。':''}${manual?' 手入力中心の月は登録内容の明示確認で充足を判定します。':''} 目標との差額は使える残高ではありません。登録されていない支出までは保証しません。</p>`;
    root.dataset.goalBasis=g.expense?g.basis:'';root.classList.remove('hidden');
    if(g.expense)$('homeMonthlySummary').querySelector('.home-benchmark')?.classList.add('hidden');
  }catch(e){if(req===profileGoalRenderRequest&&selectedMonth===month){root.innerHTML='';root.classList.add('hidden');delete root.dataset.goalBasis;console.warn('目標比較を表示できません',e);}}
}

async function profileReadDisplay(){try{return profileNormalize((await DB.get('settings',PROFILE_KEY))?.value).display;}catch(e){console.warn('家計管理設定を読み込めません',e);return profileDefault().display;}}
function profileApplyAnalysisDisplay(d){$('assetTrendCard').classList.toggle('profile-analysis-hidden',d.assetTrendHidden===true);const hidden=new Set(d.hiddenCards||[]);for(const [id] of PROFILE_ANALYSIS){const card=$(id)?.closest('.card');if(card)card.classList.toggle('profile-analysis-hidden',hidden.has(id));}const section=document.querySelector('[data-screen=history]');for(const h of section.querySelectorAll('.analysis-group-heading')){let node=h.nextElementSibling,any=false;while(node&&!node.classList.contains('analysis-group-heading')){if(node.classList.contains('card')&&!node.classList.contains('profile-analysis-hidden'))any=true;node=node.nextElementSibling;}h.classList.toggle('profile-analysis-hidden',!any);}}

const profileMonthValid=m=>typeof m==='string'&&/^\d{4}-(0[1-9]|1[0-2])$/.test(m);
const profileDefaultPolicy=()=>({mode:'dcard',required:PROFILE_ITEMS.map(x=>x[0])});
const profileDefault=()=>({version:1,policies:[],display:{priority:['家賃','仕送り','リフレッシュ費','漫画・本'],exclude:['仕送り','リフレッシュ費']}});
function profileCleanPolicy(p){if(!p||!['dcard','manual'].includes(p.mode)||!Array.isArray(p.required)||new Set(p.required).size!==p.required.length||p.required.some(k=>!PROFILE_ITEMS.some(x=>x[0]===k)))throw Error('確認項目の設定が不正です。');const result={mode:p.mode,required:PROFILE_ITEMS.map(x=>x[0]).filter(k=>p.required.includes(k))};const goals=profileCleanGoals(p.goals);if(goals)result.goals=goals;return result;}
function profileCleanCategories(list){if(!Array.isArray(list)||list.some(x=>!PROFILE_CATEGORIES.includes(x))||new Set(list).size!==list.length)throw Error('分析費目の設定が不正です。');return [...list];}
function profileNormalize(v){if(v===undefined)return profileDefault();if(!v||v.version!==1||!Array.isArray(v.policies)||!v.display)throw Error('未対応の家計管理設定です。');const policies=v.policies.map(p=>{if(!profileMonthValid(p.from))throw Error('適用月が不正です。');return {from:p.from,...profileCleanPolicy(p)};}).sort((a,b)=>a.from.localeCompare(b.from));if(new Set(policies.map(p=>p.from)).size!==policies.length)throw Error('適用月が重複しています。');return {version:1,policies,display:profileCleanDisplay(v.display)};}
function profilePolicyAt(v,m){const p=v.policies.filter(x=>x.from<=m).at(-1);return p?profileCleanPolicy(p):profileDefaultPolicy();}
function profileNextMonth(m){const [y,n]=m.split('-').map(Number);return `${n===12?y+1:y}-${String(n===12?1:n+1).padStart(2,'0')}`;}
function profileBuildSave(base,draft,today){const b=profileNormalize(base),next=profileNextMonth(today),p=profileCleanPolicy(draft.policy);const previous=profilePolicyAt(b,today);const changed=JSON.stringify(p)!==JSON.stringify(previous);const future=b.policies.filter(x=>x.from!==next);if(changed)future.push({from:next,...p});return profileNormalize({version:1,policies:future,display:draft.display});}
let profileBase=null,profileDraft=null,profileLoadId=0,profileBusy=false,profileOpenedMonth=null;
async function openHouseholdProfile(){const id=++profileLoadId;profileBase=profileDraft=null;profileOpenedMonth=DB.currentMonth();$('profileError').textContent='';$('profileEditor').classList.add('hidden');$('profileSave').disabled=true;try{const [setting,trendSetting]=await Promise.all([DB.get('settings',PROFILE_KEY),DB.get('settings',ASSET_TREND_DISPLAY_KEY)]);if(id!==profileLoadId||currentScreen!=='profile')return;profileBase=profileNormalize(setting?.value);profileAssetTrendBase=assetTrendHidden(trendSetting);profileInitialEdit=await canEditInitialProfile();if(id!==profileLoadId||currentScreen!=='profile')return;profileDraft={policy:profilePolicyAt(profileBase,profileInitialEdit?profileOpenedMonth:profileNextMonth(profileOpenedMonth)),display:JSON.parse(JSON.stringify(profileBase.display)),assetTrendHidden:profileAssetTrendBase};$('profileEditor').classList.remove('hidden');renderHouseholdProfile();profileRenderOptional();}catch(e){if(id===profileLoadId&&currentScreen==='profile')$('profileError').textContent='設定を読み込めません：'+e.message;}}
function profilePreviewPolicy(p){return `<strong>${p.mode==='dcard'?'dカードCSV＋手入力':'手入力中心'}</strong><p class="muted">${p.mode==='dcard'?'必要な2請求期間のCSV取込（従来どおり）':'月末に収支の入力内容を確認（CSV必須ではない）'}</p><div class="profile-preview-items">${PROFILE_ITEMS.map(([k,l])=>`<span class="badge">${esc(l)}：${p.required.includes(k)?'確認対象':'対象外'}</span>`).join('')}</div>${p.goals?`<p class="muted">${p.goals.expense?'生活費目標 '+formatYen(p.goals.expense)+'（'+({all:'全支出',normal:'通常支出',selected:p.goals.categories.join('・')}[p.goals.basis])+'） ':''}${p.goals.saving?'貯蓄目標 '+formatYen(p.goals.saving):''}</p>`:''}`;}
function renderHouseholdProfile(){if(!profileDraft)return;const p=profileDraft.policy;const d=profileDraft.display;const now=profileOpenedMonth,next=profileNextMonth(now);$('profileFrom').textContent=monthLabel(profileInitialEdit?now:next)+'分から適用';$('profileApplyExplanation').textContent=profileInitialEdit?'初回はまだ取引がないため、今月から設定できます。登録を始めた後の変更は原則翌月からです。':'入力方法と月末確認項目の変更は翌月から適用します。今月までの確認条件や過去の分析対象月が途中で変わらないようにするためです。';$('profileApplyDetails').textContent=profileInitialEdit?'初回の保存は今月から適用します。分析の表示設定はいつでも変更できます。':'保存後、入力方法・月末確認項目は翌月分から、分析の表示設定は即時反映する予定です。今月までの確認条件はそのままです。';$('profileNextTitle').textContent=profileInitialEdit?'今月の設定予定':'翌月の確認条件';$('profileCurrentTitle').textContent=profileInitialEdit?'現在の初期設定':'今月の確認条件（変更なし）';$('profileGoalApply').textContent=profileInitialEdit?'初回の目標は今月から適用できます。':'変更は翌月分から適用します。';$('profileCurrent').innerHTML=profilePreviewPolicy(profilePolicyAt(profileBase,now));$('profileNext').innerHTML=profilePreviewPolicy(p);$$('[name=profileMode]').forEach(x=>x.checked=x.value===p.mode);$('profileRequired').innerHTML=PROFILE_ITEMS.map(([k,l])=>`<label class="profile-check profile-mode"><span><strong>${esc(l)}</strong><small>${esc(PROFILE_HELP[k])}</small></span><input type="checkbox" data-profile-required="${k}" ${p.required.includes(k)?'checked':''}></label>`).join('');for(const name of ['priority','exclude']){const list=d[name];const rows=$('profile-'+name+'-rows');rows.innerHTML=list.length?list.map((c,i)=>`<div class="profile-list-row"><span>${esc(c)}</span><div class="profile-buttons">${name==='priority'?`<button type="button" data-profile-list="${name}" data-profile-i="${i}" data-profile-action="up" aria-label="${esc(c)}を上へ" ${i===0?'disabled':''}>↑</button><button type="button" data-profile-list="${name}" data-profile-i="${i}" data-profile-action="down" aria-label="${esc(c)}を下へ" ${i===list.length-1?'disabled':''}>↓</button>`:''}<button type="button" data-profile-list="${name}" data-profile-i="${i}" data-profile-action="delete" aria-label="${esc(c)}を削除">削除</button></div></div>`).join(''):'<p class="muted">指定なし</p>';const avail=PROFILE_CATEGORIES.filter(c=>!list.includes(c));$('profile-'+name+'-select').innerHTML=selectOptions([['','費目を選択'],...avail]);$('profile-'+name+'-add').disabled=!avail.length;}$('profileSave').disabled=profileBusy;}
async function saveHouseholdProfile(){if(profileBusy||!profileDraft)return;const error=$('profileError');error.textContent='';$('profileSaved').textContent='';if(DB.currentMonth()!==profileOpenedMonth){error.textContent='月が変わりました。画面を開き直してください。';return;}profileBusy=true;$('profileSave').disabled=true;try{const guard=await DB.householdEvidence(),latest=profileNormalize(guard.settings.find(x=>x.key===PROFILE_KEY)?.value);if(JSON.stringify(latest)!==JSON.stringify(profileBase)||assetTrendHidden(guard.settings.find(x=>x.key===ASSET_TREND_DISPLAY_KEY))!==profileAssetTrendBase)throw Error('設定が別の操作で変更されました。開き直してください。');profileCollectOptional();if(profileInitialEdit&&!await canEditInitialProfile())throw Error('登録を始めたため今月の条件は変更できません。開き直してください。');const value=profileInitialEdit?buildInitialProfileSave(profileBase,profileDraft,profileOpenedMonth):profileBuildSave(profileBase,profileDraft,profileOpenedMonth);const trendHidden=profileDraft.assetTrendHidden===true,settings=[{key:PROFILE_KEY,value}];if(trendHidden!==profileAssetTrendBase)settings.push({key:ASSET_TREND_DISPLAY_KEY,value:trendHidden});await DB.atomicChanges({settings},{},null,guard);profileBase=value;profileAssetTrendBase=trendHidden;profileRenderOptional();toast('家計管理設定を保存しました');$('profileSaved').textContent='保存しました。確認画面を開き直して保存内容を確認できます。';}catch(e){error.textContent='保存できません：'+e.message;}finally{profileBusy=false;if(currentScreen==='profile')renderHouseholdProfile();}}
function bindHouseholdProfile(){const root=$('profileEditor');root.addEventListener('change',e=>{if(profileBusy||!profileDraft)return;const t=e.target;if(t.dataset.profileAnalysis){const h=new Set(profileDraft.display.hiddenCards||[]);if(t.checked)h.delete(t.dataset.profileAnalysis);else h.add(t.dataset.profileAnalysis);profileDraft.display.hiddenCards=[...h];$('profileAnalysisSummary').textContent=profileAnalysisCount()+'項目表示';$('profileSaved').textContent='';}else if(t.id==='profileAssetTrendVisible'){profileDraft.assetTrendHidden=!t.checked;$('profileAnalysisSummary').textContent=profileAnalysisCount()+'項目表示';$('profileSaved').textContent='';}else if(t.id==='profileReminderDay'){if(t.value)profileDraft.display.reminderDay=Number(t.value);else delete profileDraft.display.reminderDay;$('profileReminderSummary').textContent=t.value?t.value+'日':'従来の設定';$('profileSaved').textContent='';}else if(t.id==='profileGoalBasis'){$('profileGoalCategories').classList.toggle('hidden',t.value!=='selected');$('profileSaved').textContent='';}else if(t.id==='profilePaymentMethod'||t.id==='profilePaymentFunding'){if(t.id==='profilePaymentMethod')$('profilePaymentFunding').value='';updatePaymentDefaultFields();$('profileSaved').textContent='';}else if(t.name==='profileMode'){$('profileSaved').textContent='';profileDraft.policy.mode=t.value;renderHouseholdProfile();}else if(t.dataset.profileRequired){$('profileSaved').textContent='';const key=t.dataset.profileRequired;const a=profileDraft.policy.required;profileDraft.policy.required=t.checked?[...new Set([...a,key])]:a.filter(k=>k!==key);renderHouseholdProfile();}});root.addEventListener('click',e=>{const t=e.target.closest('[data-profile-action]');if(!t||!profileDraft||profileBusy)return;const list=profileDraft.display[t.dataset.profileList];const i=Number(t.dataset.profileI);if(!list||!Number.isInteger(i)||i<0||i>=list.length)return;$('profileSaved').textContent='';if(t.dataset.profileAction==='delete')list.splice(i,1);else{const j=i+(t.dataset.profileAction==='up'?-1:1);if(j<0||j>=list.length)return;[list[i],list[j]]=[list[j],list[i]];}renderHouseholdProfile();});for(const name of ['priority','exclude'])$('profile-'+name+'-add').onclick=()=>{if(profileBusy||!profileDraft)return;const c=$('profile-'+name+'-select').value;const list=profileDraft.display[name];if(PROFILE_CATEGORIES.includes(c)&&!list.includes(c)){$('profileSaved').textContent='';list.push(c);renderHouseholdProfile();}};$('profileShowAll').onclick=()=>{if(profileBusy||!profileDraft)return;delete profileDraft.display.hiddenCards;profileDraft.assetTrendHidden=false;$$('[data-profile-analysis],#profileAssetTrendVisible').forEach(x=>x.checked=true);$('profileAnalysisSummary').textContent=profileAnalysisCount()+'項目表示';$('profileSaved').textContent='';};root.addEventListener('input',e=>{if(e.target.closest('#profileGoals'))$('profileSaved').textContent='';});$('profileReset').onclick=()=>{if(profileBusy||!profileDraft)return;$('profileSaved').textContent='';profileDraft=newStartMonth?{policy:{mode:'manual',required:[]},display:{priority:['食費','日用品'],exclude:[]}}:{policy:profileDefaultPolicy(),display:profileDefault().display};profileDraft.assetTrendHidden=false;renderHouseholdProfile();profileRenderOptional();};$('profileSave').onclick=saveHouseholdProfile;$('profileBack').onclick=()=>{if(!profileBusy)history.back();};$('profileQuick').onclick=()=>{if(!profileBusy)openInputPanel('cash-presets');};}

function bind(){
  HAM.PendingCSV.bind({changed:()=>currentScreen==='home'?renderHome():undefined,closed:()=>HAM.Yarikuri.dismissPending()});
  HAM.Yarikuri.bind({selected:()=>selectedMonth,active:()=>currentScreen==='home',panelOpened:(kind='manual')=>{if(historyReady){const st={hamNav:'screen',screen:'home',panel:null,yariPanel:true,yariPanelKind:kind,yariMonth:selectedMonth};history[history.state?.yariPanel?'replaceState':'pushState'](st,'',location.href);}},panelClosed:()=>{if(history.state?.yariPanel)history.back();},mode:async m=>profilePolicyAt(profileNormalize((await DB.get('settings',PROFILE_KEY))?.value),m).mode});
  bindAnalysisMode();
  HAM.SpendingReferenceView.bind({DB,esc,canInteract:()=>!swipeBusy&&!analysisModeBusy});
  bindHouseholdProfile();
  bindClassificationEdits();
  bindCashPresetEditor();
  bindMonthSwipe();
  bindBreakdownSwipe();
  historicalDefaults();
  updateRecurringCategory();
  $('bulkRecurringKind').onchange=updateRecurringCategory;
  $('bulkStatusLoad').onclick=()=>void renderHistoricalStatus();
  $('bulkRemitPreview').onclick=()=>void prepareHistoricalRemittance();
  $('bulkRemitSave').onclick=()=>void saveHistoricalRemittance();
  $('bulkBankLoad').onclick=()=>void loadHistoricalBank();
  $('bulkBankSave').onclick=()=>void saveHistoricalBank();
  $('bulkRentPreview').onclick=()=>void prepareHistoricalRent();
  $('bulkRentSave').onclick=()=>void saveHistoricalRent();
  for(const id of ['bulkRentFrom','bulkRentTo','bulkRentAmount','bulkRentDay','bulkRentAccount'])$(id).addEventListener('change',invalidateHistoricalRent);
  for(const id of ['bulkRemitFrom','bulkRemitTo','bulkRemitAmount','bulkRemitDay','bulkRecurringCategory'])$(id).addEventListener('input',()=>{$('bulkRemitSave').classList.add('hidden');historicalRemitPlan=null;});
  for(const id of ['bulkBankAccount','bulkBankFrom','bulkBankTo'])$(id).addEventListener('change',()=>{$('bulkBankSave').classList.add('hidden');historicalBankPlan=null;$('bulkBankRows').innerHTML='';});
  for(const [id,attr] of [['csvReview','data-review-merchant-name'],['csvMerchantEditList','data-csv-merchant-name']]){
    $(id).oninput=e=>{const input=e.target.closest('['+attr+']');if(input)applyCsvMerchantName(input);};
    $(id).onchange=e=>{const input=e.target.closest('['+attr+']');if(input)applyCsvMerchantName(input,{final:true});};
  }
  $('historyMerchantFilter').oninput=async()=>{const el=$('historyMerchantFilter');if(correctionDirty(null,$('historyMerchantEditList'))&&!confirm('未保存のカード明細修正があります。破棄して絞り込みますか？')){el.value=el.dataset.previousFilter||'';return;}el.dataset.previousFilter=el.value;await renderHistoryMerchantEdits();captureCorrectionBaseline($('historyMerchantEditList'));};
  $('historyMerchantEditList').onclick=e=>{
    const tempButton=e.target.closest('[data-history-temporary-save]');
    if(tempButton){void saveHistoryTemporary(tempButton);return;}
    const categoryButton=e.target.closest('[data-history-category-save]');
    if(categoryButton){void saveHistoryCategory(categoryButton);return;}
    const button=e.target.closest('[data-history-merchant-save]');
    if(button)void saveHistoryMerchantName(button);
  };
  $('historyCashEditList').onclick=e=>{
    const button=e.target.closest('[data-cash-edit-save]');
    if(button)void saveManualCashDateEdit(button);
  };
  $('homeAssetSummary').onclick=e=>{
    if(e.target.closest('[data-wallet-transfer-review]')){
      void showScreen('transfer');
      return;
    }
    const target=e.target.closest('[data-asset-breakdown]');
    if(target)void openAssetBreakdown(target.dataset.assetBreakdown);
  };
  $$('[data-breakdown-mode]').forEach(button=>button.onclick=()=>selectBreakdownMode(button.dataset.breakdownMode,{remember:true}));
  $('assetBreakdownInlineClose').onclick=()=>{assetBreakdownRequestId++;closeInlineBreakdown();};
  $$('[data-breakdown-month]').forEach(button=>button.onclick=()=>void changeSelectedMonth(monthShift(selectedMonth,button.dataset.breakdownMonth==='prev'?-1:1)));
  selectBreakdownMode(readBreakdownMode());
  $('assetBreakdownClose').onclick=()=>{$('assetBreakdownDialog').close();activeAssetBreakdownKind=null;};
  $('assetBreakdownDialog').onclick=e=>{if(e.target===$('assetBreakdownDialog'))$('assetBreakdownDialog').close();};
  $('manageNav').onclick=openManageMenu;
  $('manageMenuClose').onclick=dismissManageMenu;
  $('manageMenu').addEventListener('cancel',e=>{e.preventDefault();dismissManageMenu();});
  $('manageMenu').onclick=e=>{if(e.target===$('manageMenu'))dismissManageMenu();};
  OtherExpenseBatch.bind();RepairUI.bind();for(const id of ['historyCategories','historyMerchants'])$(id).addEventListener('click',e=>{const b=e.target.closest('[data-repair-analysis]');if(b)void RepairUI.analysisLink(b.dataset.repairAnalysis,b.dataset.repairAnalysis==='未分類'&&id==='historyCategories'?'unclassified':'all',id==='historyCategories'?'category':'merchant');});$$('[data-nav]').forEach(b=>b.onclick=()=>b.closest('#manageMenu')?navigateManageMenu(b.dataset.nav):showScreen(b.dataset.nav));$$('[data-go]').forEach(b=>b.onclick=()=>{if(b.dataset.transferMode==='repair')showScreen('transfer',{panel:'transfer-repair'});else if(b.dataset.subview)openInputPanel(b.dataset.subview);else if(b.dataset.correctionOpen){void showScreen('correction').then(ok=>{if(ok){const d=$(b.dataset.correctionOpen);if(d){RepairUI.legacyOpen(b.dataset.correctionOpen);}}});}else showScreen(b.dataset.go);});$$('[data-quick]').forEach(b=>b.onclick=()=>openInputPanel(b.dataset.quick));$$('[data-input-panel]').forEach(b=>b.onclick=()=>openInputPanel(b.dataset.inputPanel));$$('[data-close-panel]').forEach(b=>b.onclick=()=>{if(currentScreen==='input'&&currentPanel)history.back();else b.closest('.input-panel')?.classList.add('hidden');});
  $('globalMonth').onchange=async()=>{if(homeSwipeAnchor)homeSwipeAnchor.cancelled=true;if(currentScreen==='correction'&&!confirmDiscardCorrection()){$('globalMonth').value=selectedMonth;return;}if(currentScreen!=='home'){assetBreakdownRequestId++;closeInlineBreakdown();if($('assetBreakdownDialog').open)$('assetBreakdownDialog').close();}if(currentScreen==='monthend'&&!(await flushMonthEndEdits())){$('globalMonth').value=selectedMonth;return;}if(pendingAnalysisMonth){pendingAnalysisMonth=null;analysisRenderRequest++;cancelSwipeAnchor();}if(history.state?.yariPanel){HAM.Yarikuri.close();history.replaceState({hamNav:'screen',screen:'home',panel:null},'',location.href);}selectedMonth=$('globalMonth').value||DB.currentMonth();$('cashDate').value=dateForSelected();$('incomeDate').value=dateForSelected();$('rentDate').value=dateForSelected();$('advanceDate').value=dateForSelected();await renderAll();refreshVisibleBreakdown();};
  for(const id of ['cashAmount','incomeAmount','rentAmount'])setupAmountInput($(id));
  setupAmountInput($('advanceTotal'),updateAdvanceCalc);
  setupAmountInput($('advanceOwn'),updateAdvanceCalc);
  $('advanceCategory').onchange=updateAdvanceCalc;
  fillCategorySelect($('advanceCategory'));fillMealSelect($('advanceMealType'));updateAdvanceCalc();
  bindManualOrdinary();bindReceiptOCR();$('cashSave').onclick=saveManualOrdinary;$('incomeSave').onclick=saveIncome;$('rentSave').onclick=saveRent;$('advanceSave').onclick=saveAdvance;
  $$('[data-advance-mode]').forEach(b=>b.onclick=()=>{$$('[data-advance-mode]').forEach(x=>x.classList.toggle('active',x===b));$('advanceNew').classList.toggle('hidden',b.dataset.advanceMode!=='new');$('advanceRepay').classList.toggle('hidden',b.dataset.advanceMode!=='repay');if(b.dataset.advanceMode==='repay')renderOutstanding();});
  $('cashCategory').onchange=()=>{$('cashMealWrap').classList.toggle('hidden',$('cashCategory').value!=='食費');};
  $('dcardFile').onchange=e=>{if(e.target.files[0])void handleCsvFile(e.target.files[0]);};$('csvImportButton').onclick=importPreparedCsv;
  $('csvDraftResume').onclick=()=>void resumeCsvDraft();
  $('csvDraftDiscard').onclick=()=>{if(confirm('CSV取込の下書きを破棄しますか？ 正式登録済みの家計データは削除されません。'))void discardCsvDraft();};
  $('addAccountButton').onclick=()=>openAccountDialog('bank');$('addBankButton').onclick=()=>openAccountDialog('bank');$('accountDialog').addEventListener('close',()=>{});$('accountCreate').onclick=addAccountFromDialog;
  $('addPointButton').onclick=()=>$('pointDialog').showModal();$('pointDialog').addEventListener('close',()=>{});$('pointCreate').onclick=addPointFromDialog;
  window.addEventListener('beforeunload',e=>{if((currentScreen==='correction'&&correctionDirty())||currentScreen==='monthend'&&monthEndInputs().some(x=>x.dataset.dirty==='true'||x._monthEndSave)){e.preventDefault();e.returnValue='';}});
  $('completeMonthButton').onclick=completeMonth;$('backupExport').onclick=exportBackup;HAM.TransferUI.bind(()=>history.back());$('transferRestoreBackup').onclick=exportBackup;$('transferRestoreCancel').onclick=clearTransferRestore;$('transferRestoreConsent').onchange=()=>{$('transferRestoreCommit').disabled=transferRestoreBusy||!$('transferRestoreConsent').checked;};$('transferRestoreCommit').onclick=commitTransferRestore;$('backupImport').onchange=e=>{if(e.target.files[0])importBackup(e.target.files[0]);};$('clearAll').onclick=clearAll;
}


/* Optional local screen lock; does not encrypt IndexedDB or JSON backups. */
function lockConfig(){
  try{const raw=localStorage.getItem(LOCK_KEY);return raw?JSON.parse(raw):null;}
  catch(e){console.error('Lock config unreadable',e);return {invalid:true};}
}
function byteHex(bytes){return [...bytes].map(x=>x.toString(16).padStart(2,'0')).join('');}
async function pinDigest(pin,salt,iterations=LOCK_ITERATIONS){
  const enc=new TextEncoder();
  const key=await crypto.subtle.importKey('raw',enc.encode(pin),'PBKDF2',false,['deriveBits']);
  const bits=await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:new Uint8Array(salt.match(/.{2}/g).map(x=>parseInt(x,16))),iterations},key,256);
  return byteHex(new Uint8Array(bits));
}
function secureEquals(a,b){if(typeof a!=='string'||typeof b!=='string')return false;let diff=a.length^b.length;for(let i=0;i<Math.max(a.length,b.length);i++)diff|=(a.charCodeAt(i)||0)^(b.charCodeAt(i)||0);return diff===0;}
function clearVisibleRecovery(){
  $('lockRecoveryNotice').classList.add('hidden');
  $('lockRecoveryCode').textContent='';
}
function showNewRecoveryCode(code){
  $('lockRecoveryCode').textContent=code.match(/.{1,6}/g).join('-');
  $('lockRecoveryNotice').classList.remove('hidden');
}
function updateLockSettings(){
  const enabled=!!lockConfig();
  $('lockSettingsStatus').textContent=enabled?'起動ロック：有効（15分間操作がなければ再ロック。保存データの暗号化ではありません）':'起動ロック：無効';
  $('lockEnablePanel').classList.toggle('hidden',enabled);
  $('lockDisablePanel').classList.toggle('hidden',!enabled);
  $('lockNowButton').classList.toggle('hidden',!enabled);
}
function clearUnlockSession(){
  try{sessionStorage.removeItem(LOCK_SESSION_KEY);}catch(e){console.warn('ロック解除状態の削除に失敗',e);}
}
function readUnlockSession(){
  try{
    const session=JSON.parse(sessionStorage.getItem(LOCK_SESSION_KEY)||'null');
    const cfg=lockConfig();
    const now=Date.now();
    if(!cfg||cfg.invalid||!session||session.hash!==cfg.hash||
       !Number.isFinite(session.lastActive)||session.lastActive>now||
       now-session.lastActive>=LOCK_IDLE_MS)return null;
    return session;
  }catch{return null;}
}
function recordUnlockActivity({force=false}={}){
  if(document.hidden||document.body.classList.contains('app-locked')||!lockConfig())return;
  const now=Date.now();
  if(!force&&now-lastRecordedActivity<10000)return;
  if(!force&&!readUnlockSession()){showLock();return;}
  try{
    sessionStorage.setItem(LOCK_SESSION_KEY,JSON.stringify({hash:lockConfig().hash,lastActive:now}));
    lastRecordedActivity=now;
  }catch(e){console.warn('ロック解除状態の保存に失敗',e);}
}
function checkUnlockIdle(){
  if(!lockConfig()||document.body.classList.contains('app-locked'))return;
  if(!readUnlockSession())showLock();
}
function showLock(){
  if(!lockConfig())return;
  clearUnlockSession();
  cancelSwipeAnchor();
  if($('receiptOCRDialog').open)closeReceiptOCR();
  if($('manageMenu').open){hideManageMenu();if(history.state?.manageMenu){manageMenuDismissed=true;history.back();}}
  document.body.classList.add('app-locked');
  $('lockOverlay').classList.remove('hidden');
  $('lockPin').value='';
  $('lockRecoveryInput').value='';
  $('lockRecoveryForm').classList.add('hidden');
  clearVisibleRecovery();
  $('lockError').textContent='';
  $('lockPin').focus();
}
function hideLock(){
  unlockFailures=0;unlockDelayUntil=0;
  document.body.classList.remove('app-locked');
  $('lockOverlay').classList.add('hidden');
  $('lockPin').value='';
  recordUnlockActivity({force:true});
  if(currentScreen==='home')HAM.PetGame?.onScreen('home');
}
async function unlockApp(e){
  e.preventDefault();
  if(Date.now()<unlockDelayUntil)return $('lockError').textContent='しばらくしてから再試行してください。';
  const cfg=lockConfig();
  if(!cfg||cfg.invalid||!cfg.salt||!cfg.hash)return $('lockError').textContent='ロック設定を読み込めません。';
  try{
    const candidate=await pinDigest($('lockPin').value,cfg.salt,cfg.iterations);
    if(secureEquals(candidate,cfg.hash)){hideLock();return;}
    unlockFailures++;
    if(unlockFailures>=5){unlockDelayUntil=Date.now()+30000;unlockFailures=0;}
    $('lockError').textContent='PINが違います。'+(unlockDelayUntil>Date.now()?'30秒後に再試行できます。':'');
    $('lockPin').value='';
  }catch(err){$('lockError').textContent='認証処理に失敗しました。';console.error(err);}
}
async function enableLock(e){
  e.preventDefault();
  const pin=$('lockNewPin').value,confirmation=$('lockConfirmPin').value;
  if(!/^\d{6,12}$/.test(pin))return toast('PINは数字6〜12桁で入力してください。');
  if(pin!==confirmation)return toast('確認用PINが一致しません。');
  if(!crypto.subtle||!crypto.getRandomValues)return toast('この環境では安全なPIN設定ができません。');
  try{
    const salt=byteHex(crypto.getRandomValues(new Uint8Array(16)));
    const hash=await pinDigest(pin,salt);
    const recoveryCode=byteHex(crypto.getRandomValues(new Uint8Array(12)));
    const recoverySalt=byteHex(crypto.getRandomValues(new Uint8Array(16)));
    const recoveryHash=await pinDigest(recoveryCode,recoverySalt);
    localStorage.setItem(LOCK_KEY,JSON.stringify({salt,hash,iterations:LOCK_ITERATIONS,recoverySalt,recoveryHash}));
    clearUnlockSession();
    showNewRecoveryCode(recoveryCode);
    $('lockNewPin').value='';$('lockConfirmPin').value='';
    updateLockSettings();toast('起動ロックを有効にしました。');
  }catch(err){toast('設定に失敗しました: '+err.message);}
}
async function disableLock(e){
  e.preventDefault();
  const cfg=lockConfig();
  if(!cfg||cfg.invalid)return toast('ロック設定を確認できません。');
  try{
    if(!secureEquals(await pinDigest($('lockDisablePin').value,cfg.salt,cfg.iterations),cfg.hash))return toast('PINが違います。');
    localStorage.removeItem(LOCK_KEY);clearUnlockSession();$('lockDisablePin').value='';
    clearVisibleRecovery();
    updateLockSettings();toast('起動ロックを解除しました。');
  }catch(err){toast('解除に失敗しました。');}
}
async function regenerateRecovery(e){
  e.preventDefault();
  const cfg=lockConfig();
  if(!cfg?.salt||!cfg.hash||!cfg.iterations)return toast('ロック設定が読み込めません。');
  if(Date.now()<unlockDelayUntil)return toast('しばらくしてから再試行してください。');
  try{
    const entered=$('lockRegeneratePin').value;
    const digest=await pinDigest(entered,cfg.salt,cfg.iterations);
    $('lockRegeneratePin').value='';
    if(!secureEquals(digest,cfg.hash)){
      unlockFailures++;
      if(unlockFailures>=5){unlockDelayUntil=Date.now()+30000;unlockFailures=0;}
      return toast('PINが違います。');
    }
    const recoveryCode=byteHex(crypto.getRandomValues(new Uint8Array(12)));
    const recoverySalt=byteHex(crypto.getRandomValues(new Uint8Array(16)));
    const recoveryHash=await pinDigest(recoveryCode,recoverySalt,cfg.iterations);
    localStorage.setItem(LOCK_KEY,JSON.stringify({...cfg,recoverySalt,recoveryHash}));
    unlockFailures=0;unlockDelayUntil=0;
    showNewRecoveryCode(recoveryCode);
    $('lockRecoveryNotice').scrollIntoView({behavior:'smooth',block:'center'});
    toast('復旧コードを再発行しました。必ず控えてください。');
  }catch(err){toast('復旧コードの再発行に失敗しました。');console.error(err);}
}
async function recoverLock(e){
  e.preventDefault();
  const cfg=lockConfig();
  if(!cfg?.recoveryHash||!cfg.recoverySalt)return $('lockError').textContent='復旧コードが設定されていません。';
  if(Date.now()<unlockDelayUntil)return $('lockError').textContent='しばらくしてから再試行してください。';
  const code=$('lockRecoveryInput').value.replace(/[^0-9a-f]/gi,'').toLowerCase();
  try{
    if(!secureEquals(await pinDigest(code,cfg.recoverySalt,cfg.iterations),cfg.recoveryHash)){
      unlockFailures++;
      if(unlockFailures>=5){unlockDelayUntil=Date.now()+30000;unlockFailures=0;}
      $('lockError').textContent='復旧コードが違います。';
      return;
    }
    if(!confirm('起動ロックのみ解除します。家計データは削除されません。よろしいですか？'))return;
    localStorage.removeItem(LOCK_KEY);clearUnlockSession();
    $('lockRecoveryInput').value='';
    $('lockRecoveryForm').classList.add('hidden');
    hideLock();updateLockSettings();toast('起動ロックを解除しました。必要なら新しいPINを設定してください。');
  }catch(err){$('lockError').textContent='復旧処理に失敗しました。';console.error(err);}
}
function setupLock(){
  $('lockUnlockForm').onsubmit=unlockApp;
  $('lockEnableForm').onsubmit=enableLock;
  $('lockDisableForm').onsubmit=disableLock;
  $('lockNowButton').onclick=showLock;
  $('lockRecoveryForm').onsubmit=recoverLock;
  $('lockRegenerateForm').onsubmit=regenerateRecovery;
  $('lockRecoveryAcknowledged').onclick=clearVisibleRecovery;
  $('lockRecoveryToggle').onclick=()=>{const form=$('lockRecoveryForm');form.classList.toggle('hidden');if(!form.classList.contains('hidden'))$('lockRecoveryInput').focus();};
  for(const type of ['pointerdown','keydown']){
    document.addEventListener(type,()=>recordUnlockActivity(),{passive:true});
  }
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancelSwipeAnchor();if(!document.hidden)checkUnlockIdle();});
  window.addEventListener('pageshow',()=>checkUnlockIdle());
  lockIdleTimer=setInterval(checkUnlockIdle,15000);
  updateLockSettings();
  if(lockConfig()){
    if(readUnlockSession()){
      document.body.classList.remove('app-locked');
      $('lockOverlay').classList.add('hidden');
    }else showLock();
  }else clearUnlockSession();
}

// Month-end evidence shared by analysis and rewards.
const R7_FIELDS=['bank','cash','stock','dc','points','rent','income'];
function r7Relevant(tx){return tx.filter(t=>['income','expense','refund','advance_pending','advance_linked'].includes(t.kind));}
function r7Blockers(tx,mode,coverage){
  const relevant=r7Relevant(tx),manual=relevant.filter(t=>t.manualExpenseV1===true&&t.kind==='expense');
  const blockers=[];
  if(manual.some(t=>!t.fundingSource||t.fundingSource==='unknown'))blockers.push('支払元が不明の支出があります');
  if(manual.some(t=>t.fundingSource==='dcard')&&(mode==='dcard'||coverage.checks.some(x=>x.imported)||relevant.some(t=>t.sourceType==='dcard_csv')))blockers.push('dカードの手入力とCSVの重複可能性があります');
  if(relevant.some(t=>t.kind==='advance_pending'))blockers.push('CSV照合待ちの立替があります');
  const unclassified=relevant.some(t=>(t.kind==='refund'||(t.kind==='expense'&&!t.isOtherPersonExpense&&!(t.ownShare!=null&&Number(t.ownShare)===0&&Number(t.advanceShare)>0&&Number(t.advanceShare)===Number(t.amount))))&&(!t.category||t.category==='未分類'));
  return {blockers,unclassified};
}
async function r7Fingerprint(tx,policy){
  // Exact canonical record equality; SHA-256 when secure context is available.
  const canonical=DB.stableStringify({mode:policy.mode,required:policy.required,rows:r7Relevant(tx).slice().sort((a,b)=>String(a.id).localeCompare(String(b.id)))});
  return 'sha256:'+await DB.sha256Text(canonical);
}
async function r7Model(month){
  const profile=profileNormalize((await DB.get('settings',PROFILE_KEY))?.value),stored=await DB.getMonthStatus(month);
  const applied=profile.policies.filter(p=>p.from<=month).at(-1);
  // Historical completed months predating this feature retain their exact old path.
  if(!applied||(stored.completedAt&&!stored.profileCloseV1))return null;
  const policy=profilePolicyAt(profile,month),tx=await A.monthTransactions(month),imports=await DB.getAll('cardImports'),coverage=A.cardCoverage(month,imports),past=month<DB.currentMonth();
  const base=await r7LegacyRecompute(month,false),p=stored.profileCloseV1||{},fingerprint=await r7Fingerprint(tx,policy),proof=p.fingerprint===fingerprint;
  const incomeRows=tx.filter(t=>t.kind==='income'),rentRows=tx.filter(t=>t.kind==='expense'&&t.category==='家賃'&&!t.isOtherPersonExpense&&A.effExpense(t)>0),expenseRows=tx.filter(t=>(t.kind==='expense'&&!t.isOtherPersonExpense&&A.effExpense(t)>0)||t.kind==='refund');
  const income=incomeRows.reduce((s,t)=>s+n(t.amount),0),rent=rentRows.reduce((s,t)=>s+A.effExpense(t),0),expense=expenseRows.reduce((s,t)=>s+(t.kind==='refund'?-n(t.amount):A.effExpense(t)),0);
  const {blockers,unclassified}=r7Blockers(tx,policy.mode,coverage);
  const accounts=(await DB.getAll('accounts')).filter(a=>a.active!==false),points=(await DB.getAll('pointAccounts')).filter(a=>a.active!==false);
  const required=policy.required,items={};
  for(const k of R7_FIELDS){
    if(!required.includes(k))continue;
    if(k==='income'||k==='rent'){items[k]=(k==='income'?incomeRows:rentRows).length>0||proof;continue;}
    // A required bank/asset/point category with no account is not a confirmed zero.
    const list=k==='points'?points:accounts.filter(a=>a.category===k);
    const eligible=[];for(const a of list){if(!a.createdAt||String(a.createdAt).slice(0,7)<=month||['cash-wallet','stock-total','dc-total','dpoint'].includes(a.id)||await DB.get(k==='points'?'pointSnapshots':'assetSnapshots',[month,a.id]))eligible.push(a);}
    items[k]=eligible.length>0&&!!base.completionItems[k];
  }
  if(policy.mode==='manual')items.records=past&&proof;
  else items.dcard=!!stored.completionItems?.dcard;
  const rate=Math.round(Object.values(items).filter(Boolean).length/Object.keys(items).length*100);
  const ready=past&&rate===100&&!blockers.length;
  // Quality is separate from completion.
  const covered=policy.mode==='manual'?past&&proof:coverage.complete;
  const qualified=past&&covered&&!blockers.length&&!unclassified;
  const closed=!!stored.completedAt&&ready&&p.closedFingerprint===fingerprint;
  return {month,policy,stored,items,rate,ready,proof,past,coverage,blockers,unclassified,qualified,covered,fingerprint,income,rent,expense,incomeCount:incomeRows.length,rentCount:rentRows.length,expenseCount:expenseRows.length,completed:closed,changed:!!stored.completedAt&&!closed};
}
const r7LegacyRecompute=recomputeMonthStatus,r7LegacyChecklist=renderChecklist,r7LegacyComplete=completeMonth;
const r7Label=k=>k==='records'?'月の収支登録内容':itemLabel(k);
let r7Busy=false,r7RenderId=0;
async function r7WriteProof(month,expected){
  if(r7Busy)return;r7Busy=true;$('completeMonthButton').disabled=true;if($('r7ConfirmRecords'))$('r7ConfirmRecords').disabled=true;
  try{
    if(!(await flushMonthEndEdits()))return;
    const guard=await DB.householdEvidence(),m=await r7Model(month);if(!m||month!==selectedMonth||!m.past||m.fingerprint!==expected)throw Error('登録内容が変わりました。もう一度確認してください。');
    if(m.blockers.length)throw Error(m.blockers.join('／'));
    if(!confirm('この月の登録内容を確認しましたか？ 未登録の収入・支出がないこと、0円の項目は実際に0円であることを確認してください。'))return;
    const st=await DB.getMonthStatus(month);
    st.profileCloseV1={...(st.profileCloseV1||{}),version:1,fingerprint:m.fingerprint,confirmedAt:DB.now(),mode:m.policy.mode,required:[...m.policy.required]};
    await DB.atomicChanges({monthStatus:[st]}, {}, null, guard);await renderHome();
  }catch(e){toast(e.message);}finally{r7Busy=false;if(selectedMonth===month&&currentScreen==='monthend')await renderChecklist();}
}
async function r7Checklist(){
  const req=++r7RenderId,month=selectedMonth,m=await r7Model(month);
  if(req!==r7RenderId||selectedMonth!==month)return;
  const note=$('r7MonthNote');note.classList.toggle('hidden',!m);
  const btn=$('completeMonthButton');btn.textContent='この月の更新を完了';
  if(!m){await r7LegacyChecklist();return;}
  if(!m.policy.required.includes('bank'))$('monthEndBankPrompt').classList.add('hidden');
  const text=(count,amount)=>count?`${formatYen(amount)}（${count}件）`:m.proof?'0円（確認済）':'未登録（0円とは未確定）';
  note.innerHTML=`<strong>${m.policy.mode==='manual'?'手入力中心':'dカードCSV＋手入力'}・${esc(monthLabel(month))}の適用条件</strong><p class="muted">必須項目以外の残高登録は任意です。月末更新とデータ充足は別の確認です。</p>`;
  $('monthEndProgress').textContent=m.rate+'%';
  const quality=m.qualified?'データ充足条件を確認済み':m.unclassified?'未分類あり・分析判定待ち':'データ充足未確認';
  $('monthEndChecklist').innerHTML=`<div class="r7-summary"><strong>登録済みの月の収支</strong><div>実収入：${esc(text(m.incomeCount,m.income))}</div><div>実支出：${esc(text(m.expenseCount,m.expense))}</div><div>家賃：${esc(text(m.rentCount,m.rent))}</div><p class="muted">未登録と確認済みの0円は別です。登録漏れは自動で保証できません。</p>${m.proof?'<span class="badge">登録内容確認済</span>':`<button id="r7ConfirmRecords" ${r7Busy||!m.past||m.blockers.length?'disabled':''}>この月の登録内容を確認</button>`}${!m.past?'<p class="muted">月が終わってから確認できます。</p>':''}</div>`+
  Object.entries(m.items).map(([k,v])=>`<div class="status-row"><strong>${esc(r7Label(k))}</strong>${k==='dcard'&&!v?'<button id="r7ConfirmCsvCheck">確認済みにする</button>':`<span class="badge">${v?'確認済':'未確認'}</span>`}</div>`).join('')+
  (R7_FIELDS.some(k=>!m.policy.required.includes(k))?`<details><summary>任意の確認項目</summary>${R7_FIELDS.filter(k=>!m.policy.required.includes(k)).map(k=>`<div class="status-row"><span>${esc(r7Label(k))}</span><span class="badge">任意</span></div>`).join('')}</details>`:'')+
  (m.policy.mode==='dcard'?`<p class="muted">月末確認済みでも、暦月を覆う2請求期間の取込が揃うまではデータ充足になりません。<br>暦月を覆う2請求期間：${m.coverage.checks.map(x=>esc(x.paymentMonth)+' '+(x.imported?'取込済':'未取込')).join(' ／ ')}</p>`:'')+
  `<div class="alert ${m.qualified?'':'warn'}"><strong>${esc(quality)}</strong>${m.blockers.map(x=>`<div>${esc(x)}</div>`).join('')}${m.unclassified?'<div>未分類の明細を確認してください。</div>':''}<p class="muted">分析・目標比較・育成報酬の判定に連携します。</p></div>`+
  (m.changed?'<p class="muted">完了後に確認条件が変化しました。過去の完了記録を消さず、再確認を案内します。</p>':m.completed?'<p>この月は更新完了済みです。</p>':m.ready?'<p>全必須項目確認済み。下のボタンで更新を完了してください。</p>':'');
  if($('r7ConfirmRecords'))$('r7ConfirmRecords').onclick=()=>r7WriteProof(month,m.fingerprint);
  if($('r7ConfirmCsvCheck'))$('r7ConfirmCsvCheck').onclick=async()=>{if(r7Busy||selectedMonth!==month)return;r7Busy=true;$('completeMonthButton').disabled=true;try{if(!(await flushMonthEndEdits()))return;if(selectedMonth!==month)return;const guard=await DB.householdEvidence(),st=await DB.getMonthStatus(month);st.completionItems.dcard=true;await DB.atomicChanges({monthStatus:[st]}, {}, null, guard);await renderHome();}catch(e){toast(e.message);}finally{r7Busy=false;if(selectedMonth===month&&currentScreen==='monthend')await renderChecklist();}};
  btn.disabled=r7Busy||!m.ready||m.completed;btn.title=m.ready?'':'必須項目と登録内容を確認してください';if(m.completed)btn.textContent='更新完了済み';
}
async function r7Complete(){
  const month=selectedMonth;if(r7Busy)return;
  const initial=await r7Model(month);if(!initial)return r7LegacyComplete();
  if(r7Busy||selectedMonth!==month)return;r7Busy=true;$('completeMonthButton').disabled=true;try{
    if(!(await flushMonthEndEdits()))return;
    const guard=await DB.householdEvidence(),m=await r7Model(month);if(!m||selectedMonth!==month||!m.ready)return toast('未確認項目があります。');
    if(m.completed)return;
    const st=await DB.getMonthStatus(month);st.profileCloseV1={...(st.profileCloseV1||{}),version:1,mode:m.policy.mode,required:[...m.policy.required],closedFingerprint:m.fingerprint,closedAt:DB.now()};
    st.completedAt=st.completedAt||DB.now();for(const k of R7_FIELDS)if(k in m.items)st.completionItems[k]=m.items[k];st.completionRate=m.rate;await DB.atomicChanges({monthStatus:[st]}, {}, null, guard);toast(`${monthLabel(month)}の更新を完了しました。`);await renderHome();
  }catch(e){toast(e.message);}finally{r7Busy=false;if(selectedMonth===month&&currentScreen==='monthend')await renderChecklist();}
}
// Preserve the original legacy implementation; configured months use a read-only model.
renderChecklist=r7Checklist;completeMonth=r7Complete;
recomputeMonthStatus=async function(month,save=true){const m=await r7Model(month);return m?{...m.stored,completionRate:m.rate,completionItems:m.items,r7:m}:r7LegacyRecompute(month,save);};
HAM.ProfileClose={model:r7Model};
async function init(){
  try{
    const roomDB=await DB.open();await DB.seed();newStartMonth=(await DB.get('settings',NEW_START_KEY))?.value?.month||null;try{HAM.PetRoom?.init(roomDB);}catch(err){console.error("Furniture init failed",err);}await HAM.PetGame.init(showScreen);selectedMonth=DB.currentMonth();$('globalMonth').value=selectedMonth;fillCategorySelect($('cashCategory'));fillMealSelect($('cashMealType'));$('cashDate').value=dateForSelected();$('incomeDate').value=dateForSelected();$('rentDate').value=dateForSelected();$('advanceDate').value=dateForSelected();await renderCashPresets();await renderRentDefaults();bind();const refreshTab=readRefreshTab();setupNavigationHistory(refreshTab);await renderAll();if(refreshTab!=='home')await showScreen(refreshTab,{push:false});else rememberActiveTab('home');await refreshCsvDraftControls();setupLock();document.body.classList.remove('app-booting');if(history.state?.manageMenu){if(document.body.classList.contains('app-locked')){manageMenuDismissed=true;history.back();}else displayManageMenu();}if(currentScreen==='home')HAM.PetGame?.onScreen('home');
    if(location.protocol==='https:'||location.hostname==='localhost') navigator.serviceWorker?.register('service-worker.js',{updateViaCache:'none'}).catch(()=>{});
  }catch(e){console.error(e);document.body.classList.remove('app-booting');document.body.innerHTML=`<main><div class="card"><h1>起動エラー</h1><p>${esc(e.message)}</p></div></main>`;}
}
init();
})(window);
