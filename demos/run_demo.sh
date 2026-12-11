#!/usr/bin/env bash
# Run the RealVoice demo call. Needs only Python 3.9+ (no API keys, no deps).
set -euo pipefail

# Move to the repo root (parent of this script's directory).
cd "$(dirname "$0")/.."

echo "Running RealVoice demo (MockEngine, zero API keys)..."
python3 -m realvoice demo
