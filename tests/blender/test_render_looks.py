"""Pictures with a light of their own, in every Blender that the project supports."""

from __future__ import annotations

from pathlib import Path

import pytest

from forge_studio.context import AppContext
from forge_studio.media import draw
from tests.conftest import LAUNCHERS, make_settings
from tests.helpers import call

pytestmark = pytest.mark.blender


@pytest.mark.asyncio
@pytest.mark.parametrize("launcher", LAUNCHERS)
async def test_looks_render_without_noise_removal_too(tmp_path: Path, launcher: str) -> None:
    """Blender 4.0 of Ubuntu is built without OpenImageDenoiser and refused these."""
    app = AppContext(make_settings(tmp_path, launcher))
    try:
        assert (await call(app, "forge_create_3d_object", primitive="torus", name="M")).ok
        seen = {}
        for look in ("studio", "hero", "horror"):
            answer = await call(app, "forge_render_preview", name=look, look=look, transparent=look == "hero",
                                width=96, height=96, samples=2)  # fmt: skip
            assert answer.ok, answer.error
            seen[look] = draw.opened(Path(answer.data.path))
        assert seen["hero"][2, 2, 3] == 0 < seen["hero"][10:86, 10:86, 3].max()
        assert seen["studio"][..., :3].mean() > seen["horror"][..., :3].mean() * 1.5
    finally:
        await app.aclose()
