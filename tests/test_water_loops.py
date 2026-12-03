"""A water main network keeps its loops: the loop cut heads an earlier repair made (<junction>-C<n> on the same spot,
a red cross) are told to the page (its "Join cut loops back (n)" button) and merged back in one step, one undo step."""
import pytest

from water.net import netedit
from water.run import dxfnet

from test_water_dxf import make_dxf


@pytest.fixture
def name(tmp_path):
    p = str(tmp_path / "small.dxf")
    make_dxf(p)
    dxfnet.import_dxf("loops", p, ["PIPE"], ["MH"], ["GL"], "local")
    return "loops"


def heads(name):
    return [n for n in dxfnet.state(name)["net"]["nodes"] if "-C" in n]


def test_cut_loops_counted_and_joined_back(name):
    assert dxfnet.page(name)["cuts"] == 0
    dxfnet.edit(name, [{"op": "connect", "a": "MH-1", "b": "MH-3"}])                # a loop
    netedit.auto_repair(dxfnet.state(name), loops=True, merge=False)             # an old, sewer-like repair: cut
    dxfnet.keep(name)
    cut = heads(name)
    assert len(cut) == 1 and dxfnet.page(name)["cuts"] == 1
    dxfnet.edit(name, [{"op": "rejoin_cuts"}])
    assert not heads(name) and dxfnet.page(name)["cuts"] == 0
    with pytest.raises(ValueError):                                              # nothing left to join back
        dxfnet.edit(name, [{"op": "rejoin_cuts"}])
    d = dxfnet.undo(name)                                                        # one undo step: the cut again
    assert heads(name) == cut and d["cuts"] == 1
