#!/bin/bash
# Run Host Discovery Service SDN Project

echo "========================================"
echo "  Host Discovery Service — SDN Project"
echo "========================================"

# Clean any previous Mininet state
sudo mn -c 2>/dev/null

# Terminal 1 equivalent: start Ryu controller in background
echo "[1] Starting Ryu Controller..."
ryu-manager controller.py &
RYU_PID=$!
sleep 3   # Wait for controller to initialize

# Terminal 2 equivalent: start Mininet topology
echo "[2] Starting Mininet Topology..."
sudo python3 topology.py

# Cleanup
kill $RYU_PID 2>/dev/null
sudo mn -c 2>/dev/null
echo "Done."
