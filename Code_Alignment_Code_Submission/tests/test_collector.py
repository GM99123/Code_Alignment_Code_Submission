from tools.collect_repositories import flatten,collect
import pytest

def test_collector_flattens_license():
    row=flatten({'full_name':'o/r','license':{'spdx_id':'MIT'},'stargazers_count':3},'2026-10-26T00:00:00Z')
    assert row['full_name']=='o/r' and row['license']=='MIT' and row['retrieved_utc'].startswith('2026')

def test_collector_dedupes(monkeypatch):
    import tools.collect_repositories as c
    monkeypatch.setattr(c,'fetch_page',lambda *a, **k: [{'full_name':'o/r'},{'full_name':'o/r'},{'full_name':'o/s'}])
    assert len(collect(count=2))==2
    with pytest.raises(ValueError):collect(count=201)
