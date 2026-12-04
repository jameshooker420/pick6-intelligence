"""Detect dark Pick6 card gutters and read separate text regions locally."""
import re, unicodedata
import numpy as np
from PIL import Image, ImageOps
import pytesseract

def runs(mask):
    e=np.flatnonzero(np.diff(np.r_[False,mask,False])); return list(zip(e[::2],e[1::2]))

def detect(im):
    a=np.asarray(im.convert('RGB')); mask=a.max(2)>10
    cols=[(l,r) for l,r in runs(mask.mean(0)>.35) if r-l>im.width*.07]
    bands=[(t,b) for t,b in runs(mask.mean(1)>.35) if b-t>im.width*.12]
    if not cols or not bands: return []
    heights=[b-t for t,b in bands]; h=int(np.median(heights)); pitch=int(np.median(np.diff([t for t,b in bands]))) if len(bands)>1 else h
    if pitch<h: pitch=h
    boxes=[]
    for t,b in bands:
        if b-t<h*.75: continue
        starts=[t]
        if b-t>h*1.12 and len(bands)>1:
            starts=list(range(t,b-h//3,pitch))
        for y in starts:
            for l,r in cols:
                end=min(y+h,im.height)
                if end-y<h*.65: continue
                if mask[max(y,end-h//3):end,l:r].mean()<.35: continue
                boxes.append((l,y,r,end))
    # Recover partially occupied final row after a full-width navigation bar.
    if len(bands)>1:
        y=bands[0][0]+round((im.height-bands[0][0]-h)/pitch)*pitch
        if y>=0 and y+h<=im.height+h*.12 and not any(abs(t-y)<h*.25 for l,t,r,b in boxes):
            for l,r in cols:
                end=min(y+h,im.height)
                if mask[max(y,end-h//3):end,l:r].mean()>.35: boxes.append((l,y,r,end))
    return sorted(set(boxes),key=lambda b:(b[1],b[0]))

def read_region(tile, bounds, numeric=False, name=False):
    w,h=tile.size; a,b,c,d=bounds
    crop=tile.crop((int(a*w),int(b*h),int(c*w),int(d*h)))
    crop=ImageOps.grayscale(crop).resize((crop.width*3,crop.height*3))
    crop=ImageOps.autocontrast(crop)
    if name: crop=crop.point(lambda x:255 if x>110 else 0)
    if np.median(np.asarray(crop))<128: crop=ImageOps.invert(crop)
    if numeric: crop=crop.point(lambda x:255 if x>150 else 0)
    crop=ImageOps.expand(crop,border=12,fill=255)
    return pytesseract.image_to_string(crop,config=('--psm 6' if name else '--psm 7')+(' -c tessedit_char_whitelist=0123456789.' if numeric else ''),timeout=10).strip()

def read_card(tile):
    name=read_region(tile,(.04,.33,.99,.43),name=True)
    number=read_region(tile,(.24,.57,.76,.69),True)
    cat=read_region(tile,(.12,.69,.88,.77))
    sides=" | ".join(read_region(tile,b) for b in [(0,.81,.50,.97),(.50,.81,1,.97)])
    if not re.search(r"more|less",sides,re.I): sides=read_region(tile,(.02,.81,.98,.97))
    # Promotional purple digits are not a standard line. Require manual review.
    a=np.asarray(tile.convert("RGB")); region=a[int(tile.height*.57):int(tile.height*.69),int(tile.width*.24):int(tile.width*.76)].astype(int)
    if ((region[:,:,2]-region[:,:,1]>35)&(region[:,:,0]>80)).sum()>12: number=""
    return name,number,cat,sides
