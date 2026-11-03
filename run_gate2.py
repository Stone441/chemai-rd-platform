#!/usr/bin/env python3
"""Validate CSVs and produce local-only quality report, GEMD graph and planned-feature table."""
import argparse,json,sys,tempfile
from pathlib import Path
from chem_ai_poc.data_layer import read_csvs,validate
from chem_ai_poc.gate2_gemd import to_gemd,export_graph,load_graph,feature_table

def main():
    p=argparse.ArgumentParser(); p.add_argument('input_dir',type=Path); p.add_argument('--output',type=Path,required=True); p.add_argument('--target',required=True); a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True); report_path=a.output/'quality_report.json'
    if any((a.output/name).exists() for name in ('quality_report.json','gemd_graph.json','features.csv')):
        p.error('Output artifacts already exist; choose a new output directory to avoid stale or overwritten results')
    try:
        tables=read_csvs(a.input_dir); normalized,report=validate(tables)
        if not report['errors']:
            objects=to_gemd(normalized)
            with tempfile.TemporaryDirectory(dir=a.output, prefix='.gate2-') as staging:
                graph=Path(staging)/'gemd_graph.json'; features=Path(staging)/'features.csv'
                export_graph(objects,graph)
                restored=load_graph(graph); frame=feature_table(restored,a.target)
                if frame['target'].notna().sum()==0: report['warnings'].append('Selected target has no observed values; model training is not ready')
                if (frame.status!='success').any(): report['warnings'].append('Failed or unknown batches are retained; select successful batches explicitly before modeling')
                frame.to_csv(features,index=False)
                graph.replace(a.output/'gemd_graph.json'); features.replace(a.output/'features.csv')
            report['gemd_object_count']=len(objects); report['feature_rows']=len(frame); report['target_signature']=frame.attrs['target_signature']
    except Exception as exc:
        report=locals().get('report',{'counts':{},'warnings':[],'errors':[]}); report['status']='failed'; report['errors'].append(f'{type(exc).__name__}: {exc}')
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 1 if report['status']!='pass' else 0
if __name__=='__main__': sys.exit(main())
