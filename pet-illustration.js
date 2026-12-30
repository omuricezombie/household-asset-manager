/* Illustration-first companion renderer. No persistence or household calculations.
   Unified 60-cut illustrated atlas for 5 species × 3 growth stages × 4 directions.
   Cells are upsampled from a roughly 162px source, not native 2x artwork. */
(function(global){
  'use strict';
  const HAM=global.HAM=global.HAM||{};
  const species=['animal','fantasy','fairy','yokai','dino'];
  const stages=['baby','teen','adult'];
  const directions=['front','left','right','back'];
  const moods=['idle','pet','food','play','calm'];
  const typeMap={animal:'animal',fantasy:'fantasy',fairy:'fairy',yokai:'yokai',dino:'dino'};
  const STORYBOOK_SVG='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 40" aria-hidden="true"><g stroke="#4b5e6b" stroke-width="1.4" stroke-linejoin="round" stroke-linecap="round"><path fill="#6d9cb5" d="M4 11l26 4 26-4v22l-26 4-26-4z"/><path fill="#fff8ea" d="M7 9c8-2 17 0 23 4v20c-6-3-15-4-23-2z"/><path fill="#fffdf6" d="M53 9c-8-2-17 0-23 4v20c6-3 15-4 23-2z"/><line x1="30" y1="13" x2="30" y2="33" stroke="#9aa8b2" stroke-width="1.2"/><rect x="12" y="14" width="12" height="7" rx="1.4" fill="#a8d5ba" stroke="none"/><circle cx="15" cy="17.5" r="1.8" fill="#f3a683" stroke="none"/><path d="M12 25h12M12 28h9" stroke="#b9ad99" stroke-width="1.1"/><rect x="36" y="14" width="12" height="7" rx="1.4" fill="#f7d694" stroke="none"/><path d="M36 25h12M36 28h10" stroke="#b9ad99" stroke-width="1.1"/></g><path class="pet-storybook-page" fill="#fffdf6" stroke="#8596a3" stroke-width="1.1" stroke-linejoin="round" d="M30 13c7-3 15-4 22-2v19c-7-2-15-1-22 2z"/></svg>';
  const DANCE_NOTES_SVG='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 160" aria-hidden="true"><g class="pet-dance-note pet-dance-note-a" fill="#2d7a5e" stroke="#ffffff" stroke-width="1.2"><path d="M36 46v-19l14-4v5l-10 3v15a5 5 0 1 1-4-4.8z"/></g><g class="pet-dance-note pet-dance-note-b" fill="#e06f55" stroke="#ffffff" stroke-width="1.2"><path d="M114 40v-18l16-4v18a4.5 4.5 0 1 1-3.5-4.3v-10l-9 2.3v16a4.5 4.5 0 1 1-3.5-4.3z"/></g><g class="pet-dance-note pet-dance-note-c" fill="#4f82b5" stroke="#ffffff" stroke-width="1.2"><path d="M76 26v-16l12-3v4.5l-8.5 2.2v12.3a4.2 4.2 0 1 1-3.5-4.1z"/></g></svg>';
  function draw({type='fantasy',stage='baby',direction='front',mood='idle',affection=0,trait='curious'}={}){
    if(!species.includes(type))type='fantasy';
    if(!stages.includes(stage))stage='baby';
    if(!directions.includes(direction))direction='front';
    if(!moods.includes(mood))mood='idle';
    const pos=direction,older=stage!=='baby';
    const classes=['pet-art','pet-illustration','pet-unified','pet-art-'+type,'pet-art-'+stage,'pet-art-'+pos];
    if(stage==='baby')classes.push('pet-hq');
    else{classes.push('pet-hq-growth');if(stage==='adult'&&['dino','yokai'].includes(type))classes.push('pet-hq-extended');}
    const hqStyle=stage==='baby'?' style="'+['base','face','motion','food'].map(k=>'--hq-'+k+':url(assets/hq-baby/'+type+'-'+k+'.webp?v=0280)').join(';')+';--hq-face-cols:'+(type==='animal'?'500%':'300%')+';--hq-motion-rows:'+(['animal','dino'].includes(type)?'200%':'400%')+';--hq-left-row:'+(['animal','dino'].includes(type)?'0%':'33.333333%')+'"':' style="--hq-growth:url(assets/hq-growth/'+type+'-'+stage+'.webp?v=0280)"';
    // Right is an independent sprite in the unified atlas, not a flipped left view.
    const bond=Number(affection)>=70?'bonded':Number(affection)>=30?'friendly':'shy';
    const sbLayer=type==='animal'&&stage==='baby'&&pos==='front'?'<span class="pet-care-storybook" aria-hidden="true">'+STORYBOOK_SVG+'</span>':'';
    const danceLayer=type==='animal'&&stage==='baby'&&pos==='front'?'<span class="pet-care-dance" aria-hidden="true">'+DANCE_NOTES_SVG+'</span>':'';
    const mealLayer=type==='animal'&&stage==='baby'&&pos==='front'?'<span class="pet-care-meal" aria-hidden="true"></span>':'';
    return '<span class="'+classes.join(' ')+'" data-art-stage="'+stage+'" data-art-facing="'+direction+'" data-art-bond="'+bond+
      '"'+hqStyle+' aria-hidden="true"><span class="pet-art-image"></span><span class="pet-art-image pet-part-wing pet-part-wing-left"></span><span class="pet-art-image pet-part-wing pet-part-wing-right"></span><span class="pet-art-image pet-part-ear"></span><span class="pet-art-image pet-part-tail"></span><span class="pet-care-chew" aria-hidden="true"></span><span class="pet-care-food" aria-hidden="true"></span><span class="pet-care-snack" aria-hidden="true"></span>'+mealLayer+sbLayer+danceLayer+'<span class="pet-care-brush" aria-hidden="true"></span><span class="pet-art-emote" aria-hidden="true"></span></span>';
  }
  function careReply(type){return ({animal:'毛並みがふわふわになった！',fantasy:'毛並みがふわふわになった！',fairy:'髪をとかしてもらって、うれしそう。',yokai:'ほっぺをふいてもらって、ごきげん。',dino:'やさしくふいてもらって、気持ちよさそう。'})[type]||'きれいにお手入れできた！';}
  function ballReply(type){return ({animal:'ボールをくわえて戻ってきた！',fantasy:'弾むボールをくわえて戻ってきた！',fairy:'小さなボールを浮かせて運んだ！',yokai:'不思議な力でボールを返した！',dino:'鼻先でボールを弾いて返した！'})[type]||'ボールを追いかけて跳ね回った！';}
  HAM.PetIllustration={draw,careReply,ballReply,types:species.slice(),stages:stages.slice()};
})(window);
