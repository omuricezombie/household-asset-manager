/* Optional local-only pet game. Never mutates transactions or finance calculations. */
(function(global){
  'use strict';
  const HAM=global.HAM, DB=HAM.DB, A=HAM.Analysis;
  const KEY='petGameStateV1', DAILY_CAP=10, MATURITY_LEVEL=6;
  let growthOwner=null,growthRecord=null,growthReady=false,growthError='',growthBusy=false,growthOpen=false,growthSignature='';
  const GROWTH_PREFIX='petGrowthStageV1:',STAGE_NAMES={baby:'幼体',teen:'中間体',adult:'成体'};
  let starterPreviewFacing='front'; // local UI-only control; never written to settings
  const PET_TYPES=[{id:'animal',label:'動物風',hint:'人なつっこい小動物'},{id:'fantasy',label:'架空の生き物',hint:'不思議な耳と小さな翼'},{id:'fairy',label:'妖精風',hint:'羽と光をまとった子'},{id:'yokai',label:'妖怪',hint:'少し不思議で愛嬌たっぷり'},{id:'dino',label:'恐竜',hint:'小さなトゲと大きなしっぽ'}];
  const CATEGORY_LIST=['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本','リフレッシュ費','交際費','洗濯','貸本','家電','医療','教育費','仕送り','家賃','その他'];
  const DEFAULT_CATEGORIES=['食費','日用品','衣料費','交通費','通信・光熱費','サブスク','美容費','娯楽費','趣味費','漫画・本','リフレッシュ費','交際費','洗濯','貸本'];
  const LEVEL_THRESHOLDS=[0,100,250,450,700,1000,1400,1900,2500,3200,4000,5000];
  const ACTIONS=[
    {id:'pet',label:'なでる',icon:'♡',level:1,type:'pet',gain:2,reply:'うれしそうに目を細めた！'},
    {id:'feed',label:'ごはん',icon:'●',level:1,type:'food',gain:2,reply:'おいしそうにもぐもぐしている。'},
    {id:'rest',label:'見守る',icon:'☾',level:1,type:'calm',gain:1,reply:'安心したように、のんびりしている。'},
    {id:'brush',label:'お手入れ',icon:'✧',level:2,type:'pet',gain:2,reply:'きれいにお手入れできた！'},
    {id:'ball',label:'ボール',icon:'◯',level:2,type:'play',gain:3,reply:'ボールを追いかけて跳ね回った！'},
    {id:'snack',label:'おやつ',icon:'✿',level:3,type:'food',gain:2,reply:'おやつに大喜び！'},
    {id:'dance',label:'ダンス',icon:'♪',level:4,type:'play',gain:3,reply:'くるくる踊ってみせてくれた！'},
    {id:'hide',label:'かくれんぼ',icon:'?',level:5,type:'play',gain:3,reply:'見つけた！ ちょっと得意げ。'},
    {id:'blanket',label:'おふとん',icon:'☁',level:5,type:'calm',gain:1,reply:'ふかふかのおふとんで、うとうと。'},
    {id:'feast',label:'ごちそう',icon:'★',level:6,type:'food',gain:2,reply:'特別なごちそうを味わっている。'},
    {id:'fruit',label:'くだもの',icon:'♧',level:1,type:'food',gain:2,categories:['食費'],reply:'旬のくだものを食べてごきげん！'},
    {id:'storybook',label:'絵本遊び',icon:'▣',level:1,type:'calm',gain:2,categories:['趣味費','漫画・本','娯楽費'],reply:'物語に夢中になっている。'}
  ];
  let state=null, navigate=null, current='home', mood='idle', redrawBusy=false, rerender=false;
  let visitTimer=null, lastVisit=0, actionTimer=null, facingTimer=null, faceStep=0, saveChain=Promise.resolve(), initialized=false;
  let dataReplacing=false, dataEpoch=0;
  let renameOwner=null, renamePending=null;
  let visualAction='', actionSequence=0, teenAction='', teenActionStarted=0; // transient rendering only; never persisted
  let snackPhase='', snackTimer=null; // transient animal:baby snack rendering only; never persisted
  function clearSnackPhase(){clearTimeout(snackTimer);snackTimer=null;snackPhase='';}
  function snackSupportedFor(id,pet=active(),stage=pet?petStage(pet):null){return id==='snack'&&pet?.type==='animal'&&stage==='baby';}
  let sbPhase='', sbTimer=null, sbPageTimer=null; // transient animal:baby storybook rendering only; never persisted
  function clearStorybookPhase(){clearTimeout(sbTimer);clearTimeout(sbPageTimer);sbTimer=null;sbPageTimer=null;sbPhase='';}
  function storybookSupportedFor(id,pet=active(),stage=pet?petStage(pet):null){return id==='storybook'&&pet?.type==='animal'&&stage==='baby';}
  let hidePhase='', hideTimers=[];
  function clearHidePhase(){hideTimers.forEach(clearTimeout);hideTimers=[];hidePhase='';}
  // R3 blanket interaction state only; no persistence or separate sleep controller.
  let blanketPhase='', blanketTimers=[], blanketStartedAt=0;
  function clearBlanketPhase(){blanketTimers.forEach(clearTimeout);blanketTimers=[];blanketPhase='';blanketStartedAt=0;}
  let dancePhase='', danceTimer=null, danceHopTimer=null; // transient animal:baby dance rendering only; never persisted
  function clearDancePhase(){clearTimeout(danceTimer);clearTimeout(danceHopTimer);danceTimer=null;danceHopTimer=null;dancePhase='';}
  function danceSupportedFor(id,pet=active(),stage=pet?petStage(pet):null){return id==='dance'&&pet?.type==='animal'&&stage==='baby';}
  const MEAL_R2_PROPS={
    feed:{svg:'<g stroke="#8c4b37" stroke-width="1.1"><path fill="#fff0ce" d="M15 15l4 4c3-1 5 2 3 3s-3 0-3-1c-2 2-4 0-3-2l-4-3z"/><path fill="#c57853" d="M5 3c-5 4-3 11 1 14 5 3 11-1 12-6S12-1 5 3z"/><path fill="none" stroke="#f5b794" d="M5 8q1-4 5-4"/></g>',view:'0 0 24 24',bites:3,happyMs:950},
    snack:{svg:"<g stroke='#9b5c34' stroke-width='1.2' stroke-linejoin='round'><path fill='#f5c678' d='M12 3.2c1.6 0 2.7 1.3 3.3 2.5 1.3-.3 2.9.2 3.5 1.6.6 1.3-.1 2.8-1 3.7.9.9 1.6 2.4 1 3.7-.6 1.4-2.2 1.9-3.5 1.6-.6 1.2-1.7 2.5-3.3 2.5s-2.7-1.3-3.3-2.5c-1.3.3-2.9-.2-3.5-1.6-.6-1.3.1-2.8 1-3.7-.9-.9-1.6-2.4-1-3.7.6-1.4 2.2-1.9 3.5-1.6.6-1.2 1.7-2.5 3.3-2.5z'/><circle cx='12' cy='12' r='3.4' fill='#eb88a4' stroke='#a64c6a' stroke-width='1'/><circle cx='10.9' cy='10.9' r='1' fill='#ffd4e2' stroke='none'/></g>",view:'0 0 24 24',bites:2,happyMs:1050},
    fruit:{svg:'<path d="M16 9C5 1 0 15 7 25Q12 32 16 27Q23 32 28 22C34 8 23 3 16 9Z" fill="#d85b53" stroke="#963e36" stroke-width="1.3"/><path d="M16 10Q14 5 18 2" fill="none" stroke="#795238" stroke-width="2"/><path d="M17 6Q20 0 27 3Q24 10 17 6" fill="#79a45c"/><path d="M8 13Q6 17 9 20" fill="none" stroke="#f8b6a6" stroke-width="2" stroke-linecap="round"/>',view:'0 0 32 32',bites:3,happyMs:950},
    feast:{svg:'<g class="feast-plate"><ellipse cx="16" cy="22.5" rx="14.5" ry="7.2" fill="#fffdf8" stroke="#c99c58" stroke-width="1.4"/><ellipse cx="16" cy="22" rx="11.2" ry="4.9" fill="#f7eed9" stroke="#e2cca0" stroke-width="0.9"/></g><g class="feast-food"><g data-feast-part="1" stroke="#8a442c" stroke-width="0.9"><ellipse cx="11.2" cy="17.2" rx="4.4" ry="3.2" fill="#d97448"/><path d="M8.8 16.3q2-1.4 4.4-.5" fill="none" stroke="#f7c786" stroke-width="1.1" stroke-linecap="round"/></g><g data-feast-part="2" stroke="#4f7c3b" stroke-width="0.9"><circle cx="20.2" cy="16.2" r="2.6" fill="#74a857"/><circle cx="22.5" cy="17.5" r="2.1" fill="#88bc69"/><polygon points="18.2,13.2 19,14.8 20.8,14.8 19.4,15.8 19.9,17.4 18.2,16.4 16.5,17.4 17,15.8 15.6,14.8 17.4,14.8" fill="#f49342" stroke="#b95f1e" stroke-width="0.7"/></g><g data-feast-part="3" stroke="#9e7a2c" stroke-width="0.9"><rect x="7.5" y="19.5" width="6.4" height="4.4" rx="1.6" fill="#f8e27d"/><path d="M9.2 21.6h3" stroke="#fff7c9" stroke-width="1" stroke-linecap="round"/></g><g data-feast-part="4" stroke="#9e394a" stroke-width="0.9"><path d="M18.2 22.8c0-2.1 1.6-3.6 3.5-3.6s3.5 1.5 3.5 3.6c0 1.4-1.5 2.4-3.5 2.4s-3.5-1-3.5-2.4z" fill="#e05a6d"/><ellipse cx="21.7" cy="19.7" rx="2.1" ry="1.1" fill="#fff3d6" stroke="#d4b37f" stroke-width="0.7"/><circle cx="21.7" cy="18.8" r="1.1" fill="#e5485b" stroke="#9e394a" stroke-width="0.6"/></g></g>',view:'0 0 32 32',bites:4,happyMs:1650}
  };
  let mealPhase='', mealTimer=null; // transient animal:baby meal rendering only; never persisted
  function clearMealPhase(){clearTimeout(mealTimer);mealTimer=null;mealPhase='';const host=$('petAvatar')?.querySelector('.pet-art-front .pet-care-meal');if(host)host.innerHTML='';}
  function mealSupportedFor(id,pet=active(),stage=pet?petStage(pet):null){return Object.hasOwn(MEAL_R2_PROPS,id)&&pet?.type==='animal'&&stage==='baby';}
  function renderMealProp(id){
    const spec=MEAL_R2_PROPS[id],host=$('petAvatar')?.querySelector('.pet-art-front .pet-care-meal');
    if(!spec||!host)return;
    host.innerHTML='<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+spec.view+'" aria-hidden="true"><defs><mask id="petMealBiteMask" maskUnits="userSpaceOnUse" x="0" y="0" width="32" height="32"><rect width="32" height="32" fill="white"/><g class="pet-meal-holes" fill="black"></g></mask></defs><g class="pet-meal-shape">'+spec.svg+'</g></svg>';
    const shape=host.querySelector('.pet-meal-shape');
    if(!shape)return;
    if(id==='feed'){const paths=shape.querySelectorAll('path');if(paths[1])paths[1].setAttribute('mask','url(#petMealBiteMask)');if(paths[2])paths[2].setAttribute('mask','url(#petMealBiteMask)');}
    else if(id==='feast'){const food=shape.querySelector('.feast-food');if(food)food.setAttribute('mask','url(#petMealBiteMask)');}
    else shape.setAttribute('mask','url(#petMealBiteMask)');
  }
  function applyMealBite(id,biteIndex){
    const spec=MEAL_R2_PROPS[id],host=$('petAvatar')?.querySelector('.pet-art-front .pet-care-meal');
    if(!spec||!host)return;
    const holes=host.querySelector('.pet-meal-holes'),shape=host.querySelector('.pet-meal-shape');
    if(!holes||!shape)return;
    if(id==='feast'){
      const feastHoles=[[11,17,5],[20,16,5.5],[11,22,5],[21,22,5]];
      holes.innerHTML=feastHoles.slice(0,biteIndex).map(([cx,cy,r])=>'<circle cx="'+cx+'" cy="'+cy+'" r="'+r+'"/>').join('');
      const part=shape.querySelector('[data-feast-part="'+biteIndex+'"]');
      if(part)part.style.display='none';
      if(biteIndex>=spec.bites){const food=shape.querySelector('.feast-food');if(food)food.style.visibility='hidden';}
      return;
    }
    const scale=id==='fruit'?1.333:1;
    holes.innerHTML=Array.from({length:biteIndex},(_,j)=>'<circle cx="'+((id==='snack'?7+j*5:5+j*5)*scale)+'" cy="'+((id==='snack'?8+j*3:5+j*3)*scale)+'" r="'+((id==='snack'?8+j*2:6+j*2)*scale)+'"/>').join('');
    if(biteIndex>=spec.bites){
      if(id==='feed'){const paths=shape.querySelectorAll('path');if(paths[1])paths[1].style.display='none';if(paths[2])paths[2].style.display='none';}
      else shape.style.visibility='hidden';
    }
  }
  let homePosition=null, adultReturn=null;
  function rememberAdultFacing(){if(!adultLive()||adultReturn?.owner===active()?.id)return;const host=current==='home'?$('petVisitor'):$('petAvatar');adultReturn={owner:active()?.id,direction:host?.querySelector('.pet-character')?.dataset.facing||facing()};}
  function restoreAdultFacing(){const saved=adultReturn;adultReturn=null;if(!saved||!adultLive()||saved.owner!==active()?.id)return;const d=saved.direction;faceStep=Math.max(0,FACING.indexOf(d));for(const host of [$('petAvatar'),$('petVisitor')]){const ch=host?.querySelector('.pet-character'),art=ch?.querySelector('.pet-illustration');if(ch?.dataset.type===active()?.type&&ch.dataset.growth==='adult'&&art){changeTeenFacing(art,d);ch.dataset.facing=d;}}}
  // One transient sleep state shared by Home and the room. Never persisted.
  let sleepController=null,sleepOwner=null,sleepStage=null,sleepState='',sleepPaused=false,sleepQueued=null,mealSleepOwner=null;
  // Care is presentation only. It is serialized separately from the existing affection/reward save.
  let careOwner=null,careRecord=null,carePresent=false,careTimer=null,careChain=Promise.resolve(),careGeneration=0,careArrival='',careWelcomeTimer=null,careLastBand='',careError=false;
  const CARE_HOUR=3600000;
  function fullness(record,now=Date.now()){
    if(!record||!Number.isFinite(record.lastFedAt))return null;
    const h=Math.max(0,(now-record.lastFedAt)/CARE_HOUR);
    return Math.max(0,h<=8?100-h*50/8:50-(h-8)*50/6);
  }
  function careBand(record=careRecord,now=Date.now()){
    const f=fullness(record,now);return f===null?'':f<=30?'hungry':f<=60?'appetite':'full';
  }
  function careVisible(){return !dataReplacing&&state?.enabled&&active()&&sleepVisible()&&!document.hidden&&!document.body.classList.contains('app-locked')&&!document.body.classList.contains('app-booting');}
  function careForPet(){return careOwner===active()?.id?careRecord:null;}
  function careHungry(){let b=careBand(careForPet());return b==='appetite'||b==='hungry';}
  function stopCareTimer(){if(careTimer!==null)clearInterval(careTimer);careTimer=null;}
  function cancelArrival(){clearTimeout(careWelcomeTimer);careWelcomeTimer=null;careArrival='';}
  function resetCare(){stopCareTimer();cancelArrival();careGeneration++;careOwner=null;careRecord=null;carePresent=false;careLastBand='';careError=false;}
  function paintCare(){
    const record=careForPet(),f=fullness(record),band=careBand(record);
    const label=$('petFullnessText'),bar=$('petFullness');
    if(label)label.textContent=f===null?(careError?'確認できません':'確認中'):Math.round(f)+'%';
    if(bar){bar.value=f??0;bar.hidden=f===null;}
    for(const host of [$('petAvatar'),$('petVisitor')]){
      const ch=host?.querySelector('.pet-character');if(!ch)continue;
      if(record&&mood==='idle'&&!sleepState&&!careArrival&&careHungry()&&ch.dataset.growth==='baby')ch.dataset.careFace='hungry';else delete ch.dataset.careFace;
      if(careArrival)ch.dataset.careArrival=careArrival;else delete ch.dataset.careArrival;
    }
  }
  function refreshCare(){
    const band=careBand(careForPet());
    if(band!==careLastBand){careLastBand=band;paintCharacter();paintHomeSleep();if(mood==='idle')speak(moodMessage());}
    else paintCare();
  }
  function writeCare(event,owner=careOwner){
    if(!DB.recordPetCare||!owner)return Promise.resolve(null);
    const generation=careGeneration,epoch=dataEpoch;
    const job=careChain.catch(()=>{}).then(()=>DB.recordPetCare(owner,event));
    careChain=job.catch(e=>{console.warn('お世話タイムスタンプの保存失敗',e.message);return null;});
    return careChain.then(result=>{
      if(generation!==careGeneration||epoch!==dataEpoch||dataReplacing||careOwner!==owner||active()?.id!==owner)return null;
      careError=!result;careRecord=result?.value||null;
      if(careVisible())refreshCare();
      return result;
    });
  }
  function startReunion(){
    if(!careVisible()||mood!=='idle'||!carePresent)return;
    clearSleep();syncSleep();
    if(sleepController){careArrival='sleep';sleepController.reunionSleep();}
  }
  function syncCarePresence(){
    // Historic QA doubles without the optional API retain the old behavior.
    if(!DB.recordPetCare)return;
    const owner=active()?.id||null;
    if(owner!==careOwner){resetCare();careOwner=owner;}
    if(!careVisible()){
      if(carePresent){carePresent=false;stopCareTimer();if(!dataReplacing&&state?.enabled&&owner)void writeCare('leave',owner);}
      if(careArrival==='welcome')cancelArrival();
      return;
    }
    if(carePresent)return;
    carePresent=true;
    void writeCare('observe',owner).then(result=>{
      if(result?.previous&&carePresent&&careVisible()&&careOwner===owner&&result.at-result.previous.lastSeenAt>=24*CARE_HOUR)startReunion();
    });
    // No background timer. Visible repaint each minute, save a recovery checkpoint only every 5 min.
    careTimer=setInterval(()=>{
      if(!careVisible()){syncCarePresence();return;}
      refreshCare();
      if(!careRecord||Date.now()-careRecord.lastSeenAt>=5*60000)void writeCare('observe',owner);
    },60000);
  }
  function adultAnimal(stage=petStage(),pet=active()){return stage==='adult'&&pet?.type==='animal';}
  function adultLive(stage=petStage(),pet=active()){return stage==='adult'&&(adultAnimal(stage,pet)||!!HAM.AdultFourArt?.SPECIES[pet?.type]);}
  function liveStage(stage=petStage(),pet=active()){return stage==='teen'||adultLive(stage,pet);}
  function animatedStage(stage=petStage(),pet=active()){return stage==='baby'||liveStage(stage,pet);}
  function refreshTeen(){
    const host=current==='pet'?$('petAvatar'):current==='home'?$('petVisitor'):null;
    const ch=host?.querySelector('.pet-character');
    if(dataReplacing||!state?.enabled||!active()||!liveStage()||ch?.dataset.growth!==petStage()||ch?.dataset.type!==active().type||document.hidden||document.body.classList.contains('app-locked')){HAM.PetTeen?.stop();HAM.PetAdultAnimal?.stop();HAM.PetAdultFour?.stop();return;}
    const getState=()=>{const travelling=current==='pet'&&!!host.dataset.furnTravel;return {action:!travelling&&current==='pet'&&mood!=='idle'?teenAction:'',started:teenActionStarted,sequence:actionSequence,sleep:!travelling&&sleepState?sleepController?.snapshot():null,held:!!document.querySelector('#petVisitor.pet-home-held'),travelling,bond30Equipped:bond30ActiveFor(active(),petStage(),null)};};
    if(adultAnimal()){HAM.PetTeen?.stop();HAM.PetAdultFour?.stop();HAM.PetAdultAnimal?.update(ch,getState);}
    else if(adultLive()){HAM.PetTeen?.stop();HAM.PetAdultAnimal?.stop();HAM.PetAdultFour?.update(ch,getState);}
    else {HAM.PetAdultAnimal?.stop();HAM.PetAdultFour?.stop();HAM.PetTeen?.update(ch,getState);}
  }
  function sleepEligible(){return !dataReplacing&&state?.enabled&&active()&&animatedStage();}
  function sleepVisible(){return ['home','pet'].includes(current);}
  function clearSleep(){
    cancelArrival();sleepController?.dispose();sleepController=null;sleepOwner=null;sleepStage=null;sleepState='';sleepPaused=false;sleepQueued=null;
    for(const host of [$('petAvatar'),$('petVisitor')]){
      const ch=host?.querySelector('.pet-character');
      if(ch){delete ch.dataset.sleepState;delete ch.dataset.paused;}
    }
    syncBond30Dom();
    updateHomeLabel();
  }
  function sleepBlocked(){return !sleepVisible()||document.hidden||document.body.classList.contains('app-locked')||!!document.querySelector('#petVisitor.pet-home-held');}
  function syncSleep(){
    syncCarePresence();
    if(current==='home'&&!dataReplacing&&state?.enabled&&active()&&!document.hidden&&!document.body.classList.contains('app-locked')){const visitor=$('petVisitor');if(visitor&&visitor.querySelector('.pet-character')?.dataset.growth!==petStage())maybeVisit('home');}
    if(!sleepEligible()||mood!=='idle'){clearSleep();refreshTeen();return;}
    if(sleepOwner!==active().id||sleepStage!==petStage())clearSleep();
    if(current==='home'&&!document.hidden&&!document.body.classList.contains('app-locked')&&!$('petVisitor'))maybeVisit('home');
    if(!sleepController){
      if(sleepBlocked()){refreshTeen();return;}
      sleepOwner=active().id;sleepStage=petStage();
      sleepController=createSleepController({short:false,onChange:showSleep,idleScale:()=>{const p=active(),afterMeal=!!p&&mealSleepOwner===p.id;mealSleepOwner=null;return bondIdleScale(p,afterMeal);},canBedSequence:()=>window.__furnCanBedSequence?.()===true,isBedMoving:()=>HAM.PetRoom?.moving()===true});
    }
    if(sleepBlocked())sleepController.pause();else sleepController.resume();
    refreshTeen();
  }
  function showSleep(snapshot){
    if(!sleepEligible()||mood!=='idle'){clearSleep();return;}
    const previous=sleepState;
    if(!previous&&snapshot.state==='drowsy')rememberAdultFacing();
    const roomChar=$('petAvatar')?.querySelector('.pet-character');
    const phase=snapshot.bedPhase||'';
    if(roomChar&&phase==='second'&&roomChar.dataset.furnSleepPhase!=='second'){delete roomChar.dataset.sleepState;void roomChar.offsetWidth;for(const node of roomChar.querySelectorAll('span'))void getComputedStyle(node).animationName;}
    if(roomChar)roomChar.dataset.furnSleepPhase=phase;
    sleepState=['drowsy','sleep','wake'].includes(snapshot.state)?snapshot.state:'';
    sleepPaused=snapshot.paused;
    if(sleepState)faceStep=0;else if(previous)restoreAdultFacing();
    if(previous==='wake'&&!sleepState&&careArrival==='sleep'){
      if(sleepQueued)cancelArrival();
      else{
        careArrival='welcome';
        careWelcomeTimer=setTimeout(()=>{cancelArrival();paintCharacter();paintHomeSleep();if(mood==='idle')speak(moodMessage());},900);
      }
    }
    if(previous!==sleepState||sleepState){paintCharacter();paintHomeSleep();speak(moodMessage());}
    window.__furnSleepChanged?.();
    if(previous==='wake'&&!sleepState&&sleepQueued){
      const id=sleepQueued;sleepQueued=null;
      // Existing interaction remains the only path to affection/traits/save.
      if(current==='pet'&&!sleepBlocked())void interact(id);
    }
  }
  function touchCompanion(){
    if(sleepState){sleepQueued=null;sleepController?.wakeOnly();return;}
    void interact('pet');
  }
  const $=id=>document.getElementById(id);
  const safeText=v=>String(v==null?'':v).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const thisDay=()=>DB.ymd();
  function fresh(){
    return {version:2,enabled:false,startedMonth:null,activePet:null,collection:[],
      awards:{},categories:DEFAULT_CATEGORIES.slice()};
  }
  function newPet(type){
    if(!PET_TYPES.some(x=>x.id===type))throw new Error('不明なキャラクタータイプ');
    return {id:DB.uid?DB.uid('pet'):'pet-'+Date.now()+'-'+Math.random().toString(36).slice(2),
      type,name:PET_TYPES.find(x=>x.id===type).label+'の相棒',
      startedMonth:DB.currentMonth(),bornAt:DB.now(),affection:0,
      traits:{pet:0,food:0,play:0,calm:0},
      daily:{date:'',used:0,traitsUsed:0},lastAction:null};
  }
  const cap=(value,max)=>Math.max(0,Math.min(max,Number(value)||0));
  function normalizePet(p){
    if(!p||typeof p!=='object')return null;
    const type=PET_TYPES.some(x=>x.id===p.type)?p.type:'fantasy';
    const traits={pet:0,food:0,play:0,calm:0};
    for(const k of Object.keys(traits))traits[k]=cap(p.traits?.[k],10000);
    return {id:String(p.id||('pet-'+Date.now())),type,
      name:String(p.name||PET_TYPES.find(x=>x.id===type).label+'の相棒').slice(0,30),
      startedMonth:/^\d{4}-\d{2}$/.test(String(p.startedMonth||''))?p.startedMonth:DB.currentMonth(),
      bornAt:typeof p.bornAt==='string'?p.bornAt:'',affection:cap(p.affection,100),traits,
      daily:{date:String(p.daily?.date||''),used:cap(p.daily?.used,DAILY_CAP),
        traitsUsed:cap(p.daily?.traitsUsed,12)},lastAction:typeof p.lastAction==='string'?p.lastAction:null};
  }
  function normalize(value){
    const s=fresh();
    if(!value||typeof value!=='object')return s;
    s.enabled=value.enabled===true;
    if(/^\d{4}-\d{2}$/.test(String(value.startedMonth||'')))s.startedMonth=value.startedMonth;
    if(Array.isArray(value.categories))s.categories=[...new Set(value.categories.filter(x=>CATEGORY_LIST.includes(x)))];
    if(value.awards&&typeof value.awards==='object'&&!Array.isArray(value.awards)){
      for(const [k,v] of Object.entries(value.awards)){
        if(!/^\d{4}-\d{2}$/.test(k)||!v||typeof v!=='object')continue;
        const items=Array.isArray(v.items)?v.items.filter(x=>x&&CATEGORY_LIST.includes(x.category)).map(x=>({
          category:x.category,points:cap(x.points,100000),
          target:cap(x.target,1000000000),best:cap(x.best==null?x.target:x.best,1000000000),
          kind:x.kind==='maintain'?'maintain':'new'
        })):[];
        s.awards[k]={points:cap(v.points,1000000),bonus:cap(v.bonus,1000000),
          items,earnedAt:String(v.earnedAt||''),petId:typeof v.petId==='string'?v.petId:null};
      }
    }
    if(Number(value.version)>=2){
      s.activePet=normalizePet(value.activePet);
      s.collection=Array.isArray(value.collection)?value.collection.filter(x=>x&&typeof x==='object'&&PET_TYPES.some(t=>t.id===x.type)).map(x=>({
        ...normalizePet(x),earnedPoints:cap(x.earnedPoints,100000000),
        finalLevel:cap(x.finalLevel,1000),completedAt:String(x.completedAt||''),
        finalPersonality:String(x.finalPersonality||'')
      })):[];
    }else{
      // Preserve the actual candidate.1-3 companion and its awarded points.
      if(s.startedMonth||cap(value.affection,100)>0||Object.keys(s.awards).length){
        s.activePet=normalizePet({id:'legacy-companion',type:'fantasy',
          startedMonth:s.startedMonth||DB.currentMonth(),bornAt:'',
          affection:value.affection,traits:value.traits,daily:value.daily,lastAction:value.lastAction});
        for(const reward of Object.values(s.awards))reward.petId=s.activePet.id;
      }
    }
    return s;
  }
  function active(){return state?.activePet||null;}
  function petPoints(pet=active()){
    if(!pet)return 0;
    return Object.values(state.awards).reduce((sum,a)=>sum+(a.petId===pet.id?cap(a.points,1000000):0),0);
  }
  function stageForLevel(lv){return lv>=MATURITY_LEVEL?'adult':lv>=3?'teen':'baby';}
  function petStage(pet=active()){
    if(!pet)return 'baby';
    if(pet===active()&&growthOwner===pet.id&&growthRecord)return growthRecord.stage;
    if(pet.completedAt)return 'adult';
    return stageForLevel(level(petPoints(pet)));
  }
  const growthNext=()=>petStage()==='baby'?'teen':petStage()==='teen'?'adult':null;
  const growthThreshold=stage=>stage==='teen'?250:1000;
  function resetGrowth(){growthOwner=null;growthRecord=null;growthReady=false;growthError='';growthOpen=false;growthSignature='';}
  async function loadGrowth(){
    const p=active(),epoch=dataEpoch;
    if(!p){resetGrowth();return true;}
    if(growthOwner!==p.id){resetGrowth();growthOwner=p.id;growthRecord={version:1,stage:stageForLevel(level(petPoints(p))),deferred:false,teenAt:null,adultAt:null};}
    try{
      const row=await DB.get('settings',GROWTH_PREFIX+p.id);
      if(epoch!==dataEpoch||active()?.id!==p.id)return false;
      if(row){if(!DB.validPetGrowth(row.value))throw new Error('成長設定が不正です。');growthRecord=row.value;}
      else {await DB.comparePetGrowth(p.id,null,growthRecord);}
      if(epoch!==dataEpoch||active()?.id!==p.id)return false;
      growthReady=true;growthError='';return true;
    }catch(err){
      if(epoch===dataEpoch&&active()?.id===p.id){growthReady=false;growthError='成長設定を読み込めませんでした。再確認してください。';console.error('Growth load failed',err);}
      return false;
    }
  }
  async function changeGrowth(advance){
    const p=active(),next=growthNext(),epoch=dataEpoch;
    if(dataReplacing||growthBusy||!growthReady||!p||!next||points()<growthThreshold(next))return;
    growthBusy=true;renderGrowth();
    const old=growthRecord;
    const value={...old,deferred:!advance};
    if(advance){value.stage=next;value[next==='teen'?'teenAt':'adultAt']=DB.now();value.deferred=next==='teen'&&points()>=1000;}
    try{
      await flushCompanionSave();
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==p.id)return;
      // Queue the separate committed write with other companion saves, so restore waits for it.
      const job=saveChain.catch(()=>{}).then(()=>DB.comparePetGrowth(p.id,old,value,growthThreshold(next)));
      saveChain=job;await job;
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==p.id)return;
      growthRecord=value;growthReady=true;growthError='';growthOpen=false;
      if(advance){clearSleep();adultReturn=null;HAM.PetTeen?.stop();HAM.PetAdultAnimal?.stop();HAM.PetAdultFour?.stop();clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;faceStep=0;paintCharacter();syncSleep();setFacingTimer();}
    }catch(err){
      if(epoch===dataEpoch&&active()?.id===p.id){growthReady=false;growthOpen=false;growthError='成長設定を保存できませんでした。再確認してください。';console.error('Growth save failed',err);}
      // Do not leave the general save queue permanently rejected by a growth-only failure.
      saveChain=saveChain.catch(()=>{});
    }finally{
      growthBusy=false;
      if(!dataReplacing&&epoch===dataEpoch){renderGrowth();renderStats();renderCompanionChoices();void renderAlbum();}
    }
  }
  function renderGrowth(){
    const panel=$('petGrowthPanel'),p=active();if(!panel)return;
    const next=growthNext(),eligible=!!p&&!!next&&points()>=growthThreshold(next);
    const show=!!p&&(!!growthError||(growthReady&&eligible));panel.classList.toggle('hidden',!show);if(!show){panel.classList.remove('pet-growth-deferred');growthSignature='';return;}
    const isDeferred=growthReady&&eligible&&!growthError&&!!growthRecord.deferred;
    panel.classList.toggle('pet-growth-deferred',isDeferred);
    const zone=panel.parentElement;
    if(zone){
      const anchor=isDeferred?$('petBondJournal'):zone.querySelector('.pet-fullness-row');
      if(anchor&&anchor.parentElement===zone&&panel.previousElementSibling!==anchor)anchor.after(panel);
    }
    const error=$('petGrowthError'),choices=$('petGrowthChoices'),reopen=$('petGrowthReopen');
    error.textContent=growthError;$('petGrowthRetry').classList.toggle('hidden',!growthError);
    const expanded=growthReady&&eligible&&(!growthRecord.deferred||growthOpen);
    choices.classList.toggle('hidden',!expanded);reopen.classList.toggle('hidden',!growthReady||!eligible||expanded);
    const label=STAGE_NAMES[next]||'';
    $('petGrowthTitle').textContent=growthError?'成長設定の確認':expanded?label+'へ成長できるようになりました！':'今の姿で過ごしています';
    $('petGrowthHint').textContent=growthError?'家計データは変更していません。':expanded?'今の姿のまま過ごすこともできます。成長後は元の姿には戻せません。':'成長ポイント・愛情度・コインは今までどおり。いつでも成長を選べます。';
    $('petGrowthAdvance').textContent=label+'へ成長する';reopen.textContent=label+'への成長を確認する';
    for(const id of ['petGrowthAdvance','petGrowthHold','petGrowthReopen','petGrowthRetry'])$(id).disabled=growthBusy;
    const signature=expanded?p.id+':'+petStage()+':'+next:'';
    if(signature!==growthSignature){growthSignature=signature;$('petGrowthPreview').innerHTML=expanded?[petStage(),next].map((stage,i)=>'<div><span class="pet-choice-preview">'+characterHtml(false,{...p},'front',stage)+'</span><small>'+(i?'成長後':'現在')+'・'+STAGE_NAMES[stage]+'</small></div>').join(''):'';}
  }
  // The day-start affection is recoverable from the existing stored daily.used.
  // Preserve any affection earned under older versions; do not revoke it.
  function bondDailyCap(p){
    if(!p)return DAILY_CAP;
    const used=p.daily?.date===thisDay()?cap(p.daily.used,DAILY_CAP):0;
    const start=Math.max(0,p.affection-used);
    return Math.max(used,start<20?10:start<50?5:start<80?3:1);
  }
  function bondGain(p,gain){return Math.min(gain,Math.max(0,bondDailyCap(p)-(p.daily?.used||0)),Math.max(0,100-p.affection));}
  function petPersonality(pet){
    if(!pet)return {id:'curious',name:'まだ探検中'};
    const sum=Object.values(pet.traits).reduce((a,b)=>a+b,0);
    if(sum<8)return {id:'curious',name:'まだ探検中'};
    const ranked=Object.keys(pet.traits).sort((a,b)=>pet.traits[b]-pet.traits[a]);
    if((pet.traits[ranked[0]]-pet.traits[ranked[1]])/sum<0.15)return {id:'balanced',name:'バランス型'};
    return {id:ranked[0],name:({pet:'甘えんぼ',food:'食いしんぼ',play:'元気いっぱい',calm:'のんびり'})[ranked[0]]};
  }
  function bondIdleScale(p,afterMeal=false){const id=petPersonality(p).id;return id==='food'?(afterMeal?.65:.9):id==='calm'?.8:id==='play'?1.25:1;}
  function bondFacingStep(p,step,random=Math.random){return p?.affection>=40&&petPersonality(p).id==='pet'&&random()<.55?0:(step+1)%FACING.length;}
  function bondIdleMessage(p){
    if(!p)return 'まずは一緒に過ごす相棒を選ぼう。';
    const id=petPersonality(p).id,a=p.affection;
    if(a>=70)return ({pet:'そばにいると安心するみたい。',food:'一緒にごはんを食べる時間が大好き。',play:'一緒なら何でも楽しいみたい！',calm:'あなたのそばでゆったりくつろいでいる。',balanced:'あなたのそばで気ままに過ごしている。'})[id]||'あなたを見つけると、嬉しそうに近づいてくる。';
    if(a>=40)return ({pet:'あなたのほうをじっと見ている。',food:'おいしいものを思い出しているみたい。',play:'まだまだ遊びたいみたい！',calm:'ゆっくり過ごすのが好きみたい。'})[id]||'あなたに慣れてきたみたい。';
    if(a>=20)return '少しずつ仲良くなってきたね。';
    return '新しい部屋を観察している。';
  }
  function bondReply(p,id,base){
    const trait=petPersonality(p).id;if(p.affection<40)return base;
    if(id==='pet'&&trait==='pet')return 'もっとなでてほしそう。';
    if(id==='feed'&&trait==='food')return 'おなかいっぱい！ 満足そうにしている。';
    if(id==='ball'&&trait==='play')return 'まだ遊びたい！ '+base;
    if(id==='rest'&&trait==='calm')return '安心してゆったりくつろいでいる。';
    return base;
  }
  function activeRewardFor(categories,pet=active()){
    return !!pet&&Object.values(state.awards).some(a=>a.petId===pet.id&&a.items.some(x=>categories.includes(x.category)));
  }
  // Long-term memories are independent of petGameStateV1; older clients preserve this settings key.
  const JOURNAL_PREFIX='petBondJournalV1:',JOURNAL_MILESTONES=[7,30,90,180,365];
  let journalSerial=0,journalErrorOwner=null;
  // Prior-version days are user-confirmed totals, not invented daily records.
  const CARRY_PREFIX='petBondCarryV1:',CARRY_CUTOFF='2026-12-03';
  let carryBusy=false,carryOwner=null;
  function validCarry(v){
    if(!v||v.version!==1||v.cutoff!==CARRY_CUTOFF||!Number.isSafeInteger(v.days)||v.days<1||!Number.isSafeInteger(v.maxDays)||v.days>v.maxDays||!Number.isSafeInteger(v.recordedAtImport)||v.recordedAtImport<0||!journalDay(v.importDay)||v.importDay<=CARRY_CUTOFF||!v.milestones||typeof v.milestones!=='object'||Array.isArray(v.milestones))return false;
    let prev=v.importDay;
    for(const [k,d] of Object.entries(v.milestones)){if(!JOURNAL_MILESTONES.includes(Number(k))||String(Number(k))!==k||Number(k)<=v.days+v.recordedAtImport||!journalDay(d)||d<prev)return false;prev=d;}
    return true;
  }
  function carryLimit(p,j){
    if(!p||j!=null&&(!validJournal(j)||j.firstDay<=CARRY_CUTOFF)||thisDay()<=CARRY_CUTOFF)return 0;
    // A known birth date is required; no inferred start date for legacy records.
    const born=typeof p.bornAt==='string'&&Number.isFinite(Date.parse(p.bornAt))?DB.ymd(new Date(p.bornAt)):'';
    return journalDay(born)&&born<=CARRY_CUTOFF?Math.floor((Date.parse(CARRY_CUTOFF)-Date.parse(born))/86400000)+1:0;
  }
  function totalBondDays(j,c){return (validJournal(j)?j.days:0)+(validCarry(c)?c.days:0);}
  function nextCarry(c,j,next,day){
    if(!validCarry(c)||!validJournal(next)||day<=CARRY_CUTOFF)return null;
    const n=totalBondDays(next,c),prev=totalBondDays(j,c);
    if(!JOURNAL_MILESTONES.includes(n)||n<=prev||n<=c.days+c.recordedAtImport||Object.hasOwn(c.milestones,n)||day<c.importDay)return null;
    return {...c,milestones:{...c.milestones,[n]:day}};
  }
  function bondMilestoneLabel(n,j,c){
    if(!validCarry(c))return j?.milestones?.[n]||'達成日未記録';
    if(n<=c.days+c.recordedAtImport)return '引継ぎ時点で達成済み・日付不明';
    return c.milestones[n]||'達成日未記録';
  }
  function renderCarry(p,j,c,failed){
    const el=$('petBondCarry');if(!el)return;
    const max=failed||c!=null?0:carryLimit(p,j),owner=p?.id||null;
    if(carryOwner!==owner){carryOwner=owner;el.open=false;$('petCarryDays').value='';$('petCarryStatus').textContent='';}
    el.classList.toggle('hidden',!max);$('petCarryDays').max=String(max||1);$('petCarryDays').disabled=carryBusy||!max;$('petCarrySubmit').disabled=carryBusy||!max;
    $('petCarryLimit').textContent=max?'入力できる上限：'+max+'日（2026年12月3日まで）':'';
    const info=$('petCarryInfo');if(info)info.textContent=validCarry(c)?'旧版からの引継ぎ '+c.days+'日（自己申告）＋記録 '+(validJournal(j)?j.days:0)+'日':'';
  }
  async function importCarry(){
    const owner=active()?.id,epoch=dataEpoch,input=$('petCarryDays'),status=$('petCarryStatus'),days=Number(input?.value);
    if(!owner||carryOwner!==owner||dataReplacing||carryBusy||!Number.isSafeInteger(days)||days<1||!input?.value){if(status)status.textContent='1日以上の整数を入力してください。';return;}
    if(days>Number(input.max)){status.textContent='入力可能な上限を超えています。';return;}
    if(!global.confirm('旧版で実際にお世話した '+days+' 日を一度だけ引き継ぎます。後から変更できません。よろしいですか？'))return;
    carryBusy=true;status.textContent='保存中…';$('petCarrySubmit').disabled=true;
    const task=saveChain.catch(()=>{}).then(async()=>{
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==owner)throw Error('相棒が変更されました。');
      const settings=await DB.getAll('settings'),stored=settings.find(x=>x.key===KEY)?.value,key=CARRY_PREFIX+owner,j=settings.find(x=>x.key===JOURNAL_PREFIX+owner)?.value;
      if(stored?.enabled!==true||stored.activePet?.id!==owner||settings.some(x=>x.key===key))throw Error('既に引継ぎ済み、または相棒が変更されました。');
      const maxDays=carryLimit(stored.activePet,j);
      if(days>maxDays)throw Error('対象期間または記録を確認できません。');
      const value={version:1,cutoff:CARRY_CUTOFF,days,maxDays,recordedAtImport:j?.days||0,importDay:thisDay(),milestones:{}};
      if(!validCarry(value))throw Error('引継ぎの形式を確認できません。');
      await DB.atomicChanges({settings:[{key,value}]},{},null,{settings});
    });saveChain=task.then(()=>{},()=>{});
    try{await task;if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing){status.textContent='引継ぎました。';input.value='';$('petBondCarry').open=false;}}
    catch(e){if(epoch===dataEpoch&&active()?.id===owner&&status)status.textContent='引き継げませんでした。記録を再確認してください。';}
    finally{carryBusy=false;if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing){void renderJournal();if($('petAlbum')?.open)void renderAlbum();}}
  }
  const GIFT_PREFIX='petBondGiftV1:', BALL_COLORS={normal:'いつものボール',pink:'ローズ',blue:'ブルー',green:'グリーン'};
  let giftOwner=null,giftColor='normal',giftBusy=false;
  function validGift(v){return !!v&&v.version===1&&Object.hasOwn(BALL_COLORS,v.ballColor);}
  function giftUnlocked(j,c){return totalBondDays(j,c)>=7;}
  function applyGiftColor(owner,color){giftOwner=owner;giftColor=color;const room=$('petRoom');if(room)room.dataset.bondBall=active()?.id===owner?color:'normal';}
  function renderGift(owner,journal,gift,failed,carry){
    const el=$('petBondGift');if(!el)return;
    const unlocked=!failed&&giftUnlocked(journal,carry),valid=gift==null||validGift(gift),color=unlocked&&validGift(gift)?gift.ballColor:'normal';
    applyGiftColor(owner,color);el.classList.toggle('hidden',!unlocked);
    if(el.dataset.owner!==owner||el.dataset.unlocked!==String(unlocked)){el.open=unlocked&&gift==null;el.dataset.owner=owner;el.dataset.unlocked=String(unlocked);}
    $('petGiftSummary').textContent=validGift(gift)?'ボール：'+BALL_COLORS[color]+'（変更）':'7日記念のプレゼント';
    $('petGiftNote').textContent=!valid?'プレゼントの記録を確認できません。':gift?'好きな色にいつでも交換できます。':'好きなボールを相棒にプレゼントできます。';
    $('petGiftColors').innerHTML=Object.entries(BALL_COLORS).map(([key,label])=>'<button type="button" data-gift-color="'+key+'" aria-pressed="'+(color===key)+'" '+(!valid||giftBusy?'disabled':'')+'><span class="bond-ball-swatch" aria-hidden="true"></span><span>'+label+'</span><small>'+(gift&&color===key?'使用中':key==='normal'?'標準':gift?'変更する':'プレゼント')+'</small></button>').join('');
  }
  async function selectGift(color){
    const owner=active()?.id,epoch=dataEpoch;if(!owner||dataReplacing||giftBusy||!Object.hasOwn(BALL_COLORS,color))return;
    giftBusy=true;const status=$('petGiftStatus');if(status)status.textContent='保存中…';
    const task=saveChain.catch(()=>{}).then(async()=>{
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==owner)throw Error('相棒が変更されました。');
      const settings=await DB.getAll('settings'),stored=settings.find(x=>x.key===KEY)?.value,journal=settings.find(x=>x.key===JOURNAL_PREFIX+owner)?.value,carry=settings.find(x=>x.key===CARRY_PREFIX+owner)?.value,key=GIFT_PREFIX+owner,old=settings.find(x=>x.key===key)?.value;
      if(stored?.enabled!==true||stored.activePet?.id!==owner||journal!=null&&!validJournal(journal)||carry!=null&&!validCarry(carry)||!giftUnlocked(journal,carry)||old!=null&&!validGift(old))throw Error('特典を確認できません。');
      if(old?.ballColor!==color)await DB.atomicChanges({settings:[{key,value:{version:1,ballColor:color}}]},{},null,{settings});
      return old==null&&color!=='normal';
    });saveChain=task.then(()=>{},()=>{});
    try{const first=await task;if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing){applyGiftColor(owner,color);if(status)status.textContent=first?'プレゼントを渡しました！ 次のボール遊びで使えます。':BALL_COLORS[color]+'を選びました。';const panel=$('petBondGift');if(panel)panel.open=false;}}
    catch(e){if(epoch===dataEpoch&&active()?.id===owner&&status)status.textContent='保存できませんでした。もう一度お試しください。';}
    finally{giftBusy=false;if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing)void renderJournal();}
  }
  // BOND30-PHASE1: per-pet 30-day accessory selection, independent of petGameStateV1; older clients preserve unknown settings keys.
  const BOND30_PREFIX='petBond30V1:',BOND30_V='0290';
  const BOND30_NAMES={animal:'空色リボン',fantasy:'若葉の耳飾り',fairy:'花飾り',yokai:'月星の飾り',dino:'おでかけスカーフ'};
  const BOND30_BABY_SRC={animal:'assets/bond30/baby-animal.svg?v='+BOND30_V,fantasy:'assets/bond30/baby-fantasy.svg?v='+BOND30_V,fairy:'assets/bond30/baby-fairy.svg?v='+BOND30_V,yokai:'assets/bond30/baby-yokai.svg?v='+BOND30_V,dino:'assets/bond30/baby-dino-r3-strip.webp?v='+BOND30_V};
  const BOND30_BABY_SLEEP_SRC={...BOND30_BABY_SRC,fairy:'assets/bond30/baby-fairy-sleep.svg?v='+BOND30_V};
  let bond30Owner=null,bond30Unlocked=false,bond30Equipped=false,bond30Valid=true,bond30HasRow=false,bond30Busy=false,bond30Serial=0;
  function validBond30(v){
    if(!v||typeof v!=='object'||Array.isArray(v))return false;
    const keys=Object.keys(v);
    return v.version===1&&typeof v.equipped==='boolean'&&keys.length===2&&keys.every(k=>k==='version'||k==='equipped');
  }
  function bond30UnlockedDays(j,c){return totalBondDays(j,c)>=30;}
  function resetBond30Memory(){bond30Owner=null;bond30Unlocked=false;bond30Equipped=false;bond30Valid=true;bond30HasRow=false;}
  function bond30ActiveFor(pet=active(),stage=pet?petStage(pet):null,previewStage=null){
    if(previewStage||dataReplacing||!state?.enabled||!pet||pet.id!==active()?.id||pet.id!==bond30Owner)return false;
    if(stage!=='baby'&&stage!=='teen')return false;
    return bond30Unlocked&&bond30Valid&&bond30Equipped;
  }
  function bond30BabySrc(type,sleeping){
    const map=sleeping?BOND30_BABY_SLEEP_SRC:BOND30_BABY_SRC;
    return Object.hasOwn(map,type)?map[type]:'';
  }
  function appendBond30Layer(artHtml,pet,stage,previewStage){
    if(stage!=='baby'||previewStage||!artHtml||!Object.hasOwn(BOND30_BABY_SRC,pet?.type))return artHtml;
    const show=bond30ActiveFor(pet,stage,previewStage),sleeping=pet===active()&&sleepState==='sleep';
    const src=bond30BabySrc(pet.type,sleeping);
    const layer='<span class="bond30-layer" aria-hidden="true" data-bond30-species="'+safeText(pet.type)+'"'+(show&&src?' style="background-image:url(\''+safeText(src)+'\')"':' hidden')+'></span>';
    const idx=artHtml.lastIndexOf('</span>');
    return idx>=0?artHtml.slice(0,idx)+layer+artHtml.slice(idx):artHtml;
  }
  function syncBond30Dom(){
    const p=active();
    for(const host of [$('petAvatar'),$('petVisitor')]){
      const ch=host?.querySelector('.pet-character');if(!ch)continue;
      const art=ch.querySelector('.pet-illustration');if(!art)continue;
      const stage=ch.dataset.growth,type=ch.dataset.type;
      if(stage!=='baby'||!p||p.type!==type){const stray=art.querySelector('.bond30-layer');if(stray)stray.remove();ch.dataset.bond30=stage==='teen'&&bond30ActiveFor(p,'teen',null)?'on':'off';continue;}
      const show=bond30ActiveFor(p,'baby',null),sleeping=ch.dataset.sleepState==='sleep',src=bond30BabySrc(type,sleeping);
      let el=art.querySelector('.bond30-layer');
      if(!el){if(typeof art.appendChild!=='function')continue;el=document.createElement('span');el.className='bond30-layer';el.setAttribute('aria-hidden','true');el.dataset.bond30Species=type;art.appendChild(el);}
      el.dataset.bond30Species=type;
      if(show&&src){
        const nextUrl='url("'+src+'")';
        if(el.dataset.bond30Src!==src){el.style.backgroundImage=nextUrl;el.dataset.bond30Src=src;}
        el.hidden=false;
      }else{
        el.hidden=true;
      }
      ch.dataset.bond30=show?'on':'off';
    }
  }
  function applyBond30State(owner,journal,bond30Row,failed,carry){
    bond30Owner=owner;
    const valid=!failed&&(bond30Row==null||validBond30(bond30Row));
    bond30Valid=valid;
    bond30HasRow=bond30Row!=null;
    bond30Unlocked=!failed&&bond30UnlockedDays(journal,carry);
    bond30Equipped=valid&&bond30Unlocked&&bond30Row?.equipped===true;
    syncBond30Dom();
    refreshTeen();
  }
  async function loadBond30State(owner=active()?.id,epoch=dataEpoch){
    if(!owner||!state?.enabled||dataReplacing){resetBond30Memory();syncBond30Dom();refreshTeen();return;}
    const serial=++bond30Serial;
    let journal,carry,row,failed=false;
    try{
      const jr=await DB.get('settings',JOURNAL_PREFIX+owner);journal=jr?.value;if(jr&&!validJournal(journal))failed=true;
      const cr=await DB.get('settings',CARRY_PREFIX+owner);carry=cr?.value;if(cr&&!validCarry(carry))failed=true;
      const br=await DB.get('settings',BOND30_PREFIX+owner);row=br?.value;if(br&&!validBond30(row))failed=true;
    }catch(_){failed=true;}
    if(serial!==bond30Serial||epoch!==dataEpoch||active()?.id!==owner||dataReplacing)return;
    applyBond30State(owner,journal,row,failed,carry);
  }
  function renderBond30(pet,journal,bond30Row,failed,carry){
    const el=$('petBond30');if(!el)return;
    const owner=pet?.id||null,stage=pet?petStage(pet):null,days=totalBondDays(journal,carry);
    const unlocked=!failed&&bond30UnlockedDays(journal,carry);
    const valid=!failed&&(bond30Row==null||validBond30(bond30Row));
    const equipped=valid&&unlocked&&bond30Row?.equipped===true;
    if(el.dataset.owner!==String(owner)||el.dataset.unlocked!==String(unlocked)){el.open=false;el.dataset.owner=String(owner);el.dataset.unlocked=String(unlocked);}
    const label=BOND30_NAMES[pet?.type]||'記念アクセサリー';
    const summary=$('petBond30Summary'),note=$('petBond30Note'),actions=$('petBond30Actions');
    if(!summary||!note||!actions)return;
    if(!valid){
      summary.textContent='30日記念：確認できません';
      note.textContent='装飾の記録形式を確認できません。既存記録は変更していません。';
      actions.innerHTML='';return;
    }
    if(!unlocked){
      summary.textContent='30日記念：'+label+'（あと'+(30-days)+'日）';
      note.textContent='累積交流30日で解放されます（現在'+days+'日）。';
      actions.innerHTML='';return;
    }
    const adultHold=stage==='adult';
    summary.textContent='30日記念：'+label+'（'+(equipped?'装備中':'未装備')+'）';
    note.textContent=adultHold?'成体向け表示は準備中（獲得・装備状態は保持）。':'好きなタイミングで装着・解除できます。ホームと部屋で共通です。';
    actions.innerHTML='<button type="button" data-bond30-equip="true" aria-pressed="'+equipped+'" '+(bond30Busy?'disabled':'')+'>装着する</button><button type="button" data-bond30-equip="false" aria-pressed="'+(!equipped)+'" '+(bond30Busy?'disabled':'')+'>外す</button>';
  }
  async function setBond30Equipped(nextEquipped){
    const p=active(),owner=p?.id,epoch=dataEpoch;
    if(!owner||dataReplacing||!state?.enabled||bond30Busy||typeof nextEquipped!=='boolean'||bond30Owner!==owner)return;
    const expectedHasRow=bond30HasRow,expectedEquipped=bond30Equipped;
    const status=$('petBond30Status');if(status)status.textContent='保存中…';
    bond30Busy=true;
    const task=saveChain.catch(()=>{}).then(async()=>{
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==owner||!state?.enabled)throw Error('相棒が変更されました。');
      const settings=await DB.getAll('settings'),stored=settings.find(x=>x.key===KEY)?.value;
      const journal=settings.find(x=>x.key===JOURNAL_PREFIX+owner)?.value;
      const carry=settings.find(x=>x.key===CARRY_PREFIX+owner)?.value;
      const key=BOND30_PREFIX+owner,oldRow=settings.find(x=>x.key===key),old=oldRow?.value;
      if(stored?.enabled!==true||stored.activePet?.id!==owner)throw Error('相棒が変更されました。');
      if(journal!=null&&!validJournal(journal)||carry!=null&&!validCarry(carry)||!bond30UnlockedDays(journal,carry))throw Error('解放条件を確認できません。');
      if(old!=null&&!validBond30(old))throw Error('既存設定を確認できません。');
      const actualHasRow=oldRow!=null,actualEquipped=old?.equipped===true;
      if(actualHasRow!==expectedHasRow||actualEquipped!==expectedEquipped)throw Error('別の画面で更新されました。最新状態を確認してください。');
      if(actualEquipped!==nextEquipped||!actualHasRow){
        await DB.atomicChanges({settings:[{key,value:{version:1,equipped:nextEquipped}}]},{},null,{settings});
      }
      return {journal,carry,value:{version:1,equipped:nextEquipped}};
    });saveChain=task.then(()=>{},()=>{});
    try{
      const saved=await task;
      if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing){
        applyBond30State(owner,saved.journal,saved.value,false,saved.carry);
        if(status)status.textContent=nextEquipped?'装着しました。':'外しました。';
        const panel=$('petBond30');if(panel)panel.open=false;
      }
    }catch(e){
      if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing&&status)status.textContent='保存できませんでした。最新状態を確認してください。';
    }finally{
      bond30Busy=false;
      if(epoch===dataEpoch&&active()?.id===owner&&!dataReplacing)void renderJournal();
    }
  }
  function journalDay(day){
    if(typeof day!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(day))return false;
    const d=new Date(day+'T00:00:00Z');return Number.isFinite(+d)&&d.toISOString().slice(0,10)===day;
  }
  function validJournal(v){
    if(!v||v.version!==1||!Number.isSafeInteger(v.days)||v.days<1||!journalDay(v.firstDay)||!journalDay(v.lastDay)||v.firstDay>v.lastDay||!v.milestones||typeof v.milestones!=='object'||Array.isArray(v.milestones))return false;
    const span=(Date.parse(v.lastDay)-Date.parse(v.firstDay))/86400000+1;
    if(v.days>span)return false;
    let prev=v.firstDay;
    for(const [k,d] of Object.entries(v.milestones))if(!JOURNAL_MILESTONES.includes(Number(k))||String(Number(k))!==k||!journalDay(d)||d<prev||d>v.lastDay||Number(k)>v.days)return false;else prev=d;
    return JOURNAL_MILESTONES.every(n=>Object.hasOwn(v.milestones,String(n))===(v.days>=n));
  }
  function journalNext(old,day){
    if(!journalDay(day))throw Error('交流日の形式が不正です。');
    if(old!=null&&!validJournal(old))throw Error('交流記録の形式を確認できません。');
    if(old&&day<=old.lastDay)return null;
    const days=(old?.days||0)+1,milestones={...(old?.milestones||{})};
    if(JOURNAL_MILESTONES.includes(days))milestones[days]=day;
    return {version:1,days,firstDay:old?.firstDay||day,lastDay:day,milestones};
  }
  function journalCards(value,carry){
    const days=totalBondDays(value,carry);if(!days)return '<p class="muted">交流記録はまだありません。</p>';
    const rows=JOURNAL_MILESTONES.filter(n=>days>=n);
    return '<p>交流した日数：<strong>'+days+'日</strong></p>'+(validCarry(carry)?'<p class="muted">旧版からの引継ぎ '+carry.days+'日（自己申告）</p>':'')+(validJournal(value)?'<p class="muted">記録開始 '+safeText(value.firstDay)+' ／ 最後の交流 '+safeText(value.lastDay)+'</p>':'')+(rows.length?'<div class="album-medals">'+rows.map(n=>'<div class="album-medal"><span aria-hidden="true">♡</span><div><strong>交流 '+n+'日記念</strong><small>'+safeText(bondMilestoneLabel(n,value,carry))+'</small></div></div>').join('')+'</div>':'<p class="muted">最初の記念カードは交流7日で残ります。</p>');
  }
  async function renderJournal(){
    const el=$('petBondJournal'),p=active(),serial=++journalSerial,epoch=dataEpoch;if(!el)return;
    el.classList.toggle('hidden',!p||!state?.enabled||dataReplacing);if(!p||dataReplacing||!state?.enabled){applyGiftColor(null,'normal');resetBond30Memory();syncBond30Dom();refreshTeen();return;}
    const owner=p.id;let value,gift,carry,bond30Row,failed=false;if(giftOwner!==owner){applyGiftColor(owner,'normal');$('petBondGift')?.classList.add('hidden');if($('petGiftStatus'))$('petGiftStatus').textContent='';}
    if(bond30Owner!==owner){resetBond30Memory();syncBond30Dom();refreshTeen();if($('petBond30Status'))$('petBond30Status').textContent='';}
    try{const row=await DB.get('settings',JOURNAL_PREFIX+owner);value=row?.value;if(row&&!validJournal(value))failed=true;gift=(await DB.get('settings',GIFT_PREFIX+owner))?.value;const cr=await DB.get('settings',CARRY_PREFIX+owner);carry=cr?.value;if(cr&&!validCarry(carry))failed=true;const b30=await DB.get('settings',BOND30_PREFIX+owner);bond30Row=b30?.value;if(b30&&!validBond30(bond30Row))failed=true;}catch(_){failed=true;}
    if(serial!==journalSerial||epoch!==dataEpoch||active()?.id!==owner||dataReplacing)return;
    const days=totalBondDays(value,carry),next=JOURNAL_MILESTONES.find(n=>n>days),today=value?.lastDay===thisDay();
    $('petBondDays').textContent=failed?'確認できません':days+'日';
    $('petBondNote').textContent=failed?'記録を確認できません。既存記録は変更していません。':journalErrorOwner===owner?'交流記録を保存できませんでした。次のお世話で再度確認します。':today?'今日の交流を記録しました。':days?'好きなときに触れ合って記録を増やせます。':'最初のお世話から記録します。';
    $('petBondNext').textContent=failed?'':next?(next===7?'次の特典：ボールの色（交流7日・あと'+(next-days)+'日）':'次の交流記念：'+next+'日（あと'+(next-days)+'日）'):'365日記念達成。これからも交流日数は増えていきます。';
    renderCarry(p,value,carry,failed);renderGift(owner,value,gift,failed,carry);
    applyBond30State(owner,value,bond30Row,failed,carry);renderBond30(p,value,bond30Row,failed,carry);
  }
  async function recordJournal(owner,day){
    const key=JOURNAL_PREFIX+owner,row=await DB.get('settings',key);
    if(row&&!validJournal(row.value))throw Error('交流記録の形式を確認できません。');
    if(!journalNext(row?.value,day))return;
    const settings=await DB.getAll('settings'),stored=settings.find(x=>x.key===KEY)?.value;
    if(stored?.enabled!==true||stored.activePet?.id!==owner)return;
    const latest=settings.find(x=>x.key===key);if(latest&&!validJournal(latest.value))throw Error('交流記録の形式を確認できません。');
    const carry=settings.find(x=>x.key===CARRY_PREFIX+owner)?.value;
    if(validCarry(carry)&&day<=CARRY_CUTOFF)return;
    const value=journalNext(latest?.value,day);if(!value)return;
    const puts=[{key,value}],updated=nextCarry(carry,latest?.value,value,day);if(updated)puts.push({key:CARRY_PREFIX+owner,value:updated});
    await DB.atomicChanges({settings:puts},{},null,{settings});
  }
  function persistInteraction(owner,day){
    const committed=persist();
    // Serialize the independent journal after successful care save. Restore waits for both.
    saveChain=committed.then(async()=>{try{await recordJournal(owner,day);if(journalErrorOwner===owner)journalErrorOwner=null;}catch(e){journalErrorOwner=owner;console.warn('交流記録の保存失敗',e.message);}});
    return saveChain;
  }
  function persist(){
    if(dataReplacing)return Promise.resolve();
    const snapshot=JSON.parse(JSON.stringify(state)),rename=renamePending;
    saveChain=saveChain.catch(()=>{}).then(()=>{
      // Any snapshot enqueued during a name transaction adopts the name only if it committed.
      if(rename?.committed){for(const p of [snapshot.activePet,...snapshot.collection])if(p?.id===rename.id)p.name=rename.name;}
      return DB.put('settings',{key:KEY,value:snapshot},{preservePetNames:true});
    });
    return saveChain;
  }
  async function flushCompanionSave(){await saveChain;await careChain;}
  async function flushPendingSave(){await saveChain;await careChain;await HAM.PetRoom?.flush();}
  // Restore/reset must not leave a pre-restore companion in memory or allow stale async reward reads to save it.
  async function replaceStoredData(task){
    if(dataReplacing)throw new Error('育成データ更新中です。');
    dataReplacing=true;dataEpoch++;resetCare();journalSerial++;journalErrorOwner=null;bond30Serial++;resetBond30Memory();if($('petBond30')){delete $('petBond30').dataset.owner;delete $('petBond30').dataset.unlocked;$('petBond30').open=false;}if($('petBond30Status'))$('petBond30Status').textContent='';applyGiftColor(null,'normal');if($('petBondGift')){delete $('petBondGift').dataset.owner;delete $('petBondGift').dataset.unlocked;$('petBondGift').open=false;}if($('petGiftStatus'))$('petGiftStatus').textContent='';mealSleepOwner=null;closeRename();clearAlbum();renderChallenge(null);HAM.PetRoom?.suspend();
    clearSleep();adultReturn=null;HAM.PetTeen?.stop();HAM.PetAdultAnimal?.stop();HAM.PetAdultFour?.stop();hideVisitor();stopFacing();clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;
    try{
      await flushPendingSave();
      await task();
    }finally{
      // Fail closed if the restored settings cannot be read.
      state=fresh();
      try{
        const stored=await DB.get('settings',KEY);
        state=normalize(stored&&stored.value);
        resetGrowth();await loadGrowth();
      }finally{
        saveChain=Promise.resolve();faceStep=0;starterPreviewFacing='front';
        if($('petAvatar'))$('petAvatar').innerHTML='';
        if($('petNameInput'))$('petNameInput').value='';
        setVisible();dataReplacing=false;HAM.PetRoom?.resume();
        if(current==='pet'&&!state.enabled&&navigate)await navigate('home');
        else onScreen(current);
      }
    }
  }
  function setVisible(){
    document.body.classList.toggle('pet-game-enabled',!!state.enabled);
    const nav=$('petNav');
    if(nav)nav.classList.toggle('hidden',!state.enabled);
    const button=$('petEnabled');
    if(button)button.checked=state.enabled;
    const hint=$('petEnableHint');
    if(hint)hint.textContent=state.enabled?'育成中です。家計の集計は変わりません。':'OFF中は相棒の画面や訪問を表示しません。育成記録は保持されます。';
  }
  async function setEnabled(flag){
    if(dataReplacing)return;
    const epoch=dataEpoch;
    state.enabled=!!flag;
    if(!flag){resetCare();resetBond30Memory();bond30Serial++;closeRename();clearAlbum();clearSleep();adultReturn=null;HAM.PetTeen?.stop();HAM.PetAdultAnimal?.stop();HAM.PetAdultFour?.stop();clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;}
    // No companion is created just by switching the optional game ON.
    setVisible();
    await persist();
    if(epoch!==dataEpoch)return;
    if(!state.enabled){hideVisitor();stopFacing();if(current==='pet'&&navigate)void navigate('home');}
    else{void loadBond30State();setFacingTimer();if(current==='home')maybeVisit('home');syncSleep();}
  }
  function isEnabled(){return !!(state&&state.enabled);}
  function points(){return petPoints();}
  function level(p=points()){
    let lv=1;while(lv<LEVEL_THRESHOLDS.length&&p>=LEVEL_THRESHOLDS[lv])lv++;
    return lv;
  }
  function personality(){return petPersonality(active());}
  function hasCategoryAward(categories){return activeRewardFor(categories);}
  function actionAvailable(action){
    const p=active(),early=action.id==='brush'?20:action.id==='ball'?50:null;
    return !!p&&(level()>=action.level||early!==null&&p.affection>=early)&&(!action.categories||hasCategoryAward(action.categories));
  }
  function todayReset(){
    const p=active();
    if(p&&p.daily.date!==thisDay())p.daily={date:thisDay(),used:0,traitsUsed:0};
  }
  function affectionTier(pet=active()){return (pet?.affection||0)>=70?'bonded':(pet?.affection||0)>=30?'friendly':'shy';}
  // Until the rear atlas matches the adopted illustrations, avoid the old-SVG rear in automatic turns.
  // Direct draw(direction='back') remains available for QA and future rear-art integration.
  const FACING=['front','left','back','right','front'];
  function facing(){return FACING[faceStep%FACING.length];}
  function characterHtml(small=false,pet=active(),direction=facing(),previewStage=null){
    if(!pet)return '';
    const trait=petPersonality(pet).id,tier=affectionTier(pet),type=pet.type;
    const stage=previewStage||petStage(pet),drawMood=previewStage?'idle':mood;
    const art=appendBond30Layer(HAM.PetIllustration.draw({type,stage,direction,mood:drawMood,affection:pet.affection,trait}),pet,stage,previewStage);
    return '<span class="pet-character '+(small?'pet-small ':'')+'pet-mood-'+safeText(drawMood)+
      '" data-trait="'+safeText(trait)+'" data-bond="'+tier+
      '" data-type="'+safeText(type)+'" data-growth="'+stage+
      '" data-bond30="'+(bond30ActiveFor(pet,stage,previewStage)?'on':'off')+
      '" data-action="'+(pet===active()?safeText(visualAction):'')+'"'+(pet===active()&&snackPhase?' data-snack-phase="'+safeText(snackPhase)+'"':'')+(pet===active()&&sbPhase?' data-sb-phase="'+safeText(sbPhase)+'"':'')+(pet===active()&&dancePhase?' data-dance-phase="'+safeText(dancePhase)+'"':'')+(pet===active()&&hidePhase?' data-hide-phase="'+safeText(hidePhase)+'"':'')+(pet===active()&&blanketPhase?' data-blanket-phase="'+safeText(blanketPhase)+'"':'')+(pet===active()&&mealPhase?' data-meal-phase="'+safeText(mealPhase)+'"':'')+' data-facing="'+safeText(direction)+'" role="img" aria-label="'+safeText(pet.name)+'">'+
      art+(type==='animal'&&stage==='baby'?'<span class="pet-hide-screen" aria-hidden="true"></span><span class="pet-blanket-r3-quilt" aria-hidden="true"></span><span class="pet-blanket-r3-zzz" aria-hidden="true">Z z</span>':'')+(stage==='baby'?'<span class="pet-play-ball-shadow" aria-hidden="true"></span><span class="pet-play-ball" aria-hidden="true"></span>':'')+(animatedStage(stage,pet)&&pet===active()&&(!small||current==='home')?'<span class="pet-sleep-zzz" aria-hidden="true">Zzz</span>':'')+'</span>';
  }
  function moodMessage(){
    if(careArrival==='welcome')return 'おかえり！ また会えたね。';
    if(sleepState==='drowsy')return '眠くなってきたみたい。';
    if(sleepState==='sleep')return 'すやすや眠っている。';
    if(sleepState==='wake')return '目を覚ましたみたい。';
    if(mood==='pet')return 'もっとなでてほしそう。';
    if(mood==='food')return 'おいしいものが大好き！';
    if(mood==='play')return 'まだまだ遊べそう！';
    if(mood==='calm')return 'まったり過ごしている。';
    if(!active())return 'まずは一緒に過ごす相棒を選ぼう。';
    const band=careBand(careForPet());
    if(band==='hungry')return 'おなかすいたなぁ…。';
    if(band==='appetite')return 'ごはん、まだかな？';
    return bondIdleMessage(active());
  }
  function paintCharacter(){
    if(!state.enabled)return;
    const container=$('petAvatar'),pet=active();
    if(container&&pet){
      const existing=container.querySelector('.pet-character');
      const stage=petStage(pet);
      const caringBaby=animatedStage(stage)&&(['pet','food','calm'].includes(mood)||['ball','dance','hide'].includes(visualAction)||!!sleepState||!!careArrival||(stage==='baby'&&careHungry()&&mood==='idle'));
      if(caringBaby)faceStep=0;
      // Keep the node (and its running wander animation) when an action changes mood.
      // Replacing innerHTML restarts the 15s wander at the center on every tap.
      if(existing&&existing.dataset.type===pet.type&&existing.dataset.growth===stage){
        for(const kind of ['idle','pet','food','play','calm'])
          existing.classList.toggle('pet-mood-'+kind,kind===mood);
        const bond=affectionTier(pet),trait=petPersonality(pet).id;
        existing.dataset.action=visualAction;
        if(snackPhase)existing.dataset.snackPhase=snackPhase;else delete existing.dataset.snackPhase;
        if(sbPhase)existing.dataset.sbPhase=sbPhase;else delete existing.dataset.sbPhase;
        if(dancePhase)existing.dataset.dancePhase=dancePhase;else delete existing.dataset.dancePhase;
        if(hidePhase)existing.dataset.hidePhase=hidePhase;else delete existing.dataset.hidePhase;
        if(blanketPhase)existing.dataset.blanketPhase=blanketPhase;else delete existing.dataset.blanketPhase;
        if(mealPhase)existing.dataset.mealPhase=mealPhase;else delete existing.dataset.mealPhase;
        existing.dataset.bond=bond;
        existing.dataset.trait=trait;
        let art=existing.querySelector('.pet-illustration');
        // A care response looks toward the user without replacing the moving parent.
        if(caringBaby&&!container.dataset.furnTravel&&art&&existing.dataset.facing!=='front'){
          if(liveStage(stage,pet))changeTeenFacing(art,'front');else art.outerHTML=appendBond30Layer(HAM.PetIllustration.draw({type:pet.type,stage,direction:'front',mood,affection:pet.affection,trait}),pet,stage,null);
          existing.dataset.facing='front';
          art=existing.querySelector('.pet-illustration');
        }
        if(art)art.dataset.artBond=bond;
      }else container.innerHTML=characterHtml();
      const ch=container.querySelector('.pet-character');
      if(ch){
        if(animatedStage(stage)&&sleepState){ch.dataset.sleepState=sleepState;ch.dataset.paused=String(sleepPaused);}
        else{delete ch.dataset.sleepState;delete ch.dataset.paused;}
      }
    }
    const room=$('petRoom');
    if(room){
      // Theme is derived from the existing companion type, not persisted.
      room.dataset.bondBall=pet?.id===giftOwner?giftColor:'normal';
      room.dataset.roomType=pet&&PET_TYPES.some(t=>t.id===pet.type)?pet.type:'';
      room.classList.toggle('pet-room-decorated',hasCategoryAward(['日用品','家電']));
    }
    syncBond30Dom();paintCare();refreshTeen();
  }
  function updateHomeLabel(){
    const visitor=$('petVisitor');
    if(!visitor||!visitor.classList.contains('pet-home-companion'))return;
    const sleeping=!!sleepState;
    visitor.setAttribute('aria-label',sleeping?'相棒を起こす':'相棒の部屋へ移動');
    visitor.setAttribute('title',sleeping?'タップで起床・ドラッグで移動':'タップで相棒の部屋へ・ドラッグで移動');
  }
  function paintHomeSleep(){
    const visitor=$('petVisitor'),pet=active();
    if(!visitor||!visitor.classList.contains('pet-home-companion')||!pet)return;
    const ch=visitor.querySelector('.pet-character'),stage=petStage(pet);
    if(!ch)return;
    if(animatedStage(stage)&&sleepState){
      if(ch.dataset.facing!=='front'){
        const art=ch.querySelector('.pet-illustration');
        if(art){if(liveStage(stage,pet))changeTeenFacing(art,'front');else art.outerHTML=appendBond30Layer(HAM.PetIllustration.draw({type:pet.type,stage,direction:'front',mood:'idle',affection:pet.affection,trait:personality().id}),pet,stage,null);}
        ch.dataset.facing='front';
      }
      ch.dataset.sleepState=sleepState;ch.dataset.paused=String(sleepPaused);
    }else{delete ch.dataset.sleepState;delete ch.dataset.paused;}
    if(stage==='baby'&&mood==='idle'&&!sleepState&&(careHungry()||careArrival)&&ch.dataset.facing!=='front'){
      const art=ch.querySelector('.pet-illustration');if(art)art.outerHTML=appendBond30Layer(HAM.PetIllustration.draw({type:pet.type,stage,direction:'front',mood:'idle',affection:pet.affection,trait:personality().id}),pet,stage,null);
      ch.dataset.facing='front';
    }
    syncBond30Dom();paintCare();updateHomeLabel();refreshTeen();
  }
  function restartBabyCare(kind){
    const ch=$('petAvatar')?.querySelector('.pet-character[data-growth="baby"]');
    if(!ch||!ch.getAnimations)return;
    // Flush CSS before restarting; canceled animations must not be revived.
    for(const el of ch.querySelectorAll('span'))void getComputedStyle(el).animationName;
    for(const animation of ch.getAnimations({subtree:true})){
      const name=String(animation.animationName||'');
      if(!/^(pet247-care-|brush250-|ball250-|pet24-play|snack290-|dance292-|meal295-)/.test(name))continue;
      const names=getComputedStyle(animation.effect.target).animationName.split(',').map(n=>n.trim());
      if(!names.includes(name)){animation.cancel();continue;}
      if(!prefersReducedMotion()){animation.currentTime=0;animation.play();}
    }
  }
  function speak(text){
    const el=$('petSpeech');
    if(el)el.textContent=text||moodMessage();
  }
  async function interact(id){
    if(dataReplacing||!isEnabled()||!active())return;
    const epoch=dataEpoch;
    const item=ACTIONS.find(x=>x.id===id);
    if(!item||!actionAvailable(item))return;
    if(sleepState){
      if(current!=='pet'||sleepBlocked())return;
      sleepQueued=id;sleepController?.wakeOnly();return;
    }
    const priorAdultReturn=adultReturn;
    rememberAdultFacing();
    mealSleepOwner=null;clearSleep();
    const approachPet=active().id;
    if(current==='pet'&&window.__furnBeforeAction){
      if(!await window.__furnBeforeAction(id,item.type)||epoch!==dataEpoch||current!=='pet'||!isEnabled()||active()?.id!==approachPet||sleepBlocked()){if(active()?.id===approachPet&&mood==='idle')adultReturn=priorAdultReturn;return;}
    }
    todayReset();
    const p=active();
    const gained=bondGain(p,item.gain);
    p.daily.used+=gained;p.affection+=gained;
    if(p.daily.traitsUsed<12){
      for(const k of Object.keys(p.traits))p.traits[k]=Math.round(p.traits[k]*0.985*100)/100;
      p.traits[item.type]+=1;
      p.daily.traitsUsed++;
    }
    p.lastAction=DB.now();clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood=item.type;
    const isAnimalBabyMeal=mealSupportedFor(id,p,petStage(p))&&animatedStage();
    const isAnimalBabySnack=!isAnimalBabyMeal&&snackSupportedFor(id,p,petStage(p))&&animatedStage();
    const isAnimalBabyStorybook=storybookSupportedFor(id,p,petStage(p))&&animatedStage();
    const isAnimalBabyDance=danceSupportedFor(id,p,petStage(p))&&animatedStage();
    const isAnimalBabyHide=id==='hide'&&p.type==='animal'&&petStage(p)==='baby'&&animatedStage();
    const isAnimalBabyBlanket=id==='blanket'&&p.type==='animal'&&petStage(p)==='baby'&&animatedStage();
    visualAction=(['brush','ball'].includes(id)&&animatedStage())||isAnimalBabyMeal||isAnimalBabySnack||isAnimalBabyStorybook||isAnimalBabyDance||isAnimalBabyHide||isAnimalBabyBlanket?id:'';
    if(isAnimalBabyMeal)mealPhase='offer';
    if(isAnimalBabySnack)snackPhase='chew';
    if(isAnimalBabyStorybook)sbPhase='read';
    if(isAnimalBabyHide)hidePhase='hide';
    if(isAnimalBabyBlanket)blanketPhase='cover';
    if(isAnimalBabyDance)dancePhase='step-l';
    const sequence=++actionSequence;
    await persistInteraction(p.id,p.daily.date);
    if(item.type==='food'&&epoch===dataEpoch&&active()?.id===p.id&&!dataReplacing){
      if(careOwner!==p.id){resetCare();careOwner=p.id;}
      await writeCare('feed',p.id);
    }
    if(epoch!==dataEpoch||sequence!==actionSequence)return;
    teenAction=liveStage()&&['pet','feed','rest','brush','ball'].includes(id)?id:'';teenActionStarted=performance.now();
    if(isAnimalBabyBlanket){
      // Restart the cover animation on an accepted repeated tap, even if phase is unchanged.
      const ch=$('petAvatar')?.querySelector('.pet-character');
      if(ch&&ch.dataset.blanketPhase){delete ch.dataset.blanketPhase;void ch.offsetWidth;}
      blanketStartedAt=Date.now();
    }
    paintCharacter();
    if(item.type===mood)restartBabyCare(item.type);
    const reply=visualAction==='brush'?HAM.PetIllustration.careReply(p.type):visualAction==='ball'?HAM.PetIllustration.ballReply(p.type):item.reply;
    speak(bondReply(p,id,reply)+(gained?' 愛情度 +'+gained:''));
    renderStats();void renderJournal();if($('petAlbum')?.open)void renderAlbum();
    clearTimeout(actionTimer);clearTimeout(snackTimer);clearTimeout(sbTimer);clearTimeout(sbPageTimer);clearTimeout(danceTimer);clearTimeout(danceHopTimer);clearTimeout(mealTimer);
    if(isAnimalBabyMeal){
      renderMealProp(id);
      const spec=MEAL_R2_PROPS[id];
      const mealGuard=()=>epoch===dataEpoch&&sequence===actionSequence&&!dataReplacing&&isEnabled()&&active()?.id===p.id&&petStage(p)==='baby'&&p.type==='animal';
      const runBite=bite=>{
        if(!mealGuard())return;
        mealPhase='bite-'+bite;
        paintCharacter();
        applyMealBite(id,bite);
        if(bite>=spec.bites){
          mealTimer=setTimeout(()=>{
            if(!mealGuard())return;
            mealPhase='happy';
            const host=$('petAvatar')?.querySelector('.pet-art-front .pet-care-meal');
            if(host)host.innerHTML='';
            paintCharacter();
            restartBabyCare('food');
          },360);
        }else{
          mealTimer=setTimeout(()=>runBite(bite+1),400);
        }
      };
      mealTimer=setTimeout(()=>runBite(1),700);
    }
    if(isAnimalBabySnack){
      snackTimer=setTimeout(()=>{
        if(epoch!==dataEpoch||sequence!==actionSequence||dataReplacing||!isEnabled()||active()?.id!==p.id||petStage(p)!=='baby'||p.type!=='animal')return;
        snackPhase='happy';
        paintCharacter();
        restartBabyCare('food');
      },1150);
    }
    if(isAnimalBabyStorybook){
      const sbGuard=()=>epoch===dataEpoch&&sequence===actionSequence&&!dataReplacing&&isEnabled()&&active()?.id===p.id&&petStage(p)==='baby'&&p.type==='animal';
      sbTimer=setTimeout(()=>{
        if(!sbGuard())return;
        sbPhase='page';
        paintCharacter();
      },1150);
      sbPageTimer=setTimeout(()=>{
        if(!sbGuard())return;
        sbPhase='react';
        paintCharacter();
      },2250);
    }
    if(isAnimalBabyDance){
      const danceGuard=()=>epoch===dataEpoch&&sequence===actionSequence&&!dataReplacing&&isEnabled()&&active()?.id===p.id&&petStage(p)==='baby'&&p.type==='animal';
      danceTimer=setTimeout(()=>{
        if(!danceGuard())return;
        dancePhase='step-r';
        paintCharacter();
      },900);
      danceHopTimer=setTimeout(()=>{
        if(!danceGuard())return;
        dancePhase='hop';
        paintCharacter();
      },1800);
    }
    if(isAnimalBabyHide){
      for(const [ms,phase] of [[1000,'peek'],[1800,'exit'],[2350,'happy']])hideTimers.push(setTimeout(()=>{
        if(epoch!==dataEpoch||sequence!==actionSequence||dataReplacing||!isEnabled()||active()?.id!==p.id||petStage(p)!=='baby'||p.type!=='animal')return;
        hidePhase=phase;paintCharacter();speak(phase==='peek'?'ちらっ': '見つけた！');
      },ms));
      speak('どこにいるかな？'+(gained?' 愛情度 +'+gained:''));
    }
    if(isAnimalBabyBlanket){
      for(const [ms,phase] of [[650,'doze'],[2800,'wake']])blanketTimers.push(setTimeout(()=>{
        if(epoch!==dataEpoch||sequence!==actionSequence||dataReplacing||!isEnabled()||active()?.id!==p.id||petStage(p)!=='baby'||p.type!=='animal')return;
        blanketPhase=phase;paintCharacter();speak(phase==='doze'?'うとうと…':'すっきり');
      },ms));
    }
    const duration=isAnimalBabyBlanket?3400:isAnimalBabyHide?3450:isAnimalBabyMeal?(700+(MEAL_R2_PROPS[id].bites-1)*400+360+MEAL_R2_PROPS[id].happyMs):isAnimalBabySnack?2250:isAnimalBabyStorybook?3200:isAnimalBabyDance?2600:visualAction==='ball'?4100:visualAction==='brush'?2700:mood==='calm'&&(petStage()==='baby'||teenAction==='rest')?3200:1700;
    actionTimer=setTimeout(()=>{clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;restoreAdultFacing();if(item.type==='food'&&active()?.id===p.id)mealSleepOwner=p.id;paintCharacter();speak(moodMessage());syncSleep();},duration);
  }
  // Pointer events cover a tap or a sliding finger gesture on the character.
  // One gesture triggers exactly one "pet" action; dragging does not farm affection.
  function bindDirectPetting(){
    const stage=$('petAvatar');
    if(!stage)return;
    stage.setAttribute('role','button');
    stage.setAttribute('tabindex','0');
    stage.setAttribute('aria-label','キャラクターを直接なでる');
    let activePointer=null;
    stage.addEventListener('pointerdown',e=>{
      if(!isEnabled()||e.isPrimary===false||(e.pointerType==='mouse'&&e.button!==0))return;
      if(!e.target.closest('.pet-character'))return;
      activePointer=e.pointerId;
      e.preventDefault();
      stage.classList.add('pet-stroking');
      try{stage.setPointerCapture(e.pointerId);}catch(err){/* capture may be unavailable */ }
      touchCompanion();
    });
    const release=e=>{
      if(e.pointerId!==activePointer)return;
      activePointer=null;
      stage.classList.remove('pet-stroking');
    };
    for(const type of ['pointerup','pointercancel','lostpointercapture'])stage.addEventListener(type,release);
    stage.addEventListener('keydown',e=>{
      if(isEnabled()&&!e.repeat&&(e.key==='Enter'||e.key===' ')){
        e.preventDefault();
        touchCompanion();
      }
    });
  }
  function prepareMonthlyRecords(all,imports){
    const byMonth={};
    for(const tx of all){
      const month=tx.month||String(tx.date||'').slice(0,7);
      if(!/^\d{4}-\d{2}$/.test(month)||month>DB.currentMonth())continue;
      if(!byMonth[month])byMonth[month]=[];
      byMonth[month].push(tx);
    }
    return Object.keys(byMonth).sort().map(month=>{
      const tx=byMonth[month];let income=0,expense=0,normalExpense=0,unclassified=false,hasExpense=false;
      const cats={};
      for(const row of tx){
        const cat=row.category||'未分類';
        if(row.kind==='income')income+=Number(row.amount)||0;
        if(row.kind==='expense'){
          const v=A.effExpense(row);
          expense+=v;
          if(!row.isOtherPersonExpense&&cat==='未分類'&&!(row.ownShare!=null&&Number(row.ownShare)===0&&Number(row.advanceShare)>0&&Number(row.advanceShare)===Number(row.amount)))unclassified=true;
          if(v>0)hasExpense=true;
          if(!row.isTemporaryExpense){normalExpense+=v;cats[cat]=(cats[cat]||0)+v;}
        }
        if(row.kind==='refund'){
          const v=Number(row.amount)||0;
          expense-=v;normalExpense-=v;cats[cat]=(cats[cat]||0)-v;
          if(cat==='未分類')unclassified=true;
        }
      }
      for(const key of Object.keys(cats))cats[key]=Math.max(0,cats[key]);
      return {month,income,expense,normalExpense,cats,quality:A.cardCoverage(month,imports).complete&&!unclassified,
        hasExpense};
    });
  }
  // r9: configured months use the same evidence as month-end and analysis.
  // No profile/old completed month retains legacy CSV and completion semantics.
  async function prepareRewardEvidence(tx,imports,statuses){
    const done=new Set(statuses.filter(x=>x.completedAt).map(x=>x.month));
    const records=prepareMonthlyRecords(tx,imports);
    const model=HAM.ProfileClose?.model;
    const extra=()=>Promise.all([DB.get('settings','householdProfileV1'),...['accounts','pointAccounts','assetSnapshots','pointSnapshots'].map(k=>DB.getAll(k))]);
    const before=model?await extra():null;
    if(model){
      for(const r of records){
        const p=await model(r.month);
        if(!p)continue;
        r.quality=!!p.qualified;
        if(!p.completed)done.delete(r.month);
      }
    }
    const latest=await Promise.all([DB.getAll('transactions'),DB.getAll('cardImports'),DB.getAll('monthStatus')]);
    const stale=DB.stableStringify(latest)!==DB.stableStringify([tx,imports,statuses])||(model&&DB.stableStringify(await extra())!==DB.stableStringify(before));
    return {records,done,stale};
  }
  function createAward(rec,past,prev){
    const items=[];
    if(past.length===3){
      for(const cat of state.categories){
        const values=past.map(x=>x.cats[cat]||0),average=values.reduce((a,b)=>a+b,0)/3;
        const amount=rec.cats[cat]||0;
        if(values.filter(v=>v>0).length<2||average<1500)continue;
        const old=prev&&prev.items.find(x=>x.category===cat);
        if(old&&amount<=old.target*1.05){
          const previousBest=Number.isFinite(old.best)?old.best:old.target;
          const better=amount<=previousBest*0.92&&previousBest-amount>=500;
          items.push({category:cat,points:better?150:100,target:old.target,best:Math.min(previousBest,amount),kind:'maintain'});
        }else if(average-amount>=500&&amount<=average*0.92){
          items.push({category:cat,points:100,target:amount,best:amount,kind:'new'});
        }
      }
    }
    const bonus=rec.income>0&&rec.income-rec.expense>0?150:0;
    return {earnedAt:DB.now(),items,bonus,points:bonus+items.reduce((s,x)=>s+x.points,0)};
  }
  // Read-only guidance. No new reward, saved setting, or DB query.
  function challengeSnapshot(month,records,categories,awards,pet,done){
    if(!pet||month<pet.startedMonth)return null;
    const confirmed=awards[month];
    if(confirmed)return {month,confirmed,otherPet:confirmed.petId!==pet.id};
    const record=records.find(x=>x.month===month);
    const past=records.filter(x=>x.month<month&&x.quality&&x.hasExpense).slice(-3);
    const prev=awards[DB.prevMonth(month)]||null;
    const rows=[];
    if(past.length===3){
      for(const cat of categories){
        // Even if the user opted into these for existing rewards, do not encourage
        // reducing essential or one-off spending in this optional guidance.
        if(!DEFAULT_CATEGORIES.includes(cat)||['交通費','通信・光熱費'].includes(cat))continue;
        const values=past.map(x=>x.cats[cat]||0),average=values.reduce((a,b)=>a+b,0)/3;
        if(values.filter(v=>v>0).length<2||average<1500)continue;
        const old=prev?.items.find(x=>x.category===cat);
        const newTarget=Math.min(average-500,average*0.92);
        const maintainTarget=old?old.target*1.05:null;
        // The existing award accepts either maintaining the prior target or a new saving.
        const target=Math.floor(Math.max(newTarget,maintainTarget??-Infinity));
        const amount=record&&Object.hasOwn(record.cats,cat)?record.cats[cat]:null;
        rows.push({category:cat,average,target,amount,maintainTarget:maintainTarget===null?null:Math.floor(maintainTarget),newTarget:Math.floor(newTarget)});
      }
    }
    return {month,confirmed:null,past:past.map(x=>x.month),rows,hasRecord:!!record,quality:!!record?.quality,done:done.has(month)};
  }
  function renderChallenge(model){
    const box=$('petChallenge'),body=$('petChallengeContent');if(!box||!body)return;
    box.classList.toggle('hidden',!model);if(!model){body.textContent='';return;}
    $('petChallengeMonth').textContent=model.month.replace('-','年')+'月';
    const yen=n=>Math.round(n).toLocaleString('ja-JP')+'円';
    if(model.confirmed){
      const a=model.confirmed;
      body.innerHTML='<p class="pet-challenge-status">'+(model.otherPet?'他の相棒で記録済み':'月次報酬記録済み')+'</p><p>獲得済み：'+a.points.toLocaleString('ja-JP')+' pt ／ '+Math.min(100,Math.floor(Math.max(0,a.points)/5))+' コイン</p><p class="muted">追加報酬はありません。家計修正は既存の月次報酬再判定に従います。</p>';return;
    }
    const status=!model.hasRecord?'今月の明細待ち':!model.done?'月末更新待ち':!model.quality?'収支登録・取込・分類の確認待ち':'報酬判定待ち';
    const rows=model.rows.map(r=>'<div class="pet-challenge-row"><strong>'+safeText(r.category)+'</strong><span>今月の入力済み '+(r.amount===null?'—':yen(r.amount))+'</span><span>節約・維持の目安 '+yen(r.target)+' 以下</span><small>比較平均 '+yen(r.average)+(r.maintainTarget===null?'':' ／ 維持 '+yen(r.maintainTarget)+' 以下')+'</small></div>').join('');
    body.innerHTML='<p class="pet-challenge-status">'+status+'（未確定）</p><p class="muted">通常支出の入力済み金額と既存報酬の目安です。未入力・未取込の明細がある可能性があるため、今月の達成判定ではありません。</p>'+(model.past.length<3?'<p>比較可能な月があと '+(3-model.past.length)+' か月必要です。家計管理を続けると目安が表示されます。</p>':rows?'<p class="muted">比較月：'+model.past.join('・')+'</p>'+rows:'<p>現在、表示できる節約目安はありません。</p>')+'<p class="muted">必要な支出は優先してください。黒字・節約の報酬は月末更新後、既存条件で確定します。新しい報酬や追加の入力はありません。</p>';
  }
  async function rewardSnapshot(){
    await saveChain;
    const guard=await DB.householdEvidence();return {guard,tx:guard.transactions,imports:guard.cardImports,statuses:guard.monthStatus};
  }
  async function saveRewardLedger(guard,owner,awards,epoch){
    if(dataReplacing||epoch!==dataEpoch||active()?.id!==owner)return false;
    let committed=false;
    const task=saveChain.catch(()=>{}).then(async()=>{
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==owner)return;
      try{await DB.commitRewardLedger(guard,owner,awards,normalize);committed=true;}catch(e){console.warn('月次報酬はデータ変更のため再確認が必要です。',e);}
      if(committed&&!dataReplacing&&epoch===dataEpoch&&active()?.id===owner)state.awards=awards;
    });saveChain=task;await task;return committed;
  }
  async function syncRewards(){
    if(dataReplacing||!state.enabled||!active()){renderChallenge(null);return;}
    const epoch=dataEpoch;
    const {guard,tx,imports,statuses}=await rewardSnapshot();
    if(dataReplacing||epoch!==dataEpoch)return;
    const owner=active()?.id;
    if(!owner||!state.enabled)return;
    const {done,records,stale}=await prepareRewardEvidence(tx,imports,statuses);
    if(stale||dataReplacing||epoch!==dataEpoch||!state.enabled||active()?.id!==owner)return;
    const saved=normalize(guard.settings.find(x=>x.key===KEY)?.value);
    if(saved.activePet?.id!==owner||!saved.enabled||DB.stableStringify(saved.categories)!==DB.stableStringify(state.categories))return;
    const updated={...saved.awards};
    let changed=false;
    for(const r of records){
      if(r.month<active().startedMonth||!done.has(r.month)||!r.quality||updated[r.month])continue;
      const past=records.filter(x=>x.month<r.month&&x.quality&&x.hasExpense).slice(-3);
      const prev=updated[DB.prevMonth(r.month)]||null;
      updated[r.month]={...createAward(r,past,prev),petId:active().id};
      changed=true;
    }
    if(changed){if(!await saveRewardLedger(guard,owner,updated,epoch))return;}else state.awards=updated;
    if(!dataReplacing&&epoch===dataEpoch)renderChallenge(challengeSnapshot(DB.currentMonth(),records,state.categories,state.awards,active(),done));
  }
  async function rebuildRewards(){
    const p=active();if(dataReplacing||!p)return;
    const epoch=dataEpoch;
    if(!confirm('現在の相棒に付与済みの月次報酬を再判定します。他の相棒の報酬履歴は変更しません。現在のポイントや解放項目が減る場合があります。実行しますか？'))return;
    const {guard,tx,imports,statuses}=await rewardSnapshot();
    if(dataReplacing||epoch!==dataEpoch)return;
    const {done,records,stale}=await prepareRewardEvidence(tx,imports,statuses);
    if(stale||dataReplacing||epoch!==dataEpoch||active()?.id!==p.id)return;
    const saved=normalize(guard.settings.find(x=>x.key===KEY)?.value);if(saved.activePet?.id!==p.id||!saved.enabled||DB.stableStringify(saved.categories)!==DB.stableStringify(state.categories))return;const updated={...saved.awards};
    const owned=Object.keys(updated).filter(m=>updated[m].petId===p.id).sort();
    for(const month of owned){
      const r=records.find(x=>x.month===month);
      const prior=updated[month];
      if(!r||!done.has(month)||!r.quality){
        updated[month]={...prior,items:[],bonus:0,points:0}; // Preserve ownership even after a data correction.
        continue;
      }
      const past=records.filter(x=>x.month<month&&x.quality&&x.hasExpense).slice(-3);
      const prev=updated[DB.prevMonth(month)]||null;
      updated[month]={...createAward(r,past,prev),earnedAt:prior.earnedAt,petId:p.id};
    }
    if(!await saveRewardLedger(guard,p.id,updated,epoch))return;
    await render();
  }
  async function choosePet(type){
    if(dataReplacing||!state.enabled||active()||!PET_TYPES.some(t=>t.id===type))return;
    const p=newPet(type);
    const name=$('petNameInput')?.value.trim();
    if(name)p.name=name.slice(0,30);
    state.activePet=p;resetGrowth();
    if($('petNameInput'))$('petNameInput').value='';
    if(!state.startedMonth)state.startedMonth=p.startedMonth;
    faceStep=0;clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;
    await persist();
    await loadGrowth();
    setFacingTimer();
    await render();
  }
  async function restartPet(){
    if(dataReplacing||growthBusy||renamePending||!active())return;
    if(!confirm('育成中の相棒とお別れして、最初から育て直しますか？ この子の愛情度・個性は保存されません。過去の月次報酬や図鑑は残り、同じ月の報酬は再取得できません。'))return;
    resetCare();clearSleep();state.activePet=null;resetGrowth();faceStep=0;clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;
    hideVisitor();stopFacing();
    await persist();await render();
  }
  async function archivePet(){
    const p=active();
    if(dataReplacing||growthBusy||renamePending||!growthReady||!p||petStage()!=='adult')return;
    if(!confirm('成長した相棒を図鑑に保存して、新しい相棒を迎えられる状態にしますか？ 保存後はこの子との育成を続けられません。'))return;
    state.collection.push({...JSON.parse(JSON.stringify(p)),earnedPoints:petPoints(),
      finalLevel:level(),completedAt:DB.now(),finalPersonality:personality().name});
    resetCare();clearSleep();state.activePet=null;resetGrowth();faceStep=0;clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;
    hideVisitor();stopFacing();
    await persist();await render();
  }
  function closeRename(clearStatus=true){
    renameOwner=null;const form=$('petRenameForm'),input=$('petRenameInput'),button=$('petRenameOpen');
    if(form)form.classList.add('hidden');if(input)input.value='';if(button)button.setAttribute('aria-expanded','false');
    if(clearStatus&&$('petRenameStatus'))$('petRenameStatus').textContent='';
  }
  function renderRename(){
    const p=active(),busy=!!renamePending;
    if(renameOwner&&renameOwner!==p?.id)closeRename();
    for(const id of ['petRenameOpen','petRenameInput','petRenameSave','petRenameCancel'])if($(id))$(id).disabled=!p||busy;
    // Do not permit a lifecycle change during the single pending name write.
    for(const id of ['petArchive','petRestart'])if($(id))$(id).disabled=busy;
  }
  function openRename(){
    const p=active(),form=$('petRenameForm'),input=$('petRenameInput');if(!p||!form||!input||renamePending||dataReplacing)return;
    if(renameOwner===p.id&&!form.classList.contains('hidden')){closeRename();return;}
    renameOwner=p.id;input.value=p.name;form.classList.remove('hidden');$('petRenameOpen').setAttribute('aria-expanded','true');$('petRenameStatus').textContent='';renderRename();input.focus();
  }
  async function saveRename(){
    const p=active(),input=$('petRenameInput'),status=$('petRenameStatus'),epoch=dataEpoch;
    if(!p||!input||!status||renameOwner!==p.id||renamePending||dataReplacing||!state.enabled)return;
    const name=input.value.trim();if(!name||name.length>30){status.textContent='名前を1〜30文字で入力してください。';return;}
    if(name===p.name){closeRename(false);status.textContent='名前は変更されていません。';return;}
    const op={id:p.id,name,committed:false};renamePending=op;renderRename();status.textContent='保存中…';
    const expected=p.name;
    const job=saveChain.catch(()=>{}).then(async()=>{
      if(dataReplacing||epoch!==dataEpoch||active()?.id!==op.id)throw new Error('相棒が変更されました。');
      await DB.comparePetName(op.id,expected,name,normalize);
      op.committed=true;if(active()?.id===op.id)active().name=name;
    });
    // Restore/backup waits for the operation; a rejected name write does not poison the general queue.
    saveChain=job.catch(()=>{});
    try{
      await job;if(epoch!==dataEpoch||dataReplacing||active()?.id!==op.id)return;
      closeRename(false);status.textContent='名前を保存しました。';
      renderCompanionChoices();
      for(const host of [$('petAvatar'),$('petVisitor')])host?.querySelector('.pet-character')?.setAttribute('aria-label',name);
      void renderAlbum();
    }catch(err){if(epoch===dataEpoch&&!dataReplacing&&active()?.id===op.id){status.textContent='名前を保存できませんでした。別画面で変更された場合は再読み込みしてください。';console.warn('Pet name save failed',err);}}
    finally{if(renamePending===op)renamePending=null;renderRename();}
  }
  function renderCompanionChoices(){
    const p=active();
    if($('petChooser'))$('petChooser').classList.toggle('hidden',!!p);
    if($('petActiveArea'))$('petActiveArea').classList.toggle('hidden',!p);
    if($('petArchive'))$('petArchive').classList.toggle('hidden',!p||!growthReady||petStage()!=='adult');
    if($('petRestart'))$('petRestart').classList.toggle('hidden',!p);
    if($('petRecalculate'))$('petRecalculate').disabled=!p;
    if($('petCurrentType'))$('petCurrentType').textContent=p?
      p.name+'｜'+PET_TYPES.find(x=>x.id===p.type).label+'｜'+({baby:'幼体',teen:'中間体',adult:'成体'})[petStage()]:'';
    renderRename();
    if($('petTypeChoices'))$('petTypeChoices').innerHTML=p?'':PET_TYPES.map(t=>
      '<button type="button" class="pet-choice" data-pet-type="'+t.id+'">'+
      '<span class="pet-choice-preview">'+characterHtml(false,{type:t.id,name:t.label,traits:{pet:0,food:0,play:0,calm:0},affection:0},'front')+'</span>'+
      '<strong>'+t.label+'</strong><small>'+t.hint+'</small></button>').join('');
  }
  function renderStarterGallery(){
    const container=$('petStarterGallery');if(!container)return;
    for(const [id,view] of [['petPreviewFront','front'],['petPreviewSide','left']]){
      const button=$(id);if(!button)continue;
      button.classList.toggle('is-active',starterPreviewFacing===view);
      button.setAttribute('aria-pressed',String(starterPreviewFacing===view));
    }
    container.innerHTML=PET_TYPES.map(t=>'<div class="pet-choice pet-starter-card">'+
      '<span class="pet-choice-preview">'+characterHtml(false,{
        type:t.id,name:t.label,traits:{pet:0,food:0,play:0,calm:0},affection:0
      },starterPreviewFacing)+'</span><strong>'+safeText(t.label)+'</strong></div>').join('');
  }
  // Album r1: derived view only. Never writes a reward, an achievement or a setting.
  let albumSerial=0,albumSelected=null;
  function clearAlbum(){albumSerial++;albumSelected=null;const el=$('petAlbumContent');if(el)el.textContent='';const box=$('petAlbum');if(box)box.open=false;}
  function albumDate(raw){
    if(typeof raw!=='string'||!/^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2}))?$/.test(raw)||!Number.isFinite(Date.parse(raw)))return '';
    const day=raw.slice(0,10),d=new Date(day+'T00:00:00Z');
    if(d.toISOString().slice(0,10)!==day)return '';
    if(raw.length===10)return day;
    const local=new Date(raw);return local.getFullYear()+'-'+String(local.getMonth()+1).padStart(2,'0')+'-'+String(local.getDate()).padStart(2,'0');
  }
  function albumModel(p,growth,awards,archived){
    const rows=Object.entries(awards||{}).filter(([m,a])=>/^\d{4}-(0[1-9]|1[0-2])$/.test(m)&&m<=DB.currentMonth()&&a?.petId===p.id).sort((a,b)=>b[0].localeCompare(a[0])).map(([month,a])=>({month,bonus:a.bonus>0,items:a.items.filter(x=>x.points>0),points:a.points}));
    const events=[];const add=(label,date,stage)=>{if(date)events.push({label,date,stage});};
    add('相棒を迎えた日',p.id==='legacy-companion'?'':albumDate(p.bornAt),'baby');
    if(growth&&DB.validPetGrowth(growth)){
      if(growth.stage!=='baby')add('中間体に成長',albumDate(growth.teenAt),'teen');
      if(growth.stage==='adult')add('成体に成長',albumDate(growth.adultAt),'adult');
    }
    if(archived)add('図鑑に保存',albumDate(p.completedAt),'adult');
    const black=rows.filter(r=>r.bonus),saved=rows.filter(r=>r.items.some(x=>x.kind==='new')),maintained=rows.filter(r=>r.items.some(x=>x.kind==='maintain'));
    return {rows,events,black,saved,maintained};
  }
  async function renderAlbum(){
    const box=$('petAlbum'),body=$('petAlbumContent'),select=$('petAlbumOwner');if(!box||!body||!select)return;
    const serial=++albumSerial,epoch=dataEpoch;
    const pets=[...(active()?[{p:active(),archived:false}]:[]),...state.collection.map(p=>({p,archived:true}))];
    if(!pets.some(x=>x.p.id===albumSelected))albumSelected=pets[0]?.p.id||null;
    box.classList.toggle('hidden',!state.enabled);$('petAlbumHint').textContent=pets.length?'一緒に過ごした記録':'相棒を迎えると記録が並びます';
    if(!box.open){body.textContent='';return;}
    select.replaceChildren();for(const x of pets){const opt=document.createElement('option');opt.value=x.p.id;opt.textContent=(x.archived?'歴代：':'現在：')+x.p.name;select.append(opt);}select.disabled=!pets.length;select.value=albumSelected||'';
    const owner=pets.find(x=>x.p.id===albumSelected);if(!owner){body.innerHTML='<p class="muted">表示できる相棒の記録はまだありません。</p>';return;}
    const {p,archived}=owner;let growth=null,unavailable=false;
    body.innerHTML='<p class="muted">記録を確認しています。</p>';
    if(archived){try{const row=await DB.get('settings',GROWTH_PREFIX+p.id);if(row){if(DB.validPetGrowth(row.value))growth=row.value;else unavailable=true;}}catch(_){unavailable=true;}}
    else{growth=growthReady&&growthOwner===p.id?growthRecord:null;unavailable=!growthReady;}
    if(serial!==albumSerial||epoch!==dataEpoch||dataReplacing||!state.enabled||!box.open)return;
    let journal=null,carry=null,journalFailed=false;try{const row=await DB.get('settings',JOURNAL_PREFIX+p.id),cr=await DB.get('settings',CARRY_PREFIX+p.id);journal=row?.value;carry=cr?.value;if(row&&!validJournal(journal)||cr&&!validCarry(carry))journalFailed=true;}catch(_){journalFailed=true;}
    if(serial!==albumSerial||epoch!==dataEpoch||dataReplacing||!state.enabled||!box.open)return;
    const m=albumModel(p,growth,state.awards,archived),stage=archived?'adult':petStage(p),monthLabel=x=>x.replace('-','年')+'月';
    const card=(icon,title,count,rows)=>'<div class="album-medal '+(count?'':'album-empty-medal')+'"><span aria-hidden="true">'+icon+'</span><div><strong>'+title+'</strong><small>'+(count?count+'か月・初回 '+monthLabel(rows[rows.length-1].month):'記録なし')+'</small></div></div>';
    const dateLabel=d=>d.replace('-','年').replace('-','月')+'日';
    body.innerHTML='<div class="album-hero"><span class="pet-archive-preview">'+characterHtml(false,p,'front',stage)+'</span><div><strong>'+safeText(p.name)+'</strong><small>'+STAGE_NAMES[stage]+'・'+(archived?'図鑑に保存済み':'現在の相棒')+'</small><small>月次報酬台帳 '+m.rows.length+'か月分</small></div></div>'+
      '<h3>思い出</h3>'+(m.events.length?'<div class="album-timeline">'+m.events.map(e=>'<div class="album-event"><span class="pet-archive-preview">'+characterHtml(false,p,'front',e.stage)+'</span><div><strong>'+e.label+'</strong><small>'+dateLabel(e.date)+'</small></div></div>').join('')+'</div>':'<p class="muted">日付の記録はまだありません。</p>')+
      '<p class="muted">'+(unavailable?'成長日の読込ができませんでした。再確認してください。':'日付が記録されている思い出のみ表示します。')+'</p><h3>記念カード・実績</h3><div class="album-medals">'+card('★','実収支プラス',m.black.length,m.black)+card('✧','節約の達成',m.saved.length,m.saved)+card('❖','節約水準の維持',m.maintained.length,m.maintained)+'</div>'+
      '<h3>交流の記念カード</h3>'+(journalFailed?'<p class="muted">交流記録を確認できません。</p>':journalCards(journal,carry))+'<p class="muted">旧版の引継ぎ日数と記録開始以降のお世話を合算します。お世話した日を1日1回記録します。連続でなくても大丈夫です。ポイント・コインは増えません。</p>'+
      '<h3>月ごとの記録</h3>'+(m.rows.length?'<div class="album-months">'+m.rows.map(r=>'<details><summary><strong>'+monthLabel(r.month)+'</strong><span>'+r.points.toLocaleString('ja-JP')+' pt</span></summary><p>'+([...(r.bonus?['実収支プラス']:[]),...r.items.map(i=>safeText(i.category)+(i.kind==='maintain'?'・維持':'・節約'))].join(' ／ ')||'現在の台帳に成果の記録なし')+'</p></details>').join('')+'</div>':'<p class="muted">月次報酬が記録されるとここに並びます。</p>')+
      '<p class="muted">家計の記念カード・月ごとの記録は報酬台帳に基づき、報酬再判定で実績は変わります。交流の記念カードは別の記録です。記録月数は月末確定の保証ではありません。追加のポイント・コインや家具は獲得しません。</p>';
  }
  function renderArchives(){
    if(!$('petArchiveList'))return;
    if(!state.collection.length){
      $('petArchiveList').innerHTML='<p class="muted">成体まで育てて図鑑に保存すると、ここに歴代の相棒が並びます。</p>';return;
    }
    $('petArchiveList').innerHTML=state.collection.map((p,i)=>
      '<div class="pet-archive-entry"><span class="pet-archive-preview">'+characterHtml(false,p,'front')+'</span>'+
      '<div><strong>'+safeText(p.name)+'</strong><small>'+safeText(PET_TYPES.find(t=>t.id===p.type)?.label||'相棒')+
      '・Lv.'+Number(p.finalLevel||1)+'・愛情度'+Math.floor(p.affection)+'/100</small>'+
      '<small>'+safeText(p.finalPersonality||petPersonality(p).name)+'｜'+safeText(String(p.completedAt||'').slice(0,10))+'</small></div></div>').join('');
  }
  function prefersReducedMotion(){return typeof window.matchMedia==='function'&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;}
  function changeTeenFacing(art,dir){for(const d of ['front','left','back','right'])art.classList.toggle('pet-art-'+d,d===dir);art.dataset.artFacing=dir;}
  // Independent furniture trial: reuse the same direction artwork as the ordinary turn timer.
  window.__furnPose=function(dir){
    if(current!=='pet'||!state?.enabled||!active())return;
    if(!dir){paintCharacter();return;}
    const ch=$('petAvatar')?.querySelector('.pet-character'),art=ch?.querySelector('.pet-illustration');
    if(!ch||!art)return;
    if(ch.dataset.facing!==dir){
      if(liveStage(ch.dataset.growth,active()))changeTeenFacing(art,dir);
      else art.outerHTML=appendBond30Layer(HAM.PetIllustration.draw({type:active().type,stage:petStage(),direction:dir,mood:'idle',affection:active().affection,trait:personality().id}),active(),petStage(),null);
      ch.dataset.facing=dir;
    }
    refreshTeen();
  };

  function stopFacing(){if(facingTimer){clearInterval(facingTimer);facingTimer=null;}}
  function setFacingTimer(){
    stopFacing();
    if(dataReplacing||!state?.enabled||!active()||!['home','pet','history'].includes(current)||document.hidden||document.body.classList.contains('app-locked')||prefersReducedMotion())return;
    facingTimer=setInterval(()=>{
      if(sleepState||careArrival||mood!=='idle'||(petStage()==='baby'&&careHungry())||prefersReducedMotion()||document.querySelector('#petVisitor.pet-home-held'))return;
      faceStep=bondFacingStep(active(),faceStep);
      document.querySelectorAll('#petAvatar .pet-character,#petVisitor .pet-character')
        .forEach(el=>{
          if(el.closest?.('#petAvatar[data-furn-travel]'))return;
          el.dataset.facing=facing();
          // Animate only the new illustration layer, not saved pet state.
          const oldArt=el.querySelector('.pet-art');
          if(oldArt&&active()){
            if(liveStage(el.dataset.growth,active())){changeTeenFacing(oldArt,facing());return;}
            oldArt.outerHTML=appendBond30Layer(HAM.PetIllustration.draw({
              type:active().type,stage:petStage(),direction:facing(),
              mood,affection:active().affection,trait:personality().id
            }),active(),petStage(),null);
            const newArt=el.querySelector('.pet-illustration');
            if(newArt){
              newArt.classList.add('pet-turning');
              newArt.addEventListener('animationend',event=>{
                if(event.target===newArt)newArt.classList.remove('pet-turning');
              },{once:true});
            }
          }
        });
      refreshTeen();
    },3500);
  }
  window.__furnEligibility=()=>({id:!dataReplacing&&state?.enabled?active()?.id||null:null,affection:active()?.affection||0,lv:level(),food:activeRewardFor(['食費']),daily:activeRewardFor(['日用品']),hobby:activeRewardFor(['趣味費','漫画・本','娯楽費']),awards:JSON.parse(JSON.stringify(state?.awards||{}))});
  function renderStats(){
    window.__furnRefreshState?.();
    paintCare();
    const p=active(),total=points(),lv=level(total),next=LEVEL_THRESHOLDS[lv]||null;
    if($('petLevel'))$('petLevel').textContent='Lv. '+lv;
    if($('petScore'))$('petScore').textContent=total.toLocaleString('ja-JP')+' pt';
    if($('petAffection'))$('petAffection').textContent=Math.floor(p?.affection||0)+'/100';
    if($('petAffectionBar'))$('petAffectionBar').style.width=(p?.affection||0)+'%';
    if($('petProgressBar'))$('petProgressBar').style.width=next?((total-(LEVEL_THRESHOLDS[lv-1]||0))/(next-(LEVEL_THRESHOLDS[lv-1]||0))*100)+'%':'100%';
    if($('petProgressText'))$('petProgressText').textContent=next?'次のLvまで '+(next-total)+' pt':'最高Lvに到達しました。';
    renderGrowth();
    if($('petPersonality'))$('petPersonality').textContent=personality().name;
    todayReset();
    if($('petDailyCap'))$('petDailyCap').textContent=p?.affection>=100?'愛情度100・性格は触れ合いで変化します':'今日の愛情 +'+(p?.daily.used||0)+'/'+bondDailyCap(p);
    if($('petActions'))$('petActions').innerHTML=ACTIONS.map(a=>{
      const unlocked=actionAvailable(a);
      const detail=a.categories?'（'+a.categories.join('・')+'の節約報酬）':a.id==='brush'?'（愛情20 / Lv.2）':a.id==='ball'?'（愛情50 / Lv.2）':('（Lv.'+a.level+'）');
      return '<button type="button" data-pet-action="'+a.id+'" '+(unlocked?'':'disabled')+' class="pet-action">'+
        '<span class="pet-action-icon">'+a.icon+'</span><span>'+a.label+'</span>'+
        (unlocked?'':'<small>'+safeText(detail)+'</small>')+'</button>';
    }).join('');
    if($('petCatalog'))$('petCatalog').innerHTML=ACTIONS.map(a=>'<span class="pet-catalog-item '+(actionAvailable(a)?'is-open':'')+'">'+safeText(a.label)+(actionAvailable(a)?' ✓':' 🔒')+'</span>').join('');
    if($('petAwards')){
      const rows=Object.entries(state.awards).sort((a,b)=>b[0].localeCompare(a[0]));
      $('petAwards').innerHTML=rows.length?rows.slice(0,8).map(([month,r])=>{
        const titles=r.items.map(x=>safeText(x.category)+(x.kind==='maintain'?' 維持':' 節約')+' +'+x.points);
        if(r.bonus)titles.push('実収支プラス +'+r.bonus);
        return '<div class="pet-award-row"><strong>'+safeText(month)+'</strong><div>'+
          (titles.length?titles.join(' / '):'報酬条件に該当する分類なし')+'</div><b>+'+r.points+' pt</b></div>';
      }).join(''):'<p class="muted">対象月の月末更新と、設定に応じた収支登録・取込・分類の確認が揃うと、月1回の成果がここに記録されます。</p>';
    }
  }
  async function render(){
    if(dataReplacing||!isEnabled())return;
    const epoch=dataEpoch;
    if(redrawBusy){rerender=true;return;}
    redrawBusy=true;
    try{
      if(!active()||growthReady||await loadGrowth())await syncRewards();
      if(dataReplacing||epoch!==dataEpoch)return;
      if(!sleepEligible()||sleepOwner!==active()?.id||sleepStage!==petStage())clearSleep();
      paintCharacter();
      syncSleep();
      renderStats();void renderJournal();
      renderCompanionChoices();
      renderStarterGallery();
      renderArchives();
      void renderAlbum();
      speak(moodMessage());
      if($('petStartMonth'))$('petStartMonth').textContent=active()?.startedMonth||'-';
      if($('petCategoryOptions'))$('petCategoryOptions').innerHTML=CATEGORY_LIST.map(cat=>
        '<label class="pet-category-choice"><input type="checkbox" data-pet-category="'+safeText(cat)+'" '+
        (state.categories.includes(cat)?'checked':'')+'><span>'+safeText(cat)+'</span></label>').join('');
    }catch(err){
      renderChallenge(null);
      console.error('Pet game render failed',err);
      if($('petSpeech'))$('petSpeech').textContent='育成データを確認できませんでした。家計データは変更していません。';
    }finally{
      redrawBusy=false;
      if(rerender){rerender=false;void render();}
    }
  }
  // Home placement is session-local UI state, never part of a saved companion.
  function clampHomePosition(el,x,y){
    const width=document.documentElement.clientWidth||global.innerWidth;
    const height=document.documentElement.clientHeight||global.innerHeight;
    const nav=document.querySelector('.bottom-nav');
    const navTop=nav?nav.getBoundingClientRect().top:height;
    const bottom=navTop>0&&navTop<height?navTop:height;
    const w=el.offsetWidth,h=el.offsetHeight;
    if(!w||!h)return null;
    // Reserve the sprite's overhang and normal idle steps as well as the button box.
    const minX=Math.min(24,Math.max(0,width-w)),minY=Math.min(16,Math.max(0,bottom-h));
    const maxX=Math.max(minX,width-w-16),maxY=Math.max(minY,bottom-h-16);
    return {x:Math.max(minX,Math.min(maxX,x)),y:Math.max(minY,Math.min(maxY,y))};
  }
  function applyHomePosition(el,x,y){
    const p=clampHomePosition(el,x,y);
    if(!p)return;
    homePosition=p;
    el.style.left=p.x+'px';el.style.top=p.y+'px';
    el.style.right='auto';el.style.bottom='auto';
  }
  function restoreHomePosition(){
    const el=$('petVisitor');
    if(homePosition&&el&&el.classList.contains('pet-home-companion'))
      applyHomePosition(el,homePosition.x,homePosition.y);
  }
  function bindHomeDrag(visitor){
    let gesture=null,suppressClick=false;
    visitor.addEventListener('pointerdown',e=>{
      if(gesture||e.isPrimary===false||(e.pointerType==='mouse'&&e.button!==0))return;
      suppressClick=false;
      const r=visitor.getBoundingClientRect();
      gesture={id:e.pointerId,x:e.clientX,y:e.clientY,left:r.left,top:r.top,dragged:false};
      visitor.classList.add('pet-home-held');
      syncSleep();
      try{visitor.setPointerCapture(e.pointerId);}catch(err){/* implicit capture may still apply */}
    });
    visitor.addEventListener('pointermove',e=>{
      if(!gesture||gesture.id!==e.pointerId)return;
      const dx=e.clientX-gesture.x,dy=e.clientY-gesture.y;
      if(!gesture.dragged&&Math.hypot(dx,dy)<8)return;
      gesture.dragged=true;suppressClick=true;
      if(e.cancelable)e.preventDefault();
      applyHomePosition(visitor,gesture.left+dx,gesture.top+dy);
    });
    const finish=e=>{
      if(!gesture||gesture.id!==e.pointerId)return;
      if(e.type==='pointerup'){
        const dx=e.clientX-gesture.x,dy=e.clientY-gesture.y;
        if(gesture.dragged||Math.hypot(dx,dy)>=8){
          suppressClick=true;
          applyHomePosition(visitor,gesture.left+dx,gesture.top+dy);
        }
      }else suppressClick=true;
      const dragged=gesture.dragged||(e.type==='pointerup'&&suppressClick);
      gesture=null;
      visitor.classList.remove('pet-home-held');
      syncSleep();
      if(dragged&&sleepState){sleepQueued=null;sleepController?.wakeOnly();}
      try{if(visitor.hasPointerCapture(e.pointerId))visitor.releasePointerCapture(e.pointerId);}catch(err){}
    };
    for(const type of ['pointerup','pointercancel','lostpointercapture'])visitor.addEventListener(type,finish);
    visitor.addEventListener('keydown',e=>{
      if(e.key==='Enter'||e.key===' ')suppressClick=false;
    });
    visitor.addEventListener('click',e=>{
      if(!suppressClick)return;
      suppressClick=false;e.preventDefault();e.stopImmediatePropagation();
    },true);
    visitor.addEventListener('contextmenu',e=>e.preventDefault());
  }
  function hideVisitor(){
    if(visitTimer){clearTimeout(visitTimer);visitTimer=null;}
    const el=$('petVisitor');if(el)el.remove();
  }
  function maybeVisit(name){
    const existing=$('petVisitor');
    if(name==='home'&&!dataReplacing&&state.enabled&&active()&&existing?.classList.contains('pet-home-companion')&&existing.dataset.petId===active().id&&existing.querySelector('.pet-character')?.dataset.growth===petStage()){paintHomeSleep();return;}
    hideVisitor();
    if(dataReplacing||!state.enabled||!active()||!['home','history'].includes(name))return;
    if(document.body.classList.contains('app-locked')||document.querySelector('dialog[open]'))return;
    const homeCompanion=name==='home';
    // Keep a small, background-free companion on Home. Visits to History stay rare.
    if(!homeCompanion&&(Date.now()-lastVisit<30*60*1000||Math.random()>0.22))return;
    if(!homeCompanion)lastVisit=Date.now();
    const visitor=document.createElement('button');
    visitor.type='button';visitor.id='petVisitor';
    visitor.className='pet-visitor '+(homeCompanion?'pet-home-companion':'pet-guest-companion');
    visitor.setAttribute('aria-label','相棒の部屋へ移動');
    visitor.setAttribute('title',homeCompanion?'タップで相棒の部屋へ・ドラッグで移動':'相棒の部屋へ');
    visitor.dataset.petId=active().id;
    visitor.innerHTML=characterHtml(true,active(),homeCompanion&&sleepState?'front':facing());
    visitor.onclick=()=>{
      if(homeCompanion&&sleepState){sleepQueued=null;sleepController?.wakeOnly();return;}
      hideVisitor();if(navigate)void navigate('pet');
    };
    document.body.appendChild(visitor);
    if(homeCompanion){bindHomeDrag(visitor);restoreHomePosition();paintHomeSleep();if(bond30Owner!==active().id)void loadBond30State(active().id,dataEpoch);}
    if(!homeCompanion)visitTimer=setTimeout(hideVisitor,6500);
  }
  function onScreen(name){
    if(name!==current&&(visualAction==='ball'||visualAction==='snack'||visualAction==='storybook'||visualAction==='dance'||visualAction==='hide'||visualAction==='blanket'||visualAction==='feed'||visualAction==='fruit'||visualAction==='feast'||(liveStage()&&teenAction))){clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';teenAction='';actionSequence++;restoreAdultFacing();paintCharacter();}
    // Navigation is not a touch. Preserve the same controller and remaining time.
    if(name!==current&&current==='pet'){sleepQueued=null;closeRename();}
    current=name;
    HAM.PetRoom?.onScreen(name);
    if(name==='pet'){hideVisitor();paintCharacter();void render();}
    else maybeVisit(name);
    syncSleep();
    setFacingTimer();
  }
  async function init(onNavigate){
    if(initialized)return;
    initialized=true;navigate=onNavigate;
    const stored=await DB.get('settings',KEY);
    state=normalize(stored&&stored.value);
    await loadGrowth();
    if(state.enabled&&active())await loadBond30State(active().id,dataEpoch);
    setVisible();
    if($('petEnabled'))$('petEnabled').addEventListener('change',e=>{void setEnabled(e.target.checked);});
    bindDirectPetting();
    if($('petActions'))$('petActions').addEventListener('click',e=>{
      const b=e.target.closest('[data-pet-action]');if(b)void interact(b.dataset.petAction);
    });
    if($('petCategoryOptions'))$('petCategoryOptions').addEventListener('change',e=>{
      if(dataReplacing)return;
      const input=e.target.closest('[data-pet-category]');
      if(!input)return;
      const cat=input.dataset.petCategory;
      if(!CATEGORY_LIST.includes(cat))return;
      state.categories=CATEGORY_LIST.filter(k=>k===cat?input.checked:state.categories.includes(k));
      void persist();
    });
    if($('petCarrySubmit'))$('petCarrySubmit').onclick=()=>void importCarry();
    if($('petGiftColors'))$('petGiftColors').addEventListener('click',e=>{const b=e.target.closest('[data-gift-color]');if(b)void selectGift(b.dataset.giftColor);});
    if($('petBond30Actions'))$('petBond30Actions').addEventListener('click',e=>{const b=e.target.closest('[data-bond30-equip]');if(b)void setBond30Equipped(b.dataset.bond30Equip==='true');});
    if($('petAlbum'))$('petAlbum').addEventListener('toggle',()=>{if(state&&!dataReplacing)void renderAlbum();});
    if($('petAlbumOwner'))$('petAlbumOwner').onchange=e=>{albumSelected=e.target.value;void renderAlbum();};
    if($('petRecalculate'))$('petRecalculate').onclick=()=>void rebuildRewards();
    if($('petRefresh'))$('petRefresh').onclick=()=>void render();
    if($('petPreviewFront'))$('petPreviewFront').onclick=()=>{starterPreviewFacing='front';renderStarterGallery();};
    if($('petPreviewSide'))$('petPreviewSide').onclick=()=>{starterPreviewFacing='left';renderStarterGallery();};
    if($('petTypeChoices'))$('petTypeChoices').addEventListener('click',e=>{
      const b=e.target.closest('[data-pet-type]');
      if(b)void choosePet(b.dataset.petType);
    });
    if($('petRenameOpen'))$('petRenameOpen').onclick=openRename;
    if($('petRenameCancel'))$('petRenameCancel').onclick=()=>{closeRename();$('petRenameOpen').focus();};
    if($('petRenameForm'))$('petRenameForm').onsubmit=e=>{e.preventDefault();void saveRename();};
    if($('petRestart'))$('petRestart').onclick=()=>void restartPet();
    if($('petArchive'))$('petArchive').onclick=()=>void archivePet();
    if($('petGrowthAdvance'))$('petGrowthAdvance').onclick=()=>void changeGrowth(true);
    if($('petGrowthHold'))$('petGrowthHold').onclick=()=>void changeGrowth(false);
    if($('petGrowthReopen'))$('petGrowthReopen').onclick=()=>{growthOpen=true;renderGrowth();};
    if($('petGrowthRetry'))$('petGrowthRetry').onclick=async()=>{if(growthBusy)return;growthBusy=true;renderGrowth();try{await loadGrowth();}finally{growthBusy=false;}await render();};
    document.addEventListener('visibilitychange',()=>{if((!document.hidden&&visualAction==='blanket'&&blanketStartedAt&&Date.now()-blanketStartedAt>=3400)||(document.hidden&&(visualAction==='snack'||visualAction==='storybook'||visualAction==='dance'||visualAction==='hide'||visualAction==='blanket'||visualAction==='feed'||visualAction==='fruit'||visualAction==='feast'))){clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';actionSequence++;paintCharacter();}setFacingTimer();syncSleep();});
    // The existing app lock toggles body class without navigating away.
    if(typeof MutationObserver!=='undefined')new MutationObserver(()=>{if(document.body.classList.contains('app-locked')&&(visualAction==='snack'||visualAction==='storybook'||visualAction==='dance'||visualAction==='hide'||visualAction==='blanket'||visualAction==='feed'||visualAction==='fruit'||visualAction==='feast')){clearTimeout(actionTimer);clearSnackPhase();clearStorybookPhase();clearDancePhase();clearHidePhase();clearBlanketPhase();clearMealPhase();mood='idle';visualAction='';actionSequence++;paintCharacter();}syncSleep();}).observe(document.body,{attributes:true,attributeFilter:['class']});
    global.addEventListener('pagehide',()=>{if(visualAction==='hide'||visualAction==='blanket'){clearTimeout(actionTimer);clearHidePhase();clearBlanketPhase();mood='idle';visualAction='';actionSequence++;paintCharacter();}if(carePresent){carePresent=false;stopCareTimer();void writeCare('leave');}});
    global.addEventListener('pageshow',()=>syncSleep());
    global.addEventListener('resize',restoreHomePosition);
    // Defaults are intentionally OFF; no extra persistent data is written until enabled.
  }
  HAM.PetGame={init,onScreen,render,isEnabled,setEnabled,flushPendingSave,flushCompanionSave,replaceStoredData,normalizeLegacyForRoom:value=>normalize(value),sleepSnapshot:()=>sleepController?.snapshot()||null,
    _test:{fullness,careBand,prepareMonthlyRecords,createAward,level,normalize,newPet,petStage,petPoints,stageForLevel,petPersonality,bondDailyCap,bondGain,bondIdleScale,bondFacingStep,bondIdleMessage,bondReply,actionAvailable,validJournal,journalNext,validGift,giftUnlocked,validCarry,carryLimit,totalBondDays,nextCarry,bondMilestoneLabel,validBond30,bond30UnlockedDays,bond30ActiveFor,loadBond30State,syncBond30Dom,sleepSnapshot:()=>sleepController?.snapshot()||null}};
})(window);
