from pathlib import Path
import sys

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.optimization.factory import OptimizerFactory


@pytest.mark.parametrize(
    'algorithm,kwargs',
    [
        ('mopso', {'swarm_size': 12, 'iterations': 10, 'seed': 7}),
        ('moga', {'population_size': 16, 'generations': 10, 'seed': 7}),
        ('woa', {'population_size': 16, 'iterations': 10, 'seed': 7}),
    ],
)
def test_all_optimizers_return_solution(algorithm, kwargs):
    optimizer = OptimizerFactory.create(algorithm, **kwargs)
    demand = {'浦东新区': 12, '黄浦区': 9, '徐汇区': 8}
    sols = optimizer.optimize(demand, total_ambulances=20, total_beds=120)

    assert len(sols) >= 1
    s0 = sols[0]
    assert sum(s0['ambulance_allocation'].values()) == 20
    assert sum(s0['bed_allocation'].values()) == 120


def test_factory_alias_normalization():
    assert OptimizerFactory.normalize_algorithm('MOPSO(custom)') == 'mopso'
    assert OptimizerFactory.normalize_algorithm('NSGA-II') == 'moga'
    assert OptimizerFactory.normalize_algorithm('woa') == 'woa'
