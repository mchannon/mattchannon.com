'use strict';
const API='https://1.pillcall.com/lmcv.pl?public';
const render=(rows,live)=>renderGuide(rows,live,document.querySelector('#offices'),document.querySelector('#guide'),document.querySelector('#status'));
render(ROSTER,false);fetch(API,{cache:'no-store',credentials:'omit'}).then(r=>{if(!r.ok)throw Error('API unavailable');return r.json()}).then(d=>{if(!Array.isArray(d.candidates)||d.candidates.length!==32)throw Error('Unexpected roster');render(d.candidates,true)}).catch(()=>render(ROSTER,false));
