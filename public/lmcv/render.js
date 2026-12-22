const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e};
function renderGuide(rows,live,nav,guide,status,interviews){nav.replaceChildren();guide.replaceChildren();const count=rows.filter(r=>r.response).length;status.textContent=live?`${count} of ${rows.length} questionnaires published online. The downloadable PDF is a dated snapshot.`:'Live responses unavailable. Showing the candidate roster; see the dated PDF for published responses.';OFFICES.forEach((office,i)=>{const candidates=rows.filter(r=>r.office===office);if(!candidates.length)return;const id='office-'+(i+1);const a=el('a',office);a.href='#'+id;a.append(el('small',`${candidates.filter(r=>r.response).length}/${candidates.length} published online`));nav.append(a);const section=el('section',null,'office');section.id=id;section.append(el('h2',office));const wrap=el('div',null,'scroll'),table=el('table'),cols=el('colgroup');[28,15,15,15,27].forEach(w=>{const c=el('col');c.style.width=w+'%';cols.append(c)});table.append(cols);const head=el('thead'),hr=el('tr');['Candidate / biography (150 words)',...QUESTIONS[office].map((q,j)=>`${j+1}. ${q} (${j===3?200:100} words)`)].forEach(q=>{const th=el('th',q);th.scope='col';hr.append(th)});head.append(hr);table.append(head);const body=el('tbody');candidates.forEach(c=>{const tr=el('tr'),bio=el('td');bio.append(el('strong',c.name,'candidate-name'));renderInterviewLinks(c,bio,interviews);const r=c.response;if(r){const panel=el('div',null,'identity-panel');const portrait=el('div',null,'identity-portrait');if(r.photo && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(r.photo)){const img=el('img',null,'photo');img.src=r.photo;img.alt=c.name;portrait.append(img)}panel.append(portrait);const center=el('div',null,'identity-center');if(r.ward){center.append(el('div','From H.D.','ward-label'),el('div',r.ward,'ward-number'))}if(r.community)center.append(el('div',r.community,'identity-city'));panel.append(center);const geography=el('div',null,'identity-county');if(r.county&&COUNTIES[r.county])geography.append(countyMap(r.county,r.dot));if(r.county)geography.append(el('div',r.county+' County','county-label'));panel.append(geography);if(r.photo||r.ward||r.community||r.county)bio.append(panel);bio.append(el('p',r.bio||''));if(r.website){try{const u=new URL(r.website.includes('://')?r.website:'https://'+r.website);if(['https:','http:'].includes(u.protocol)){const link=el('a',r.website);link.href=u.href;link.rel='noopener noreferrer';bio.append(link)}}catch{}}}tr.append(bio);if(!r){const td=el('td',live?'Response not yet published.':'Live response status unavailable.','pending');td.colSpan=4;tr.append(td)}else{QUESTIONS[office].forEach((q,j)=>{const td=el('td');td.dataset.question=`${j+1}. ${q}`;td.append(el('p',r['q'+(j+1)]||''));tr.append(td)})}body.append(tr)});table.append(body);wrap.append(table);section.append(wrap);guide.append(section)})}

// Interviews belong to the roster entry, not to the questionnaire response.
function renderInterviewLinks(candidate, cell, interviews) {
    if (!interviews) return;
    const record = interviews.candidates[String(candidate.id)];
    if (!record || record.name !== candidate.name) {
        cell.append(el('div', 'No interview link on file.', 'interview-note'));
        return;
    }
    const section = el('div', null, 'candidate-interviews');
    record.urls.forEach((url, index) => {
        const label = record.urls.length === 1 ? 'Video interview' : `Video interview ${index + 1}`;
        const link = el('a', `${label} - ${interviews.interviewer}`, 'interview-link');
        link.href = url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        section.append(link);
    });
    cell.append(section);
}
