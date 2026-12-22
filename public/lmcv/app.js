'use strict';
const API='https://1.pillcall.com/lmcv.pl?public';
let currentRows=ROSTER, liveResponses=false, interviewData=null;
const interviewStatus=document.querySelector('#interview-status');
const render=()=>renderGuide(currentRows,liveResponses,document.querySelector('#offices'),document.querySelector('#guide'),document.querySelector('#status'),interviewData);

function checkInterviewData(data) {
    if (!data || data.interviewer !== 'Corrine Rios' || !data.candidates || typeof data.candidates !== 'object' || Array.isArray(data.candidates)) throw Error('Invalid interview data');
    const byId = new Map(ROSTER.map(c => [String(c.id),c]));
    const seen = new Set();
    for (const [id,record] of Object.entries(data.candidates)) {
        if (!byId.has(id) || !record || record.name !== byId.get(id).name || !Array.isArray(record.urls) || !record.urls.length) throw Error('Invalid candidate interview entry');
        for (const url of record.urls) {
            if (typeof url !== 'string' || !/^https:\/\/www\.facebook\.com\/reel\/[0-9]+$/.test(url) || seen.has(url)) throw Error('Invalid or duplicate interview URL');
            seen.add(url);
        }
    }
    return data;
}

render();
fetch('interviews.json',{cache:'no-store',credentials:'omit'}).then(r=>{if(!r.ok)throw Error('Interview list unavailable');return r.json()}).then(checkInterviewData).then(data=>{
    interviewData=data;
    const n=Object.keys(data.candidates).length;
    interviewStatus.textContent=`${n} of ${ROSTER.length} candidates have video interview links (Corrine Rios).`;
    render();
}).catch(()=>{interviewStatus.textContent='Interview links are temporarily unavailable. See the dated PDF.'});

fetch(API,{cache:'no-store',credentials:'omit'}).then(r=>{if(!r.ok)throw Error('API unavailable');return r.json()}).then(d=>{
    if(!Array.isArray(d.candidates)||d.candidates.length!==ROSTER.length||d.candidates.some((c,i)=>c.id!==ROSTER[i].id||c.name!==ROSTER[i].name||c.office!==ROSTER[i].office))throw Error('Unexpected roster');
    currentRows=d.candidates;liveResponses=true;render();
}).catch(()=>{currentRows=ROSTER;liveResponses=false;render()});
