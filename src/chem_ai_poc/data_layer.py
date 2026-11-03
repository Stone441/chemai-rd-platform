"""Offline CSV ingestion and explicit, conservative validation for Gate 2."""
from pathlib import Path
import math
import pandas as pd

SCHEMA = {
 'sources': ['source_id','kind','reference','notes'],
 'materials': ['material_id','name','notes'],
 'batches': ['batch_id','recipe_family','replicate_group','status','source_id','failure_reason'],
 'ingredients': ['batch_id','material_id','raw_lot_id','planned_fraction','fraction_unit','actual_amount','actual_unit'],
 'steps': ['batch_id','step_order','step_name','planned_temperature','temperature_unit','planned_duration','duration_unit','actual_temperature','actual_temperature_unit','actual_duration','actual_duration_unit'],
 'measurements': ['measurement_id','batch_id','property_name','value','unit','method','test_temperature','test_temperature_unit','missing_reason','source_id'],
}
REQUIRED = {'sources':['source_id','kind','reference'], 'materials':['material_id','name'], 'batches':['batch_id','recipe_family','status','source_id'], 'ingredients':['batch_id','material_id','planned_fraction','fraction_unit'], 'steps':['batch_id','step_order','step_name','planned_temperature','temperature_unit','planned_duration','duration_unit'], 'measurements':['measurement_id','batch_id','property_name','unit','method','source_id']}
KEYS={'sources':['source_id'],'materials':['material_id'],'batches':['batch_id'],'ingredients':['batch_id','material_id'],'steps':['batch_id','step_order'],'measurements':['measurement_id']}
# Explicit allowlist: unknown units are rejected, never inferred.
UNITS={
 'fraction':{'1':(1,0),'%':(.01,0)},
 'mass':{'g':(1,0),'kg':(1000,0),'mg':(.001,0)},
 'duration':{'min':(1,0),'s':(1/60,0),'h':(60,0)},
 'temperature':{'C':(1,0),'K':(1,-273.15)},
 'measurement':{'1':('dimensionless',1,0),'%':('dimensionless',.01,0),'Pa*s':('pascal * second',1,0),'mPa*s':('pascal * second',.001,0),'Pa':('pascal',1,0),'kPa':('pascal',1000,0),'MPa':('pascal',1e6,0)},
}
class DataValidationError(ValueError):
    def __init__(self, report):
        self.report=report
        super().__init__('Data validation failed: ' + '; '.join(report['errors']))

def read_csvs(directory):
    directory=Path(directory); tables={}
    for name, columns in SCHEMA.items():
        path=directory/(name+'.csv')
        if not path.is_file(): raise ValueError(f'Missing required file: {path}')
        df=pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')
        absent=set(columns)-set(df.columns); extra=set(df.columns)-set(columns)
        if absent or extra: raise ValueError(f'{name}: missing columns {sorted(absent)}; unknown columns {sorted(extra)}')
        tables[name]=df[columns].apply(lambda c:c.str.strip())
    return tables

def validate(tables):
    errors=[]; warnings=[]
    def err(msg): errors.append(msg)
    for name, columns in SCHEMA.items():
        df=tables[name]
        for col in REQUIRED[name]:
            rows=(df[col]=='').sum()
            if rows: err(f'{name}.{col}: {rows} blank required values')
        if df.duplicated(KEYS[name]).any(): err(f'{name}: duplicate key {KEYS[name]}')
    if tables['batches'].empty: err('batches: at least one batch required')
    for col,allowed in [('kind',{'SYNTHETIC','REAL'})]:
        if not set(tables['sources'][col]) <= allowed: err('sources.kind must be SYNTHETIC or REAL')
    if not set(tables['batches'].status) <= {'success','failed','unknown'}: err('batches.status must be success, failed or unknown')
    for row in tables['batches'].itertuples():
        if row.status=='failed' and not row.failure_reason: err(f'batch {row.batch_id}: failed requires failure_reason')
    for table,col,other,key in [('batches','source_id','sources','source_id'),('ingredients','batch_id','batches','batch_id'),('ingredients','material_id','materials','material_id'),('steps','batch_id','batches','batch_id'),('measurements','batch_id','batches','batch_id'),('measurements','source_id','sources','source_id')]:
        missing=set(tables[table][col])-set(tables[other][key])
        if missing: err(f'{table}.{col}: unresolved references {sorted(missing)}')
    for table in ('ingredients','steps'):
        missing=set(tables['batches'].batch_id)-set(tables[table].batch_id)
        if missing: err(f'{table}: batches without rows {sorted(missing)}')
    normalized={k:v.copy() for k,v in tables.items()}
    def number(row,col,unit,kind,where,required=False):
        raw=row[col]; u=row[unit]
        if not raw:
            if u: err(f'{where}: {unit} supplied without {col}')
            return None
        try: v=float(raw)
        except ValueError: err(f'{where}: invalid numeric {col}={raw!r}'); return None
        if not math.isfinite(v): err(f'{where}: non-finite {col}'); return None
        if u not in UNITS[kind]: err(f'{where}: unsupported {kind} unit {u!r}'); return None
        factor,offset=UNITS[kind][u]; v=v*factor+offset
        if kind in ('mass','duration') and v<=0: err(f'{where}: {col} must be positive')
        if kind=='temperature' and v < -273.15: err(f'{where}: below absolute zero')
        if kind=='fraction' and not 0 <= v <= 1: err(f'{where}: fraction outside [0,1]')
        return v
    for idx,row in tables['ingredients'].iterrows():
        loc=f'ingredients row {idx+2}'
        for col,unit,kind in [('planned_fraction','fraction_unit','fraction'),('actual_amount','actual_unit','mass')]:
            v=number(row,col,unit,kind,loc); normalized['ingredients'].at[idx,col]=v
            if v is not None: normalized['ingredients'].at[idx,unit]={'fraction':'1','mass':'g'}[kind]
    for batch,group in normalized['ingredients'].groupby('batch_id'):
        values=group.planned_fraction
        if values.notna().all() and not math.isclose(sum(values),1,abs_tol=1e-6): err(f'batch {batch}: planned fractions must sum to 1')
    for idx,row in tables['steps'].iterrows():
        loc=f'steps row {idx+2}'
        try:
            order=int(row.step_order)
            if order<1 or str(order)!=row.step_order: raise ValueError()
        except ValueError: err(f'{loc}: step_order must be a positive integer')
        for col,unit,kind in [('planned_temperature','temperature_unit','temperature'),('planned_duration','duration_unit','duration'),('actual_temperature','actual_temperature_unit','temperature'),('actual_duration','actual_duration_unit','duration')]:
            v=number(row,col,unit,kind,loc); normalized['steps'].at[idx,col]=v
            if v is not None: normalized['steps'].at[idx,unit]={'temperature':'C','duration':'min'}[kind]
    for idx,row in tables['measurements'].iterrows():
        loc=f'measurements row {idx+2}'
        if bool(row.value)==bool(row.missing_reason): err(f'{loc}: provide exactly one of value or missing_reason')
        if row.unit not in UNITS['measurement']: err(f'{loc}: unsupported measurement unit {row.unit!r}')
        elif row.value:
            try:
                v=float(row.value)
                if not math.isfinite(v): raise ValueError()
                canonical,factor,offset=UNITS['measurement'][row.unit]
                normalized['measurements'].at[idx,'value']=v*factor+offset; normalized['measurements'].at[idx,'unit']=canonical
            except ValueError: err(f'{loc}: invalid or non-finite value')
        elif row.unit in UNITS['measurement']: normalized['measurements'].at[idx,'unit']=UNITS['measurement'][row.unit][0]
        v=number(row,'test_temperature','test_temperature_unit','temperature',loc)
        normalized['measurements'].at[idx,'test_temperature']=v
        if v is not None: normalized['measurements'].at[idx,'test_temperature_unit']='C'
    for col in ('raw_lot_id','actual_amount'):
        count=(tables['ingredients'][col]=='').sum()
        if count: warnings.append(f'ingredients.{col}: {count} missing; traceability or actual execution incomplete')
    for col in ('actual_temperature','actual_duration'):
        count=(tables['steps'][col]=='').sum()
        if count: warnings.append(f'steps.{col}: {count} missing; actual execution incomplete')
    for col in ('test_temperature',):
        count=(tables['measurements'][col]=='').sum()
        if count: warnings.append(f'measurements.{col}: {count} missing; measurement comparability needs review')
    unmeasured=set(tables['batches'].batch_id)-set(tables['measurements'].batch_id)
    if unmeasured: warnings.append(f'batches without measurements: {sorted(unmeasured)}')
    if (tables['batches'].replicate_group=='').any(): warnings.append('Some replicate_group values missing; replicate leakage cannot be ruled out')
    for batch,g in tables['measurements'].groupby('batch_id'):
        if g.duplicated(['property_name']).any(): warnings.append(f'batch {batch}: repeated property measurements require explicit selection or aggregation')
    report={'status':'failed' if errors else 'pass','counts':{k:len(v) for k,v in tables.items()},'missing_cells':{name:{col:int((df[col]=='').sum()) for col in df.columns if (df[col]=='').any()} for name,df in tables.items()},'errors':errors,'warnings':warnings}
    return normalized,report

def load_validated(directory):
    tables=read_csvs(directory); normalized,report=validate(tables)
    if report['errors']: raise DataValidationError(report)
    return normalized,report
