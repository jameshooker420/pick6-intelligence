from nba_api.stats.endpoints import leaguegamelog
from datetime import date,datetime
from pathlib import Path
root=Path(__file__).parent
now=date.today(); y=now.year if now.month>=10 else now.year-1; season=f'{y}-{str(y+1)[-2:]}'
try:
    d=leaguegamelog.LeagueGameLog(season=season,player_or_team_abbreviation='P',timeout=60).get_data_frames()[0]
    if d.empty: raise ValueError('Empty response')
    p=root/f'logs-{season}.csv'; tmp=p.with_suffix('.tmp'); d.to_csv(tmp,index=False); tmp.replace(p)
    msg='Refresh successful'
except Exception as e: msg=f'Refresh failed: {e}'
with (root/'refresh.log').open('a') as f: f.write(f'{datetime.now()} {msg}\n')
