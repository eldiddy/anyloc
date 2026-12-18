# AnyLoc for mobile robots · Independent reproduction and extensions

[Español](README.es.md) · [Run the demo](#run-the-demo) · [Experiments](docs/results.md) · [Use your own images](docs/usage.md) · [ROS 2](ros2/README.md)

Nikhil Keetha and colleagues introduced **AnyLoc** in [*AnyLoc: Towards Universal Visual Place Recognition*](https://arxiv.org/abs/2308.00688). This is my independent, unofficial reproduction of their DINOv2–VLAD pipeline. The authors maintain the [official implementation](https://github.com/AnyLoc/AnyLoc).

**Can a robot recognize a place it visited on a different day?** Given one camera frame, the system searches a map of reference images and returns the position of the selected image.

- **What I reproduced.** I used a frozen, pretrained DINOv2 model. I implemented patch feature extraction, vocabulary learning, VLAD aggregation and cosine search from scratch.
- **What I optimized.** I process spherical k-means in blocks, compute batched VLAD from per-cluster sums and counts, and stop DINOv2 at the last requested block for patch-only runs. These choices reduce intermediate storage and avoid unnecessary computation.
- **What I added.** I re-rank the top ten candidates using SIFT or XFeat correspondences and geometric verification. I also built a browser viewer and ROS 2 nodes, then evaluated the system on public benchmarks and two traversals recorded with a ZED X on a Husarion Panther.

![Actual replay of four Panther queries showing the reference map, feature matches and the ranking before and after verification](docs/media/walkthrough.gif)

**Follow query 044.** The closest global descriptor picks a place 31.1 m away. XFeat finds 121 geometrically consistent matches for the fourth candidate. It moves to first place, reducing the error to **3.7 m**. Try query 160 to see a false match. These examples come from a small CPU demo with 12 references.

## Run the demo

```bash
git clone https://github.com/eldiddy/anyloc.git
cd anyloc
```

**Instant replay.** Open [demo.html](demo.html) from the cloned folder in a browser. Select one of four queries and toggle the match lines. It works offline and displays saved predictions. GitHub shows the HTML source when you browse the file online.

**Run inference yourself.** On Linux with Git, Bash, Python 3.12 and `venv`, run the following from the repository root. The setup creates `.venv`, installs CPU PyTorch and fetches pinned model code. The first map build downloads the ViT-S/14 weights. The sample images are included.

```bash
bash scripts/setup_env.sh
source .venv/bin/activate
python -m vpr.localizer build --route examples/campus --config configs/demo.yaml --out maps/demo.pt
python -m vpr.demo --map maps/demo.pt --consultas examples/campus --orden secuencial --device cpu
```

Open [localhost:8800](http://localhost:8800) if the browser doesn't open automatically. Press **Localize frame** or Space, inspect the two rankings, then choose **Next frame**. The server writes images and a CSV to `demo_capturas/`. Stop it with Ctrl+C. Only load maps and caches you trust.

| [Frame preview](docs/media/preview.jpg) | [CPU inference](docs/media/inference.jpg) |
|:---:|:---:|
| ![Preview of the next recorded frame in the web app](docs/media/preview.jpg) | ![Actual localization result with map and rankings](docs/media/inference.jpg) |

## What changed after geometric verification?

Recall@1 is the percentage of queries whose first result is a valid reference. Each row uses the **same global ranking** before and after verifying ten candidates. The DINOv2 rows use ViT-g/14. VLAD–RootSIFT uses a classical descriptor. All rows come from full experiments, separate from the small replay above.

| Setting | Global descriptor | Global only | With XFeat | Change |
|---|---|---:|---:|---:|
| Baidu Mall · 2,292 queries | AnyLoc, 128 centers | 76.66% | **80.80%** | +4.14 pp |
| Gardens Point · 200 queries | DINOv2 CLS | 72.00% | **94.50%** | +22.50 pp |
| Gardens Point · 200 queries | AnyLoc, 128 centers | **98.00%** | 95.00% | −3.00 pp |
| Panther campus · 241 queries | VLAD–RootSIFT | 43.57% | **69.29%** | +25.72 pp |

Re-ranking helps most when the right place is already on the shortlist and local evidence separates it from the others. In Gardens Point, AnyLoc already retrieved the right place for 196 of 200 queries. XFeat displaced some correct answers. [Inspect the metrics, thresholds and failure cases](docs/results.md).

## Inside the implementation

| Step | Engineering choice | Code |
|---|---|---|
| Extract patches | Read query, key, value or token features at selected blocks. Stop at the deepest requested block for patch-only runs. | [backbone.py](vpr/backbone.py) |
| Learn a vocabulary | Spherical k-means with k-means++ seeding, restarts and blockwise updates. Fit on references only. | [kmeans.py](vpr/kmeans.py) |
| Aggregate | Sum patch vectors by cluster and subtract the center times its count. Avoid allocating a patch × cluster × feature residual tensor. | [vlad.py](vpr/vlad.py) |
| Retrieve | Exact cosine search in PyTorch, batched top-k and Recall@N. | [retrieval.py](vpr/retrieval.py) |
| Verify | Verify RootSIFT matches with a similarity transform or fundamental matrix. Use a fundamental matrix for XFeat. Rank by inliers, then global similarity. | [local.py](vpr/local.py) · [rerank.py](vpr/rerank.py) |
| Deploy | Share map building, localization and debug views across offline evaluation, a browser and ROS 2. | [localizer.py](vpr/localizer.py) · [demo.py](vpr/demo.py) · [vpr_ros](ros2/vpr_ros) |

The returned position belongs to a map image. Its precision depends on map spacing, pose quality and viewpoint. Estimating continuous 6-DoF pose would require another stage.

## Explore further

- [Build your own map, query a folder, use a camera or call the Python API](docs/usage.md).
- [Compare GeM, CLS, BoVW and VLAD, sweep layers and reproduce benchmarks](docs/experiments.md).
- [Record and localize with ROS 2 Jazzy](ros2/README.md).
- [Read about the sample images and regenerate the offline replay](examples/campus/README.md).

Run the suite in the activated environment with `python -m pip install -r requirements-dev.txt` followed by `python -m pytest -q`. The camera and ROS node tests use test doubles.

## Attribution and licenses

**Original method.** Please cite Nikhil Keetha, Avneesh Mishra, Jay Karhade, Krishna Murthy Jatavallabhula, Sebastian Scherer, Madhava Krishna and Sourav Garg, [*AnyLoc: Towards Universal Visual Place Recognition*](https://doi.org/10.1109/LRA.2023.3343602), *IEEE Robotics and Automation Letters*, 9(2), 1286–1293. The authors publish their [reference code under BSD-3-Clause](https://github.com/AnyLoc/AnyLoc/blob/main/LICENSE).

**Implementation and extensions by Sebastián Calderón.** The official AnyLoc source code is neither bundled nor required. I adapted the ratio test and similarity RANSAC from my earlier image matching work. The [results](docs/results.md) report measurements from this project. This independent project claims no affiliation with or endorsement by the AnyLoc authors.

**License scope.** This repository has no project-wide license. The [ROS 2 package](ros2/vpr_ros/package.xml) declares BSD-3-Clause in its metadata. The sample images and screenshots are from this project's [Panther demo](examples/campus/README.md).

**External components.** The [setup script](scripts/models.sh) fetches the model implementations separately. The standard [DINOv2 backbones and weights](https://github.com/facebookresearch/dinov2/tree/7764ea0f912e53c92e82eb78a2a1631e92725fc8#license) used here and the [XFeat repository](https://github.com/verlab/accelerated_features/blob/e92685f57f8318b18725c5c8c0bd28c7fe188d9a/LICENSE) use Apache-2.0. [OpenCV](https://opencv.org/license/) provides SIFT and robust fundamental matrix estimation. Each [benchmark dataset](docs/experiments.md#data-layout) is obtained separately under its provider's terms.
