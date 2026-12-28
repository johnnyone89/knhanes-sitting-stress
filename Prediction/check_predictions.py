"""Check aggregate point scores against the archived estimates and fold totals."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('results', type=Path, nargs='?', default=here/'results')
folder = p.parse_args().results
def read(path):
    return pd.read_csv(path, float_precision="round_trip")

archive = read(here/'archive/XGB_Weighted_Performance.csv').rename(columns={'average_precision':'AP'}).set_index('model')
for n, events in [(7981, 2807), (8041, 2828)]:
    folds = read(folder/f'folds_{n}.csv')
    assert len(folds) == 5 and folds.fold.nunique() == 5
    assert folds.psu_overlap.eq(0).all() and folds.n_validation.sum() == n
    assert (folds.n_train + folds.n_validation).eq(n).all()
    assert folds.events_validation.sum() == events and folds.n_validation_psu.sum() == 1079
    scores = read(folder/f'performance_{n}.csv')
    assert len(scores) == 40 and scores.n.eq(n).all()
    assert scores[['algorithm','inputs','metric']].drop_duplicates().shape[0] == 40
    assert np.isfinite(scores[['estimate','lower_95','upper_95']]).all().all()
    assert (scores.lower_95 <= scores.upper_95).all()
    xgb = scores.query("algorithm=='XGB'").pivot(index='inputs', columns='metric', values='estimate')
    ref = archive if n==7981 else read(folder/'XGB_Weighted_Performance.csv').rename(columns={'average_precision':'AP'}).set_index('model')
    values = xgb.loc[ref.index,ref.columns]
    assert values.shape == (4,3)
    np.testing.assert_allclose(values,ref,atol=1e-8,rtol=0)
    print(f'n={n}. Five folds verified. Maximum absolute difference for the 12 XGBoost point scores vs ' +
          ('archive' if n==7981 else 'figure inputs') + f' = {np.abs(values.values-ref.values).max():.4g}.')
