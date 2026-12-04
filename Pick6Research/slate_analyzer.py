import pandas as pd
import numpy as np
import streamlit as st
from pathlib import Path
from datetime import date
ROOT=Path(__file__).parent
COLS=['Date','Player','Category','Line','Source']

def read_board(uploaded, cats):
    if uploaded.name.lower().endswith('.xlsx'):
        book=pd.ExcelFile(uploaded,engine='openpyxl')
        sheet=next((n for n in book.sheet_names if n.casefold()=='props'),book.sheet_names[0])
        frame=pd.read_excel(book,sheet_name=sheet)
    else:
        frame=pd.read_csv(uploaded)
    frame.columns=[str(c).strip() for c in frame.columns]
    aliases={'date':'Date','slate date':'Date','player':'Player','player name':'Player','category':'Category','prop':'Category','stat':'Category','line':'Line','prop line':'Line','source':'Source'}
    frame=frame.rename(columns={c:aliases.get(c.casefold(),c) for c in frame.columns})
    if frame.columns.duplicated().any(): raise ValueError('Duplicate column headings')
    if not set(COLS).issubset(frame.columns): raise ValueError('Required columns: '+', '.join(COLS))
    frame=frame[COLS].dropna(how='all').copy()
    mapping={k.casefold():k for k in cats}
    mapping.update({'pts':'Points','reb':'Rebounds','ast':'Assists','3pm':'Threes','3pt':'Threes','three-pointers':'Threes','p+a':'Points + assists','pa':'Points + assists','p+r':'Points + rebounds','pr':'Points + rebounds','r+a':'Rebounds + assists','ra':'Rebounds + assists','points + rebounds + assists':'PRA'})
    frame['Category']=frame.Category.astype(str).str.strip().str.casefold().map(mapping)
    frame['Date']=pd.to_datetime(frame.Date,errors='coerce').dt.strftime('%Y-%m-%d')
    frame['Line']=pd.to_numeric(frame.Line,errors='coerce')
    invalid=frame.isna().any(axis=1)|~np.isfinite(frame.Line)|frame.Player.astype(str).str.strip().eq('')
    if invalid.any(): raise ValueError(f'{invalid.sum()} invalid rows; check dates, names, categories, numeric lines and sources.')
    frame['Player']=frame.Player.astype(str).str.strip()
    return frame.drop_duplicates(['Date','Player','Category','Line'])

def analyze(d, board, cats, window, minimum, direction):
    rows=[]
    for r in board.drop_duplicates(['Player','Category','Line']).itertuples(index=False):
        if r.Category not in cats: continue
        try: line=float(r.Line)
        except (ValueError,TypeError): continue
        if not np.isfinite(line): continue
        g=d[d.PLAYER_NAME==r.Player].sort_values('GAME_DATE',ascending=False)
        x=g[cats[r.Category]].head(window).dropna()
        if len(x)<minimum: continue
        for side in ['LESS','MORE'] if direction=='Both' else [direction]:
            allowed=getattr(r,'Allowed','Both')
            if pd.notna(allowed) and allowed not in ('Both',side): continue
            h=int((x<line if side=='LESS' else x>line).sum()); n=len(x); p=h/n; z=1.96
            lower=(p+z*z/(2*n)-z*np.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)
            rows.append({'Player':r.Player,'Team':g.iloc[0].TEAM_ABBREVIATION,'Category':r.Category,'Line':line,'Side':side,'Games':n,'Hits':h,'Historical rate':p,'Wilson lower bound':lower,'Ties':int((x==line).sum()),'Average':x.mean(),'Last 5 avg':x.head(5).mean(),'Source':r.Source})
    return pd.DataFrame(rows).sort_values(['Wilson lower bound','Games'],ascending=False) if rows else pd.DataFrame()

def render_slate(d,slate,s,cats):
    st.header('Top 20 slate analyzer')
    st.caption('Historical comparisons only, not predictions or verified betting edges. No automatic Pick6 feed. Import actual lines for the selected date; source labels are user supplied.')
    day=st.date_input('Board date',date.today(),key='boarddate')
    path=ROOT/'slate_board.csv'
    saved=pd.read_csv(path) if path.exists() else pd.DataFrame(columns=COLS)
    from screenshot_import import render_screens
    confirmed=render_screens(sorted(d.PLAYER_NAME.dropna().unique()),day)
    if confirmed is not None:
        saved=confirmed
        saved.to_csv(path,index=False)
        st.success('Reviewed screenshot board saved. Historical comparisons below update automatically.')
    uploaded=st.file_uploader('Import ChatGPT Excel or CSV prop board',type=['xlsx','csv'],key='slateupload')
    st.download_button('Download blank CSV template',pd.DataFrame(columns=COLS).to_csv(index=False),'prop_board_template.csv')
    if uploaded is not None:
        try:
            incoming=read_board(uploaded,cats)
            saved=incoming
            st.success(f'Loaded {len(incoming)} prop rows. Click Save prop board to retain them.')
        except Exception as e: st.error(str(e))
    if confirmed is not None: st.session_state['board_epoch']=st.session_state.get('board_epoch',0)+1
    board=st.data_editor(saved,num_rows='dynamic',key='slateboard'+str(st.session_state.get('board_epoch',0)),column_config={'Category':st.column_config.SelectboxColumn(options=list(cats))})
    if st.button('Save prop board'): board.to_csv(path,index=False); st.success('Saved locally')
    board=board[pd.to_datetime(board.Date,errors='coerce').dt.date==day]
    st.write(f'{len(board)} saved props for {day}')
    if not st.checkbox('Filter by scheduled teams (optional)',value=False):
        pass
    elif s is None or day!=date.today():
        st.warning('Schedule not verified for selected date; showing only manually dated board rows.')
    else:
        if s.empty: st.info('No scheduled games returned.'); return
        latest=d.drop_duplicates('PLAYER_ID'); teammap=latest.drop_duplicates('TEAM_ID').set_index('TEAM_ID').TEAM_ABBREVIATION.to_dict()
        games={f"{teammap.get(r.VISITOR_TEAM_ID,r.VISITOR_TEAM_ID)} @ {teammap.get(r.HOME_TEAM_ID,r.HOME_TEAM_ID)} — {r.GAME_STATUS_TEXT}":{r.VISITOR_TEAM_ID,r.HOME_TEAM_ID} for r in s.itertuples()}
        chosen=st.multiselect('Games in slate (select early, late or individual games)',list(games),default=list(games))
        ids=set().union(*(games[k] for k in chosen)) if chosen else set()
        if ids: board=board[board.Player.isin(latest[latest.TEAM_ID.isin(ids)].PLAYER_NAME)]
    direction=st.radio('Direction',['Both','LESS','MORE'],horizontal=True,key='slatedirection')
    window=st.selectbox('Games to compare',[10,20,40,1000],index=1,key='slatewindow')
    minimum=st.slider('Minimum sample',5,20,5,key='slatemin')
    selected=st.multiselect('Categories',list(cats),default=list(cats),key='slatecats')
    board=board[board.Category.isin(selected)]
    history=d[d.GAME_DATE<pd.Timestamp(day)]
    from screenshot_import import norm
    lookup={}
    for name in history.PLAYER_NAME.unique(): lookup.setdefault(norm(name),[]).append(name)
    board=board.copy()
    board['Player']=board.Player.map(lambda n: lookup.get(norm(n),[n])[0] if len(lookup.get(norm(n),[]))==1 else n)
    counts=history.groupby('PLAYER_NAME').size()
    diagnostics=board[['Player','Category','Line']].copy()
    diagnostics['Historical games']=diagnostics.Player.map(counts).fillna(0).astype(int)
    diagnostics['Status']=diagnostics['Historical games'].map(lambda n: 'No matching history' if n==0 else ('Below minimum sample' if n<minimum else 'History available'))
    with st.expander('Analysis diagnostics',expanded=True):
        st.write(f'{len(board)} props after filters; {len(history):,} historical player games before board date.')
        st.dataframe(diagnostics,hide_index=True)
    result=analyze(history,board,cats,window,minimum,direction)
    if result.empty: st.info('No qualifying historical comparisons. Import dated lines and check player names, categories and sample size.'); return
    st.caption('Sorted by conservative Wilson historical hit-rate bound; ties count as non-hits. Multiple props per player may appear. No injury, correlation, odds or payout adjustment.')
    view=st.selectbox("Top 20 category",["All categories"]+list(cats)); subset=result if view=="All categories" else result[result.Category==view]; top=subset.head(20)
    from command_center import leaderboard
    leaderboard(result,top,history,cats)
    st.dataframe(top,hide_index=True,column_config={'Historical rate':st.column_config.NumberColumn(format='%.3f'),'Wilson lower bound':st.column_config.NumberColumn(format='%.3f')}); st.download_button('Export top 20 comparisons',top.to_csv(index=False),'slate_top20.csv')
    from lineup_generator import render
    render(top)
