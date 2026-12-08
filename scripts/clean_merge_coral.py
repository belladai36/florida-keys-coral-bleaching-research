#!/usr/bin/env python3
"""Clean Florida Keys colony surveys and join exact-date NOAA measurements.
Run: python3 scripts/clean_merge_coral.py
Requires pandas, numpy, scipy. Original files are never changed.
"""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import pandas as pd
from scipy.io import netcdf_file
from scipy.spatial import cKDTree

REGIONS = ['Upper Keys', 'Mid-Upper Keys Transition', 'Middle Keys', 'Lower Keys']
MAX_DISTANCE_KM = 7.5  # explicit spatial tolerance; never match the offshore coordinate outliers
EARTH_KM = 6371.0088

def xyz(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    return np.column_stack([np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)])

def read_surveys(root):
    frames, audit = [], []
    for source, filename, event in [
        ('FRRP', 'frrp_transects_1_2.csv', 'Batch'),
        ('DRM', 'drm_transects_1_2.csv', 'EventID')]:
        raw = pd.read_csv(root/'data/raw'/filename, dtype=str, keep_default_na=False)
        # No drop_duplicates: two measured colonies can have identical recorded attributes.
        raw['identical_attributes_flag'] = raw.duplicated(keep=False)
        raw['source_row'] = np.arange(2, len(raw)+2)
        for c in raw.select_dtypes('object'): raw[c] = raw[c].str.strip()
        d = raw[raw['Subregion'].isin(REGIONS)].copy()
        datepart = d.Date.str.split().str[0]
        fmt = '%m/%d/%Y' if source == 'FRRP' else '%Y-%m-%d'
        d['survey_date'] = pd.to_datetime(datepart, format=fmt, errors='coerce')
        assert d.survey_date.notna().all(), 'Unparseable survey dates'
        d['source'] = source
        d['source_file'] = filename
        d['event_id'] = d[event]
        d['year'] = d.survey_date.dt.year
        assert (d.event_id.str.extract(r'(\d{4})', expand=False).astype(int) == d.year).all()
        d = d.rename(columns={'Site':'site_id', 'Transect':'transect', 'Latitude':'latitude',
                 'Longitude':'longitude', 'Enddepth':'depth_ft', 'Subregion':'subregion_original',
                 'Species':'species_code', 'Width':'width_cm', 'Height':'height_cm',
                 'Zone':'zone', 'Habitat':'habitat', 'Bleaching':'bleaching_code_raw'})
        for c in ['latitude','longitude','depth_ft','width_cm','height_cm','transect']:
            d[c] = pd.to_numeric(d[c], errors='coerce')
        assert d.transect.isin([1,2]).all(), 'Unexpected targeted transect'
        d['depth_m'] = d.depth_ft * 0.3048
        # Upper Keys was split in 2017. Recombine for consistent geographic categories.
        d['region'] = d.subregion_original.replace({'Mid-Upper Keys Transition':'Upper Keys'})
        d['bleaching_code'] = d.bleaching_code_raw.str.upper()
        if source == 'FRRP':
            # FRRP in-water protocol 2021: Blank = No bleaching; see saved protocol PDF.
            d.loc[d.bleaching_code.eq(''), 'bleaching_code'] = 'N'
            d['old_mortality_pct'] = pd.to_numeric(d['Old'], errors='coerce')
            d['recent_mortality_pct'] = pd.to_numeric(d['Recent'], errors='coerce')
        else:
            d['old_mortality_pct'] = pd.to_numeric(d['Old_Mortality'], errors='coerce')
            d['recent_mortality_pct'] = pd.to_numeric(d.Other_Rec_Mort, errors='coerce') + pd.to_numeric(d.Disease_Rec_Mort, errors='coerce')
        d['bleaching_code_known'] = d.bleaching_code.isin(['N','P','PB','BL'])
        d['bleaching_category'] = d.bleaching_code.map({'N':'none','P':'pale','PB':'partially_bleached','BL':'fully_bleached'})
        # Strict bleaching excludes P (paling). Alternative outcome retains all color loss.
        d['bleached_binary'] = d.bleaching_code.map({'N':0,'P':0,'PB':1,'BL':1}).astype('Int64')
        d['pale_or_bleached_binary'] = d.bleaching_code.map({'N':0,'P':1,'PB':1,'BL':1}).astype('Int64')
        total_mort = d.old_mortality_pct + d.recent_mortality_pct
        d['mortality_valid'] = (d.old_mortality_pct.between(0,100) & d.recent_mortality_pct.between(0,100) & total_mort.le(100))
        d['live_tissue_flag'] = d.mortality_valid & total_mort.lt(100)
        # Fully dead colonies have no living tissue on which to assess bleaching.
        d['outcome_eligible'] = d.bleaching_code_known & d.live_tissue_flag
        d['size_quality_flag'] = d.width_cm.isna() | d.width_cm.lt(4) | d.height_cm.lt(0)
        d['coordinate_in_box'] = d.latitude.between(24,26) & d.longitude.between(-83.5,-80)
        d['survey_id'] = d.source + '|' + d.event_id + '|' + d.site_id + '|' + d.survey_date.dt.strftime('%Y-%m-%d')
        d['colony_record_id'] = d.source + ':' + d.source_row.astype(str)
        for c, code in [('n_none','N'),('n_pale','P'),('n_partial','PB'),('n_full','BL')]:
            d[c] = (d.outcome_eligible & d.bleaching_code.eq(code)).astype(int)
        cols = ['colony_record_id','source','source_file','source_row','event_id','survey_id','site_id','transect',
                'survey_date','year','latitude','longitude','subregion_original','region','zone','habitat','species_code',
                'depth_ft','depth_m','width_cm','height_cm','old_mortality_pct','recent_mortality_pct',
                'bleaching_code_raw','bleaching_code','bleaching_category','bleaching_code_known',
                'bleached_binary','pale_or_bleached_binary','live_tissue_flag','outcome_eligible',
                'size_quality_flag','coordinate_in_box','identical_attributes_flag','n_none','n_pale','n_partial','n_full']
        frames.append(d[cols])
        audit.append({'source':source,'raw_rows':len(raw),'keys_rows':len(d),
                      'eligible_colonies':int(d.outcome_eligible.sum()),
                      'no_live_tissue_or_invalid_mortality':int((~d.live_tissue_flag).sum()),
                      'unknown_bleaching_codes':int((~d.bleaching_code_known).sum()),
                      'identical_attribute_rows_retained':int(d.identical_attributes_flag.sum()),
                      'size_quality_flags_retained':int(d.size_quality_flag.sum())})
    colonies = pd.concat(frames, ignore_index=True)
    assert colonies.colony_record_id.is_unique
    g = colonies.groupby('survey_id', sort=True)
    # One site/date/event = one survey. Do not merge site numbers across years.
    for c in ['survey_date','latitude','longitude','region','subregion_original']:
        assert g[c].nunique(dropna=False).le(1).all(), f'Ambiguous site survey field: {c}'
    surveys = g.agg(source=('source','first'),event_id=('event_id','first'),site_id=('site_id','first'),
           survey_date=('survey_date','first'),year=('year','first'),region=('region','first'),
           subregion_original=('subregion_original','first'),latitude=('latitude','first'),longitude=('longitude','first'),
           coordinate_in_box=('coordinate_in_box','all'),n_colonies_recorded=('colony_record_id','size'),
           n_outcome_eligible=('outcome_eligible','sum'),n_none=('n_none','sum'),n_pale=('n_pale','sum'),
           n_partial=('n_partial','sum'),n_full=('n_full','sum'),n_transects_with_colonies=('transect','nunique'),
           n_species_recorded=('species_code','nunique')).reset_index()
    # Each transect gets equal depth weight, not weight proportional to colony abundance.
    transect_depth = colonies.groupby(['survey_id','transect']).depth_m.agg(['median','nunique']).reset_index()
    depths = transect_depth.groupby('survey_id').agg(depth_m=('median','mean'),depth_within_transect_conflict=('nunique',lambda x:bool((x>1).any())))
    surveys = surveys.merge(depths,on='survey_id',validate='one_to_one')
    surveys['n_bleached'] = surveys.n_partial + surveys.n_full
    surveys['n_not_bleached'] = surveys.n_none + surveys.n_pale
    denom = surveys.n_outcome_eligible.replace(0,np.nan)
    surveys['bleaching_prevalence_pct'] = 100*surveys.n_bleached/denom
    surveys['pale_or_bleached_prevalence_pct'] = 100*(surveys.n_pale+surveys.n_bleached)/denom
    surveys['bleaching_any'] = surveys.n_bleached.gt(0).astype('Int64').where(denom.notna())
    surveys['n_outcome_excluded'] = surveys.n_colonies_recorded-surveys.n_outcome_eligible
    assert (surveys.n_bleached+surveys.n_not_bleached==surveys.n_outcome_eligible).all()
    assert surveys.bleaching_prevalence_pct.dropna().between(0,100).all()
    return colonies,surveys,audit

def load_noaa(root, product, variable):
    arrays, dates = [], []
    reference = None
    for path in sorted((root/'data/raw/noaa').glob(f'florida_keys_daily_{product}_*.nc')):
        with netcdf_file(path,mmap=False) as n:
            v = n.variables[variable]
            a = np.array(v.data,dtype=float)
            assert not hasattr(v,'scale_factor'), 'Handle packed data explicitly before proceeding'
            fill = getattr(v,'_FillValue',np.nan)
            a[a==fill] = np.nan
            a[(a<float(v.valid_min)) | (a>float(v.valid_max))] = np.nan
            lat=np.array(n.variables['latitude'].data,dtype=float);lon=np.array(n.variables['longitude'].data,dtype=float)
            lon=((lon+180)%360)-180
            ilat=np.argsort(lat);ilon=np.argsort(lon)
            a=a[:,ilat,:][:,:,ilon];lat=lat[ilat];lon=lon[ilon]
            if reference is None:reference=(lat,lon)
            assert np.allclose(reference[0],lat) and np.allclose(reference[1],lon)
            t = pd.to_datetime(np.array(n.variables['time'].data),unit='s',utc=True)
            assert t.hour.eq(12).all() if hasattr(t.hour,'eq') else (t.hour==12).all()
            dates.extend(t.tz_localize(None).normalize());arrays.append(a)
    data=np.concatenate(arrays);dates=pd.DatetimeIndex(dates)
    # Validate, then remove overlaps caused by nearest-date year-end queries.
    for date in dates[dates.duplicated()].unique():
        indices=np.flatnonzero(dates==date)
        for k in indices[1:]:assert np.allclose(data[indices[0]],data[k],equal_nan=True), f'Conflicting NOAA duplicates: {date}'
    keep=~dates.duplicated();data=data[keep];dates=dates[keep]
    order=np.argsort(dates);dates=dates[order];data=data[order]
    assert dates.is_unique and dates.is_monotonic_increasing
    return dates,data,reference

def satellite_join(root,surveys):
    td,dhw,(lat,lon)=load_noaa(root,'dhw','degree_heating_week')
    ts,sst,(slat,slon)=load_noaa(root,'sst','analysed_sst')
    assert np.allclose(lat,slat) and np.allclose(lon,slon)
    # Fixed ocean mask based only on environmental availability, never on bleaching outcomes.
    ocean=np.isfinite(dhw[0]) & np.isfinite(sst[0])
    yy,xx=np.where(ocean);gridlat=lat[yy];gridlon=lon[xx]
    tree=cKDTree(xyz(gridlat,gridlon))
    chord,nearest=tree.query(xyz(surveys.latitude.to_numpy(),surveys.longitude.to_numpy()))
    distance=2*EARTH_KM*np.arcsin(np.clip(chord/2,0,1))
    surveys=surveys.copy();surveys['satellite_latitude']=gridlat[nearest];surveys['satellite_longitude']=gridlon[nearest]
    surveys['satellite_distance_km']=distance
    surveys['spatial_match_ok']=surveys.coordinate_in_box & surveys.satellite_distance_km.le(MAX_DISTANCE_KM)
    surveys['pixel_id']=[f'{y:.6f},{x:.6f}' for y,x in zip(gridlat[nearest],gridlon[nearest])]
    surveys['satellite_prior_date']=surveys.survey_date-pd.Timedelta(days=1)
    surveys['satellite_same_day_date']=surveys.survey_date
    surveys['prior_date_lag_days']=(surveys.survey_date-surveys.satellite_prior_date).dt.days
    pixelpairs=list(zip(yy[nearest],xx[nearest]))
    lookup={}
    calendar=pd.date_range(min(td.min(),ts.min()),max(td.max(),ts.max()),freq='D')
    for pair in sorted(set(pixelpairs)):
        y,x=pair
        s=pd.Series(sst[:,y,x],index=ts).reindex(calendar)
        h=pd.Series(dhw[:,y,x],index=td).reindex(calendar)
        lookup[pair]=pd.DataFrame({'sst':s,'dhw':h,
            'sst_mean_28d':s.rolling(28,min_periods=28).mean(),
            'sst_days_28d':s.rolling(28,min_periods=1).count(),
            'dhw_max_84d':h.rolling(84,min_periods=84).max(),
            'dhw_days_84d':h.rolling(84,min_periods=1).count()})
    cols=['sst_prior_day_c','dhw_prior_day_c_weeks','sst_mean_prior_28d_c','sst_days_prior_28d',
          'dhw_max_prior_84d_c_weeks','dhw_days_prior_84d','sst_same_day_c','dhw_same_day_c_weeks']
    vals=[]
    for row,pair in zip(surveys.itertuples(),pixelpairs):
        if not row.spatial_match_ok:vals.append([np.nan]*len(cols));continue
        table=lookup[pair];prior=table.loc[row.satellite_prior_date];same=table.loc[row.survey_date]
        vals.append([prior.sst,prior.dhw,prior.sst_mean_28d,prior.sst_days_28d,prior.dhw_max_84d,prior.dhw_days_84d,same.sst,same.dhw])
    surveys[cols]=pd.DataFrame(vals,index=surveys.index)
    surveys['prior_date_in_dhw_source']=surveys.satellite_prior_date.isin(td)
    surveys['prior_date_in_sst_source']=surveys.satellite_prior_date.isin(ts)
    surveys['match_status']='matched'
    for mask,label in [
       (~surveys.prior_date_in_dhw_source | ~surveys.prior_date_in_sst_source,'missing_exact_prior_date'),
       (surveys.dhw_prior_day_c_weeks.isna() | surveys.sst_prior_day_c.isna(),'missing_pixel_or_date'),
       (~surveys.spatial_match_ok,'beyond_spatial_tolerance'),
       (~surveys.coordinate_in_box,'coordinate_outside_download_box')]:
        surveys.loc[mask,'match_status']=label
    surveys['model_ready']=surveys.spatial_match_ok & surveys.sst_prior_day_c.notna() & surveys.dhw_prior_day_c_weeks.notna() & surveys.depth_m.gt(0) & surveys.n_outcome_eligible.gt(0)
    assert surveys.prior_date_lag_days.eq(1).all()
    assert (surveys.satellite_prior_date<surveys.survey_date).all()
    assert surveys.loc[surveys.model_ready,'satellite_distance_km'].le(MAX_DISTANCE_KM).all()
    return surveys

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project-dir',type=Path,default=Path(__file__).resolve().parents[1]);args=parser.parse_args()
    root=args.project_dir;out=root/'data/processed';out.mkdir(exist_ok=True);auditdir=root/'outputs/cleaning_audit';auditdir.mkdir(parents=True,exist_ok=True)
    colonies,surveys,audit=read_surveys(root)
    surveys=satellite_join(root,surveys)
    before=len(colonies)
    satellite_cols=['survey_id']+[c for c in surveys if c.startswith(('satellite_','sst_','dhw_','prior_date_'))]+['spatial_match_ok','pixel_id','match_status','model_ready']
    colonies=colonies.merge(surveys[satellite_cols],on='survey_id',how='left',validate='many_to_one')
    assert len(colonies)==before
    colonies['model_ready']=colonies.model_ready & colonies.outcome_eligible & colonies.depth_m.gt(0)
    surveys=surveys.sort_values(['survey_date','region','survey_id']).reset_index(drop=True)
    colonies=colonies.sort_values(['survey_date','survey_id','transect','source_row']).reset_index(drop=True)
    # Main requested merged dataset retains unmatched surveys with explanatory flags.
    surveys.to_csv(out/'florida_keys_merged_final.csv',index=False,date_format='%Y-%m-%d')
    surveys[surveys.model_ready].to_csv(out/'florida_keys_model_ready.csv',index=False,date_format='%Y-%m-%d')
    colonies.to_csv(out/'florida_keys_colonies_merged.csv',index=False,date_format='%Y-%m-%d')
    surveys[~surveys.model_ready].to_csv(auditdir/'unmatched_or_ineligible_surveys.csv',index=False,date_format='%Y-%m-%d')
    pd.DataFrame(audit).to_csv(auditdir/'source_cleaning_counts.csv',index=False)
    surveys.groupby(['year','region']).agg(surveys=('survey_id','size'),model_ready=('model_ready','sum'),colonies=('n_colonies_recorded','sum'),eligible_colonies=('n_outcome_eligible','sum')).to_csv(auditdir/'coverage_by_year_region.csv')
    missing=surveys.isna().sum().rename('missing_count').to_frame();missing['missing_pct']=missing.missing_count/len(surveys)*100;missing.to_csv(auditdir/'survey_missingness.csv')
    summary={'raw_source_counts':audit,'keys_colonies':len(colonies),'surveys':len(surveys),'model_ready_surveys':int(surveys.model_ready.sum()),'model_ready_colonies':int(colonies.model_ready.sum()),'survey_start':str(surveys.survey_date.min().date()),'survey_end':str(surveys.survey_date.max().date()),'match_status_counts':surveys.match_status.value_counts().to_dict(),'depth_conflicts_within_transect':int(surveys.depth_within_transect_conflict.sum()),'outcome_ineligible_surveys':int(surveys.n_outcome_eligible.eq(0).sum()),'maximum_matched_distance_km':float(surveys.loc[surveys.spatial_match_ok,'satellite_distance_km'].max()),'sst_missing_prior_day':int(surveys.sst_prior_day_c.isna().sum()),'dhw_missing_prior_day':int(surveys.dhw_prior_day_c_weeks.isna().sum()),'exact_prior_day_match':True,'no_future_model_features':True,'duplicate_colonies_removed':0,'inputs':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'data/raw').glob('*transects_1_2.csv')}}
    (auditdir/'cleaning_summary.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
