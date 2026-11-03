"""Map validated Gate 2 tables to native GEMD and derive planned-only features."""
import json
import pandas as pd

NS='gate2'
def _uid(kind, key): return {NS:f'{kind}:{key}'}
def _tag(row): return ['gate2_json:'+json.dumps(dict(row),ensure_ascii=False,sort_keys=True)]
def _meta(obj):
    tags=[x for x in obj.tags if x.startswith('gate2_json:')]
    if len(tags)!=1: raise ValueError('Missing or ambiguous Gate 2 metadata')
    return json.loads(tags[0][11:])
def _key(*parts): return json.dumps(parts,ensure_ascii=False,separators=(',',':'))

def to_gemd(tables):
    from gemd import (MaterialSpec,MaterialRun,ProcessSpec,ProcessRun,IngredientSpec,IngredientRun,
                      MeasurementSpec,MeasurementRun,MaterialTemplate,ProcessTemplate,MeasurementTemplate,
                      Parameter,Property,Condition,NominalReal)
    objects=[]
    mt=MaterialTemplate('Gate 2 material',uids=_uid('template','material'))
    pt=ProcessTemplate('Gate 2 planned process',uids=_uid('template','process'))
    qt=MeasurementTemplate('Gate 2 measurement',uids=_uid('template','measurement'))
    objects.extend([mt,pt,qt])
    materials={}
    for _,r in tables['materials'].iterrows():
        m=MaterialSpec(r['name'],template=mt,uids=_uid('material',r.material_id),tags=_tag(r)); objects.append(m); materials[r.material_id]=m
    sources={r.source_id:dict(r) for _,r in tables['sources'].iterrows()}
    for _,b in tables['batches'].iterrows():
        bid=b.batch_id
        batch_meta=dict(b); batch_meta['source']=sources[b.source_id]
        parameters=[]; actual=[]
        for _,s in tables['steps'][tables['steps'].batch_id==bid].iterrows():
            for col,unit,offset in [('planned_temperature','kelvin',273.15),('planned_duration','minute',0)]:
                parameters.append(Parameter(_key('step',s.step_order,s.step_name,col),value=NominalReal(float(s[col])+offset,unit)))
            for col,unit,offset in [('actual_temperature','kelvin',273.15),('actual_duration','minute',0)]:
                if s[col] is not None: actual.append(Parameter(_key('step',s.step_order,s.step_name,col),value=NominalReal(float(s[col])+offset,unit)))
        ps=ProcessSpec('planned '+bid,template=pt,parameters=parameters,uids=_uid('process_spec',bid),tags=_tag(batch_meta))
        pr=ProcessRun('executed '+bid,spec=ps,parameters=actual,uids=_uid('process_run',bid),tags=_tag(batch_meta))
        outspec=MaterialSpec('output '+bid,template=mt,process=ps,uids=_uid('output_spec',bid))
        out=MaterialRun('output '+bid,spec=outspec,process=pr,uids=_uid('output_run',bid),tags=_tag(batch_meta))
        objects.extend([ps,pr,outspec,out])
        for _,i in tables['ingredients'][tables['ingredients'].batch_id==bid].iterrows():
            key=_key(bid,i.material_id)
            spec=IngredientSpec(i.material_id,material=materials[i.material_id],process=ps,mass_fraction=NominalReal(float(i.planned_fraction),'dimensionless'),uids=_uid('ingredient_spec',key),tags=_tag(i))
            # A MaterialRun is created only when an actual lot identifier is provided.
            raw=None
            if i.raw_lot_id:
                raw=MaterialRun(i.raw_lot_id,spec=materials[i.material_id],uids=_uid('raw_run',key),tags=_tag(i)); objects.append(raw)
            amount=NominalReal(float(i.actual_amount),'gram') if i.actual_amount is not None else None
            run=IngredientRun(spec=spec,material=raw,process=pr,absolute_quantity=amount,uids=_uid('ingredient_run',key),tags=_tag(i))
            objects.extend([spec,run])
        for _,m in tables['measurements'][tables['measurements'].batch_id==bid].iterrows():
            measurement_meta=dict(m); measurement_meta['source']=sources[m.source_id]
            spec=MeasurementSpec(m.property_name,template=qt,uids=_uid('measurement_spec',m.measurement_id),tags=_tag(measurement_meta))
            props=[] if m.value == '' else [Property(m.property_name,value=NominalReal(float(m.value),m.unit))]
            conditions=[] if m.test_temperature is None else [Condition('test_temperature',value=NominalReal(float(m.test_temperature)+273.15,'kelvin'))]
            run=MeasurementRun(m.measurement_id,spec=spec,material=out,properties=props,conditions=conditions,uids=_uid('measurement_run',m.measurement_id),tags=_tag(measurement_meta))
            objects.extend([spec,run])
    return objects

def export_graph(objects,path):
    from gemd import json as gemd_json
    with open(path,'w',encoding='utf8') as f: gemd_json.dump(objects,f,indent=2)

def load_graph(path):
    from gemd import json as gemd_json
    with open(path,encoding='utf8') as f: return gemd_json.load(f)

def feature_table(objects, target_property):
    """Read only IngredientSpec fractions and ProcessSpec parameters; targets from MeasurementRun."""
    from gemd import ProcessSpec, IngredientSpec, MeasurementRun, MaterialRun
    processes=[x for x in objects if isinstance(x,ProcessSpec) and x.uids.get(NS,'').startswith('process_spec:')]
    ingredients=[x for x in objects if isinstance(x,IngredientSpec) and NS in x.uids]
    measures=[x for x in objects if isinstance(x,MeasurementRun) and NS in x.uids]
    rows=[]; signatures=set()
    for ps in processes:
        b=_meta(ps); bid=b['batch_id']; row={'batch_id':bid,'recipe_family':b['recipe_family'],'replicate_group':b['replicate_group'],'status':b['status']}
        for i in ingredients:
            if i.process is ps:
                material=_meta(i.material)['material_id']; row['ingredient:'+_key(material)]=float(i.mass_fraction.nominal)
        for p in ps.parameters:
            try: parts=json.loads(p.name)
            except (ValueError,TypeError): raise ValueError('Unexpected process feature')
            if len(parts)!=4 or parts[0]!='step' or parts[3] not in ('planned_temperature','planned_duration'):
                raise ValueError('Only planned process parameters may be features')
            row['process:'+p.name]=float(p.value.nominal)
        matches=[m for m in measures if _meta(m)['batch_id']==bid and _meta(m)['property_name']==target_property]
        if len(matches)>1: raise ValueError(f'{bid}: repeated target measurements; select or aggregate explicitly before modeling')
        row['target']=None
        if matches:
            outputs=[x for x in objects if isinstance(x,MaterialRun) and x.uids.get(NS)==f'output_run:{bid}']
            if len(outputs)!=1 or matches[0].material is not outputs[0] or outputs[0].process.spec is not ps:
                raise ValueError(f'{bid}: measurement-to-material/process reference mismatch')
            meta=_meta(matches[0]); signatures.add((meta['unit'],meta['method'],meta['test_temperature']))
            if matches[0].properties: row['target']=float(matches[0].properties[0].value.nominal)
        rows.append(row)
    if len(signatures)>1: raise ValueError('Target measurements have different units, methods or test temperatures; harmonize explicitly')
    frame=pd.DataFrame(rows)
    ingredient_cols=[c for c in frame if c.startswith('ingredient:')]
    frame[ingredient_cols]=frame[ingredient_cols].fillna(0.0)
    frame.attrs['target_signature']=next(iter(signatures),None)
    return frame
