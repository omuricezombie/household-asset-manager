/* Adopted r2 artwork renderer. No timers, persistence, rewards or UI ownership. */
(function(g){'use strict';
const art=g.HAM.AdultFourArt;
async function create(species,load){
 const DATA=art.SPECIES[species];if(!DATA)throw Error('Unknown adult species: '+species);
 const lp=async p=>[...p.slice(0,4),await load(p[4])];const lps=a=>Promise.all(a.map(lp));const lgroup=a=>Promise.all(a.map(lps));
 const fantasy=species==='fantasy';const group=a=>Promise.all(a.map(load));
 const [images,closed,half,frames,mouthImages,foodImage,sleepArt,playArt]=await Promise.all([group(DATA.base),fantasy?group(DATA.closed):lgroup(DATA.closed),fantasy?group(DATA.half):lgroup(DATA.half),fantasy?Promise.all(DATA.frames.map(group)):lgroup(DATA.motion),fantasy?group(DATA.mouth):lps(DATA.mouth),load(DATA.food),Promise.all(Object.entries(art.SLEEP_ASSETS).filter(([k])=>species==='fairy'?k==='fairy':species==='yokai'?k!=='fairy':false).map(async ([k,v])=>[k,await load(v)])).then(Object.fromEntries),Promise.all([species,'ball'].map(async k=>[k,await load(art.PLAY_PROPS[k])])).then(Object.fromEntries)]);
 function apply(c,p){if(!p)return;const [x,y,w,h,im]=p;c.clearRect(x,y,w,h);c.drawImage(im,x,y,w,h)}
 function render(c,d,f,b,m){c.clearRect(0,0,640,c.canvas.height);if(species==='fantasy'){c.drawImage(f?frames[d][f]:images[d],0,0);if(b&&d!==2){for(const [x,y,rx,ry] of DATA.eyes[d])c.drawImage(b===2?half[d]:closed[d],x-rx-7,y-ry-7,rx*2+14,ry*2+14,x-rx-7,y-ry-7,rx*2+14,ry*2+14)}if(m>=0&&d===0)c.drawImage(mouthImages[m],283,358);return;}c.drawImage(images[d],0,0);if(f&&frames[d].length)apply(c,frames[d][f-1]);if(b&&d!==2)for(const p of (b===2?half[d]:closed[d]))apply(c,p);if(m>=0&&d===0)apply(c,mouthImages[m]);}
 function draw(c,{direction=0,frame=0,eyes=0,mouth=-1,offer=-1,heart=-1,sleep='',brush=-1}={}){
 const d=direction,f=frame,b=eyes,m=mouth;render(c,d,f,b,m);
 if(offer>=0){const p=offer,sz=84*(p<.6?1:Math.max(.08,1-(p-.6)*2.3)),[x,y]=fantasy?[319,382]:DATA.mouthAt;c.save();c.globalAlpha=p>.85?(1-p)/.15:1;c.drawImage(foodImage,x-sz/2,y-sz/2+85*(1-p),sz,sz);c.restore();}
 if(heart>=0){const p=heart;c.save();c.globalAlpha=Math.max(0,Math.min(1,p*6,(1-p)*3));c.font='60px sans-serif';c.fillStyle='#c85d76';c.fillText('♥',500,200-50*p);c.restore();}
 if(sleep==='sleep'&&species==='fairy'){c.clearRect(0,0,640,752);c.drawImage(sleepArt.fairy,0,0);}else if(species==='yokai'&&['drowsy','sleep','wake'].includes(sleep)&&b){c.clearRect(0,0,640,752);c.drawImage(sleepArt[b===2?'yHalf':'yClosed'],0,0);}
 if(brush>=0){const [x,y,w,h,ox,oy]=art.BRUSH[species],k=mixTrack(art.PLAY_TRACKS[species].brush,brush);c.save();c.translate(x+k[1]*w,y+k[2]*h);c.rotate(k[3]*Math.PI/180);c.globalAlpha=k[4];c.drawImage(playArt[species],-w*ox,-h*oy,w,h);c.restore();}
 }
 return {height:fantasy?720:752,draw,render,ballImage:playArt.ball,frameCount:d=>fantasy?frames[d].length-1:frames[d].length};
}
function mixTrack(keys,p){let i=keys.findIndex(k=>k[0]>=p);if(i===0)return keys[0];if(i<0)return keys.at(-1);let a=keys[i-1],b=keys[i],u=(p-a[0])/Math.max(.000001,b[0]-a[0]);return a.map((v,j)=>v+(b[j]-v)*u);}
g.HAM.PetAdultFourCore={create,mixTrack};
})(window);
