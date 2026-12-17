# From a folder of images to a position

[Project](../README.md) · [Experiments](experiments.md) · [ROS 2](../ros2/README.md)

Run commands from the project root. Use a shell with `source .venv/bin/activate` after the initial [setup](../README.md#run-the-demo). The Python code, command-line flags and logs retain some Spanish terminology. `consultas` means query images and `semejanza` means a similarity transform.

## 1. Prepare a route

Create a folder such as `data/my_route/`. Put the reference photographs in `db/` and create `db_poses.csv`. Each row names one image and its local position in meters. Keep both traversals in the same coordinate system. The first row is a header.

```csv
filename,x,y
frame_000.jpg,0.0,0.0
frame_001.jpg,2.1,0.0
frame_002.jpg,4.2,0.1
```

Your actual files must match these names. Use a representative set of textured images. Aim for at least ten references to fill a ten-candidate shortlist. For quantitative evaluation add `query/` and `query_poses.csv` using the same columns. The [sample](../examples/campus) shows the format. Poses are optional when browsing an unlabeled folder through the web app.

## 2. Build a map once

```bash
python -m vpr.localizer build --route data/my_route --config configs/demo.yaml --out maps/my_route.pt
```

The [CPU preset](../configs/demo.yaml) saves global vectors for AnyLoc, CLS, VLAD-SIFT and BoVW, the learned visual vocabularies, reference positions and SIFT/XFeat features. Only reference images contribute to the map. To build only the AnyLoc and XFeat branches, append `--set 'methods=[anyloc]' --set 'local=[xfeat]'`. The default without a preset uses the much larger ViT-g/14.

A map stores the original path to its reference folder. If you move it, supply `--route data/my_route` to the viewer. Use a new route name and cache directory whenever you replace frames. Some cache keys depend on names and image counts. To isolate a build, pass `--set cache_dir=cache/run2`. Maps and caches contain serialized Python objects. Load only files you built or trust.

## 3. Query, compare and evaluate

```bash
# Run the web interface on a directory containing JPEG or PNG images.
python -m vpr.demo --map maps/my_route.pt --consultas path/to/photos --device cpu

# Try the classical pipeline on the bundled map.
python -m vpr.demo --map maps/demo.pt --consultas examples/campus --method vlad-sift --verifier sift-semejanza --device cpu

# Score a labeled traversal once per configuration.
python -m vpr.localizer eval --map maps/demo.pt --route examples/campus --device cpu --verifier none
python -m vpr.localizer eval --map maps/demo.pt --route examples/campus --device cpu --verifier xfeat-fundamental
```

| Flag | Values and behavior |
|---|---|
| `--method` | `anyloc`, `cls`, `vlad-sift` or `bovw`. GeM is available in the experiment runner. |
| `--verifier` | `none`, `sift-semejanza`, `sift-fundamental` or `xfeat-fundamental`. Requires the corresponding features in the map. |
| `--top-n` | Number of global candidates to verify, default 10. Use at least 10 to evaluate R@10 on a sufficiently large map. |
| `--min-inliers` | Set lower counts to zero before sorting. Default 0. This flag does not reject a localization. |
| `--orden` | Use `secuencial` to process files alphabetically or `azar` for a shuffled order in the web viewer. |
| `--out` | Choose a new output folder to keep captures from each web session separate. |
| `--sin-navegador` | Start the viewer without launching a browser. Add `--port 8900` to change its port. |

The website binds to localhost by default. With labels it shows the error relative to the query pose. Unlabeled images show the predicted map coordinates and processing time. The 15-inlier warning is informational. A failed match can still score highly in repetitive scenes.

## 4. Use the Python API

```python
import numpy as np
from PIL import Image
from vpr.localizer import Localizer

localizer = Localizer("maps/demo.pt", device="cpu", route_dir="examples/campus")
rgb = np.asarray(Image.open("examples/campus/query/query-044.jpg").convert("RGB"))
result = localizer.localize(rgb)
print(result.best["image"], result.best["rank_before"], result.best["inliers"])
print(result.best["x"], result.best["y"], result.ms)
```

## 5. Capture with a ZED X

The optional [recorder](../scripts/grabar_zed.py) requires the ZED SDK and `pyzed.sl` on the camera computer. Run a single camera process at a time. The web application can run separately on a laptop. For local testing on the same host, use two terminals.

```bash
# Camera host with the ZED SDK
python3 scripts/grabar_zed.py --out routes/preview --servir 8765
```

```bash
# Computer with the map and the Python environment
python -m vpr.demo --map maps/my_route.pt --jetson http://127.0.0.1:8765 --device cpu
```

For separate computers, keep the camera service on loopback and forward its port from the laptop with `ssh -N -L 8765:127.0.0.1:8765 user@camera-host`. Both browser preview and Python capture can then use the same localhost URL. The HTTP services do not authenticate clients. Keep them off public networks. The visualizer reads frames and sends no motion commands.

To collect a new route, record two separate passes. End each recording before starting the next. Transfer the output folders to the processing computer before alignment.

```bash
python3 scripts/grabar_zed.py --out routes/first --split db --area-out routes/first/site.area
python3 scripts/grabar_zed.py --out routes/second --split query --area-in routes/first/site.area
python scripts/armar_ruta.py --db routes/first --query routes/second --out data/my_route
```

The alignment tool assumes overlapping traversals with similar initial positions. It estimates a planar rigid transform using ICP on the trajectories. Check the alignment before interpreting accuracy. Keep the linked source folders available. The optional plot requires Matplotlib.

## Troubleshooting

- If model download fails, check the network and the pinned folders in `third_party/`. DINOv2 caches its weights through Torch Hub. The replay always works offline with the sample directory intact.
- Linux setup defaults to CPU. For a compatible GPU, use a new environment, for example `VENV=.venv-gpu TORCH_INDEX="" bash scripts/setup_env.sh` for default PyPI wheels. Activate it and use `--set device=cuda` when building and `--device cuda` when querying.
- If pytest loads conflicting ROS plugins, run `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` in the activated project environment.
