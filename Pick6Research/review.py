import pandas as pd
import numpy as np
CATS=['Points','Rebounds','Assists','Threes','PRA','Points + assists','Points + rebounds','Rebounds + assists']
def split_rows(rows,names):
    x=rows.copy(); x['Line']=pd.to_numeric(x.Line,errors='coerce')
    valid=x.Player.isin(names)&x.Category.isin(CATS)&np.isfinite(x.Line)&x.Line.ge(0)&x.Allowed.isin(['LESS','MORE','Both'])
    good=x.loc[valid].copy(); bad=x.loc[~valid].copy()
    keys=['Player','Category','Line','Allowed']
    return good.drop_duplicates(keys),bad
