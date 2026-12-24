"""仮の人(歩く仕組みの試験用)。本物ができたら差し替える"""
import real as rl
def load(night=False):
    M = rl.people(30); return [dict(name='tmp%02d' % i, sex='mf'[i % 2], height=1.7, stride=1.4, walk=[m.copy() for _ in range(24)], stand=[m, m]) for i, m in enumerate(M)]
