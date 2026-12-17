# The four-query demo

The sample comes from two daytime Panther traversals with a ZED X. The first traversal supplies twelve reference images. The second supplies four queries, selected to show different retrieval outcomes. Frames were resized to 640 × 360 and encoded as JPEGs without EXIF. The two pose tables use a shared local XY frame in meters after odometry alignment and a common translation. The reference points are sparse. Straight lines between them would misrepresent the path.

| Query | First by cosine | After XFeat | Position error | What to look for |
|---|---:|---:|---|---|
| 044 | 061 | 046 | 31.1 → 3.7 m | The fourth candidate wins with 121 inliers. |
| 099 | 219 | 101 | 24.3 → 2.0 m | The second candidate moves to first. |
| 132 | 133 | 133 | 0.6 → 0.6 m | Both stages agree. |
| 160 | 192 | 061 | 42.8 → 133.0 m | A bad initial estimate gets worse despite 31 inliers. |

The saved [replay](../../demo.html) reads [replay.js](replay.js) plus the JPEGs. Each query includes all ten candidates, per-candidate distances and up to 32 sampled inlier links for the winning pair. The viewer shows the first five in each ranking. The inlier score counts **all** geometrically consistent matches.

To regenerate the replay, activate the project environment and run these commands from the repository root. This overwrites the generated `examples/campus/replay.js`. Keep the bundled map separate from any private route.

```bash
python -m vpr.localizer build --route examples/campus --config configs/demo.yaml --out maps/demo.pt
python -m scripts.export_replay
```

The [preset](../../configs/demo.yaml) uses ViT-S/14, block 9, value descriptors, eight centers and XFeat with a fundamental matrix. The sample is deliberately small. Results can vary slightly with numerical libraries and hardware. See the [full-size experiments](../../docs/results.md) for accuracy claims.
