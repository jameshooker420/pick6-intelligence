import json
from pathlib import Path
from datetime import date
from decimal import Decimal
import streamlit as st
import pandas as pd
PATH=Path(__file__).parent/'bankroll.json'
def load():
    return json.loads(PATH.read_text()) if PATH.exists() else {'budget':0,'entries':[]}
def save(d):
    tmp=PATH.with_suffix('.tmp'); tmp.write_text(json.dumps(d,indent=2)); tmp.replace(PATH)
def totals(d):
    stake=sum(e['stake'] for e in d['entries']); returned=sum(e['returned'] or 0 for e in d['entries']); pending=sum(e['stake'] for e in d['entries'] if e['returned'] is None)
    return stake,returned,pending

def render_bankroll():
    st.header('Bankroll & risk management')
    st.caption('Local recordkeeping only. No bets are placed. Returns include returned stake. Never use money needed for bills or savings.')
    try: d=load()
    except Exception as e: st.error(f'Cannot read ledger: {e}'); return
    budget=st.number_input('Total entertainment budget ($)',min_value=0.0,value=float(d['budget']),step=10.0)
    if st.button('Save budget'):
        d['budget']=round(budget,2); save(d); st.rerun()
    stake,returned,pending=totals(d); net=returned-stake+pending; remaining=d['budget']-stake
    for col,label,val in zip(st.columns(4),['Total staked','Settled net profit/loss','Pending stakes','Unspent original budget'],[stake,net,pending,remaining]): col.metric(label,f'${val:,.2f}')
    st.caption('Unspent budget excludes winnings: this is a cumulative spending cap, not a recommended stake or account balance.')
    if remaining<=0: st.warning('Spending cap reached. Stop entering new paid contests.')
    with st.form('record_entry'):
        day=st.date_input('Entry date',date.today()); note=st.text_input('Entry reference / notes'); amount=st.number_input('Actual amount already staked ($)',min_value=0.0,step=1.0); submitted=st.form_submit_button('Record existing entry')
    if submitted:
        if amount<=0: st.error('Enter a positive amount.')
        else:
            d['entries'].append({'date':str(day),'note':note,'stake':round(amount,2),'returned':None}); save(d); st.rerun()
    pending_ids=[i for i,e in enumerate(d['entries']) if e['returned'] is None]
    if pending_ids:
        with st.form('settle_entry'):
            i=st.selectbox('Pending entry',pending_ids,format_func=lambda i:f"#{i+1} | {d['entries'][i]['date']} | ${d['entries'][i]['stake']:.2f} | {d['entries'][i]['note']}"); payout=st.number_input('Actual total payout ($), zero for loss',min_value=0.0,step=1.0); settle=st.form_submit_button('Record result')
        if settle: d['entries'][i]['returned']=round(payout,2); save(d); st.rerun()
    if d['entries']:
        df=pd.DataFrame(d['entries']); df['net']=df['returned']-df['stake']; st.dataframe(df,hide_index=True); st.download_button('Export ledger CSV',df.to_csv(index=False),'bankroll.csv'); settled=df[df.returned.notna()];
        if not settled.empty:
            st.metric('Realized return on settled stakes',f"{settled.net.sum()/settled.stake.sum():.1%}"); st.line_chart(settled.net.cumsum().reset_index(drop=True).rename('Cumulative settled net ($)'))
    st.info('Historical simulations are not reliable evidence of future profit. A positive past return does not establish an edge. Set a spending cap in the actual platform too; this ledger cannot enforce it.')
