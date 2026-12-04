import pandas as pd
import streamlit as st
from pathlib import Path
from datetime import date
import numpy as np
ROOT=Path(__file__).parent

def read(name,cols):
    p=ROOT/name
    return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=cols)

def editor(name,cols):
    x=st.data_editor(read(name,cols),num_rows='dynamic',key=name)
    if st.button('Save '+name,key='save'+name):
        x.to_csv(ROOT/name,index=False); st.success('Saved locally')
    return x

def render(d,latest,slate,s,cats):
    st.header('Advanced research')
    tabs=st.tabs(['Injuries & teammate splits','Defense & opponent','Usage & minutes','Schedule & margin','Market comparison','Accuracy tracker'])
    names=sorted(d.PLAYER_NAME.unique())
    with tabs[0]:
        st.caption("Manual injury notes (separate from official reports).")
        editor('injuries.csv',['Player','Status','As of','Source'])
        n=st.selectbox('Research player',names,key='splitplayer'); g=d[d.PLAYER_NAME==n]; team=g.iloc[0].TEAM_ID
        mates=sorted(d[(d.TEAM_ID==team)&(d.PLAYER_NAME!=n)].PLAYER_NAME.unique())
        if mates:
            m=st.selectbox('Teammate',mates); q=d[(d.PLAYER_NAME==m)&(d.TEAM_ID==team)]; g=g[g.TEAM_ID==team].copy()
            # Restrict to observed teammate tenure; absence is not necessarily injury.
            if not q.empty:
                g=g[g.GAME_DATE.between(q.GAME_DATE.min(),q.GAME_DATE.max())].copy(); g['Teammate played']=g.GAME_ID.isin(q.GAME_ID)
                st.dataframe(g.groupby('Teammate played').agg(Games=('PTS','size'),Points=('PTS','mean'),PRA=('PRA','mean'),FGA=('FGA','mean'),Minutes=('MIN_NUM','mean')).round(2))
        st.caption('Same-team games during observed teammate tenure only. Absence is not proof of injury; small samples and trades can distort comparisons.')
    with tabs[1]:
        st.caption('Team-level opponent production, not individual defender assignments or pace-adjusted ratings.')
        k=cats[st.selectbox('Defense statistic',list(cats),key='defcat')]; t=d.groupby(['GAME_ID','OPP'])[k].sum().groupby('OPP').agg(['mean','count']).sort_values('mean'); st.dataframe(t)
        n=st.selectbox('Player matchup history',names,key='oppplayer'); g=d[d.PLAYER_NAME==n]; opp=st.selectbox('Opponent',sorted(d.OPP.dropna().unique())); st.dataframe(g[g.OPP==opp][['GAME_DATE','MATCHUP','MIN_NUM','PTS','REB','AST','PRA','FGA']]); st.caption('Current loaded season only.')
    with tabs[2]:
        rows=[]
        for n,g in d[d.PLAYER_ID.isin(slate.PLAYER_ID)].groupby('PLAYER_NAME'):
            a=g.head(5); b=g.iloc[5:20]; rows.append({'Player':n,'Recent games':len(a),'Prior games':len(b),'Recent FGA':a.FGA.mean(),'Prior FGA':b.FGA.mean(),'FGA change':a.FGA.mean()-b.FGA.mean(),'Recent minutes':a.MIN_NUM.mean(),'Prior minutes':b.MIN_NUM.mean(),'Minutes baseline (last 10)':g.MIN_NUM.head(10).median(),'Recent FTA':a.FTA.mean() if 'FTA' in a else np.nan})
        st.dataframe(pd.DataFrame(rows).round(2),hide_index=True); st.caption('Shot attempts are a role proxy, not official usage rate. Minutes baseline is a historical median, not a validated forecast.')
    with tabs[3]:
        last=d.groupby('TEAM_ID').GAME_DATE.max(); rows=[]
        for _,r in slate.drop_duplicates('TEAM_ID').iterrows():
            days=(pd.Timestamp(date.today())-last[r.TEAM_ID]).days; rows.append({'Team':r.TEAM_ABBREVIATION,'Last recorded game':last[r.TEAM_ID].date(),'Days since game':days,'Played yesterday':days==1})
        st.dataframe(pd.DataFrame(rows)); st.caption('Schedule flags depend on freshness of game logs and today’s schedule.')
        n=st.selectbox('Historical margin player',names,key='marginplayer'); g=d[d.PLAYER_NAME==n].copy()
        if 'PLUS_MINUS' in d: 
            totals=d.groupby(['GAME_ID','TEAM_ID']).PTS.sum().reset_index(); totals['Margin']=2*totals.PTS-totals.groupby('GAME_ID').PTS.transform('sum'); counts=totals.groupby('GAME_ID').TEAM_ID.transform('size'); totals=totals[counts==2]; g=g.merge(totals[['GAME_ID','TEAM_ID','Margin']],on=['GAME_ID','TEAM_ID']); g['Final margin 20+']=g.Margin.abs()>=20; st.dataframe(g.groupby('Final margin 20+').agg(Games=('PTS','size'),Minutes=('MIN_NUM','mean'),Points=('PTS','mean')).round(2))
        st.caption('Final score margin is retrospective; not a live blowout forecast or causal estimate.')
    with tabs[4]:
        st.caption('Manual exact-line market records. No live odds or Pick6 feed. American odds must be nonzero and magnitude at least 100.')
        x=editor('market.csv',['Player','Category','Line','Book','Over odds','Under odds','As of','Source'])
        def prob(v):
            try:
                v=float(v); return abs(v)/(abs(v)+100) if v<=-100 else 100/(v+100) if v>=100 else np.nan
            except: return np.nan
        if not x.empty:
            o=x['Over odds'].map(prob); u=x['Under odds'].map(prob); y=x.copy(); y['No-vig LESS']=u/(o+u); y['No-vig MORE']=o/(o+u); st.dataframe(y)
    with tabs[5]:
        st.caption('Record dated forecasts before games; enter actual result afterward. No automatic grading of external entries.')
        x=editor('forecasts.csv',['Date','Player','Category','Line','Side','Probability (0-1)','Actual'])
        if not x.empty:
            p=pd.to_numeric(x['Probability (0-1)'],errors='coerce'); a=pd.to_numeric(x.Actual,errors='coerce'); l=pd.to_numeric(x.Line,errors='coerce'); side=x.Side.astype(str).str.upper(); ok=p.between(0,1)&a.notna()&l.notna()&(a!=l)&side.isin(['LESS','MORE']); h=((side=='LESS')&(a<l))|((side=='MORE')&(a>l));
            if ok.any(): st.metric('Graded forecasts',int(ok.sum())); st.metric('Observed accuracy',f'{h[ok].mean():.1%}'); st.metric('Brier score (lower is better)',f'{((p[ok]-h[ok].astype(float))**2).mean():.3f}')
