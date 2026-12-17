#!/usr/bin/env bash
# Arma el workspace de ROS 2 con el paquete vpr_ros. No usa sudo ni toca el
# Python del sistema.
#
# Dos formas de tener ROS 2 Jazzy:
#   (por defecto)  apt, con ROS 2 ya instalado en /opt/ros/jazzy. Si falta un paquete de apt,
#                  el script imprime la línea para instalarlo y se detiene.
#   CONDA=1        RoboStack en $WS/.conda, sin sudo ni /opt/ros (~8 GB). Requiere micromamba.
#
# Uso, desde la raíz del repo:
#   bash ros2/setup_ws.sh                 # con ROS 2 Jazzy en /opt/ros/jazzy
#   CONDA=1 bash ros2/setup_ws.sh         # sin ROS instalado
# Variables:
#   WS=ros2_ws          dónde queda el workspace (src/ con enlaces al repo, build/, install/)
#   VENV=$WS/.venv       (apt) entorno de Python con torch; ve los paquetes de ROS (--system-site-packages)
#   TORCH_INDEX=...      índice de pip para torch, p. ej. https://download.pytorch.org/whl/cu126
#                        (vacío = el torch de PyPI; ver ros2/README.md para la Jetson)
#
# Al final deja $WS/env.sh: `source ros2_ws/env.sh` en cada terminal.
set -euo pipefail
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
WS=${WS:-$REPO/ros2_ws}
VENV=${VENV:-$WS/.venv}
CONDA=${CONDA:-0}
ROS=/opt/ros/jazzy

if [ "$CONDA" = "1" ]; then
    # ------------------------------------------------------------ ROS 2 desde RoboStack (sin sudo)
    ENV=$WS/.conda
    MAMBA=$(command -v micromamba || true)
    [ -n "$MAMBA" ] || [ ! -x "$HOME/.local/bin/micromamba" ] || MAMBA=$HOME/.local/bin/micromamba
    if [ -z "$MAMBA" ]; then
        echo "Install micromamba first or use the system ROS 2 installation." >&2
        exit 1
    fi
    export MAMBA_ROOT_PREFIX=${MAMBA_ROOT_PREFIX:-$HOME/.mamba}     # caché de paquetes de micromamba
    # setuptools < 80: desde la 80 no existe `setup.py develop` y colcon --symlink-install falla.
    # El OpenCV de conda-forge trae SIFT y USAC_MAGSAC; numpy lo elige el solver junto con ROS.
    pkgs="python=3.12 pip setuptools<80 colcon-common-extensions numpy scipy pillow pyyaml tqdm opencv
ros-jazzy-ros-base ros-jazzy-std-srvs ros-jazzy-rqt-image-view"
    if [ -d "$ENV/conda-meta" ]; then action=install; else action=create; fi    # se puede volver a correr
    echo "== ROS 2 Jazzy desde RoboStack en $ENV (unos GB la primera vez)"
    # shellcheck disable=SC2086
    "$MAMBA" $action -y -p "$ENV" --override-channels -c conda-forge -c robostack-jazzy $pkgs
    PY=$ENV/bin/python
    if ! "$PY" -c "import torch" 2> /dev/null; then
        echo "== instalando torch con pip dentro del entorno (unos GB la primera vez)"
        if [ -n "${TORCH_INDEX:-}" ]; then "$PY" -m pip install torch --index-url "$TORCH_INDEX"
        else "$PY" -m pip install torch; fi
    fi
    # Lo que va al principio de env.sh: activar el entorno, que trae ROS 2.
    ACTIVATE="export MAMBA_ROOT_PREFIX=$MAMBA_ROOT_PREFIX
eval \"\$($MAMBA shell hook -s bash)\"
micromamba activate $ENV"
    EXTRA_PATH=""
else
    # ------------------------------------------------------------ ROS 2 de apt (/opt/ros/jazzy)
    [ -f "$ROS/setup.bash" ] || { echo "No está ROS 2 Jazzy en $ROS. Usar CONDA=1 o ver ros2/README.md."; exit 1; }
    need="python3-venv python3-colcon-common-extensions ros-jazzy-rclpy ros-jazzy-std-srvs ros-jazzy-sensor-msgs \
ros-jazzy-nav-msgs ros-jazzy-geometry-msgs ros-jazzy-rqt-image-view"
    missing=""
    for p in $need; do dpkg -s "$p" > /dev/null 2>&1 || missing="$missing $p"; done
    if [ -n "$missing" ]; then
        echo "Faltan paquetes de apt. Instalarlos con esta línea y volver a correr el script:"
        echo
        echo "sudo apt-get install -y$missing"
        exit 1
    fi

    # --system-site-packages para ver rclpy y los mensajes. numpy < 2 porque los
    # módulos compilados de ROS Jazzy (mensajes, cv_bridge) se construyeron con
    # numpy 1.x, y OpenCV < 4.12 porque desde la 4.12 pide numpy 2.
    echo "== entorno de Python en $VENV"
    [ -x "$VENV/bin/python" ] || /usr/bin/python3 -m venv --system-site-packages "$VENV"
    "$VENV/bin/pip" install --quiet --upgrade pip
    if ! "$VENV/bin/python" -c "import torch" 2> /dev/null; then
        echo "== instalando torch (unos GB la primera vez)"
        if [ -n "${TORCH_INDEX:-}" ]; then
            "$VENV/bin/pip" install torch --index-url "$TORCH_INDEX"
        else
            "$VENV/bin/pip" install torch
        fi
    fi
    "$VENV/bin/pip" install --quiet "numpy<2" "opencv-python-headless>=4.8,<4.12" "pillow>=10" "pyyaml>=6" "tqdm>=4.60"
    PY=$VENV/bin/python
    ACTIVATE="source $ROS/setup.bash"
    # Los nodos corren con el Python del sistema; se les agrega torch y compañía del entorno.
    EXTRA_PATH="$("$PY" -c "import sysconfig; print(sysconfig.get_paths()['purelib'])"):"
fi

bash "$REPO/scripts/models.sh"

# ---------------------------------------------------------------- workspace
mkdir -p "$WS/src"
if [[ ! -e "$WS/src/vpr_ros" && ! -L "$WS/src/vpr_ros" ]]; then
    ln -s "$REPO/ros2/vpr_ros" "$WS/src/vpr_ros"
elif [[ ! "$WS/src/vpr_ros" -ef "$REPO/ros2/vpr_ros" ]]; then
    echo "Another package exists in this workspace. Choose a new WS." >&2
    exit 1
fi
echo "== colcon build"
(
    set +u                                  # los scripts de activación de ROS usan variables sin definir
    eval "$ACTIVATE"
    cd "$WS"
    colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF
)

cat > "$WS/env.sh" << ENVEOF
# source $WS/env.sh   (en cada terminal)
$ACTIVATE
source $WS/install/setup.bash
# El paquete vpr del repo (y, con apt, torch y compañía del entorno de Python).
export PYTHONPATH="$REPO:$EXTRA_PATH\$PYTHONPATH"
export PATH="$(dirname "$PY"):\$PATH"
export VPR_REPO="$REPO"
export DINOV2_REPO="$REPO/third_party/dinov2"
export XFEAT_REPO="$REPO/third_party/accelerated_features"
ENVEOF
echo
"$PY" - << 'PYEOF'
import torch
ok = torch.cuda.is_available()
print(">> torch", torch.__version__, "| CUDA:", ok, "|", torch.cuda.get_device_name(0) if ok else "sin GPU")
PYEOF
echo "Listo. En cada terminal: source $WS/env.sh"
