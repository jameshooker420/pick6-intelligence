import streamlit as st
import pandas as pd
import numpy as np
from datetime import date, timedelta
from pathlib import Path
from nba_api.stats.endpoints import leaguegamelog, scoreboardv2
st.set_page_config(page_title='Pick6 Research Center',layout='wide')
ROOT=Path(__file__).parent
now=date.today(); year=now.year if now.month>=10 else now.year-1
season=f'{year}-{str(year+1)[-2:]}'
@st.cache_data(ttl=3600,show_spinner=False)
def logs(season):
    path=ROOT/f'logs-{season}.csv'
    try:
        d=leaguegamelog.LeagueGameLog(season=season,player_or_team_abbreviation='P',timeout=60).get_data_frames()[0]
        if d.empty: raise ValueError('Empty response')
        d.to_csv(path,index=False); return d,'NBA Stats retrieved now'
    except Exception as e:
        if path.exists(): return pd.read_csv(path),f'Cached data only: {e}'
        raise
@st.cache_data(ttl=1800,show_spinner=False)
def schedule(day):
    return scoreboardv2.ScoreboardV2(game_date=day,timeout=30).get_data_frames()[0]
from command_center import theme, scoreboard
theme()
st.caption('Free historical NBA research • No API key • No verified Pick6 feed')
if st.sidebar.button('Refresh NBA data'): st.cache_data.clear()
season=st.sidebar.text_input('NBA season',season)
workspace=st.sidebar.radio('Workspace',['Daily research','Live injury center','Bankroll & risk management','ESPN Live Game Center'])
if workspace=='ESPN Live Game Center':
    from live_games import render_live_games
    render_live_games()
    st.stop()
if workspace=='Bankroll & risk management':
    from bankroll import render_bankroll
    render_bankroll()
    st.stop()
if workspace=='Live injury center':
    from injuries_live import render_live
    render_live()
    st.stop()
if st.sidebar.checkbox('Show live scoreboard ticker',value=True): scoreboard()
try:
    with st.spinner('Loading NBA game logs…'): d,status=logs(season)
except Exception as e:
    st.error(f'NBA Stats unavailable: {e}. Retry later or use a different network.'); st.stop()
st.info(status)
d['GAME_DATE']=pd.to_datetime(d.GAME_DATE); d=d[d.MIN.astype(str).str.extract(r'^(\d+)')[0].fillna('0').astype(int)>0].sort_values('GAME_DATE',ascending=False)
d['MIN_NUM']=pd.to_numeric(d.MIN.astype(str).str.split(':').str[0],errors='coerce'); d['OPP']=d.MATCHUP.str.split().str[-1]
d['PRA']=d.PTS+d.REB+d.AST; d['PA']=d.PTS+d.AST; d['PR']=d.PTS+d.REB; d['RA']=d.REB+d.AST
cats={'Points':'PTS','Rebounds':'REB','Assists':'AST','Threes':'FG3M','PRA':'PRA','Points + assists':'PA','Points + rebounds':'PR','Rebounds + assists':'RA'}
m=st.columns(3)
m[0].metric('Historical player games',f'{len(d):,}')
m[1].metric('Players in database',d.PLAYER_ID.nunique())
m[2].metric('Latest game',d.GAME_DATE.max().strftime('%b %d'))
st.caption(f'Latest game in database: {d.GAME_DATE.max():%Y-%m-%d} • {len(d):,} player games')
s=None
try:
    s=schedule(now.strftime('%m/%d/%Y')); teams=set(s.HOME_TEAM_ID)|set(s.VISITOR_TEAM_ID)
    st.write(f'Today: {len(s)} scheduled games'); st.dataframe(s[[c for c in ['GAME_DATE_EST','GAME_STATUS_TEXT','HOME_TEAM_ID','VISITOR_TEAM_ID'] if c in s]],hide_index=True)
except Exception as e:
    teams=set(); st.warning(f'Schedule unavailable; showing all players. {e}')
latest=d.drop_duplicates('PLAYER_ID'); slate=latest[latest.TEAM_ID.isin(teams)] if teams else latest
if slate.empty: slate=latest
names=sorted(slate.PLAYER_NAME.unique()); allnames=sorted(d.PLAYER_NAME.unique())
a,b,c,e,f,h=st.tabs(['Daily player dashboard','Player research','2–6 player simulator','Advanced research','ChatGPT assistant','Top 20 slate analyzer'])
with a:
    cat=st.selectbox('Statistic',list(cats)); k=cats[cat]; rows=[]
    for n,g in d[d.PLAYER_NAME.isin(names)].groupby('PLAYER_NAME'):
        rows.append({'Player':n,'Team':g.iloc[0].TEAM_ABBREVIATION,'Games':len(g),'Season avg':g[k].mean(),'Last 5':g[k].head(5).mean(),'Last 10':g[k].head(10).mean(),'Last 20':g[k].head(20).mean(),'Median':g[k].median(),'Last 10 FGA':g.FGA.head(10).mean()})
    t=pd.DataFrame(rows).round(2); st.dataframe(t,hide_index=True); st.download_button('Export dashboard CSV',t.to_csv(index=False),'daily_stats.csv')
with b:
    n=st.selectbox('Player',allnames); g=d[d.PLAYER_NAME==n]; cat=st.selectbox('Research category',list(cats)); k=cats[cat]; line=st.number_input('Research line (manual, not a live prop)',value=10.5,step=.5)
    for col,num in zip(st.columns(4),[5,10,20,len(g)]):
        x=g[k].head(num); col.metric(f'Last {len(x)} LESS',f'{(x<line).mean():.1%}',f'{x.mean():.1f} average',delta_color='off')
    st.line_chart(g.set_index('GAME_DATE')[k].sort_index()); st.dataframe(g[['GAME_DATE','MATCHUP','MIN','PTS','REB','AST','FG3M','FGA','PRA']],hide_index=True)
with c:
    st.caption('Manual exact lines only. Historical resampling assumes independent outcomes; no injury or odds adjustments. Ties reported separately.')
    entry_size=st.radio("Number of players", [2,3,4,5,6], index=4, horizontal=True)
    picks=[]
    for i in range(entry_size):
        cols=st.columns([3,2,1,1]); n=cols[0].selectbox(f'Player {i+1}', ['']+allnames,key=f'n{i}'); cat=cols[1].selectbox('Category',list(cats),key=f'c{i}'); line=cols[2].number_input('Line',value=10.5,step=.5,key=f'l{i}'); side=cols[3].selectbox('Side',['LESS','MORE'],key=f's{i}'); picks.append((n,cat,line,side))
    window=st.selectbox('Historical window',[10,20,40,1000],index=1)
    if st.button('Simulate 50,000 entries'):
        if any(not p[0] for p in picks) or len(set(p[0] for p in picks))!=entry_size: st.error(f'Select {entry_size} distinct players.')
        elif any(d[d.PLAYER_NAME==n][cats[cat]].head(window).dropna().empty for n,cat,line,side in picks): st.error('At least one player has no usable historical data.')
        else:
            rng=np.random.default_rng(42); hits=np.zeros(50000,dtype=int); ties=np.zeros(50000,dtype=int); rows=[]
            for n,cat,line,side in picks:
                x=d[d.PLAYER_NAME==n][cats[cat]].head(window).dropna().to_numpy(); v=rng.choice(x,50000); h=v<line if side=='LESS' else v>line; hits+=h; ties+=v==line; rows.append({'Player':n,'Games':len(x),'Historical hit rate':float((x<line if side=='LESS' else x>line).mean()),'Tie rate':float((x==line).mean())})
            st.dataframe(pd.DataFrame(rows),hide_index=True); st.bar_chart(pd.Series([(hits==i).mean() for i in range(entry_size+1)],name='Probability')); st.metric(f'All {entry_size} hit',f'{(hits==entry_size).mean():.2%}'); st.metric('At least one tie',f'{(ties>0).mean():.2%}'); st.warning('Historical scenario only, not calibrated future probabilities or payout estimates.')

with e:
    from advanced import render
    render(d,latest,slate,s,cats)

with f:
    from chat_assistant import render_chat
    render_chat(d,slate,cats,picks,status)

with h:
    from slate_analyzer import render_slate
    render_slate(d,slate,s,cats)
