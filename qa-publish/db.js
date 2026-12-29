(function(global){
  'use strict';
  const HAM=global.HAM=global.HAM||{};
  const APP_VERSION='0.2.94-candidate.1';
  const SCHEMA_VERSION=3; // New completion semantics must not be opened by pre-profile clients.
  const LEGACY_SCHEMA_VERSION=2;
  const DB_NAME='householdAssetManagerDB_v2';
  const DB_VERSION=2; // Version fence; existing stores and indexes are retained.
  const STORES=['meta','settings','accounts','assetSnapshots','transactions','cardImports','paymentPlans','pointAccounts','pointSnapshots','categoryRules','monthStatus'];
  let db=null;

  function reqP(req){return new Promise((resolve,reject)=>{req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});}
  function txP(tx){return new Promise((resolve,reject)=>{tx.oncomplete=()=>resolve();tx.onabort=()=>reject(tx.error||new Error('IndexedDB transaction aborted'));tx.onerror=()=>reject(tx.error||new Error('IndexedDB transaction failed'));});}
  function uid(prefix='id'){return (crypto.randomUUID?crypto.randomUUID():`${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`);}
  function now(){return new Date().toISOString();}
  function ymd(d=new Date()){const x=new Date(d);return `${x.getFullYear()}-${String(x.getMonth()+1).padStart(2,'0')}-${String(x.getDate()).padStart(2,'0')}`;}
  function monthOfDate(s){return String(s||'').slice(0,7);}
  function currentMonth(){return ymd().slice(0,7);}
  function prevMonth(m){const [y,mo]=m.split('-').map(Number);const d=new Date(y,mo-2,1);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}`;}
  function monthEndDate(m){const [y,mo]=m.split('-').map(Number);const d=new Date(y,mo,0);return ymd(d);}
  function stableSortObject(v){if(Array.isArray(v))return v.map(stableSortObject);if(v&&typeof v==='object'){const o={};Object.keys(v).sort().forEach(k=>o[k]=stableSortObject(v[k]));return o;}return v;}
  function stableStringify(v){return JSON.stringify(stableSortObject(v));}
  async function sha256Text(text){if(!crypto.subtle)throw new Error('SHA-256を利用できません。');const buf=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));return [...new Uint8Array(buf)].map(b=>b.toString(16).padStart(2,'0')).join('');}
  async function sha256Bytes(buf){if(!crypto.subtle)throw new Error('SHA-256を利用できません。');const hash=await crypto.subtle.digest('SHA-256',buf);return [...new Uint8Array(hash)].map(b=>b.toString(16).padStart(2,'0')).join('');}

  function open(){return new Promise((resolve,reject)=>{
    const r=indexedDB.open(DB_NAME,DB_VERSION);
    let cancelled=false,upgradeError=null;
    r.onblocked=()=>{cancelled=true;reject(new Error('旧バージョンの画面が開いています。他のタブ・アプリを閉じてから再起動してください。データは削除しないでください。'));};
    r.onupgradeneeded=e=>{
      const d=e.target.result;
      if(cancelled){r.transaction.abort();return;}
      if(!d.objectStoreNames.contains('meta')) d.createObjectStore('meta',{keyPath:'key'});
      if(!d.objectStoreNames.contains('settings')) d.createObjectStore('settings',{keyPath:'key'});
      if(!d.objectStoreNames.contains('accounts')){const s=d.createObjectStore('accounts',{keyPath:'id'});s.createIndex('category','category');s.createIndex('active','active');}
      if(!d.objectStoreNames.contains('assetSnapshots')){const s=d.createObjectStore('assetSnapshots',{keyPath:['month','accountId']});s.createIndex('month','month');s.createIndex('accountId','accountId');}
      if(!d.objectStoreNames.contains('transactions')){const s=d.createObjectStore('transactions',{keyPath:'id'});['date','month','kind','category','merchantNormalized','paymentMethod','sourceImportId','advanceStatus'].forEach(k=>s.createIndex(k,k));s.createIndex('sourceRowKey','sourceRowKey',{unique:true});}
      if(!d.objectStoreNames.contains('cardImports')){const s=d.createObjectStore('cardImports',{keyPath:'id'});s.createIndex('importedAt','importedAt');s.createIndex('fileHash','fileHash',{unique:true});s.createIndex('paymentDate','paymentDate');}
      if(!d.objectStoreNames.contains('paymentPlans')){const s=d.createObjectStore('paymentPlans',{keyPath:'id'});s.createIndex('dueDate','dueDate');s.createIndex('status','status');s.createIndex('type','type');}
      if(!d.objectStoreNames.contains('pointAccounts')){const s=d.createObjectStore('pointAccounts',{keyPath:'id'});s.createIndex('active','active');}
      if(!d.objectStoreNames.contains('pointSnapshots')){const s=d.createObjectStore('pointSnapshots',{keyPath:['month','pointAccountId']});s.createIndex('month','month');s.createIndex('pointAccountId','pointAccountId');}
      if(!d.objectStoreNames.contains('categoryRules')){const s=d.createObjectStore('categoryRules',{keyPath:'id'});s.createIndex('matchType','matchType');s.createIndex('enabled','enabled');}
      if(!d.objectStoreNames.contains('monthStatus')) d.createObjectStore('monthStatus',{keyPath:'month'});
      // Upgrade metadata in the same version-change transaction; never clear finance or reward stores.
      const meta=r.transaction.objectStore('meta'),request=meta.get('app');
      request.onsuccess=()=>{
        const row=request.result;
        if(!row)return; // Empty / historical metadata-less DB: seed handles it.
        if(row.schemaVersion!==LEGACY_SCHEMA_VERSION&&row.schemaVersion!==SCHEMA_VERSION){
          upgradeError=new Error(`schemaVersion ${row.schemaVersion} は未対応です。`);r.transaction.abort();return;
        }
        if(row.schemaVersion===LEGACY_SCHEMA_VERSION)meta.put({...row,schemaVersion:SCHEMA_VERSION,appVersion:APP_VERSION,updatedAt:now()});
      };
    };
    r.onsuccess=()=>{const opened=r.result;if(cancelled){opened.close();return;}db=opened;opened.onversionchange=()=>{opened.close();if(db===opened)db=null;};resolve(db);};
    r.onerror=()=>{if(!cancelled)reject(upgradeError||r.error);};
  });}
  function ensure(){if(!db)throw new Error('DB未初期化');return db;}
  function store(name,mode='readonly'){return ensure().transaction(name,mode).objectStore(name);}
  function get(name,key){return reqP(store(name).get(key));}
  function getAll(name){return reqP(store(name).getAll());}
  function put(name,value,options){
    if(options?.preservePetNames===true&&name==='settings'&&value?.key==='petGameStateV1')return putPetSnapshot(value);
    return writeStore(name,s=>s.put(value));
  }
  // Only ordinary pet snapshots use this guard. Restore, reset and explicit naming keep their original paths.
  // A queued or other-tab snapshot can update affection etc., but cannot rename an existing individual.
  async function putPetSnapshot(row){
    const tx=ensure().transaction('settings','readwrite'),done=txP(tx),s=tx.objectStore('settings');done.catch(()=>{});
    try{
      const stored=await reqP(s.get('petGameStateV1')),raw=stored?.value;
      const names=new Map();
      for(const p of [raw?.activePet,...(Array.isArray(raw?.collection)?raw.collection:[])]){
        if(typeof p?.id==='string'&&typeof p.name==='string'&&p.name===p.name.trim()&&p.name.length>0&&p.name.length<=30)names.set(p.id,p.name);
      }
      const value=JSON.parse(JSON.stringify(row.value));
      if(Number(raw?.version)>=2&&Number(value.version)>=2)value.awards=JSON.parse(JSON.stringify(raw.awards||{}));
      for(const p of [value.activePet,...(Array.isArray(value.collection)?value.collection:[])])if(p&&names.has(p.id))p.name=names.get(p.id);
      s.put({...row,value});
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;return row.key;
  }
  // Report success only after commit. Abort queued writes on synchronous IDB exceptions.
  async function writeTransaction(names,apply){
    const tx=ensure().transaction(names,'readwrite'),done=txP(tx);done.catch(()=>{});
    let result;
    try{result=apply(tx);}catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;return result;
  }
  async function writeStore(name,apply){const request=await writeTransaction(name,tx=>apply(tx.objectStore(name)));return request.result;}
  function del(name,key){return writeStore(name,s=>s.delete(key));}
  function clear(name){return writeStore(name,s=>s.clear());}
  function getAllByIndex(name,indexName,key){return reqP(store(name).index(indexName).getAll(key));}
  function getByIndex(name,indexName,key){return reqP(store(name).index(indexName).get(key));}

  async function bulkPut(name,values){if(!values.length)return;await writeTransaction(name,tx=>{const s=tx.objectStore(name);values.forEach(v=>s.put(v));});}
  async function atomicChanges(puts,deletes={},advanceGuard=null,expectedStores=null){
    const names=[...new Set([...Object.keys(puts),...Object.keys(deletes),...Object.keys(expectedStores||{})])];
    if(!names.length)return;
    for(const name of names)if(!STORES.includes(name))throw new Error('不明な保存先: '+name);
    const tx=ensure().transaction(names,'readwrite'),done=txP(tx);done.catch(()=>{});
    try{
      if(expectedStores){
        for(const [name,expected] of Object.entries(expectedStores)){
          const actual=await reqP(tx.objectStore(name).getAll());
          if(stableStringify(actual)!==stableStringify(expected))throw new Error('他の操作でデータが変更されました。画面を開き直してください。');
        }
      }
      if(advanceGuard){
        const current=await reqP(tx.objectStore('transactions').getAll());
        const matching=advanceImportCandidates(current,advanceGuard.rows);
        if(stableStringify(matching)!==stableStringify(advanceGuard.expected))throw new Error('立替の内容が変更されました。CSV照合候補を再確認してください。');
      }
      for(const name of names){const store=tx.objectStore(name);
        for(const value of (puts[name]||[]))store.put(value);
        for(const key of (deletes[name]||[]))store.delete(key);
      }
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;
  }
  async function readEvidence(names){
    const tx=ensure().transaction(names,'readonly'),done=txP(tx);done.catch(()=>{});
    const rows=await Promise.all(names.map(name=>reqP(tx.objectStore(name).getAll())));await done;
    return Object.fromEntries(names.map((name,i)=>[name,rows[i]]));
  }
  function householdEvidence(){
    return readEvidence(['transactions','monthStatus','settings','cardImports','accounts','assetSnapshots','pointAccounts','pointSnapshots','paymentPlans','categoryRules']);
  }
  function transferBalanceEvidence(){
    return readEvidence(['accounts','assetSnapshots','settings','transactions']);
  }
  // Asset analysis needs a coherent readonly view of only these two stores.
  async function assetTrendEvidence(){
    const names=['accounts','assetSnapshots'];
    const tx=ensure().transaction(names,'readonly'),done=txP(tx);done.catch(()=>{});
    const rows=await Promise.all(names.map(name=>reqP(tx.objectStore(name).getAll())));await done;
    return {accounts:rows[0],assetSnapshots:rows[1]};
  }
  async function commitRewardLedger(expected,owner,awards,normalizeState){
    const row=expected.settings.find(r=>r.key==='petGameStateV1'),raw=row?.value;
    const old=Number(raw?.version)>=2?raw:typeof normalizeState==='function'?normalizeState(raw):null;
    if(!old||Number(old.version)<2||old.activePet?.id!==owner||old.enabled!==true)throw new Error('相棒の状態が変更されました。');
    await atomicChanges({settings:[{...row,value:{...old,awards}}]}, {}, null, expected);
  }
  // A separate settings key survives old petGameStateV1 normalization during rollback.
  const GROWTH_PREFIX='petGrowthStageV1:';
  function validPetGrowth(value){
    return value&&value.version===1&&['baby','teen','adult'].includes(value.stage)&&typeof value.deferred==='boolean'&&
      ['teenAt','adultAt'].every(k=>value[k]===null||(typeof value[k]==='string'&&Number.isFinite(Date.parse(value[k]))));
  }
  async function comparePetGrowth(id,expected,value,minPoints=0){
    if(typeof id!=='string'||!id||!validPetGrowth(value)||!Number.isFinite(minPoints)||minPoints<0)throw new Error('成長設定が不正です。');
    const tx=ensure().transaction('settings','readwrite'),done=txP(tx),s=tx.objectStore('settings'),key=GROWTH_PREFIX+id;
    done.catch(()=>{});
    try{
      const [old,petRow]=await Promise.all([reqP(s.get(key)),reqP(s.get('petGameStateV1'))]);
      const data=petRow?.value;
      const owner=String(data?.activePet?.id||'');
      const legacy=!!data&&!(Number(data.version)>=2)&&id==='legacy-companion'&&!owner;
      if(owner!==id&&!legacy)throw new Error('相棒が変更されました。');
      if(stableStringify(old?.value??null)!==stableStringify(expected??null))throw new Error('他の画面で成長設定が変更されました。');
      const stages=['baby','teen','adult'];
      if(expected&&(!validPetGrowth(expected)||stages.indexOf(value.stage)<stages.indexOf(expected.stage)||stages.indexOf(value.stage)>stages.indexOf(expected.stage)+1))throw new Error('成長段階が不正です。');
      const threshold=expected&&value.stage!==expected.stage?(value.stage==='teen'?250:1000):minPoints;
      const points=Object.values(data?.awards||{}).reduce((sum,a)=>sum+((a?.petId===id||legacy)?Math.max(0,Math.min(1000000,Number(a?.points)||0)):0),0);
      if(points<threshold)throw new Error('成長条件を満たしていません。');
      s.put({key,value});
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;
  }
  // Optional care timestamps are per companion and remain readable after a rollback.
  function validPetCare(v){
    return !!v&&v.version===1&&['lastFedAt','lastSeenAt'].every(k=>Number.isSafeInteger(v[k])&&v[k]>=0&&v[k]<=8640000000000000);
  }
  async function recordPetCare(id,event){
    if(typeof id!=='string'||!id||!['observe','leave','feed'].includes(event))throw Error('お世話の指定が不正です。');
    const tx=ensure().transaction('settings','readwrite'),done=txP(tx),s=tx.objectStore('settings'),key='petCareV1:'+id;
    done.catch(()=>{});
    let result;
    try{
      const [row,petRow]=await Promise.all([reqP(s.get(key)),reqP(s.get('petGameStateV1'))]);
      const p=petRow?.value,legacy=!!p&&!(Number(p.version)>=2)&&id==='legacy-companion'&&!p.activePet?.id;
      if(p?.enabled!==true||(!legacy&&p.activePet?.id!==id))throw Error('相棒が変更されました。');
      if(row&&!validPetCare(row.value))throw Error('お世話の記録形式を確認できません。');
      const at=Date.now(),previous=row?.value||null;
      // Future values after clock correction are treated as now; never cause punitive depletion.
      const value={version:1,lastFedAt:event==='feed'?at:Math.min(previous?.lastFedAt??at,at),lastSeenAt:at};
      if(!previous||value.lastFedAt!==previous.lastFedAt||value.lastSeenAt!==previous.lastSeenAt)s.put({key,value});
      result={previous,value,at};
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;return result;
  }
  // Naming is an atomic, compare-and-update of the existing individual, not a new setting.
  async function comparePetName(id,expected,name,normalizeState){
    if(typeof id!=='string'||!id||typeof expected!=='string'||typeof name!=='string'||name!==name.trim()||!name||name.length>30||typeof normalizeState!=='function')throw new Error('名前が不正です。');
    const tx=ensure().transaction('settings','readwrite'),done=txP(tx),s=tx.objectStore('settings');done.catch(()=>{});
    try{
      const row=await reqP(s.get('petGameStateV1')),raw=row?.value;
      const normalized=normalizeState(raw),pet=normalized?.activePet;
      if(!normalized?.enabled||!pet||pet.id!==id||pet.name!==expected)throw new Error('相棒または名前が変更されました。');
      // Preserve every existing field in v2; use the established normalization only for a legacy individual.
      let value;
      if(Number(raw?.version)>=2){if(raw?.activePet?.id!==id)throw new Error('相棒が変更されました。');value={...raw,activePet:{...raw.activePet,name}};}
      else{value={...normalized,activePet:{...pet,name}};}
      s.put({...row,key:'petGameStateV1',value});
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;
  }
  async function bulkDelete(name,keys){if(!keys.length)return;await writeTransaction(name,tx=>{const s=tx.objectStore(name);keys.forEach(k=>s.delete(k));});}

  const ADVANCE_METHODS=['cash','bank_transfer','dbarai','id','dcard','other'];
  const advanceCardMethod=method=>['dbarai','id','dcard'].includes(method);
  function sameAdvanceCandidate(a,b){
    return a.paymentMethod===b.paymentMethod&&Number(a.amount)===Number(b.amount)&&Math.abs(Date.parse(a.date+'T00:00:00Z')-Date.parse(b.date+'T00:00:00Z'))<=31*86400000;
  }
  function advanceImportCandidates(all,rows){
    return all.filter(t=>t.sourceType==='manual'&&Number(t.advanceShare)>0&&advanceCardMethod(t.paymentMethod)&&!t.linkedCsvTransactionId&&['expense','advance_pending'].includes(t.kind)&&rows.some(r=>r.kind==='expense'&&!r.isOtherPersonExpense&&sameAdvanceCandidate(t,r))).sort((a,b)=>String(a.id).localeCompare(String(b.id)));
  }
  function manualExpenseRevision(t,expected,change,all){
    if(!t||stableStringify(t)!==stableStringify(expected))throw new Error('取引が変更されています。画面を開き直してください。');
    const cash=t.paymentMethod==='cash'&&t.kind==='expense';
    const manualAdvance=['expense','advance_pending'].includes(t.kind)&&t.ownShare!=null&&Number(t.advanceShare)>0;
    if(t.sourceType!=='manual'||t.isOtherPersonExpense||(!cash&&!manualAdvance)||t.advanceRecordId||t.linkedCsvTransactionId)throw new Error('この取引は修正対象外です。');
    const total=Number(t.amount),oldOwn=t.ownShare==null?total:Number(t.ownShare),own=change.own;
    if(!Number.isSafeInteger(total)||total<=0||!Number.isSafeInteger(oldOwn)||oldOwn<0||oldOwn>total||!Number.isSafeInteger(own)||own<0||own>total)throw new Error('自分負担額を確認してください。');
    if(t.ownShare!=null&&Number(t.advanceShare)!==total-oldOwn)throw new Error('既存の立替額に不整合があります。');
    const linked=all.some(x=>x.id!==t.id&&(x.advanceRecordId===t.id||x.linkedCsvTransactionId===t.id||(x.kind==='advance_repayment'&&x.linkedTransactionId===t.id)));
    if(own!==oldOwn&&(!cash||linked))throw new Error('返金・照合済み、または現金以外の立替額は変更できません。');
    const method=change.paymentMethod??t.paymentMethod,methodChanged=method!==t.paymentMethod;
    if(methodChanged){
      if(!ADVANCE_METHODS.includes(method)||linked)throw new Error('返金・照合済みの立替、または不明な支払方法は変更できません。');
      if(own===total&&method!=='cash')throw new Error('通常の非現金支出への変更は対象外です。カード通常明細はCSVから登録してください。');
      if(advanceCardMethod(method)&&all.some(x=>x.sourceType==='dcard_csv'&&x.kind==='expense'&&sameAdvanceCandidate({...t,paymentMethod:method},x)))throw new Error('同じ金額・支払方法の取込済みCSV候補があります。重複防止のため変更を停止しました。既存明細を確認してください。');
    }
    const category=change.category,meal=change.mealType;
    if(!['未分類','食費','日用品','衣料費','交通費','医療','教育費','サブスク','交際費','通信・光熱費','家電','美容費','娯楽費','趣味費','漫画・本','リフレッシュ費','仕送り','洗濯','貸本','家賃','その他'].includes(category)||![null,'breakfast','lunch','dinner','snack','other'].includes(meal))throw new Error('分類を確認してください。');
    const next={...t,category:own>0?category:'未分類',mealType:own>0&&category==='食費'?meal:null};
    if(own===0){if(t.isTemporaryExpense)next.isTemporaryExpense=false;}
    else if(change.isTemporaryExpense!==undefined){const temp=Boolean(change.isTemporaryExpense);if(temp!==Boolean(t.isTemporaryExpense))next.isTemporaryExpense=temp;}
    if(cash&&own!==oldOwn){
      if(own===total){delete next.ownShare;delete next.advanceShare;delete next.advanceStatus;}
      else{next.ownShare=own;next.advanceShare=total-own;next.advanceStatus='unpaid';}
    }
    if(methodChanged){next.paymentMethod=method;next.kind=advanceCardMethod(method)?'advance_pending':'expense';}
    if(stableStringify(next)===stableStringify(t))return null;
    return {...next,updatedAt:now()};
  }
  function manualCashDateRevision(t,expected,date,all){
    if(!t||stableStringify(t)!==stableStringify(expected)||t.kind!=='expense'||t.sourceType!=='manual'||t.paymentMethod!=='cash'||t.ownShare!=null||Number(t.advanceShare)>0||t.advanceRecordId||t.linkedCsvTransactionId||all.some(x=>x.kind==='advance_repayment'&&x.linkedTransactionId===t.id))throw new Error('対象取引が変更されています。画面を開き直してください。');
    const d=new Date(date+'T00:00:00Z');if(!/^\d{4}-\d{2}-\d{2}$/.test(date)||!Number.isFinite(d.getTime())||d.toISOString().slice(0,10)!==date)throw new Error('日付が不正です。');
    return {...t,date,month:monthOfDate(date),updatedAt:now()};
  }
  function advanceRepaymentRevision(t,row,all){
    const valid=t&&['expense','advance_pending','advance_linked'].includes(t.kind)&&!(t.kind==='expense'&&t.advanceRecordId)&&!t.isOtherPersonExpense;
    const paid=all.filter(x=>x.kind==='advance_repayment'&&x.linkedTransactionId===t?.id).reduce((sum,x)=>sum+Number(x.amount),0);
    if(!valid||!Number.isSafeInteger(row.amount)||row.amount<=0||row.kind!=='advance_repayment'||row.paymentMethod!=='cash'||row.linkedTransactionId!==t.id||!Number.isSafeInteger(Number(t.advanceShare))||!Number.isSafeInteger(paid)||row.amount>Number(t.advanceShare)-paid||all.some(x=>x.id===row.id))throw new Error('立替額または返金履歴が変更されています。再確認してください。');
    return row;
  }
  async function editTransactionAtomically(id,revise){
    const tx=ensure().transaction('transactions','readwrite'),done=txP(tx),s=tx.objectStore('transactions');done.catch(()=>{});
    let next;
    try{const [t,all]=await Promise.all([reqP(s.get(id)),reqP(s.getAll())]);next=revise(t,all);if(next)s.put(next);}
    catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;return next;
  }
  function reviseManualExpense(expected,change){return editTransactionAtomically(expected.id,(t,all)=>manualExpenseRevision(t,expected,change,all));}
  function reviseManualCashDate(expected,date){return editTransactionAtomically(expected.id,(t,all)=>manualCashDateRevision(t,expected,date,all));}
  function registerAdvanceRepayment(row){return editTransactionAtomically(row.linkedTransactionId,(t,all)=>advanceRepaymentRevision(t,row,all));}
  async function seed(){
    const m=await get('meta','app');
    if(!m){
      const tx=ensure().transaction(STORES,'readwrite'),done=txP(tx);done.catch(()=>{});
      try{
        const rows=await Promise.all(STORES.map(name=>reqP(tx.objectStore(name).getAll())));
        if(rows.every(r=>!r.length)){
          const at=now(),month=currentMonth(),s=tx.objectStore('settings');
          tx.objectStore('meta').put({key:'app',schemaVersion:SCHEMA_VERSION,appVersion:APP_VERSION,createdAt:at,updatedAt:at});
          s.put({key:'householdProfileV1',value:{version:1,policies:[{from:month,mode:'manual',required:[]}],display:{priority:['食費','日用品'],exclude:[]}}});
          s.put({key:'householdStartV1',value:{month}});s.put({key:'cashPresets',value:[{label:'食費',category:'食費'},{label:'日用品',category:'日用品'},{label:'交通費',category:'交通費'},{label:'その他',category:'未分類'}]});
          s.put({key:'reminderDay',value:10});tx.objectStore('accounts').put({id:'cash-wallet',name:'財布現金',category:'cash',active:true,sortOrder:20,createdAt:at});
        }else if(!rows[0].some(r=>r.key==='app')){tx.objectStore('meta').put({key:'app',schemaVersion:SCHEMA_VERSION,appVersion:APP_VERSION,createdAt:now(),updatedAt:now()});}
      }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}await done;
    }
    else if(m.schemaVersion!==SCHEMA_VERSION) throw new Error(`schemaVersion ${m.schemaVersion} は未対応です。`);
    if(!await get('settings','cashPresets')) await put('settings',{key:'cashPresets',value:defaultCashPresets()});
    if(!await get('settings','reminderDay')) await put('settings',{key:'reminderDay',value:10});
    if(!(await getAll('accounts')).length){await bulkPut('accounts',[
      {id:'cash-wallet',name:'財布現金',category:'cash',active:true,sortOrder:20,createdAt:now()},
      {id:'stock-total',name:'株式',category:'stock',active:true,sortOrder:30,createdAt:now()},
      {id:'dc-total',name:'DC',category:'dc',active:true,sortOrder:40,createdAt:now()}
    ]);}
    if(!(await get('settings','householdStartV1'))&&!(await getAll('pointAccounts')).length) await put('pointAccounts',{id:'dpoint',name:'dポイント',active:true,sortOrder:10,createdAt:now()});
  }

  function defaultCashPresets(){return [
      {label:'コインランドリー',category:'洗濯'},
      {label:'貸本',category:'貸本'},
      {label:'リフレッシュ費',category:'リフレッシュ費'},
      {label:'食費',category:'食費'},
      {label:'その他',category:'未分類'}
    ];}

  async function touchMeta(){const m=await get('meta','app')||{key:'app',createdAt:now()};m.schemaVersion=SCHEMA_VERSION;m.appVersion=APP_VERSION;m.updatedAt=now();await put('meta',m);}

  async function readAllStores(){
    const tx=ensure().transaction(STORES,'readonly'),done=txP(tx);done.catch(()=>{});
    const rows=await Promise.all(STORES.map(name=>reqP(tx.objectStore(name).getAll())));await done;
    return Object.fromEntries(STORES.map((name,i)=>[name,rows[i]]));
  }
  // Separate reference-only setting. Serialize read/modify/write in one IDB transaction.
  async function updateYarikuri(mutator){
    const tx=ensure().transaction('settings','readwrite'),done=txP(tx),s=tx.objectStore('settings');done.catch(()=>{});
    let next;
    try{
      const old=await reqP(s.get('yarikuriV1'));
      next=mutator(old?.value);
      if(next===undefined)next=old?.value;
      else {global.YariStore.validate(next);s.put({key:'yarikuriV1',value:next});}
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;return next;
  }
  // Independent reference-only setting: no changes to schema, stores or finance aggregates.
  const EXTERNAL_REFERENCE_KEY='externalReferenceV1';
  function validateExternalReference(value){
    if(!value||value.version!==1||!Array.isArray(value.datasets))throw new Error('参考資料の保存形式が不正です。');
    if(!global.ExternalReference)throw new Error('参考資料の検証機能を読み込めません。');
    return {version:1,datasets:value.datasets.length?global.ExternalReference.validate({format:'household-reference-v1',datasets:value.datasets}).datasets:[]};
  }
  async function readExternalReference(){
    const row=await get('settings',EXTERNAL_REFERENCE_KEY);
    return row===undefined?[]:validateExternalReference(row.value).datasets;
  }
  async function mutateExternalReference(mutator){
    const tx=ensure().transaction('settings','readwrite'),done=txP(tx),s=tx.objectStore('settings');done.catch(()=>{});
    let next;
    try{
      const row=await reqP(s.get(EXTERNAL_REFERENCE_KEY));
      const old=row===undefined?[]:validateExternalReference(row.value).datasets;
      next=validateExternalReference({version:1,datasets:mutator(old)});
      if(next.datasets.length)s.put({key:EXTERNAL_REFERENCE_KEY,value:next});
      else s.delete(EXTERNAL_REFERENCE_KEY);
    }catch(e){try{tx.abort();}catch(_){}await done.catch(()=>{});throw e;}
    await done;return next.datasets;
  }
  async function mergeExternalReference(pack){
    // Validate before the transaction, then merge against the latest committed state.
    const p=global.ExternalReference.validate(pack);
    return mutateExternalReference(old=>global.ExternalReference.merge(old,p));
  }
  async function deleteExternalReference(id){
    if(typeof id!=='string'||!id)throw new Error('資料を選択してください。');
    return mutateExternalReference(old=>old.filter(d=>d.id!==id));
  }
  async function buildBackup(){
    await touchMeta();
    const stores=await readAllStores();
    const counts={};STORES.forEach(s=>counts[s]=stores[s].length);
    const dataHash=await sha256Text(stableStringify(stores));
    return {format:'household-asset-manager-backup',backupFormatVersion:1,schemaVersion:SCHEMA_VERSION,appVersion:APP_VERSION,exportedAt:now(),stores,counts,integrity:{algorithm:'SHA-256',dataHash}};
  }
  async function validateBackup(p){
    if(!p||p.format!=='household-asset-manager-backup')throw new Error('バックアップ形式が違います。');
    if(p.backupFormatVersion!==1)throw new Error('backupFormatVersionが未対応です。');
    if(p.schemaVersion!==SCHEMA_VERSION&&p.schemaVersion!==LEGACY_SCHEMA_VERSION)throw new Error(`schemaVersion ${p.schemaVersion} は未対応です。`);
    for(const s of STORES) if(!Array.isArray(p.stores?.[s])) throw new Error(`${s} がありません。`);
    for(const s of STORES) if(Number(p.counts?.[s])!==p.stores[s].length) throw new Error(`${s} の件数が一致しません。`);
    const hash=await sha256Text(stableStringify(p.stores));
    if(hash!==p.integrity?.dataHash) throw new Error('バックアップの整合性確認に失敗しました。');
    // All keys emitted by supported app versions are nonempty strings (or pairs of them).
    // A duplicate primary key would otherwise silently overwrite a row during restore.
    const paths={meta:['key'],settings:['key'],accounts:['id'],assetSnapshots:['month','accountId'],transactions:['id'],cardImports:['id'],paymentPlans:['id'],pointAccounts:['id'],pointSnapshots:['month','pointAccountId'],categoryRules:['id'],monthStatus:['month']};
    for(const name of STORES){
      const seen=new Set();
      for(const row of p.stores[name]){
        if(!row||typeof row!=='object'||Array.isArray(row))throw new Error(`${name} のレコード形式が不正です。`);
        const parts=paths[name].map(k=>Object.hasOwn(row,k)?row[k]:undefined);
        if(parts.some(k=>typeof k!=='string'||!k.length))throw new Error(`${name} の主キーが不正です。`);
        const key=JSON.stringify(parts);
        if(seen.has(key))throw new Error(`${name} の主キーが重複しています。`);
        seen.add(key);
      }
    }
    const externalRows=p.stores.settings.filter(row=>row?.key===EXTERNAL_REFERENCE_KEY);
    if(externalRows.length>1)throw new Error('参考資料設定が重複しています。');
    if(externalRows.length)validateExternalReference(externalRows[0].value);
    const growthKeys=new Set();
    for(const row of p.stores.settings){if(typeof row?.key==='string'&&row.key.startsWith(GROWTH_PREFIX)){
      if(row.key.length===GROWTH_PREFIX.length||growthKeys.has(row.key)||!validPetGrowth(row.value))throw new Error('成長設定が不正です。');
      growthKeys.add(row.key);
    }}
    const roomRows=p.stores.settings.filter(row=>row?.key==='petRoomRewardsV1');
    if(roomRows.length>1)throw new Error('家具設定が重複しています。');
    if(roomRows.length&&global.PetRoomStore)global.PetRoomStore.validateSetting(roomRows[0]);
    const yariRows=p.stores.settings.filter(row=>row?.key==='yarikuriV1');
    if(yariRows.length>1)throw new Error('仮やりくり設定が重複しています。');
    if(yariRows.length&&global.YariStore)global.YariStore.validate(yariRows[0].value);
    const pendingRows=p.stores.settings.filter(row=>row?.key==='dcardPendingV1');
    if(pendingRows.length>1)throw new Error('途中CSV設定が重複しています。');
    if(pendingRows.length)global.DCardPendingStore.validate(pendingRows[0].value);
    return true;
  }
  async function replaceAllStores(storesData,expectedSetting=null){
    let guardError;
    try{
      await writeTransaction(STORES,tx=>{
        function replace(){
          for(const name of STORES){
            const store=tx.objectStore(name);
            store.clear();
            for(const row of storesData[name])store.put(row);
          }
        }
        if(!expectedSetting){replace();return;}
        const request=tx.objectStore('settings').get(expectedSetting.key);
        request.onsuccess=()=>{
          try{
            if(stableStringify(request.result??null)!==stableStringify(expectedSetting.row)){
              const error=new Error('お金の移動の履歴が変更されました。復元内容を確認し直してください。');
              error.code='STALE_RESTORE';
              throw error;
            }
            replace();
          }catch(error){
            guardError=error;
            tx.abort();
          }
        };
      });
    }catch(error){throw guardError??error;}
  }
  async function restoreBackup(payload,{expectedSetting=null}={}){
    await validateBackup(payload);
    const previous=payload.stores.meta.find(row=>row?.key==='app');
    const meta={...(previous||{key:'app',createdAt:now()}),schemaVersion:SCHEMA_VERSION,appVersion:APP_VERSION,updatedAt:now()};
    await replaceAllStores({...payload.stores,meta:[...payload.stores.meta.filter(row=>row?.key!=='app'),meta]},expectedSetting);
  }

  async function latestSnapshot(accountId,upToMonth){const all=await getAllByIndex('assetSnapshots','accountId',accountId);return all.filter(x=>!upToMonth||x.month<=upToMonth).sort((a,b)=>b.month.localeCompare(a.month))[0]||null;}
  async function latestPointSnapshot(pointAccountId,upToMonth){const all=await getAllByIndex('pointSnapshots','pointAccountId',pointAccountId);return all.filter(x=>!upToMonth||x.month<=upToMonth).sort((a,b)=>b.month.localeCompare(a.month))[0]||null;}
  async function getMonthStatus(month){return await get('monthStatus',month)||{month,completionItems:{dcard:false,bank:false,cash:false,stock:false,dc:false,points:false,rent:false,income:false},completionRate:0,createdAt:now()};}
  async function saveMonthStatus(status){const vals=Object.values(status.completionItems||{});status.completionRate=vals.length?Math.round(vals.filter(Boolean).length/vals.length*100):0;status.updatedAt=now();await put('monthStatus',status);return status;}

  HAM.DB={APP_VERSION,SCHEMA_VERSION,DB_NAME,STORES,open,seed,defaultCashPresets,get,getAll,put,del,clear,getAllByIndex,getByIndex,bulkPut,bulkDelete,atomicChanges,updateYarikuri,householdEvidence,transferBalanceEvidence,assetTrendEvidence,commitRewardLedger,comparePetGrowth,comparePetName,recordPetCare,validPetCare,reviseManualExpense,reviseManualCashDate,registerAdvanceRepayment,advanceImportCandidates,validPetGrowth,uid,now,ymd,currentMonth,prevMonth,monthEndDate,monthOfDate,sha256Text,sha256Bytes,stableStringify,buildBackup,validateBackup,restoreBackup,readAllStores,latestSnapshot,latestPointSnapshot,getMonthStatus,saveMonthStatus,touchMeta,readExternalReference,mergeExternalReference,deleteExternalReference};
})(window);
