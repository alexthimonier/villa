#!/bin/bash
set -eu
cd "$(dirname "$0")"
base=https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com
vol800="$base/PHerc0800/volumes/20250521135224-8.640um-1.2m-116keV-masked.zarr"
vol139="$base/PHerc0139/volumes/20250728140407-9.362um-1.2m-113keV-masked.zarr"
./sample "$vol800" ph800 hold800
./sample "$vol139" w045 w047 hold139
