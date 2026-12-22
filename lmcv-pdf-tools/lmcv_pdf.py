#!/usr/bin/env python3
"""Generate and release immutable LMCV PDF editions from the public API."""
import argparse, base64, datetime, hashlib, io, json, os, re, shutil, tempfile, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, PageBreak, Spacer, Image, KeepTogether
from reportlab.graphics.shapes import Drawing, Path as ShapePath, Circle
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.lib.utils import ImageReader
from PIL import Image as PILImage
API='https://1.pillcall.com/lmcv.pl?public'
SIZE=(1224,792); WIDTH=1160; HEIGHT=720
GUIDE_URL='https://mattchannon.com/lmcv/'

def constant(path,name):
    s=path.read_text(); match=re.search(r'\bconst\s+'+name+r'\s*=\s*',s); return json.JSONDecoder().raw_decode(s[match.end():])[0]

def para(s, size=12, bold=False, center=False, white=False):
    return Paragraph(escape(str(s)).replace('\n','<br/>'),ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Times-Roman',fontSize=size,leading=size*1.23,alignment=1 if center else 0,textColor=colors.white if white else colors.black,splitLongWords=True))

def mapdraw(rings,dot,w=100,h=85):
    d=Drawing(w,h); pts=[p for ring in rings for p in ring]; xs,ys=zip(*pts); x0,x1=min(xs),max(xs); y0,y1=min(ys),max(ys); scale=min((w-8)/max(1,x1-x0),(h-8)/max(1,y1-y0)); ox=(w-(x1-x0)*scale)/2; oy=(h-(y1-y0)*scale)/2
    def xy(x,y):return ox+(x-x0)*scale,h-oy-(y-y0)*scale
    for ring in rings:
        p=ShapePath(fillColor=colors.HexColor('#eeeeee'),strokeColor=colors.black,strokeWidth=.7); p.moveTo(*xy(*ring[0])); [p.lineTo(*xy(*q)) for q in ring[1:]]; p.closePath(); d.add(p)
    if re.fullmatch(r'\d+(?:\.\d+)?,\d+(?:\.\d+)?',dot or ''):
        x,y=map(float,dot.split(',')); d.add(Circle(*xy(x,y),2.5,fillColor=colors.black,strokeColor=None))
    return d

def identity(r,counties):
    photo=''; raw=r.get('photo','')
    if raw:
        if not raw.startswith('data:image/jpeg;base64,'):raise ValueError('Unexpected photo format')
        im=PILImage.open(io.BytesIO(base64.b64decode(raw.split(',',1)[1],validate=True))).convert('L'); from PIL import ImageOps; im=ImageOps.fit(im,(552,600),centering=(0.5,0.35)); b=io.BytesIO(); im.save(b,format='PNG'); b.seek(0); photo=Image(b,92,100)
    ward=[para('From H.D.',9,True,True),para(r.get('ward',''),30,True,True)] if r.get('ward') else []
    if r.get('community'):ward.append(para(r['community'],10,True,True))
    county=r.get('county',''); geo=[]
    if county in counties:geo.append(mapdraw(counties[county],r.get('dot','')))
    if county:geo.append(para(county+' County',10,True,True))
    t=Table([[photo,ward,geo]],colWidths=[96,104,105]);t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(0,0),(-1,-1),'CENTER'),('LEFTPADDING',(0,0),(-1,-1),1),('RIGHTPADDING',(0,0),(-1,-1),1)]));return t

def load_interviews(path, roster):
    data=json.loads(path.read_text())
    if not isinstance(data,dict) or data.get('interviewer')!='Corrine Rios' or not isinstance(data.get('candidates'),dict):
        raise ValueError('Invalid interview list')
    by_id={str(c['id']):c['name'] for c in roster}; seen=set()
    for cid,record in data['candidates'].items():
        if cid not in by_id or not isinstance(record,dict) or record.get('name')!=by_id[cid] or not isinstance(record.get('urls'),list) or not record['urls']:
            raise ValueError('Invalid interview roster entry: '+cid)
        for url in record['urls']:
            if not isinstance(url,str) or not re.fullmatch(r'https://www\.facebook\.com/reel/[0-9]+',url) or url in seen:
                raise ValueError('Invalid or duplicate interview URL for '+record['name'])
            seen.add(url)
    return data

def interview_labels(candidate, interviews):
    record=interviews['candidates'].get(str(candidate['id']))
    if not record:
        return [Paragraph('No interview link on file.',ParagraphStyle('interview-note',fontName='Helvetica-Oblique',fontSize=10,leading=12,textColor=colors.black))]
    labels=[]
    for i,url in enumerate(record['urls'],1):
        label='VIDEO INTERVIEW' if len(record['urls'])==1 else f'VIDEO INTERVIEW {i}'
        title=escape(label+' - '+interviews['interviewer'].upper())
        labels.append(Paragraph(f'<link href={quoteattr(url)}><u>{title}</u></link>',ParagraphStyle('interview-link',fontName='Helvetica-Bold',fontSize=10,leading=12,textColor=colors.black)))
    return labels

def qr_code(url, size=78):
    widget=QrCodeWidget(url,barBorder=4)
    x0,y0,x1,y1=widget.getBounds();scale=size/max(x1-x0,y1-y0)
    drawing=Drawing(size,size,transform=[scale,0,0,scale,-x0*scale,-y0*scale]);drawing.add(widget)
    return drawing

def generate(out,rows,offices,questions,counties,edition,date,masthead,interviews):
    count=sum(r['response'] is not None for r in rows); widths=[WIDTH*x for x in (.28,.15,.15,.15,.27)]; sections=[]; toc=[]; page=2
    for office in offices:
        candidates=[r for r in rows if r['office']==office]; header=[para('Candidate / biography (150 words)',11,True,white=True)]+[para(f'{i+1}. {q} ({200 if i==3 else 100} words)',11,True,white=True) for i,q in enumerate(questions[office])]; batches=[]; current=[]
        def table(batch):
            t=Table([header]+[v for v,_ in batch],colWidths=widths,repeatRows=1,splitByRow=1,splitInRow=1); commands=[('BACKGROUND',(0,0),(-1,0),colors.HexColor('#222222')),('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.5,colors.HexColor('#aaaaaa')),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]
            for i,(_,pending) in enumerate(batch,1):
                if i%2==0:commands.append(('BACKGROUND',(0,i),(-1,i),colors.HexColor('#eeeeee')))
                if pending:commands.append(('SPAN',(1,i),(4,i)))
            t.setStyle(TableStyle(commands));return t
        for c in candidates:
            r=c['response']; bio=[para(c['name'],15,True)]+interview_labels(c,interviews)
            if r is None: row=([bio,para('Response not yet published.'),'','',''],True)
            else:
                bio.extend([Spacer(1,4),identity(r,counties),Spacer(1,5),para(r.get('bio',''))]);
                if r.get('website'):bio.extend([Spacer(1,8),para(r['website'],13,True)])
                row=([bio]+[para(r.get('q'+str(i),'')) for i in range(1,5)],False)
            if table(current+[row]).wrap(WIDTH,HEIGHT)[1]>HEIGHT-65:
                if current:
                    batches.append(table(current))
                    current=[]
                t=table([row])
                if t.wrap(WIDTH,HEIGHT)[1]>HEIGHT-65:
                    remaining=[t]
                    while remaining:
                        part=remaining.pop(0)
                        def has_content(v):
                            if isinstance(v, Paragraph):
                                return bool(v.getPlainText().strip())
                            if isinstance(v, (list, tuple)):
                                return any(has_content(x) for x in v)
                            if isinstance(v, str):
                                return bool(v.strip())
                            if isinstance(v, Spacer):
                                return False
                            return v is not None
                        if not any(has_content(r) for r in part._cellvalues[1:]):
                            continue
                        if part.wrap(WIDTH,HEIGHT)[1]<=HEIGHT-65:
                            batches.append(part)
                        else:
                            pieces=part.split(WIDTH,HEIGHT-65)
                            if len(pieces)<2:
                                raise ValueError('Cannot split candidate row: '+c['name'])
                            batches.append(pieces[0])
                            remaining=pieces[1:]+remaining
                    continue
            current.append(row)
        if current:batches.append(table(current))
        toc.append((office,len(candidates),page));page+=len(batches)
        for i,batch in enumerate(batches):sections.extend([PageBreak(),para(office+(' — continued' if i else ''),24,True),para(f'{len(candidates)} candidates | {sum(c["response"] is not None for c in candidates)} published questionnaires',12),Spacer(1,10),batch])
    story=[]
    if masthead.exists():
        im=ImageReader(str(masthead));w,h=im.getSize();f=min((WIDTH-112)/w,125/h)
        banner=Table([[Image(str(masthead),w*f,h*f),[qr_code(GUIDE_URL),para('Scan for interviews',9,True,True)]]],colWidths=[WIDTH-108,108])
        banner.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(0,0),(-1,-1),'CENTER'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),0),('TOPPADDING',(0,0),(-1,-1),0),('BOTTOMPADDING',(0,0),(-1,-1),0)]))
        story.append(banner)
    story += [para('VOTER GUIDE',48,True),para('Republican Party of New Mexico | 2027 Leadership Elections',24,True),para(f'January 9, 2027 • Clovis Civic Center • Edition {edition} • {date}',16),Spacer(1,16),para(f'32 candidates. Eight offices. In their own words.',22,True),para(f'{count} of 32 candidate questionnaires published.',16),para(f'{len(interviews["candidates"])} of 32 candidates have video interview links.',16),Spacer(1,12),para('About this guide',16,True),para('An independent voter guide organized by Matthew J. Channon, himself a candidate for First Vice Chair. Participation is voluntary. Candidates for the same office receive identical questions and word limits. Responses are presented in their own words, without substantive editorial modification, ratings or endorsements. This is not an official publication of the Republican Party of New Mexico or the League of Women Voters.',13),Spacer(1,10),para('Reading this edition',16,True),para('All candidates listed in the December 7, 2026 RPNM announcement appear in its published order, which is not necessarily ballot order. Response not yet published refers only to this guide. Video interviews are independent third-party material by Corrine Rios; no link on file does not establish that no interview occurred. Click the underlined interview labels in the PDF or scan the cover QR code. Limits: biography 150 words; questions 1–3 100 words each; question 4 200 words.',13),Spacer(1,8),para('RPNM: Republican Party of New Mexico. SCC: State Central Committee. SEC: State Executive Committee. USRs: Uniform State Rules. LMCV: League of Matt Channon Voters.',12),Spacer(1,12)]
    t=Table([[para('OFFICE',11,True),para('CANDIDATES',11,True),para('PAGE',11,True)]]+[[para(a,12),para(b,12),para(c,12)] for a,b,c in toc],colWidths=[WIDTH*.7,WIDTH*.15,WIDTH*.15]);t.setStyle(TableStyle([('ROWBACKGROUNDS',(0,0),(-1,-1),[colors.HexColor('#eeeeee'),colors.white]),('LINEBELOW',(0,0),(-1,0),1,colors.black)]));story += [t,Spacer(1,12),para("You vote how you like. That's your business.",16,True),Paragraph(f'<link href={quoteattr(GUIDE_URL)}><u>mattchannon.com/lmcv/</u></link>',ParagraphStyle('guide-link',fontName='Helvetica',fontSize=12,leading=15,textColor=colors.black))]+sections
    def footer(c,d):c.setFont('Helvetica',9);c.drawString(32,20,f'LMCV • Edition {edition} • {date}');c.drawRightString(1192,20,str(d.page))
    SimpleDocTemplate(str(out),pagesize=SIZE,leftMargin=26,rightMargin=26,topMargin=26,bottomMargin=34,title=f'LMCV Edition {edition}').build(story,onFirstPage=footer,onLaterPages=footer)

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','release']);p.add_argument('edition');p.add_argument('--site',type=Path,default=Path.home()/'mattchannon.com/public/lmcv');p.add_argument('--snapshot',type=Path,help='Offline testing only; cannot release');a=p.parse_args();site=a.site.resolve();edition=a.edition
    if not re.fullmatch(r'\d+(?:\.\d+){0,2}',edition):p.error('Invalid edition')
    work=Path.home()/'.lmcv-pdf';work.mkdir(exist_ok=True);pdf=work/f'edition-{edition}.pdf';meta=pdf.with_suffix('.json');archive=site/'archive'/pdf.name
    if a.action=='release':
        m=json.loads(meta.read_text())
        assert not m['offline'],'Cannot release offline test';assert not a.snapshot,'Snapshot is for build only'
        assert hashlib.sha256(pdf.read_bytes()).hexdigest()==m['sha256'],'PDF changed since build'
        assert hashlib.sha256((site/'interviews.json').read_bytes()).hexdigest()==m.get('interviews_sha256'),'Interview list changed since build; rebuild PDF first'
        assert not archive.exists(),'Edition already released'
        index=site/'index.html';html=index.read_text()
        stamp=datetime.datetime.strptime(m['date'],'%B %d, %Y').strftime('%B %d').replace(' 0',' ')
        anchor=f'<a class="download" id="pdf-download" href="latest.pdf?v={edition}">{stamp} Edition · PDF ({edition})</a>'
        updated,n=re.subn(r'<a class="download" id="pdf-download" href="latest\.pdf(?:\?v=[0-9.]+)?">[^<]*</a>',lambda _:anchor,html)
        assert n==1,'Could not locate unique PDF download button; no files released'
        archive.parent.mkdir(exist_ok=True);shutil.copyfile(pdf,archive)
        tmp=site/'latest.pdf.tmp';shutil.copyfile(pdf,tmp);os.replace(tmp,site/'latest.pdf')
        tmp=index.with_suffix('.html.tmp');tmp.write_text(updated);os.replace(tmp,index)
        print('Released locally. Commit latest.pdf, archive/'+pdf.name+' and index.html to GitHub.');return
    if archive.exists():p.error('Edition already released; choose another number')
    offices=constant(site/'data.js','OFFICES');questions=constant(site/'data.js','QUESTIONS');roster=constant(site/'data.js','ROSTER');counties=constant(site/'county.js','COUNTIES')
    interviews=load_interviews(site/'interviews.json',roster)
    if a.snapshot: data=json.loads(a.snapshot.read_text())
    else:
        with urllib.request.urlopen(API,timeout=30) as f:data=json.load(f)
    rows=data['candidates'];expected=[(r['id'],r['name'],r['office']) for r in roster];actual=[(r['id'],r['name'],r['office']) for r in rows];assert len(rows)==32 and actual==expected,'API roster mismatch';assert all(r['response'] is None or isinstance(r['response'],dict) for r in rows),'Invalid response'
    assert any(r['response'] is not None for r in rows),'No published responses; publish candidate first'
    date=datetime.date.today().strftime('%B %d, %Y');tmp=pdf.with_suffix('.tmp');generate(tmp,rows,offices,questions,counties,edition,date,site/'masthead.png',interviews);os.replace(tmp,pdf);meta.write_text(json.dumps({'sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'offline':bool(a.snapshot),'count':sum(r['response'] is not None for r in rows),'interviews_count':len(interviews['candidates']),'interviews_sha256':hashlib.sha256((site/'interviews.json').read_bytes()).hexdigest(),'date':date}));print(pdf)
if __name__=='__main__':main()
