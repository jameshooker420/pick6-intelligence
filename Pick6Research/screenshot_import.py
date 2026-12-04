"""Local screenshot OCR; every extracted row requires human confirmation."""
import re, shutil, os, io, base64
import streamlit.components.v1 as components
from pathlib import Path
from difflib import get_close_matches
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps, ImageGrab
import pytesseract

paste_component=components.declare_component('pick6_clipboard',path=str(Path(__file__).parent/'clipboard_component'))

COLUMNS=['Date','Player','Category','Line','Source','Allowed']
def norm(s): return re.sub(r'[^a-z0-9]','',str(s).lower())
def match_name(raw,names):
    raw=norm(raw)
    matches=[n for n in names if raw in (norm(n),norm(n.split()[0][0]+''.join(n.split()[1:]))) ]
    if len(matches)==1:return matches[0]
    return ''
def match_name_region(raw,names):
    from difflib import SequenceMatcher
    tokens=re.findall(r"[A-Za-z][A-Za-z.'-]*",raw)
    candidates=set()
    for i in range(len(tokens)):
        for j in range(i+1,min(len(tokens),i+4)+1):
            candidates.add(norm(' '.join(tokens[i:j])))
    scores=[]
    for n in names:
        parts=n.split()
        if not parts: continue
        keys=[norm(n),norm(parts[0][0]+''.join(parts[1:]))]
        score=max((SequenceMatcher(None,k,c).ratio() for k in keys for c in candidates if len(c)>=5),default=0)
        scores.append((score,n))
    scores.sort(reverse=True)
    if scores and scores[0][0]>=.88 and (len(scores)==1 or scores[0][0]-scores[1][0]>=.04): return scores[0][1]
    return ''
def parse_card(text,names,day):
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    player=''; category=''; line=None
    for x in lines:
        candidate=re.sub(r'\s+(PG|SG|SF|PF|C|G|F)$','',x,flags=re.I).strip(' |©®')
        p=match_name(candidate,names)
        if p: player=p
    aliases={'points':'Points','rebounds':'Rebounds','assists':'Assists','threes':'Threes','3pointers':'Threes','ptsrebsasts':'PRA','ptsrebasts':'PRA','ptsrebsast':'PRA','pointsreboundsassists':'PRA','pra':'PRA','pointsassists':'Points + assists','pointsrebounds':'Points + rebounds','reboundsassists':'Rebounds + assists','3ptmade':'Threes','3pointersmade':'Threes','ptsasts':'Points + assists','ptsrebs':'Points + rebounds','rebsasts':'Rebounds + assists'}
    for i,x in enumerate(lines):
        if norm(x) in aliases:
            category=aliases[norm(x)]
            if i:
                nums=re.findall(r'(?<!\d)\d+(?:\.\d+)?(?!\d)',lines[i-1])
                if len(nums)==1:line=float(nums[0])
    # Never infer offered directions or standard multiplier from OCR alone.
    return dict(Date=str(day),Player=player,Category=category,Line=line,Source='Pick6 screenshot (review required)',Allowed='',OCR=' | '.join(lines))
def render_screens(names,day):
    st.subheader('Screenshot import — local OCR')
    st.caption('Paste screenshots, extract cards, then verify names, lines and offered directions. No images are sent to an AI service. Use only standard multiplier sides if desired.')
    exe=shutil.which('tesseract') or next((str(p) for p in [Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'Tesseract-OCR'/'tesseract.exe',Path(os.environ.get('LOCALAPPDATA',''))/'Programs'/'Tesseract-OCR'/'tesseract.exe'] if p.is_file()),None)
    if not exe:
        st.warning('Install Tesseract OCR first, then restart Start.bat. See README. Excel/CSV still works.');return None
    pytesseract.pytesseract.tesseract_cmd=exe
    st.caption('Capture with Windows + Shift + S, then click Paste from Windows clipboard. Repeat for each screenshot. No files needed.')
    shots=st.session_state.setdefault('native_shots',[])
    left,right=st.columns(2)
    if left.button('Paste from Windows clipboard',type='primary'):
        try:
            im=ImageGrab.grabclipboard()
            if not isinstance(im,Image.Image): raise ValueError('No screenshot image found. Capture again with Windows + Shift + S.')
            buf=io.BytesIO(); im.convert('RGB').save(buf,format='PNG'); data=buf.getvalue()
            if data not in shots:
                if len(shots)>=20: raise ValueError('Maximum 20 screenshots per batch.')
                shots.append(data)
        except Exception as e: st.error(f'Clipboard: {e}')
    if right.button('Clear screenshot batch'):
        shots.clear(); st.session_state.pop('shotrecords',None); st.session_state.pop('shotreview',None)
        st.session_state['paste_epoch']=st.session_state.get('paste_epoch',0)+1
    pasted=paste_component(key='pick6_paste_'+str(st.session_state.get('paste_epoch',0)),default=[]) or []
    for data in pasted:
        try:
            raw=base64.b64decode(data.split(',',1)[1],validate=True)
            if raw not in shots and len(shots)<20: shots.append(raw)
        except Exception: pass
    st.write(f'{len(shots)} screenshots in batch')
    if shots: st.image(shots,width=120)
    st.caption('Automatic card detection. Review every line and offered side; promotional or unclear lines are left blank.')
    if st.button('Read screenshots',disabled=not shots):
        from card_reader import detect, read_card
        records=[]
        with st.spinner('Detecting cards and reading separate text regions…'):
            for i,content in enumerate(shots):
                try:
                    im=Image.open(io.BytesIO(content)).convert('RGB'); boxes=detect(im)
                    st.write(f'Screenshot {i+1}: {len(boxes)} candidate cards')
                    for j,box in enumerate(boxes):
                        name,number,cat,sides=read_card(im.crop(box))
                        rec=parse_card(name+'\n'+number+'\n'+cat,names,day)
                        rec['Player']=match_name_region(name,names)
                        rec['Line']=float(number) if re.fullmatch(r'\d{1,2}(?:\.\d)?',number) else None
                        more=bool(re.search(r'\bmore\b',sides,re.I)); less=bool(re.search(r'\bless\b',sides,re.I))
                        rec['Allowed']='Both' if more and less else 'MORE' if more else 'LESS' if less else ''
                        rec['OCR']=f'{i+1}/{j+1}: {name} | {number} | {cat} | {sides}'
                        records.append(rec)
                except Exception as e: st.error(f'Screenshot {i+1}: {e}')
        st.session_state.pop('shotreview',None)
        st.session_state['shotrecords']=pd.DataFrame(records)
        if not records: st.warning('No cards detected. Check that the screenshot contains dark Pick6 cards.')
    records=st.session_state.get('shotrecords')
    if records is None or records.empty:return None
    st.write(f'{len(records)} candidate cards; {records.Line.notna().sum()} numeric lines recognized. Verify all rows, especially sides and multipliers; delete promotional or unreadable cards if not wanted.')
    edited=st.data_editor(records,num_rows='dynamic',key='shotreview',column_config={'Allowed':st.column_config.SelectboxColumn('Verified offered sides',options=['LESS','MORE','Both']),'OCR':st.column_config.TextColumn(disabled=True)})
    from review import split_rows
    good,bad=split_rows(edited,names)
    st.write(f'{len(good)} complete unique rows; {len(bad)} incomplete rows will be skipped, not deleted.')
    if not bad.empty:
        with st.expander('Incomplete cards — optional review'):
            st.dataframe(bad,hide_index=True)
    if st.button('Confirm complete rows and analyze',disabled=good.empty):
        out=good[COLUMNS].copy();out['Date']=str(day);out['Source']='Pick6 screenshot (user reviewed)'
        if len(bad): st.warning(f'Skipped {len(bad)} incomplete rows. They remain in the review table.')
        return out
    return None
