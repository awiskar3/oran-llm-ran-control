#!/usr/bin/env bash
#
# O-RAN LLM RAN Control: Environment Setup (Ubuntu)
#
# Tested target: Ubuntu 22.04 / 24.04
#
# This script:
#   1. Installs the system packages ns-3 and 5G-LENA need to build
#   2. Clones ns-3-dev and checks out ns-3.48
#   3. Clones the 5G-LENA "nr" module into contrib/nr and checks out 5g-lena-v5.1.y
#   4. Configures and builds ns-3 with examples and tests enabled
#   5. Runs the cttc-nr-demo example to confirm the build works
#
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

PROJECTS_DIR="$HOME/projects"
NS3_DIR="$PROJECTS_DIR/ns-3-dev"

echo "=== O-RAN LLM RAN Control: Environment Setup ==="

# ---------------------------------------------------------------------------
# 1. System dependencies
# ---------------------------------------------------------------------------
echo ""
echo "=== Installing system dependencies (requires sudo) ==="

sudo apt-get update

sudo apt-get install -y \
    git \
    cmake \
    ninja-build \
    build-essential \
    g++ \
    python3 \
    python3-dev \
    python3-pip \
    python3-setuptools \
    pkg-config \
    sqlite3 \
    libsqlite3-dev \
    libeigen3-dev \
    libxml2 \
    libxml2-dev \
    libgtk-3-dev \
    libgsl-dev \
    gsl-bin \
    tcpdump \
    gdb \
    valgrind \
    ccache \
    curl \
    unzip

# ---------------------------------------------------------------------------
# 2. Clone ns-3
# ---------------------------------------------------------------------------
mkdir -p "$PROJECTS_DIR"
cd "$PROJECTS_DIR"

if [ ! -d "$NS3_DIR" ]; then
    echo ""
    echo "=== Cloning ns-3-dev ==="
    git clone https://gitlab.com/nsnam/ns-3-dev.git
fi

cd "$NS3_DIR"
git fetch --all --tags
git checkout ns-3.48

# ---------------------------------------------------------------------------
# 3. Clone 5G-LENA
# ---------------------------------------------------------------------------
if [ ! -d "contrib/nr" ]; then
    echo ""
    echo "=== Cloning 5G-LENA (nr module) ==="
    git clone https://gitlab.com/cttc-lena/nr.git contrib/nr
fi

cd contrib/nr
git fetch --all --tags
git checkout 5g-lena-v5.1.y

echo ""
echo "=== Applying project 5G-LENA patch ==="

PATCH_FILE="$REPO_DIR/patches/5g-lena-custom-cttc-nr-demo.patch"

git apply --check "$PATCH_FILE"
git apply "$PATCH_FILE"


cd "$NS3_DIR"

# ---------------------------------------------------------------------------
# 4. Configure and build
# ---------------------------------------------------------------------------
echo ""
echo "=== Configuring ns-3 ==="
./ns3 configure --enable-examples --enable-tests

echo ""
echo "=== Building ns-3 (this can take a while) ==="
./ns3 build

# ---------------------------------------------------------------------------
# 5. Smoke test 5G-LENA
# ---------------------------------------------------------------------------
echo ""
echo "=== Running 5G-LENA test (cttc-nr-demo) ==="
./ns3 run "cttc-nr-demo"

echo ""
echo "=== Setup completed successfully ==="
echo "ns-3 tree: $NS3_DIR"

# ---------------------------------------------------------------------------
# 6. O-RAN LLM study: KPM scenario + LLM runtime
# ---------------------------------------------------------------------------
echo ""
echo "=== Building oran-kpm-scenario (sim/oran-kpm-scenario.cc) ==="
ln -sf "$REPO_DIR/sim/oran-kpm-scenario.cc" "$NS3_DIR/scratch/oran-kpm-scenario.cc"
cd "$NS3_DIR" && ./ns3 build scratch/oran-kpm-scenario

echo ""
echo "=== Python env + llama.cpp + model weights ==="
cd "$REPO_DIR"
python3 -m venv .venv
.venv/bin/pip install -q pandas pyyaml requests scikit-learn huggingface_hub matplotlib tqdm anthropic
mkdir -p "$HOME/llm" && cd "$HOME/llm"
if [ ! -x llama-b11270/llama-server ]; then
    curl -sL -o llama.tgz https://github.com/ggml-org/llama.cpp/releases/download/b11270/llama-b11270-bin-ubuntu-x64.tar.gz
    tar xzf llama.tgz
fi
cd "$REPO_DIR" && .venv/bin/python scripts/download_models.py
