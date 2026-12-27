#!/usr/bin/env bash
# Install official upstream SDK and ROS 2 driver into a separate overlay.
set -eo pipefail
source /opt/ros/humble/setup.bash
workspace="${1:-$HOME/ydlidar_humble_ws}"
mkdir -p "$workspace/src"
sudo apt-get install -y git cmake build-essential python3-colcon-common-extensions python3-rosdep
if [ ! -d "$workspace/YDLidar-SDK/.git" ]; then
  git clone https://github.com/YDLIDAR/YDLidar-SDK.git "$workspace/YDLidar-SDK"
fi
cmake -S "$workspace/YDLidar-SDK" -B "$workspace/YDLidar-SDK/build" -DCMAKE_BUILD_TYPE=Release
cmake --build "$workspace/YDLidar-SDK/build" -j2
sudo cmake --install "$workspace/YDLidar-SDK/build"
sudo ldconfig
if [ ! -d "$workspace/src/ydlidar_ros2_driver/.git" ]; then
  git clone --branch humble https://github.com/YDLIDAR/ydlidar_ros2_driver.git "$workspace/src/ydlidar_ros2_driver"
fi
cd "$workspace"
rosdep install --from-paths src --ignore-src -r -y --rosdistro humble
colcon build --symlink-install --packages-select ydlidar_ros2_driver
printf 'Source the driver overlay: source %q\n' "$workspace/install/setup.bash"
