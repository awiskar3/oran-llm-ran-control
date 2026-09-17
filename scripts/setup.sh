#!/usr/bin/env bash

set -e

PROJECTS_DIR="$HOME/projects"
NS3_DIR="$PROJECTS_DIR/ns-3-dev"

echo "=== O-RAN LLM RAN Control: Environment Setup ==="

mkdir -p "$PROJECTS_DIR"
cd "$PROJECTS_DIR"

# Clone ns-3
if [ ! -d "$NS3_DIR" ]; then
    git clone https://gitlab.com/nsnam/ns-3-dev.git
fi

cd "$NS3_DIR"
git checkout ns-3.48

# Clone 5G-LENA
if [ ! -d "contrib/nr" ]; then
    git clone https://gitlab.com/cttc-lena/nr.git contrib/nr
fi

cd contrib/nr
git checkout 5g-lena-v5.1.y

cd "$NS3_DIR"

# Configure and build
./ns3 configure --enable-examples --enable-tests
./ns3 build

# Test 5G-LENA
echo ""
echo "=== Running 5G-LENA test ==="
./ns3 run "cttc-nr-demo"

echo ""
echo "=== Setup completed successfully ==="
