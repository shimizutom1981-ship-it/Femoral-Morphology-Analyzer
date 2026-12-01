"""最小の回帰テスト：python tests_ctvhu.py"""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ct_vhu import features as F  # noqa: E402
from ct_vhu import io as IO  # noqa: E402
from ct_vhu import pipeline as P  # noqa: E402

from run_ctvhu import resample_like  # noqa: E402

SP = (1.0, 0.72, 0.72)


def test_small_sphere_is_single_voxel():
    assert F.sphere_footprint(0.5, SP).sum() == 1
    assert F.sphere_footprint(1.0, SP).sum() == 7  # 面内4近傍＋上下（1.0 mm）


def test_original_not_overwritten():
    with tempfile.TemporaryDirectory() as d:
        v = IO.Volume(np.zeros((4, 5, 6), np.float32), SP)
        p = IO.save_volume(v.data, v, os.path.join(d, "ct.nrrd"))
        v2 = IO.load_volume(p)
        assert v2.data.shape == (4, 5, 6)
        try:
            IO.save_volume(v2.data, v2, p)
        except ValueError:
            pass
        else:
            raise AssertionError("元データへの上書きが拒否されない")


def test_isolated_spike_removed_and_plate_kept():
    hu = np.full((20, 40, 40), 0.0, np.float32)
    hu[:, 10:13, 5:35] = 1500.0      # 板状の骨（連続）
    hu[10, 30, 20] = 1800.0          # 単一ボクセルの高HU
    f = P.multiscale_field(hu, SP, presence="adaptive")
    assert f[10, 30, 20] < 0
    assert (f[5:15, 11, 10:30] >= 0).mean() > 0.95


def test_lps_index_roundtrip():
    v = IO.Volume(np.zeros((3, 3, 3), np.float32), SP, origin=(10.0, 20.0, 30.0))
    p = v.index_to_lps([[1, 2, 3]])[0]
    assert np.allclose(p, [10 + 3 * 0.72, 20 + 2 * 0.72, 30 + 1.0])


def test_mask_moves_to_matching_physical_point_on_rotated_grid():
    # Same shape, spacing and origin. The proper rotation swaps x/y and reverses z.
    mask = IO.Volume(np.zeros((5, 5, 5), np.uint8), (1., 1., 1.),
                     origin=(50., 60., 70.), direction=(0., 1., 0., 1., 0., 0., 0., 0., -1.))
    ref = IO.Volume(np.zeros_like(mask.data), mask.spacing, origin=mask.origin)
    mask.data[0, 2, 1] = 3
    aligned = resample_like(mask, ref)
    assert aligned.dtype == bool
    assert np.array_equal(np.argwhere(aligned), [[0, 1, 2]])
    assert np.array_equal(ref.index_to_lps(np.argwhere(aligned)), [[52., 61., 70.]])


def test_same_grid_preserves_positive_labels():
    mask = IO.Volume(np.arange(8).reshape(2, 2, 2), SP, origin=(1., 2., 3.))
    ref = IO.Volume(np.zeros_like(mask.data), SP, origin=mask.origin)
    assert np.array_equal(resample_like(mask, ref), mask.data > 0)


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            fn()
            print("ok", k)
