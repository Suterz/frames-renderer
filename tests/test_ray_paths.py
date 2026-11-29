from pathlib import Path

import pytest

from storyboard_renderer.daily_visual import exact, visible_fraction
from storyboard_renderer.grounding import NeedsReview


def test_ray_check_proves_one_blocked_and_one_open(tmp_path: Path):
    data = {"operation": "ray-paths", "emitter": [.18, .45, .64],
            "disk": [.52, .5, .07], "screen": [.83, .52],
            "labels": ["Light", "Ball", "Wall"], "require_partial": True}
    image = tmp_path / "proof.png"
    result = exact(data, (360, 640), image)
    assert image.is_file()
    first, second = result["proof"]["rays"]
    assert first["reaches_target"] is False and first["endpoint"][0] < .52
    assert second["reaches_target"] is True and second["endpoint"] == [.83, .52]
    data["emitter"] = [.18, .475, .505]
    with pytest.raises(NeedsReview, match="does not distinguish"):
        exact(data, (360, 640), image)


@pytest.mark.parametrize("size", [(360, 640), (1080, 1920)])
@pytest.mark.parametrize("center", [.42, .5])
def test_partial_target_is_resolved_without_changing_authored_objects(tmp_path, size, center):
    data = {"operation": "ray-paths", "emitter": [.18, center-.12, center+.12],
            "disk": [.52, center, .07], "screen": [.83, center],
            "labels": ["Light", "Ball", "Wall"], "require_partial": True}
    with pytest.raises(NeedsReview, match="does not distinguish"):
        exact(data, size, tmp_path / "fixed.png")
    proof = exact({**data, "target_mode": "nearest-partial"}, size, tmp_path / "solved.png")["proof"]
    assert proof["emitter"] == data["emitter"] and proof["disk"] == data["disk"]
    assert proof["screen_hint"] == data["screen"]
    assert proof["screen"][0] == .83 and proof["screen"][1] != center
    assert {ray["reaches_target"] for ray in proof["rays"]} == {False, True}


def test_subpixel_partial_band_is_not_promoted(tmp_path):
    data = {"operation": "ray-paths", "emitter": [.18, .49999, .50001],
            "disk": [.52, .5, .07], "screen": [.83, .5], "target_mode": "nearest-partial",
            "labels": ["Light", "Ball", "Wall"], "require_partial": True}
    with pytest.raises(NeedsReview, match="no resolvable partially lit"):
        exact(data, (360, 640), tmp_path / "near-point.png")


def test_analytic_visibility_distinguishes_dark_partial_and_lit():
    emitter, disk = (0, -10, 10), (10, 0, 2)
    assert visible_fraction((0, -1, 1), disk, (20, 0)) == 0
    assert 0 < visible_fraction(emitter, disk, (20, 0)) < 1
    assert visible_fraction(emitter, disk, (20, 30)) == 1


@pytest.mark.parametrize("center", [.45, .50])
def test_exact_band_comparison_changes_only_source_width(tmp_path, center):
    data = {"operation": "shadow-bands", "scene": [.18, center, .52, center, .055, .81],
            "widths": [.04, .14], "labels": ["Narrow source", "Wide source"]}
    result = exact(data, (360, 640), tmp_path / "bands.png")["proof"]
    assert result["scene"] == data["scene"]
    short, wide = result["bands"]
    assert short["partial_height_fraction"] < wide["partial_height_fraction"]
    reversed_ = exact({**data, "widths": [.14, .04]}, (360, 640), tmp_path / "reverse.png")["proof"]
    assert reversed_["bands"][0]["partial_height_fraction"] == wide["partial_height_fraction"]
    with pytest.raises(NeedsReview, match="distinct source widths"):
        exact({**data, "widths": [.14, .14]}, (360, 640), tmp_path / "same.png")


@pytest.mark.parametrize("center", [.5, .57])
def test_shared_window_recovers_clipped_transitions_at_one_scale(tmp_path, center):
    data = {"operation": "shadow-bands", "labels": ["Narrow source", "Wide source"],
            "scene": [.28, center, .45, center, .1, .72], "widths": [.006, .34]}
    with pytest.raises(NeedsReview, match="clipped"):
        exact(data, (360, 640), tmp_path / "fixed.png")
    result = exact({**data, "framing": "shared-fit"}, (360, 640), tmp_path / "fitted.png")["proof"]
    assert result["scene"] == data["scene"]
    assert result["shared_wall_range"][1] - result["shared_wall_range"][0] > .46
    assert result["bands"][1]["partial_height_fraction"] > result["bands"][0]["partial_height_fraction"]
