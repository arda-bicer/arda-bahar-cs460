#!/usr/bin/env bash
# One-command end-to-end demo (Linux/macOS).
set -e
cd "$(dirname "$0")"
python -m experiments.run_experiment
echo
echo "Open experiments/out/metrics.md and experiments/out/report.md"
