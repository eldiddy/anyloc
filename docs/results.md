# When does geometric verification help?

[Project](../README.md) · [Reproduction commands](experiments.md) · [Global retrieval CSV](retrieval.csv) · [Re-ranking CSV](verification.csv)

A frame passes Recall@N if any of the first N references meets the ground-truth rule. Each query contributes one hit or one miss. The denominator includes all queries. Ranking only uses images. The poses and aligned indices are used to score the result.

| Dataset | References | Queries | A valid result |
|---|---:|---:|---|
| Gardens Point | 200 | 200 | Within two frames of the aligned index, day right → night right |
| Baidu Mall | 689 | 2,292 | Within 10 m of the query camera center in 3D |
| Panther campus | 244 | 241 | Within 5 m in the common local XY frame |

In Baidu, 44 queries have no valid reference under the 10 m rule. They count as misses. The highest attainable Recall@1 is therefore 2,248 / 2,292, about 98.1%.

## Global retrieval

Recall@1 in percent. The DINOv2 rows use a frozen ViT-g/14. AnyLoc uses the value facet from block 31, hard assignment, intra-normalization and final L2 normalization. Vocabulary-based methods use each map's reference images unless marked as shared.

| Descriptor | Baidu Mall | Gardens Point | Panther campus |
|---|---:|---:|---:|
| RootSIFT + BoVW, 1,024 words | 26.09 | 8.00 | 31.54 |
| RootSIFT + VLAD, 64 centers | 22.47 | 7.00 | 43.57 |
| DINOv2 CLS | 50.04 | 72.00 | 94.19 |
| DINOv2 GeM | 49.83 | 88.00 | — |
| AnyLoc, 32 centers | 68.98 | 96.50 | 100.00 |
| AnyLoc, 32 shared centers | 71.38 | 95.50 | — |
| AnyLoc, 128 centers | 76.66 | 98.00 | 100.00 |

Dashes indicate unreported combinations. The shared vocabulary uses 1,295 references from Baidu, Gardens and 17 Places. Changing the vocabulary size changes descriptor length. With 1,536 components per center, K=32 gives 49,152 values per image and K=128 gives 196,608.

Both campus runs followed the same direction in daylight, one overcast and one sunny. The map had a reference about every two meters. A 100% score means 241 of 241 queries fell within the 5 m tolerance after aligning the odometry with ICP. The experiment does not measure absolute surveying accuracy or performance on unfamiliar places.

## A second look at the top ten

The verifier ranks ten candidates by their number of geometrically consistent correspondences. Cosine similarity breaks ties. With threshold 15, counts below 15 are scored as zero. If every score becomes zero, the original order survives. The set of candidates stays fixed, so Recall@10 is unchanged.

| Setting | Global R@1 | Verifier | R@1 at threshold 0 | R@1 at threshold 15 |
|---|---:|---|---:|---:|
| Baidu, AnyLoc K=128 | 76.66 | XFeat + fundamental | 80.80 | 80.80 |
| Gardens, AnyLoc K=128 | 98.00 | SIFT + similarity | 78.00 | 96.50 |
| Gardens, AnyLoc K=128 | 98.00 | SIFT + fundamental | 64.00 | 89.00 |
| Gardens, AnyLoc K=128 | 98.00 | XFeat + fundamental | 95.00 | 95.00 |

**Why the drop in Gardens?** Across 200 initial top-ranked pairs, the median inlier count was 3 for SIFT similarity, 8 for SIFT fundamental and 90 for XFeat fundamental. With SIFT fundamental and zero threshold, re-ranking lost 69 correct answers and recovered one, leaving 128 of 200. Higher counts alone cannot guarantee a unique place.

**Why include a failure in the viewer?** In [sample 160](../examples/campus/README.md), the first result already misses and the tenth-ranked place wins after geometric verification. It still lies 133 m away. A threshold of 15 would allow its 31 inliers through. A useful follow-up is to score how widely the inliers cover the image and whether the next frame supports the same place.

## From simulation to recorded routes

| Gazebo run | Offline AnyLoc R@1 | Offline with XFeat | Online ROS 2 within 5 m |
|---|---:|---:|---:|
| Campus at night | 88.1% | 82.1% | 76 / 92 (82.6%) |
| Mine in darkness | 88.8% | 98.8% | 117 / 121 (96.7%) |

The simulated campus contains repeated façades. Geometric agreement can support the wrong building. In the mine, local verification helped under darkness and dust, with at least 96% Recall@1 across the three tested conditions. These are historical simulation measurements. Online and offline runs have different queries. The physical Panther measurements above were evaluated from recorded traversals. The simulator worlds and robot configuration are outside this repository.

## Measurement notes

The CSVs are projections of previously recorded experiment logs. They retain evaluation settings, retrieval depths and scores while omitting machine-specific paths and run metadata. Repeated parameter combinations can occur across different sweeps. The simulation numbers are reported separately. No benchmark images are bundled.

The original extraction measurements used an RTX 2060 with 6 GB. On Baidu, forcing 320 × 320 instead of 480 × 640 reduced extraction time from 167.1 to 49.7 ms per image and lowered R@1 from 68.98 to 65.88 for K=32. Those timings concern feature extraction alone. Device, resolution, batching and cache state affect latency. Single-run differences should be interpreted cautiously.
