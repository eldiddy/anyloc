"""Rebuild demo.html's local prediction data from the small, bundled map.

Run from the repository root with python -m scripts.export_replay.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from vpr.demo import Demo, RouteSource, ui_settings
from vpr.localizer import Localizer


def main():
    route = Path("examples/campus")
    loc = Localizer("maps/demo.pt", device="cpu", route_dir=route)
    src = RouteSource(route, "secuencial")
    with TemporaryDirectory() as tmp:
        demo = Demo(loc, src, tmp)
        cases = []
        for _ in src.names:
            result = demo.capture()
            # Do not export machine-specific timing, filenames outside the sample, or timestamps.
            cases.append({k: result[k] for k in ("id", "consulta", "candidatos", "real", "pairs")})
        replay = dict(config=ui_settings(demo), xy=loc.db_xy.round(2).tolist(), cases=cases)
        (route / "replay.js").write_text("window.replay = " + json.dumps(replay, indent=2) + ";\n")


if __name__ == "__main__":
    main()
