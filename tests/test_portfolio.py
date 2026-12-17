"""Acceptance tests for shipped examples and public benchmark summaries."""
import csv
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from vpr.data import load_route
from vpr.localizer import MapConfig, build_map, evaluate, load_map_config
from test_geometry import make_route

ROOT = Path(__file__).resolve().parents[1]


def test_map_needs_no_query_traversal(tmp_path):
    route = tmp_path / "route"
    make_route(route)
    (route / "query").rename(tmp_path / "held-out")
    (route / "query_poses.csv").rename(tmp_path / "labels.csv")
    cfg = MapConfig(route=str(route), methods=["vlad-sift"], local=["sift"], device="cpu",
                    cache_dir=str(tmp_path / "cache"), sift_vlad_clusters=4, max_kp=200)
    file = tmp_path / "db.pt"
    model = build_map(cfg, file)
    assert model["global"]["vlad-sift"].shape == (6, 512)
    with pytest.raises(ValueError, match="consultas"):
        evaluate(str(file), str(route), "vlad-sift", "none")


def test_replay_is_self_contained_and_consistent():
    folder = ROOT / "examples/campus"
    source = (folder / "replay.js").read_text().strip()
    replay = json.loads(source.removeprefix("window.replay = ").removesuffix(";"))
    ds = load_route(folder, "campus")
    config = load_map_config(str(ROOT / "configs/demo.yaml"), [])
    assert replay["config"]["modelo"] == config.model
    assert len(replay["xy"]) == ds.n_db == 12
    expected = {Path(path).name: valid for path, valid in zip(ds.q_paths, ds.positives)}
    assert set(expected) == {r["consulta"] for r in replay["cases"]}
    for path in ds.db_paths + ds.q_paths:
        with Image.open(path) as img:
            assert img.size == (640, 360) and not img.getexif()
    for row in replay["cases"]:
        cs = row["candidatos"]
        assert sorted(c["rank_before"] for c in cs) == list(range(1, 11))
        assert len({c["db_index"] for c in cs}) == 10
        for i, c in enumerate(cs):
            assert c["rank"] == i + 1
            assert Path(ds.db_paths[c["db_index"]]).name == c["image"]
            assert c["correcto"] == (c["db_index"] in expected[row["consulta"]])
            assert c["error_m"] == pytest.approx(np.linalg.norm(np.subtract([c["x"], c["y"]], row["real"])), abs=.006)
        pts = np.array(row["pairs"])
        assert pts.shape == (min(cs[0]["inliers"], 32), 4)
        assert np.all((pts >= 0) & (pts <= 1))


def test_reranking_keeps_recall_at_10():
    with (ROOT / "docs/verification.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert {r["dataset"] for r in rows} == {"campus", "gardens", "baidu"}
    for row in rows:
        assert row["depth"] == "10" and row["before@10"] == row["after@10"]
        for stage in ("before", "after"):
            r1, r5, r10 = (float(row[f"{stage}@{n}"]) for n in [1, 5, 10])
            assert 0 <= r1 <= r5 <= r10 <= 100
