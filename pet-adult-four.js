/* Adopted r2 live adapter; PetGame owns action/sleep/save state. */
(function(g){'use strict';
const H=g.HAM,A=H.AdultFourArt,C=H.PetAdultFourCore,dirs=['front','left','back','right'],mq=matchMedia('(prefers-reduced-motion: reduce)');
let target,layer,read,core,timer=0,generation=0,key='',last='',nextBlink=0,nextMotion=0,blinkAt=-1,motionAt=-1,previousDir=-1;
const clamp=(n,a=0,b=1)=>Math.max(a,Math.min(b,n)),mix=C.mixTrack;
function halt(){clearTimeout(timer);timer=0;}
function stop(){halt();generation++;if(layer){delete layer.parentNode?.dataset?.fourLive;if(target)delete target.dataset.adultAction;layer.remove();}target=layer=read=core=null;key=last='';}
function load(p){return new Promise((ok,no)=>{const im=new Image();im.onload=()=>ok(im);im.onerror=()=>no(Error(p));im.src=p+'?v=0271c1';});}
function reset(now){nextBlink=now+3000+Math.random()*2500;nextMotion=now+4200+Math.random()*2300;blinkAt=motionAt=-1;previousDir=-1;}
function available(){return target?.isConnected&&layer?.isConnected&&!document.hidden&&!document.body.classList.contains('app-locked')&&!!read?.();}
function update(ch,getState){const art=ch?.querySelector('.pet-illustration'),species=ch?.dataset.type;if(!art||ch.dataset.growth!=='adult'||!A.SPECIES[species]){stop();return;}
 if(ch===target&&layer?.parentNode===art){read=getState;refresh();return;}
 stop();target=ch;read=getState;const token=generation;layer=document.createElement('span');layer.className='adult-four-live';layer.hidden=true;layer.innerHTML='<canvas width="640" aria-hidden="true"></canvas><span class="four-shadow" hidden></span><img class="four-ball" alt="" hidden>';art.append(layer);reset(performance.now());
 C.create(species,load).then(result=>{if(token!==generation||!layer?.isConnected)return;core=result;const c=layer.querySelector('canvas');c.height=core.height;layer.dataset.species=species;layer.querySelector('img').src=core.ballImage.src;layer.hidden=false;art.dataset.fourLive='true';refresh();}).catch(e=>{if(token===generation){console.error('Adult four artwork load failed',e);stop();}});
}
function refresh(){halt();if(available()&&core)draw();}
function ball(p,reduced,c,species){const q=A.BALL[species], [r,l]=q.turn,d=reduced?3:p<.06125?0:p<r?3:p<l?0:p<.875?1:0;
 const k=mix(A.PLAY_TRACKS[species].chase,p),roll=mix(A.PLAY_TRACKS[species].roll,p),shadow=mix(A.PLAY_TRACKS[species].shadow,p),box=layer.getBoundingClientRect(),bounds=target.closest('#petRoom')?.getBoundingClientRect()||box,scale=box.width/Math.max(1,layer.offsetWidth),sc=layer.offsetWidth/640;
 const cap=Math.max(0,(bounds.right-box.right-4)/Math.max(.01,scale)),dx=reduced?0:Math.min(cap,k[1]*layer.offsetWidth),dy=reduced?0:k[2]*layer.offsetHeight;let x=460+q.size/2+roll[1]*q.size,y=q.floor-q.size/2+roll[2]*q.size,angle=roll[3],ground=shadow[4];
 const v=(a,b,u)=>a+(b-a)*clamp(u);if(species==='fantasy'&&!reduced){if(p>=.4875&&p<.825){const a=d===3?q.right:d===1?q.left:q.front;if(p<.5375){x=v(460+q.size/2+1.3139*q.size,a[0]+dx/sc,(p-.4875)/.05);y=v(q.floor-q.size/2,a[1]+dy/sc,(p-.4875)/.05);}else{x=a[0]+dx/sc;y=a[1]+dy/sc;}ground=0;}else if(p>=.825&&p<.8725){x=q.left[0];y=v(q.left[1],q.floor-q.size/2,(p-.825)/.0475);ground=p>.868?1:0;}else if(p>=.8725){x=v(q.left[0],q.left[0]-20,(p-.8725)/.06);y=q.floor-q.size/2;}}
 c.style.transform=`translate(${dx}px,${dy}px)`;const b=layer.querySelector('.four-ball'),sh=layer.querySelector('.four-shadow'),sz=q.size*sc,bx=clamp(x*sc-sz/2,(bounds.left-box.left+2)/Math.max(.01,scale),Math.max((bounds.left-box.left+2)/Math.max(.01,scale),(bounds.right-box.left-2)/Math.max(.01,scale)-sz)),by=clamp(y*sc-sz/2,(bounds.top-box.top+2)/Math.max(.01,scale),Math.max((bounds.top-box.top+2)/Math.max(.01,scale),(bounds.bottom-box.top-2)/Math.max(.01,scale)-sz));
 Object.assign(b.style,{left:bx+'px',top:by+'px',width:sz+'px',height:sz+'px',opacity:reduced?1:roll[4],transform:`rotate(${angle}deg)`});b.hidden=!reduced&&roll[4]<=0;Object.assign(sh.style,{left:bx+'px',top:(q.floor*sc-2)+'px',width:sz+'px',height:Math.max(3,sz*.18)+'px',opacity:ground});sh.hidden=b.hidden||ground<=0;c.dataset.ballPhase=p<.4875?'chase':p<.60?'pickup':p<.825?'return':p<.875?'release':'finish';return d;
}
function draw(){if(!available()||!core){halt();return;}const s=read(),species=target.dataset.type,c=layer.querySelector('canvas'),now=performance.now(),reduced=mq.matches,action=s.action||'',sleep=s.sleep?.state||'',t=Math.max(0,now-s.started),mode=action?({pet:'carePet',feed:'careFeed',rest:'careRest',brush:'careBrush',ball:'careBall'}[action]||'auto'):sleep||'auto',newKey=[action,s.sequence,sleep,s.sleep?.bedPhase,!!s.travelling].join(':');
 if(key!==newKey){key=newKey;last='';reset(now);layer.dataset.action=action||'idle';layer.dataset.sleep=sleep;target.toggleAttribute('data-adult-action',!!action);}
 layer.dataset.paused=String(!!s.sleep?.paused||!!s.held);let d=action||sleep?0:Math.max(0,dirs.indexOf(target.dataset.facing)),f=0,b=0,m=-1,offer=-1,heart=-1,brush=-1,transform='',delay=35;
 if(mode!=='careBall'){layer.querySelector('.four-ball').hidden=true;layer.querySelector('.four-shadow').hidden=true;delete c.dataset.ballPhase;}
 if(sleep){const e=(sleep==='drowsy'?3600:750)-s.sleep.remaining;if(sleep==='sleep'){b=1;m=0;}else if(sleep==='drowsy'){b=reduced?2:e<648?0:e<1260?2:e<1692?1:e<2196?2:1;m=0;}else{b=reduced?0:e<263?1:e<563?2:0;m=b?0:-1;}if(!reduced&&sleep!=='sleep'){const p=clamp(e/(sleep==='drowsy'?3600:750)),y=sleep==='drowsy'?3*(.45+.55*Math.cos(p*Math.PI*4)**2)*p:3*(1-p);transform=`translateY(${y*(target.closest('#petVisitor')?.5:1)}px) rotate(${-2*y/3}deg)`;}}
 else if(action==='ball'){d=ball(reduced?.30:clamp(t/4000),reduced,c,species);}
 else if(action==='brush'){brush=reduced?.30:clamp(t/2600);b=species==='yokai'?(brush<.12?0:brush<.76?2:brush<.9?1:0):(brush<.12?0:brush<.18?2:brush<.76?1:brush<.90?2:0);m=b?0:-1;if(!reduced){const p=clamp(t/2600);transform=`rotate(${Math.sin(p*Math.PI*4)*Math.sin(p*Math.PI)*1.1}deg)`;}}
 else if(action==='pet'){b=reduced?1:t<145?0:t<300?2:t<1280?1:t<1450?2:0;m=b?0:-1;if(!reduced&&t>=190&&t<1550)heart=Math.floor((t-190)/25)*25/1360;}
 else if(action==='feed'){if(!reduced&&t<480)offer=Math.min(.999,Math.floor(t/25)*25/480);else if(t<1550||reduced){m=!reduced&&t>=650&&t<1450&&Math.floor((t-650)/160)%2===0?1:0;b=reduced?1:t<480?0:t<1240?2:t<1450?1:t<1550?2:0;}}
 else if(action==='rest'){b=reduced?1:t<380?0:t<610?2:t<2532?1:t<2800?2:0;m=b?0:-1;}
 else if(!reduced&&!s.held&&!s.travelling){if(previousDir!==d){blinkAt=motionAt=-1;}if(now>=nextBlink){blinkAt=now;nextBlink=now+3000+Math.random()*2500;}if(now>=nextMotion){motionAt=now;nextMotion=now+4200+Math.random()*2300;}if(blinkAt>=0){const e=now-blinkAt;b=e<60?2:e<190?1:e<250?2:0;}if(motionAt>=0&&now-motionAt<1900){const v=Math.sin((now-motionAt)/1900*Math.PI*2);f=v<-.75?2:v<-.25?1:v>.75?4:v>.25?3:0;}if(!b&&!f)delay=90;}
 if(!reduced&&A.BODY[mode]){const keys=A.BODY[mode],p=clamp(t/(action==='rest'?3200:1700)),i=Math.max(1,keys.findIndex(k=>k[0]>=p)),a=keys[i-1],z=keys[i],v=(p-a[0])/(z[0]-a[0]),u=v*v*(3-2*v),lerp=j=>a[j]+(z[j]-a[j])*u;transform=`translateY(${lerp(4)*(target.closest('#petVisitor')?.5:1)}px) rotate(${lerp(1)}deg) scale(${lerp(2)},${lerp(3)})`;}
 if(action!=='ball')c.style.transform=transform;previousDir=d;f=Math.min(f,Math.max(0,core.frameCount(d)));if(d===2)b=0;if(species==='yokai'&&reduced&&!sleep)b=0;
 const state={direction:d,frame:f,eyes:b,mouth:m,offer,heart,sleep,brush},stamp=JSON.stringify(state);if(stamp!==last){core.draw(c.getContext('2d'),state);last=stamp;}Object.assign(c.dataset,{direction:dirs[d],eyes:b===2?'half':b?'closed':'open',frame:String(f),mouth:String(m),sleepPose:String(sleep==='sleep'&&species==='fairy'),tool:brush>=0?species:''});
 if(!s.sleep?.paused&&!s.held&&sleep!=='sleep'&&!reduced)timer=setTimeout(draw,delay);
}
mq.addEventListener?.('change',refresh);document.addEventListener('visibilitychange',()=>{if(document.hidden)halt();else refresh();});H.PetAdultFour={update,stop,_test:{running:()=>!!timer}};
})(window);
