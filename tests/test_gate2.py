import copy
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from chem_ai_poc.data_layer import read_csvs, validate, load_validated
from chem_ai_poc.gate2_gemd import to_gemd, export_graph, load_graph, feature_table
from chem_ai_poc.gate2_model import checked_split, fit_checked_baselines, ModelReadinessError

EXAMPLE=Path(__file__).resolve().parents[1]/'data/synthetic_example'

def test_units_missing_failed_and_sources():
    tables,report=load_validated(EXAMPLE)
    assert report['status']=='pass' and report['counts']['batches']==2
    assert tables['ingredients'].iloc[0].planned_fraction==.6
    assert tables['ingredients'].iloc[0].actual_amount==600
    assert tables['steps'].iloc[0].planned_temperature==25
    assert tables['steps'].iloc[0].planned_duration==30
    assert tables['measurements'].iloc[1].missing_reason=='experiment failed'
    assert report['warnings']

@pytest.mark.parametrize('table,column,value,match',[
 ('ingredients','material_id','unknown','unresolved references'),
 ('ingredients','fraction_unit','g','unsupported fraction unit'),
 ('ingredients','planned_fraction','NaN','non-finite'),
 ('ingredients','planned_fraction','20','fractions must sum'),
 ('steps','planned_duration','-1','must be positive'),
 ('batches','failure_reason','','failed requires'),
 ('measurements','missing_reason','','exactly one'),
])
def test_invalid_data_is_reported(table,column,value,match):
    tables=read_csvs(EXAMPLE); idx=1 if (table,column) in [('batches','failure_reason'),('measurements','missing_reason')] else 0
    tables[table].loc[idx,column]=value
    _,report=validate(tables)
    assert report['status']=='failed' and match in ' '.join(report['errors'])

def test_duplicate_keys_and_orphan_batch():
    tables=read_csvs(EXAMPLE); tables['materials']=pd.concat([tables['materials'],tables['materials'].iloc[[0]]],ignore_index=True)
    tables['steps'].loc[0,'batch_id']='not-a-batch'
    _,report=validate(tables); assert 'duplicate key' in str(report['errors']); assert 'unresolved references' in str(report['errors'])

def test_graph_roundtrip_and_no_leak(tmp_path):
    tables,_=load_validated(EXAMPLE); original=to_gemd(tables); graph=tmp_path/'graph.json'; export_graph(original,graph); restored=load_graph(graph)
    assert len(restored)==len(original)==27
    frame=feature_table(restored,'synthetic_score')
    assert frame.iloc[0].target==45 and np.isnan(frame.iloc[1].target)
    assert frame.iloc[0]['ingredient:["SYN-A"]']==.6
    assert all('actual' not in c and 'measurement' not in c and 'status'!=c for c in frame if c.startswith(('ingredient:','process:')))
    assert frame.attrs['target_signature']==('dimensionless','synthetic_method',25.0)
    with pytest.raises(ModelReadinessError,match='Failed/unknown'): checked_split(frame)

def test_measurement_zero_and_repeated_target():
    tables=read_csvs(EXAMPLE); tables['measurements'].loc[0,'value']='0'
    normalized,report=validate(tables); assert not report['errors']
    frame=feature_table(to_gemd(normalized),'synthetic_score'); assert frame.iloc[0].target==0
    duplicate=tables['measurements'].iloc[[0]].copy(); duplicate.loc[:,'measurement_id']='OTHER'; tables['measurements']=pd.concat([tables['measurements'],duplicate],ignore_index=True)
    normalized,report=validate(tables); assert report['warnings']
    with pytest.raises(ValueError,match='repeated target'): feature_table(to_gemd(normalized),'synthetic_score')

def test_target_methods_cannot_mix():
    tables=read_csvs(EXAMPLE); tables['measurements'].loc[1,'method']='other'
    normalized,_=validate(tables)
    with pytest.raises(ValueError,match='different units'): feature_table(to_gemd(normalized),'synthetic_score')

def modeling_frame():
    # Repeated feature grid is intentionally family-specific to avoid duplicate-feature leakage.
    rows=[]
    for family in range(4):
        for i in range(6): rows.append({'batch_id':f'{family}-{i}','recipe_family':f'f{family}','replicate_group':f'r{family}-{i}','status':'success','ingredient:a':float(i+family*.01),'target':float(i)})
    f=pd.DataFrame(rows); f.attrs['target_signature']=('dimensionless','method',25.0); return f

def test_model_failure_guards():
    f=modeling_frame()
    with pytest.raises(ModelReadinessError,match='Insufficient'): checked_split(f.iloc[:3])
    f.loc[0,'replicate_group']=f.loc[6,'replicate_group']
    with pytest.raises(ModelReadinessError,match='crosses'): checked_split(f)
    f=modeling_frame(); f.loc[0,'ingredient:a']=np.nan
    with pytest.raises(ModelReadinessError,match='Missing or non-finite'): checked_split(f)
    f=modeling_frame(); f.loc[6,'ingredient:a']=f.loc[0,'ingredient:a']
    with pytest.raises(ModelReadinessError,match='Identical planned'): checked_split(f)
    f=modeling_frame()
    with pytest.raises(ModelReadinessError,match='outside training range'): checked_split(f)

def test_model_fit_with_group_safe_in_range_data():
    f=modeling_frame()
    # Compute chosen holdout first, then place its values strictly inside the training range.
    from sklearn.model_selection import GroupShuffleSplit
    train,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=19).split(f,groups=f.recipe_family))
    f.loc[test,'ingredient:a']=np.linspace(1.11,3.11,len(test))
    result=fit_checked_baselines(f)
    assert set(result['models'])=={'ridge','random_forest'} and len(result['training_cv_folds'])==3
    assert set(f.iloc[train].recipe_family).isdisjoint(f.iloc[test].recipe_family)

def test_measurement_link_must_match():
    from gemd import MeasurementRun, MaterialRun
    tables,_=load_validated(EXAMPLE); objects=to_gemd(tables)
    measurement=next(x for x in objects if isinstance(x,MeasurementRun))
    wrong=next(x for x in objects if isinstance(x,MaterialRun) and x.uids.get('gate2')=='output_run:SYN-B02')
    measurement.material=wrong
    with pytest.raises(ValueError,match='reference mismatch'): feature_table(objects,'synthetic_score')

def test_cli_failure_writes_report_and_no_stale_artifacts(tmp_path):
    import subprocess,sys,shutil
    source=tmp_path/'input'; shutil.copytree(EXAMPLE,source)
    ingredients=pd.read_csv(source/'ingredients.csv',dtype=str,keep_default_na=False); ingredients.loc[0,'material_id']='missing'; ingredients.to_csv(source/'ingredients.csv',index=False)
    output=tmp_path/'output'; result=subprocess.run([sys.executable,'run_gate2.py',str(source),'--output',str(output),'--target','synthetic_score'],capture_output=True,text=True)
    assert result.returncode==1
    report=json.loads((output/'quality_report.json').read_text()); assert report['status']=='failed' and 'unresolved references' in str(report['errors'])
    assert not (output/'gemd_graph.json').exists()
    result=subprocess.run([sys.executable,'run_gate2.py',str(EXAMPLE),'--output',str(output),'--target','synthetic_score'],capture_output=True,text=True)
    assert result.returncode!=0 and 'already exist' in result.stderr

def test_checked_lolo_fit():
    pytest.importorskip('lolopy')
    from sklearn.model_selection import GroupShuffleSplit
    f=modeling_frame(); _,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=19).split(f,groups=f.recipe_family)); f.loc[test,'ingredient:a']=np.linspace(1.11,3.11,len(test))
    result=fit_checked_baselines(f,include_lolo=True)
    mean,std=result['models']['lolo'].predict(f.iloc[test][result['features']].to_numpy(dtype=float),return_std=True)
    assert np.asarray(mean).shape==(len(test),) and np.isfinite(std).all() and (np.asarray(std)>=0).all()

def test_cli_mapping_failure_leaves_no_graph(tmp_path):
    import subprocess,sys,shutil
    source=tmp_path/'input'; shutil.copytree(EXAMPLE,source)
    measurements=pd.read_csv(source/'measurements.csv',dtype=str,keep_default_na=False)
    duplicate=measurements.iloc[[0]].copy(); duplicate.loc[:,'measurement_id']='OTHER'; pd.concat([measurements,duplicate]).to_csv(source/'measurements.csv',index=False)
    out=tmp_path/'output'
    result=subprocess.run([sys.executable,'run_gate2.py',str(source),'--output',str(out),'--target','synthetic_score'],capture_output=True,text=True)
    assert result.returncode==1 and json.loads((out/'quality_report.json').read_text())['status']=='failed'
    assert not (out/'gemd_graph.json').exists() and not (out/'features.csv').exists()
