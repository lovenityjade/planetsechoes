"""The batch runner must not count a solver path or an early exit as a win."""
import json
from types import SimpleNamespace

import pytest
from preset_runs import ORDER,PRESETS,outcome,strategy

def test_all_pairs_play_new_game():
    assert len(ORDER)==len(set(ORDER))==len(PRESETS)==20
    assert set(ORDER)==set(PRESETS)
    for case in ORDER:
        args=strategy(case)
        assert args[0]=="--witness" and "--card" not in args and "--limit" not in args
        if case.endswith("0"):assert args==["--witness"]
        if "--train" in args:assert 1<=int(args[args.index("--train")+1])<=99

@pytest.fixture
def run():
    plan=SimpleNamespace(seal="ABCDEF01",checks=[SimpleNamespace(id=i) for i in ("a","b","c")],
                         o=dict(required=1,goals=["shards","roster"]))
    rows=[dict(action="start",checks=0,seal=plan.seal),
          dict(action="received",location="a"),dict(action="received",location="b"),
          dict(action="approval",goal="roster"),
          dict(action="complete",room=72,seal=plan.seal,checks=2,reports=1,time=[0,24,31],
               percent=66.67,total=3,counters=dict(checks=2))]
    def result(rc=0):return outcome(map(json.dumps,rows),plan,rc)["ok"]
    return rows,result

def test_completion_requires_credits_summary_and_clean_exit(run):
    rows,result=run
    assert result()
    assert not result(1)
    rows.pop()
    assert not result()

@pytest.mark.parametrize("i,edit",[
    (0,dict(checks=1)),(0,dict(seal="ABCDEF02")),(1,dict(location="b")),
    (2,dict(location="d")),(3,dict(goal="weapons")),(4,dict(counters=dict(checks=1))),
    (4,dict(percent=66.66)),(4,dict(reports=2)),(4,dict(total=4)),(4,dict(room=744)),
    (4,dict(seal="ABCDEF02"))])
def test_mismatches_fail(run,i,edit):
    rows,result=run
    rows[i].update(edit)
    assert not result()
