import re, io, json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import requests, pdfplumber
import pandas as pd
import streamlit as st
ROOT=Path(__file__).parent
INDEX='https://www.nba.com/players/injury-report'
BASE='https://ak-static.cms.nba.com/referee/injury/'
PAT=r'Injury-Report_(\d{4}-\d{2}-\d{2})_(\d{2}_\d{2}[AP]M)\.pdf'
ET=ZoneInfo('America/New_York')
STATUS={'Out','Doubtful','Questionable','Probable','Available'}
def parse_rows(tables):
    rows=[]; day=match=team=''
    for table in tables:
        for row in table:
            if len(row)!=7: continue
            a,b,c,d,e,f,g=[' '.join((v or '').split()) for v in row]
            if a=='Game Date': continue
            if re.fullmatch(r'\d{1,2}/\d{1,2}/\d{4}',a): day=a
            if c and '@' in c: match=c; team=''
            if d: team=d
            if f in STATUS and e and team:
                name=e
                if ',' in e:
                    last,first=e.split(',',1); name=first.strip()+' '+last.strip()
                rows.append(dict(Date=day,Matchup=match,Team=team,Player=name,Status=f,Reason=g))
            elif 'NOT YET SUBMITTED' in g.upper() or 'NO INJURIES' in g.upper():
                rows.append(dict(Date=day,Matchup=match,Team=team,Player='',Status='Not submitted' if 'NOT YET' in g.upper() else 'No injuries reported',Reason=g))
    if not rows: raise ValueError('No recognizable injury rows; PDF format may have changed.')
    return rows

def positioned_tables(pdf):
    tables=[]; anchors=None
    for page in pdf.pages:
        words=page.extract_words(x_tolerance=0.5,y_tolerance=2)
        header=[w for w in words if w['text']=='Matchup']
        start=75
        if header:
            y=header[0]['top']; line=[w for w in words if abs(w['top']-y)<2]
            line.sort(key=lambda w:w['x0'])
            anchors=[next(w['x0'] for w in line if w['text']==t)-3 for t in ['Game','Time','Matchup','Team','Player','Current','Reason']]
            anchors[1]=[w['x0'] for w in line if w['text']=='Game'][1]-3
            start=y+12
        if anchors is None: raise ValueError('Report column headers not found')
        ends=sorted(set(round(e['top'],2) for e in page.edges if e['orientation']=='h' and e['x1']>anchors[6]+100 and e['top']>start))
        table=[]
        for end in ends:
            cells=[]
            for i,x in enumerate(anchors):
                right=anchors[i+1] if i<6 else page.width
                cell=[w for w in words if start<=w['top']<end and x<=w['x0']<right]
                cells.append(' '.join(w['text'] for w in sorted(cell,key=lambda w:(round(w['top'],1),w['x0']))))
            table.append(cells); start=end
        tables.append(table)
    return tables

def parse_pdf(data):
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return parse_rows(positioned_tables(pdf))

def fetch():
    now=datetime.now(ET); slot=now.replace(minute=now.minute//15*15,second=0,microsecond=0)
    candidates={slot-timedelta(minutes=15*i) for i in range(9)}
    headers={'User-Agent':'Mozilla/5.0','Referer':INDEX}
    try:
        r=requests.get(INDEX,headers=headers,timeout=10); r.raise_for_status()
        for day,t in re.findall(PAT,r.text):
            stamp=datetime.strptime(day+' '+t,'%Y-%m-%d %I_%M%p').replace(tzinfo=ET)
            if now-timedelta(hours=3)<=stamp<=now: candidates.add(stamp)
    except requests.RequestException: pass
    errors=[]
    for stamp in sorted(candidates,reverse=True):
        url=BASE+stamp.strftime('Injury-Report_%Y-%m-%d_%I_%M%p.pdf')
        try:
            r=requests.get(url,headers=headers,timeout=8); r.raise_for_status()
            if not r.content.startswith(b'%PDF'): raise ValueError('Not a PDF')
            rows=parse_pdf(r.content)
            return dict(url=url,stamp=stamp.isoformat(),rows=rows)
        except Exception as e: errors.append(str(e))
    raise RuntimeError('No recent report could be downloaded and parsed. '+(errors[0] if errors else ''))

@st.cache_data(ttl=900,show_spinner=False)
def update():
    p=ROOT/'official_injuries.json'; old=json.loads(p.read_text(encoding='utf8')) if p.exists() else None
    try:
        new=fetch()
        if old and new['stamp']<old['stamp']: raise ValueError('Downloaded report older than saved report')
        if not old or old['stamp']!=new['stamp']:
            prev={(r['Date'],r['Team'],r['Player']):r['Status'] for r in (old or {}).get('rows',[]) if r['Player']}
            changes=[dict(r,Previous=prev[(r['Date'],r['Team'],r['Player'])],Report=new['stamp']) for r in new['rows'] if r['Player'] and (r['Date'],r['Team'],r['Player']) in prev and prev[(r['Date'],r['Team'],r['Player'])]!=r['Status']]
            new['changes']=((old or {}).get('changes',[])+changes)[-2000:]
            tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(new),encoding='utf8'); tmp.replace(p)
        else: new=old
        return new,''
    except Exception as e: return old,str(e)

@st.fragment(run_every='15m')
def render_live():
    st.subheader('Official NBA injury center — parser repair 5.2')
    if st.button('Refresh official injury report'): update.clear()
    with st.spinner('Checking NBA injury reports…'): data,error=update()
    if error: st.warning('Live update failed; saved report may be stale. '+error)
    if not data:
        st.info('No saved official report available.')
        st.link_button('Open official NBA injury reports',INDEX)
        return
    stamp=datetime.fromisoformat(data['stamp']); age=(datetime.now(ET)-stamp).total_seconds()/60
    st.caption(f'Report: {stamp:%Y-%m-%d %I:%M %p ET} • Age: {age:.0f} minutes')
    st.link_button('Open original NBA PDF',data['url'])
    if age>45: st.warning('Report is older than 45 minutes. Verify availability before relying on it.')
    df=pd.DataFrame(data['rows']); dates=sorted(df.Date.unique()); selected=st.selectbox('Game date',dates,key='injdate'); df=df[df.Date==selected]
    for col,status in zip(st.columns(5),['Out','Questionable','Doubtful','Probable','Available']): col.metric(status,int((df.Status==status).sum()))
    teams=st.multiselect('Filter teams',sorted(df.Team.unique()),key='injteams'); df=df[df.Team.isin(teams)] if teams else df
    st.dataframe(df,hide_index=True); st.download_button('Export injury report',df.to_csv(index=False),'official_injuries.csv')
    st.caption('Unlisted players are not confirmed available. Changes are observed between retrieved reports only; available does not guarantee minutes.')
    st.subheader('Observed status changes'); st.dataframe(pd.DataFrame(data.get('changes',[])),hide_index=True)
