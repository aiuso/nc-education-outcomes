"""Median in-state tuition & fees by state, public 4-year (Carnegie C21BASIC 15-23), 2024 dollars."""
import zipfile,io,glob,re,pandas as pd
import sys
up=sys.argv[1] if len(sys.argv)>1 else '/mnt/user-data/uploads/nc-data/'  # folder holding HDyyyy.zip and ICyyyy_AY.zip; pass e.g. ../ on the PC
def rd(p):
    z=zipfile.ZipFile(p); cs=[n for n in z.namelist() if n.lower().endswith('.csv')]; rv=[n for n in cs if '_rv' in n.lower()]
    d=pd.read_csv(io.BytesIO(z.read((rv or cs)[0])),encoding='utf-8-sig',encoding_errors='replace',dtype=str,low_memory=False,index_col=False); d.columns=[c.strip().upper() for c in d.columns]; return d
hd=[]
for p in sorted(glob.glob(up+'HD*.zip')):
    y=int(re.search(r'HD(\d{4})',p).group(1)); d=rd(p); d=d[[c for c in ['UNITID','STABBR','SECTOR','C21BASIC'] if c in d]]; d['y']=y; hd.append(d)
hd=pd.concat(hd).sort_values('y').drop_duplicates('UNITID',keep='last')
hd=hd[hd.SECTOR.str.strip()=='1']  # public 4-year+
hd=hd[pd.to_numeric(hd.C21BASIC,errors='coerce').between(15,23)]  # bachelor's-dominant or higher (drops CC bachelor's colleges)
rows=[]
for p in sorted(glob.glob(up+'IC*_AY.zip')):
    y=int(re.search(r'IC(\d{4})',p).group(1)); d=rd(p)
    if 'CHG2AY3' not in d: print('missing',y); continue
    d=d[['UNITID','CHG2AY3','CHG3AY3']].merge(hd,on='UNITID')
    for c in ['CHG2AY3','CHG3AY3']: d[c]=pd.to_numeric(d[c],errors='coerce')
    d=d[d.CHG2AY3>0]; d['acad_year']=y; rows.append(d)
a=pd.concat(rows)
dy=pd.read_csv(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','clean','dim_year.csv'))[['acad_year','cpi_factor_2024']]
g=a.groupby(['STABBR','acad_year']).agg(n_schools=('UNITID','nunique'),instate_nominal=('CHG2AY3','median'),outstate_nominal=('CHG3AY3','median')).reset_index().merge(dy,on='acad_year')
g['instate_2024']=(g.instate_nominal*g.cpi_factor_2024).round(0); g['outstate_2024']=(g.outstate_nominal*g.cpi_factor_2024).round(0)
names={'AL':'Alabama','AK':'Alaska','AZ':'Arizona','AR':'Arkansas','CA':'California','CO':'Colorado','CT':'Connecticut','DE':'Delaware','DC':'District of Columbia','FL':'Florida','GA':'Georgia','HI':'Hawaii','ID':'Idaho','IL':'Illinois','IN':'Indiana','IA':'Iowa','KS':'Kansas','KY':'Kentucky','LA':'Louisiana','ME':'Maine','MD':'Maryland','MA':'Massachusetts','MI':'Michigan','MN':'Minnesota','MS':'Mississippi','MO':'Missouri','MT':'Montana','NE':'Nebraska','NV':'Nevada','NH':'New Hampshire','NJ':'New Jersey','NM':'New Mexico','NY':'New York','NC':'North Carolina','ND':'North Dakota','OH':'Ohio','OK':'Oklahoma','OR':'Oregon','PA':'Pennsylvania','RI':'Rhode Island','SC':'South Carolina','SD':'South Dakota','TN':'Tennessee','TX':'Texas','UT':'Utah','VT':'Vermont','VA':'Virginia','WA':'Washington','WV':'West Virginia','WI':'Wisconsin','WY':'Wyoming'}
g['STABBR']=g.STABBR.str.strip(); g=g[g.STABBR.isin(names)].copy(); g['state']=g.STABBR.map(names)
g['rank_cheapest']=g.groupby('acad_year').instate_2024.rank(method='min').astype(int)
g['school_year']=g.acad_year.astype(str)+'-'+((g.acad_year+1)%100).astype(str).str.zfill(2)
g['is_nc']=g.STABBR=='NC'
g=g.rename(columns={'STABBR':'state_abbr'})[['state','state_abbr','acad_year','school_year','n_schools','instate_nominal','instate_2024','outstate_2024','rank_cheapest','is_nc']]
g.to_csv(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','exports','state_tuition.csv'),index=False)
print(g.acad_year.value_counts().sort_index().to_string())
print(g[g.is_nc][['acad_year','instate_2024','rank_cheapest','n_schools']].to_string())
l=g[g.acad_year==g.acad_year.max()].sort_values('instate_2024'); print(l.head(5).to_string()); print(l.tail(5).to_string()); print('US median',l.instate_2024.median())
