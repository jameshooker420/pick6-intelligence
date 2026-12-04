"""Generate research combinations from the displayed leaderboard only."""
from itertools import combinations
import pandas as pd

def generate(top, size, direction='Both', limit=5, max_per_team=None):
    pool=top.copy()
    if direction!='Both': pool=pool[pool.Side==direction]
    pool=pool.drop_duplicates(['Player','Category','Line','Side'])
    rows=pool.to_dict('records')
    candidates=[]
    for combo in combinations(rows,size):
        if len({r['Player'] for r in combo})!=size: continue
        teams={r['Team'] for r in combo}
        if len(teams)<2: continue
        if max_per_team and any(sum(r['Team']==t for r in combo)>max_per_team for t in teams): continue
        score=sum(float(r['Wilson lower bound']) for r in combo)/size
        candidates.append((score,combo))
    candidates.sort(key=lambda c:c[0],reverse=True)
    return candidates[:limit]

def render(top):
    import streamlit as st
    st.subheader('Pick6 lineup generator')
    st.caption('Research combinations from the currently displayed Top 20 only. Historical ranking scores are not joint win probabilities. Team labels reflect last recorded history; verify current teams, offered sides, multipliers and contest eligibility.')
    a,b,c=st.columns(3)
    size=a.selectbox('Players per lineup',[2,3,4,5,6],index=4,key='gen_size')
    direction=b.selectbox('Lineup direction',['Both','LESS','MORE'],key='gen_direction')
    limit=c.selectbox('Number of alternatives',[1,3,5,10],index=1,key='gen_limit')
    cap=st.checkbox('Maximum two players per team',value=False,key='gen_cap')
    if not st.checkbox('I have verified the offered sides and current teams',key='gen_verified'): return
    results=generate(top,size,direction,limit,2 if cap else None)
    if not results:
        st.warning('Not enough eligible unique players across two teams in the displayed Top 20. Change the filters or lineup size.'); return
    export=[]
    for i,(score,combo) in enumerate(results,1):
        with st.container(border=True):
            st.markdown(f'**Lineup {i} · {size} players**')
            st.caption(f'Mean conservative historical score: {score:.1%} (not a lineup probability)')
            frame=pd.DataFrame(combo)
            st.dataframe(frame[['Player','Team','Category','Line','Side','Games','Hits','Historical rate']],hide_index=True)
            for r in combo: export.append({'Lineup':i,**r})
    st.download_button('Export generated lineups',pd.DataFrame(export).to_csv(index=False),'research_lineups.csv',key='gen_export')
    st.caption('Alternatives may overlap. No correlation, injury, odds, multiplier or payout optimization is performed.')
