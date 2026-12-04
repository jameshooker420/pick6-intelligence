"""Read-only ESPN scoreboard and box scores; unofficial public endpoints."""
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
import pandas as pd
import streamlit as st
BASE='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'
@st.cache_data(ttl=30,show_spinner=False)
def fetch(endpoint,params):
    r=requests.get(BASE+endpoint,params=params,timeout=12)
    r.raise_for_status(); data=r.json()
    if not isinstance(data,dict): raise ValueError('Unexpected ESPN response')
    return data,datetime.now().astimezone().isoformat(timespec='seconds')

def box_rows(data):
    rows=[]
    for team in data.get('boxscore',{}).get('players',[]):
        for group in team.get('statistics',[]):
            labels=group.get('labels',[])
            for item in group.get('athletes',[]):
                a=item.get('athlete',{}); stats=item.get('stats',[])
                row={'Player':a.get('displayName','Unknown'),'Team':team.get('team',{}).get('abbreviation',''),'Status':'DNP' if item.get('didNotPlay') else item.get('reason','')}
                row.update(zip(labels,stats)); rows.append(row)
    return rows

def render_live_games():
    st.header('ESPN Live Game Center')
    st.caption('Unofficial ESPN public feed • scores may be delayed • no API key')
    day=st.date_input('Game date',datetime.now(ZoneInfo('America/New_York')).date(),key='espn_day')
    auto=st.checkbox('Refresh every 30 seconds while this page is open',True)
    @st.fragment(run_every=30 if auto else None)
    def panel():
        if st.button('Refresh ESPN now'): fetch.clear()
        try:
            data,stamp=fetch('scoreboard',{'dates':day.strftime('%Y%m%d')})
            if 'events' not in data: raise ValueError('Scoreboard events missing')
        except Exception as e:
            st.error(f'ESPN scoreboard unavailable: {e}'); st.link_button('Open ESPN scoreboard','https://www.espn.com/nba/scoreboard'); return
        st.caption('Scoreboard retrieved: '+stamp)
        events=data['events']; options={}
        for event in events:
            comp=next(iter(event.get('competitions',[])),{})
            status=event.get('status',{}).get('type',{}).get('detail','Unknown')
            teams=sorted(comp.get('competitors',[]),key=lambda x:x.get('homeAway')!='away')
            with st.container(border=True):
                st.caption(status)
                cols=st.columns(max(1,len(teams)))
                for col,t in zip(cols,teams): col.metric(t.get('team',{}).get('displayName','Team'),t.get('score','—') if event.get('status',{}).get('type',{}).get('state')!='pre' else '—')
            if event.get('id'): options[str(event['id'])]=event.get('name',str(event['id']))
        if not options: st.info('No games returned for this date.'); return
        game=st.selectbox('Game details',list(options),format_func=options.get,key='espn_game')
        try: summary,ts=fetch('summary',{'event':game})
        except Exception as e: st.warning(f'Box score unavailable: {e}'); return
        st.caption('Game details retrieved: '+ts)
        rows=box_rows(summary)
        if rows:
            frame=pd.DataFrame(rows)
            if all(k in frame for k in ['PTS','REB','AST']): frame['PRA']=sum(pd.to_numeric(frame[k],errors='coerce') for k in ['PTS','REB','AST'])
            st.subheader('Player box scores'); st.dataframe(frame,hide_index=True)
            st.download_button('Export box score',frame.to_csv(index=False),'espn_boxscore.csv',key='espn_export')
        else: st.info('Player statistics not available yet.')
        plays=summary.get('plays',[])
        if plays:
            st.subheader('Recent play-by-play')
            st.dataframe(pd.DataFrame([{'Period':p.get('period',{}).get('number'),'Clock':p.get('clock',{}).get('displayValue'),'Play':p.get('text')} for p in plays[-20:][::-1]]),hide_index=True)
        st.link_button('Open game on ESPN',f'https://www.espn.com/nba/game/_/gameId/{game}')
    panel()
