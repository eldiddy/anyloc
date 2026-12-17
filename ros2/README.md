# ROS 2 Jazzy · vpr_ros

[Project](../README.md) · [Non-ROS web viewer](../docs/usage.md) · [Message conversion](vpr_ros/vpr_ros/conversions.py)

This optional package shares the Python localizer with the web viewer. It records positioned reference frames and consumes a camera topic for localization. Its outputs are observations. The package does not send velocity commands. No Gazebo worlds, drivers or robot-specific launch files are included.

## Build

From the repository root on Ubuntu with ROS 2 Jazzy installed in `/opt/ros/jazzy`, run the following in a fresh shell, outside the standalone Python environment.

```bash
bash ros2/setup_ws.sh
source ros2_ws/env.sh
ros2 pkg executables vpr_ros
```

The helper checks apt dependencies, prepares an isolated workspace at `ros2_ws/`, installs Python dependencies, fetches the pinned model code and builds with colcon. To use a different workspace, export an absolute `WS` path first. In every new terminal, source that workspace's `env.sh`. An optional `CONDA=1` path uses an existing micromamba installation and RoboStack. Match the PyTorch wheel to your compute platform. Jetson users should use an environment compatible with their JetPack release.

## Record and build

Choose image and pose topics for your system. This example assumes a rectified color camera and odometry in a consistent frame.

```bash
ros2 launch vpr_ros map_recorder.launch.py out_dir:="$PWD/data/my_route" split:=db \
  image_topic:=/camera/image_raw pose_topic:=/odom pose_type:=odom min_dist:=2.0
```

Stop recording before building. For evaluation, run a second recording with `split:=query` in the same route directory. Align trajectories first if the odometry origin resets. With NavSatFix, choose `pose_type:=fix` and the appropriate `pose_topic`, and keep a common origin. See [recorder parameters](vpr_ros/config/map_recorder.yaml).

```bash
ros2 run vpr_ros build_map --route "$PWD/data/my_route" --config configs/demo.yaml --out "$PWD/maps/my_route.pt"
```

## Localize on demand

```bash
ros2 launch vpr_ros place_recognition.launch.py map_file:="$PWD/maps/my_route.pt" \
  image_topic:=/camera/image_raw device:=cpu method:=anyloc verifier:=xfeat-fundamental
```

From another sourced terminal with the camera publishing, request one localization.

```bash
ros2 service call /place_recognition/localize std_srvs/srv/Trigger '{}'
ros2 topic echo /place_recognition/result
```

Start the echo before a subsequent request to observe a new message. Use `rate_hz:=1.0` at launch for periodic processing, `compressed:=true` for a compressed image topic, and `use_sim_time:=true` with a running simulation clock.

| Output | Content |
|---|---|
| `/place_recognition/result` | JSON in a String with candidates, timings and the acceptance decision |
| `/place_recognition/position` | PointStamped for accepted matches in the map frame |
| `/place_recognition/debug_image` | Image with the query and candidates |

[Node settings](vpr_ros/config/place_recognition.yaml) distinguish `rerank_min_inliers`, which zeros weak scores during sorting, from `min_inliers`, which gates position publication. With verification active, the defaults allow all scores during sorting and require at least 15 inliers to publish a position. A low count can still produce a diagnostic result.

The [tests](../tests/test_ros_nodes.py) exercise callback behavior with message and node doubles. They do not require a robot.
