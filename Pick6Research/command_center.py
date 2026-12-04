import html
from datetime import date
import streamlit as st
import pandas as pd

def theme():
    st.markdown('''<style>
    .stApp {background: radial-gradient(ellipse at top right,#132b42 0%,#0b101a 45%);}
    [data-testid="stSidebar"] {background:#101a2a; border-right:1px solid #26384d;}
    [data-testid="stMetric"] {background:#142033;border:1px solid #293b50;border-radius:14px;padding:16px;}
    [data-testid="stMetricValue"] {color:#38bdf8;}
    .stButton button[kind="primary"] {background:#087ca9;color:white;}
    .stTabs [data-baseweb="tab-list"] {gap:10px;flex-wrap:wrap;}
    .stTabs [data-baseweb="tab"] {background:#152135;border-radius:8px;padding:10px;}
    .hero {padding:24px;border:1px solid #31536d;border-radius:18px;background:linear-gradient(110deg,#142238,#0e3447);margin-bottom:16px;}
    .hero small {color:#7dd3fc;letter-spacing:3px;font-weight:bold;}
    .hero h1 {margin:4px 0;color:#f1f5f9;font-size:34px;}
    .hero p {color:#a8bbcf;margin:0;}
    .rankcard {background:#142033;border:1px solid #293b50;border-radius:12px;padding:14px;margin-bottom:8px;}
    .rankcard strong {color:#f1f5f9;} .rankcard small {color:#a8bbcf;}
    
    /* High contrast cloud dashboard fix */
    .stApp {
        color: #f1f5f9 !important;
    }

    .stApp h1, .stApp h2, .stApp h3,
    .stApp h4, .stApp p, .stApp label,
    .stApp li {
        color: #f1f5f9 !important;
    }

    [data-testid="stMarkdownContainer"] {
        color: #f1f5f9 !important;
    }

    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] p {
        color: #b8c9df !important;
    }

    [data-testid="stMetricLabel"] p {
        color: #e2e8f0 !important;
    }

    [data-testid="stMetricValue"] {
        color: #38bdf8 !important;
    }

    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] span {
        color: #f1f5f9 !important;
    }

    .stTabs [data-baseweb="tab"] {
        color: #e2e8f0 !important;
        background: #192b42 !important;
    }

    .stTabs [aria-selected="true"] {
        background: #164e63 !important;
        color: #67e8f9 !important;
    }

    [data-testid="stHeader"] {
        background: #0b101a !important;
    }

    [data-testid="stFileUploaderDropzone"] {
        background: #162338 !important;
        border: 1px solid #38bdf8 !important;
    }

    .hero h1 {
        color: #ffffff !important;
    }

    .hero p {
        color: #b8c9df !important;
    }

    </style>''',unsafe_allow_html=True)
    st.markdown('<div class="hero"><small>NBA / RESEARCH TERMINAL / V18</small><h1>Pick6 Intelligence</h1><p>Elite Research Command Center • Historical research & live game monitoring</p></div>',unsafe_allow_html=True)

def scoreboard():
    from live_games import fetch
    @st.fragment(run_every=30)
    def ticker():
        try:
            data,stamp=fetch('scoreboard',{'dates':date.today().strftime('%Y%m%d')})
            games=data.get('events',[])
            st.caption('ESPN SCOREBOARD • '+stamp+' • unofficial feed')
            if not games: st.caption('No games returned.'); return
            for start in range(0,len(games),4):
                batch=games[start:start+4]
                for col,event in zip(st.columns(len(batch)),batch):
                    teams=next(iter(event.get('competitions',[])),{}).get('competitors',[])
                    status=event.get('status',{}).get('type',{})
                    label=' @ '.join(t.get('team',{}).get('abbreviation','?') for t in sorted(teams,key=lambda t:t.get('homeAway')!='away'))
                    with col:
                        with st.container(border=True):
                            st.caption(label)
                            st.write('**'+(' – '.join(str(t.get('score','—')) for t in sorted(teams,key=lambda t:t.get('homeAway')!='away')) if status.get('state')!='pre' else 'Upcoming')+'**')
                            st.caption(status.get('detail','Unknown'))
        except Exception: st.caption('ESPN scoreboard temporarily unavailable. Research remains available.')
    ticker()

def leaderboard(result,top,history,cats):
    cols=st.columns(4)
    cols[0].metric('Qualifying props',len(result.drop_duplicates(['Player','Category','Line'])))
    cols[1].metric('LESS comparisons',int((result.Side=='LESS').sum()))
    cols[2].metric('MORE comparisons',int((result.Side=='MORE').sum()))
    cols[3].metric('Displayed',len(top))
    st.caption('Historical rates, not future probabilities. Ranking uses the Wilson lower bound.')
    for i,r in enumerate(top.to_dict('records'),1):
        name=html.escape(str(r['Player'])); cat=html.escape(str(r['Category'])); side=html.escape(str(r['Side'])); team=html.escape(str(r['Team'])); p=float(r['Historical rate']); color='#4ade80' if side=='LESS' else '#fbbf24'
        st.markdown(f'<div class="rankcard"><small>#{i:02d} · {team} · {cat}</small><br><strong>{name} — {side} {float(r["Line"]):g}</strong><span style="float:right;color:{color};font-weight:bold">{p:.0%}</span><div style="background:#293b50;height:6px;border-radius:8px;margin:9px 0"><div style="background:{color};width:{p*100:.2f}%;height:6px;border-radius:8px"></div></div><small>{r["Hits"]}/{r["Games"]} historical hits · average {r["Average"]:.1f} · conservative bound {r["Wilson lower bound"]:.0%}</small></div>',unsafe_allow_html=True)
    if not top.empty:
        options=list(range(len(top)))
        idx=st.selectbox('Inspect performance trend',options,format_func=lambda i:f'{top.iloc[i].Player} — {top.iloc[i].Category} {top.iloc[i].Line:g} {top.iloc[i].Side}')
        r=top.iloc[idx]; g=history[history.PLAYER_NAME==r.Player].sort_values('GAME_DATE').tail(int(r.Games)); chart=pd.DataFrame({'Actual':g[cats[r.Category]].to_numpy(),'Prop line':float(r.Line)},index=g.GAME_DATE)
        st.line_chart(chart,color=['#38bdf8','#fbbf24'])
