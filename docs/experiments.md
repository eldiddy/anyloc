# Reproduce the experiments

[Project](../README.md) · [Results and protocols](results.md) · [Full list of presets](../configs)

Run commands from the project root after [installation](../README.md#run-the-demo). Only the bundled example can be run without obtaining additional images. Use the terms of each dataset provider when downloading and processing their files.

## A CPU benchmark with a small download

```bash
source .venv/bin/activate
bash scripts/descargar_datos.sh gardens
python -m vpr.run configs/prueba_cpu.yaml
```

The helper requires `wget` and `md5sum`. It checks all known datasets at the end, so Baidu and 17 Places may appear as missing when you request Gardens alone. Inspect `results/prueba_cpu.csv`. The small configuration uses ViT-S/14 at block 9 with 224 × 224 evaluation images, eight centers and one initialization. In a CPU run using the full 200 day and 200 night frames, the results were:

| Aggregation | Recall@1 | Recall@5 | Recall@10 |
|---|---:|---:|---:|
| VLAD | 91.0% | 98.5% | 100.0% |
| CLS | 77.0% | 97.5% | 98.0% |

This benchmark uses a different resolution and vocabulary from the four-query replay and a smaller model than the [historical comparisons](results.md).

## Data layout

| Input | Local directory | How to obtain it |
|---|---|---|
| Gardens Point Walking | `data/gardens/` | [Zenodo record](https://zenodo.org/records/4590133) · `bash scripts/descargar_datos.sh gardens` |
| Baidu Mall | `data/baidu/` | [Authors' archive](https://www.dropbox.com/s/4mksiwkxb7t4a8a/IDL_dataset_cvpr17_3852.zip?dl=1) · `bash scripts/descargar_datos.sh baidu`. Allow several GB for the archive and extracted files. |
| 17 Places | `data/17places/ref/` | Obtain `17places_only_dataset.zip` from the dataset links in [Revisit-Anything](https://github.com/AnyLoc/Revisit-Anything). Only required for the shared vocabulary. |
| Robot route | `data/campus/` | Supply your own [aligned route](usage.md). The complete original traversals are excluded. |

Run `python -m vpr.data data` to inspect the public splits. Use `bash scripts/descargar_datos.sh all` to fetch both supported archives. The [ZIP reader](../vpr/unzip.py) handles wrapped offsets in the large Baidu file.

## Full benchmark workflow

The first four commands assume both Gardens and Baidu. For a single dataset, append `--set 'datasets=[gardens]'` to each one. Keep the rankings from the last two descriptor runs in place before invoking the verifier. The large ViT-g/14 weights and features require substantially more memory and time than the demo.

```bash
# VLAD, GeM and CLS under per-map evaluation
python -m vpr.run configs/e1_reproduccion.yaml --set vocab.mode=map
# RootSIFT with BoVW and VLAD
python -m vpr.baselines configs/e2_baselines.yaml
# Save global top-10 rankings for the DINOv2 configurations
python -m vpr.run configs/e3_panther.yaml --set vocab.mode=map
# Verify all six rankings with three models at two thresholds
python -m vpr.rerank configs/e4_rerank.yaml
```

The shared-vocabulary comparison requires all three datasets. Run `python -m vpr.run configs/e1_vocab_dominio.yaml`. It requires the 17 Places references and compares `domain` with `map`. Other presets can fall back to map vocabularies when data is missing. Check the actual `vocabulario` and `imgs_vocabulario` columns.

| What to vary | Command |
|---|---|
| Transformer depth | `python -m vpr.run configs/e5_capas.yaml --set vocab.mode=map` |
| Number of centers | `python -m vpr.run configs/e6_vocabulario.yaml --set vocab.mode=map` |
| Query, key, value and token | `python -m vpr.run configs/e7_facetas.yaml --set vocab.mode=map` |
| Evaluation resolution | `python -m vpr.run configs/e9_resolucion.yaml --set vocab.mode=map` |
| Backbone size | `python -m vpr.run configs/e10_modelos.yaml --set vocab.mode=map` |
| Signed square root | `python -m vpr.run configs/e11_power_norm.yaml --set vocab.mode=map` |

For a custom two-pass route, keep resolution consistent between global retrieval and local verification.

```bash
python -m vpr.run configs/e8_campus.yaml
python -m vpr.baselines configs/e2_baselines.yaml --set 'datasets=[campus]' --set eval_resize.campus=600x960
python -m vpr.rerank configs/e4_rerank.yaml --set 'datasets=[campus]' --set eval_resize.campus=600x960
```

## Reading outputs

`results/resultados.csv` and `results/rerank.csv` accumulate rows. `results/rankings/` stores shortlist indices and similarities, and `results/figuras_rerank/` stores visual comparisons. An existing ranking with the same tag can be replaced by a subsequent run. Keep separate copies when changing the dataset, resolution or vocabulary. Use separate `cache_dir` values for runs on different underlying images.

The experiment runner reports Recall as a percentage. Thresholds control how many inliers are needed to contribute to sorting. The ROS node additionally has a separate acceptance rule for positions.
