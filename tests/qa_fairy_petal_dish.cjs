const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const cp=require('node:child_process');
const old=cp.execFileSync('git',['show',(process.env.QA_CANDIDATE1_REF||'d4361ffaa55b314d670c8b98e1e9bad8b32f8630')+':pet-room.js'],{encoding:'utf8'});
const current=fs.readFileSync('pet-room.js','utf8');
// Extract the JSON literal before the room initialization closure.
function load(s){const a=s.indexOf('const furnPropsStorybook=');const e=s.indexOf(';(()=>{const room=',a)+1;const d=s.indexOf('const speciesMarks=');const end=s.indexOf('window.__furnArtRefresh=',d);const room={dataset:{roomType:'animal'}};const c=vm.createContext({room});vm.runInContext(s.slice(a,e)+'\n'+s.slice(d,end),c);return (sp,k)=>{room.dataset.roomType=sp;return vm.runInContext('furnArt('+JSON.stringify(k)+')',c);};}
const before=load(old),after=load(current);let count=0;
for(const sp of ['animal','fantasy','fairy','dino','yokai'])for(const kind of ['bowl','bed','cushion','plant','box','none']){const a=before(sp,kind),b=after(sp,kind);if(sp==='fairy'&&kind==='bowl'){assert.notEqual(a,b);assert.match(b,/data-fairy-petal-dish="true"/);assert.match(b,/viewBox="0 0 88 56"/);assert.equal(a.split('</defs>')[0].split('<defs>')[1],b.split('</defs>')[0].split('<defs>')[1]);}else assert.equal(b,a,sp+'/'+kind);count++;}
console.log('FAIRY PETAL DISH PASS',count);
