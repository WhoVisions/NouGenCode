from native.usecases import CASES, steal_candidates, by_pattern, gates
def test_registry():
    assert len(CASES)>=41
    assert all(c.invariant for c in CASES)
def test_steal_and_gates():
    s=steal_candidates(); assert 0<len(s)<len(CASES)
    assert any(c.name=="adhd-gatekeeper" for c in s)
    g=gates(); assert "second-ai-check" in g and "read-only-jobs" in g
def test_patterns():
    assert by_pattern("orchestration") and by_pattern("accessibility")
