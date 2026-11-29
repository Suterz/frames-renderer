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
