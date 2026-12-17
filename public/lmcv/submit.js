'use strict';
const $=id=>document.getElementById(id), api='https://1.pillcall.com/lmcv.pl?';let token='',photo='',fields={},busy=false,dot='',candidate=null;
async function request(action,data){const r=await fetch(api+action,{method:data?'POST':'GET',headers:{Authorization:'Bearer '+token,...(data?{'Content-Type':'application/json'}:{})},...(data?{body:JSON.stringify(data)}:{}),cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer'});const j=await r.json();if(!r.ok)throw Error(j.error||'Request failed');return j;}
const words=s=>(s.match(/\S+/gu)||[]).length;
function field(key,label,limit,value,multi){const l=document.createElement('label');l.textContent=label;const e=document.createElement(key==='county'?'select':multi?'textarea':'input');if(key==='county'){for(const n of ['',...Object.keys(COUNTIES).sort()]){const o=document.createElement('option');o.value=n;o.textContent=n||'Select county';e.append(o);}if(value&&!COUNTIES[value]){const o=document.createElement('option');o.value=value;o.textContent=value;e.append(o);}}e.value=value||'';if(key==='ward'){e.inputMode='numeric';e.placeholder='51';e.title='Enter only the House district number, 1–70';}if(key==='community')e.placeholder='Albuquerque';l.append(e);const count=document.createElement('small');l.append(count);$('fields').append(l);const update=()=>{count.textContent=words(e.value)+' / '+limit+' words';e.setCustomValidity(words(e.value)>limit?'Word limit exceeded':'');};e.addEventListener('input',update);update();fields[key]=e;if(key==='county')e.addEventListener('change',()=>{dot='';refreshLocationChoices();drawMap();});}
function showPhoto(){ $('preview').hidden=!photo;if(photo)$('preview').src=photo;else $('preview').removeAttribute('src');}
async function openForm(key){token=key.trim();if(!/^[a-f0-9]{64}$/.test(token)){$('status').textContent='Enter your private access key.';$('access').hidden=false;return;}try{const d=await request('draft');candidate=d.candidate;const p=d.submission?.data||{};dot=p.dot||'';$('name').textContent=d.candidate.name;$('office').textContent=d.candidate.office;$('fields').replaceChildren();fields={};for(const [k,l,n] of [['county','County',10],['ward','New Mexico House district (1–70)',10],['community','Based out of City',20],['website','Public website (e.g. www.candidate4rpnm.org)',5]])field(k,l,n,p[k],false);field('bio','Biography',150,p.bio,true);QUESTIONS[d.candidate.office].forEach((q,i)=>field('q'+(i+1),q,i===3?200:100,p['q'+(i+1)],true));photo=p.photo||'';showPhoto();refreshLocationChoices();drawMap();$('status').textContent=d.submission?'Saved status: '+d.submission.status:'No saved questionnaire yet.';$('access').hidden=true;$('form').hidden=false;history.replaceState(null,'',location.pathname+'#'+token);}catch(e){$('status').textContent=e.message;$('access').hidden=false;}}
$('unlock').onclick=()=>openForm($('key').value);$('remove').onclick=()=>{photo='';$('photo').value='';showPhoto();};
$('photo').onchange=async()=>{const f=$('photo').files[0];if(!f)return;try{if(f.size>10000000)throw Error('Choose a photo smaller than 10 MB.');const b=await createImageBitmap(f);const scale=Math.min(1,480/Math.max(b.width,b.height));const c=document.createElement('canvas');c.width=Math.max(1,Math.round(b.width*scale));c.height=Math.max(1,Math.round(b.height*scale));const ctx=c.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(b,0,0,c.width,c.height);b.close();photo=c.toDataURL('image/jpeg',.78);if(photo.length>200000){photo='';throw Error('Photo too large after resizing.');}showPhoto();$('result').textContent='Photo ready. Save to retain it.';}catch(e){$('result').textContent=e.message;}};
function validLocation(){if(!Object.hasOwn(COUNTIES,fields.county.value)){fields.county.focus();$('result').textContent='Select your county before continuing.';return false;}if(!/^(?:[1-9]|[1-6][0-9]|70)$/.test(fields.ward.value)){fields.ward.focus();$('result').textContent='Enter your New Mexico House district as a number from 1 to 70.';return false;}if(!dot||!countyContains(fields.county.value,dot)){$('result').textContent='Place the dot inside your county near your city or community before continuing.';$('map').scrollIntoView({block:'center'});return false;}return true;}

function fillLocationSelect(id,values,placeholder){
  const select=$(id);select.replaceChildren(new Option(placeholder,''));
  for(const name of Object.keys(values||{}).sort((a,b)=>a.localeCompare(b,undefined,{numeric:true})))select.add(new Option(name,name));
  select.disabled=select.options.length===1;
}
function refreshLocationChoices(){
  const d=LMCV_LOCATIONS[fields.county.value]||{};
  fillLocationSelect('locationCommunity',d.communities,'Choose a community');
  fillLocationSelect('locationZip',d.zips,'Choose a ZIP code');
  $('locationStatus').textContent='Choose a community or ZIP area, or click the map yourself.';
}
function resetLocationChoices(){$('locationCommunity').value='';$('locationZip').value='';}
function selectLocation(kind){
  const id=kind==='communities'?'locationCommunity':'locationZip', other=kind==='communities'?'locationZip':'locationCommunity';
  const n=$(id).value, mark=LMCV_LOCATIONS[fields.county.value]?.[kind]?.[n];
  if(!mark||!countyContains(fields.county.value,mark))return;
  $(other).value='';dot=mark;
  if(kind==='communities'){fields.community.value=n;fields.community.dispatchEvent(new Event('input'));}
  drawMap();$('locationStatus').textContent='Approximate '+(kind==='communities'?'community':'ZIP-area')+' location placed. You can move the dot manually.';
}
$('locationCommunity').onchange=()=>selectLocation('communities');
$('locationZip').onchange=()=>selectLocation('zips');

function drawMap(){ $('map').replaceChildren(countyMap(fields.county.value,dot,v=>{dot=v;resetLocationChoices();drawMap();$('locationStatus').textContent='Manual location placed.';})); }
$('clearDot').onclick=()=>{dot='';resetLocationChoices();drawMap();$('locationStatus').textContent='Location cleared.';};
function payload(){return {...Object.fromEntries(Object.entries(fields).map(([k,e])=>[k,e.value])),photo,dot};}
function step(id){for(const k of ['form','review','done'])$(k).hidden=k!==id;window.scrollTo(0,0);}
async function save(action){if(busy)return;busy=true;const b=action==='submit'?$('send'):$('save');b.disabled=true;try{await request(action,payload());$('status').textContent='Saved status: '+(action==='submit'?'submitted':'draft');if(action==='submit'){step('done');}else $('result').textContent='Draft saved successfully. You may safely close this page and return using your original invitation link.';}catch(e){$(action==='submit'?'reviewResult':'result').textContent=e.message;}finally{busy=false;b.disabled=false;}}
$('save').onclick=()=>{if($('form').reportValidity())save('draft');};
$('form').onsubmit=e=>{e.preventDefault();if(!$('form').reportValidity()||busy)return;for(const k of ['bio','q1','q2','q3','q4'])if(!fields[k].value.trim()){fields[k].focus();$('result').textContent='Complete the biography and all four answers before previewing.';return;}if(!validLocation())return;renderGuide([{...candidate,response:payload()}],true,$('previewNav'),$('previewGuide'),$('previewStatus'));$('reviewResult').textContent='';step('review');};
$('edit').onclick=()=>step('form');$('revise').onclick=()=>step('form');$('send').onclick=()=>save('submit');const match = location.hash.match(/^#([a-f0-9]{64})(?![a-f0-9])/i);
if (match) {
    $('key').value = match[1].toLowerCase();
    openForm($('key').value);
} else {
    $('access').hidden = false;
    $('status').textContent = 'Enter your private access key.';
}
