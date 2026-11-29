from pathlib import Path

import pytest

from storyboard_renderer.daily_visual import exact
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
