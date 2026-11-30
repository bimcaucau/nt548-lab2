#!/usr/bin/env bash
# Run the Lab 1 requirement tests against the deployed infrastructure.
#
# Usage:
#   MY_IP_CIDR=123.23.142.128/28 tests/run_tests.sh               # Terraform
#   MY_IP_CIDR=123.23.142.128/28 tests/run_tests.sh cloudformation
#
# MY_IP_CIDR must be EXACTLY the value used when deploying
# (the MY_IP_CIDR GitHub secret), because test_req14 compares it with the SG rule.
set -euo pipefail
cd "$(dirname "$0")/.."

export AWS_REGION="${AWS_REGION:-us-east-1}"
export DEPLOY="${1:-${DEPLOY:-terraform}}"
: "${MY_IP_CIDR:?set MY_IP_CIDR to the same value as the MY_IP_CIDR GitHub secret}"

# env -u PYTHONPATH : ROS 2 (sourced in ~/.bashrc) puts its packages on PYTHONPATH,
#                     and its 'launch_testing' pytest plugin crashes modern pytest.
# --no-project      : don't use the repo's .venv; run in a clean, temporary environment.
exec env -u PYTHONPATH uv run --no-project --with pytest python -m pytest -v tests/test.py
