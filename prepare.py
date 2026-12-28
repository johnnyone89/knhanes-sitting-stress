"""Build unweighted domain flags before analysis. Keep generated files private."""
import pandas as pd, numpy as np, sys
from pathlib import Path
root, out=map(Path,sys.argv[1:3])
out.mkdir(exist_ok=True,parents=True)
cols='ID year age sex psu kstrata wt_itvex ho_incm edu BP1 BE8_1 BE8_2 pa_aerobic HE_BMI EC_wht_23 EC_occp marri_2 BP16_21 D_1_1 sm_presnt dr_month occp BP16_1 BP16_2 BP16_11 BP16_12 BP16_13 BP16_14 BP16_22 BP16_23 BP16_24'.split()
frames=[]
for yr in range(2019,2025):
    path,=root.rglob(f'KNHANES_{yr}_ALL.csv')
    t=pd.read_csv(path,usecols=lambda x:x in cols,dtype={'ID':str,'psu':str},low_memory=False)
    assert t.year.eq(yr).all() and t.ID.is_unique
    frames.append(t)
d=pd.concat(frames,ignore_index=True)
d['valid_survey_design']=d.wt_itvex.gt(0)&d.psu.notna()&d.kstrata.notna()
d['wt_pool_6yr']=d.wt_itvex/6
d['high_stress']=d.BP1.le(2).astype(int).where(d.BP1.isin([1,2,3,4]))
d['active']=d.pa_aerobic.where(d.pa_aerobic.isin([0,1]))
d['sedentary_hours']=(d.BE8_1+d.BE8_2/60).where(d.BE8_1.between(0,23)&d.BE8_2.between(0,59))
d['income_4cat']=d.ho_incm.where(d.ho_incm.between(1,4))
d['education_4cat']=d.edu.where(d.edu.between(1,4))
sel=d.age.between(19,39)
print('n, age',len(d),sel.sum())
for name in ['high_stress','sedentary_hours','active','income_4cat','education_4cat']:
    sel &= d[name].notna()
    print(name,sel.sum())
d['analysis_included']=sel & d.valid_survey_design
bad=d.HE_BMI.isna()|d.EC_wht_23.eq(999)|d.EC_occp.eq(99)|d.marri_2.isin([8,99])|d.BP16_21.eq(99)
d['keep']=d.analysis_included & ~bad
assert d.analysis_included.sum()==8041 and d.valid_survey_design.sum()==41734
assert d.loc[d.analysis_included,'high_stress'].sum()==2828
assert d.loc[d.analysis_included,'active'].sum()==4623
print('Analytic sample',d.analysis_included.sum())
a=d[d.keep]
print('keep',len(a),'stress',a.high_stress.sum(),'active',a.active.sum(),'weighted',np.average(a.high_stress,weights=a.wt_itvex))
print(a.groupby('year').size(),a.groupby('income_4cat').size())
assert (len(d),sel.sum(),len(a),a.high_stress.sum(),a.active.sum())==(42750,8041,7981,2807,4598)
assert d.groupby('psu').year.nunique().max()==1
d['BP1_valid']=d.BP1.where(d.BP1.between(1,4))
d['stress_extreme']=(d.BP1==1).astype(int).where(d.high_stress.notna())
d['analysis_included']=d.analysis_included.astype(int)
d['valid_survey_design']=d.valid_survey_design.astype(int)
d['keep']=d.keep.astype(int)
d['ID']=d.ID.astype(str)
d['sex']=d.sex.astype('Int64')
d['year']=d.year.astype(int)
c='ID year analysis_included valid_survey_design age sex income_4cat education_4cat high_stress sedentary_hours active psu kstrata wt_itvex wt_pool_6yr keep stress_extreme BP1_valid'.split()
d[c].to_csv(out/'context.csv',index=False)
# Secondary, complete-case adjustment. Preserve nonapplicable work as its own category.
x=d[['ID','year']].copy()
x['factor_job']=d.EC_occp.where(d.EC_occp.isin([*range(1,11),88]))
hours=d.EC_wht_23
x['factor_work']=pd.cut(hours.where(hours.between(0,168)),[-1,39,52,168],labels=['under40','40to52','over52']).astype(object)
x.loc[hours.eq(888),'factor_work']='not_applicable'
x['numeric_bmi']=d.HE_BMI
x['factor_health']=d.D_1_1.where(d.D_1_1.between(1,5))
x['factor_smoke']=d.sm_presnt.where(d.sm_presnt.isin([0,1]))
x['factor_alcohol']=d.dr_month.where(d.dr_month.isin([0,1]))
# Usual weekday hours in 2019/20/22/23; bed-to-rise interval in 2021/24.
def clock(h,m):
    return (h%24+m/60).where(h.between(0,24)&m.between(0,59))
duration=(clock(d.BP16_13,d.BP16_14)-clock(d.BP16_11,d.BP16_12))%24
x['numeric_weekdaysleep']=d.BP16_1.where(~d.year.isin([2021,2024]),duration)
x['numeric_weekdaysleep']=x.numeric_weekdaysleep.where(x.numeric_weekdaysleep.between(0,24,inclusive='neither'))
x.to_csv(out/'extras.csv',index=False)
print(x[sel].notna().sum(),len(x[sel].dropna()))
