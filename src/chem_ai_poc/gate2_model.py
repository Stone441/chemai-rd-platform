"""Conservative guards before using the existing regression algorithms."""
import numpy as np
from sklearn.model_selection import GroupShuffleSplit, GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor

class ModelReadinessError(ValueError): pass

def checked_split(frame, min_samples=20):
    signature=frame.attrs.get('target_signature')
    if not signature or signature[2] is None: raise ModelReadinessError('Target method, unit and test temperature must be known and consistent')
    features=[c for c in frame.columns if c.startswith(('ingredient:','process:'))]
    if not features: raise ModelReadinessError('No pre-experiment features')
    if (frame.status!='success').any(): raise ModelReadinessError('Failed/unknown batches cannot be silently modeled; select successful batches explicitly')
    if frame[['batch_id','recipe_family','replicate_group']].isna().any().any() or (frame[['batch_id','recipe_family','replicate_group']]=='').any().any(): raise ModelReadinessError('Missing batch, family or replicate group; cannot rule out replicate leakage')
    if frame.batch_id.duplicated().any(): raise ModelReadinessError('Duplicate batch rows')
    if frame.groupby('replicate_group').recipe_family.nunique().max()>1: raise ModelReadinessError('Replicate group crosses recipe families; group split would leak')
    if len(frame)<min_samples or frame.recipe_family.nunique()<4: raise ModelReadinessError(f'Insufficient data: need at least {min_samples} samples and 4 recipe families for held-out + 3-fold group CV; thresholds are engineering minimums, not proof of validity')
    try: X=frame[features].to_numpy(dtype=float); y=frame.target.to_numpy(dtype=float)
    except (ValueError,TypeError): raise ModelReadinessError('Missing or nonnumeric feature/target values; no implicit imputation')
    if not np.isfinite(X).all() or not np.isfinite(y).all(): raise ModelReadinessError('Missing or non-finite feature/target values; no implicit imputation')
    for _, group in frame.assign(_feature_key=[tuple(row) for row in X]).groupby('_feature_key'):
        if group.recipe_family.nunique()>1: raise ModelReadinessError('Identical planned features occur across families; possible replicate leakage requires review')
    train,test=next(GroupShuffleSplit(n_splits=1,test_size=.25,random_state=19).split(X,y,groups=frame.recipe_family))
    if frame.iloc[train].recipe_family.nunique()<3: raise ModelReadinessError('Fewer than 3 training families for group cross-validation')
    if set(frame.iloc[train].replicate_group)&set(frame.iloc[test].replicate_group): raise ModelReadinessError('Replicates cross holdout split')
    # Conservative range check; this is not a statistical distribution-shift test.
    outside=((X[test] < X[train].min(axis=0)-1e-12) | (X[test] > X[train].max(axis=0)+1e-12)).any(axis=0)
    if outside.any(): raise ModelReadinessError('Held-out features outside training range: '+', '.join(np.array(features)[outside])+'; distribution shift or extrapolation requires review')
    return X,y,train,test,features

def fit_checked_baselines(frame, include_lolo=False):
    """Return fitted models only; intentionally do not claim performance validity."""
    X,y,train,test,features=checked_split(frame)
    models={'ridge':make_pipeline(StandardScaler(),Ridge(alpha=1)), 'random_forest':RandomForestRegressor(n_estimators=100,min_samples_leaf=2,random_state=42,n_jobs=1)}
    if include_lolo:
        from lolopy.learners import RandomForestRegressor as Lolo
        models['lolo']=Lolo()
    for model in models.values(): model.fit(X[train],y[train])
    # Explicit indices permit callers to perform group-aware CV; no score fabricated here.
    folds=list(GroupKFold(n_splits=3).split(X[train],y[train],groups=frame.iloc[train].recipe_family))
    return {'models':models,'train_index':train,'test_index':test,'training_cv_folds':folds,'features':features}
