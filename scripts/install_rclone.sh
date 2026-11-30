#!/bin/bash
# Install the rclone binary into tools/bin (git-ignored). Run on a compute node, not the login node:
#   srun -p short -t 00:10:00 bash scripts/install_rclone.sh
# Downloads the current release from downloads.rclone.org and checks it against the release's SHA256SUMS.
source "$(dirname "$0")/../slurm/env.sh"
set -euo pipefail
VER=$(curl -fsS https://downloads.rclone.org/version.txt | awk '{print $2}')   # e.g. v1.xx.y
ZIP=rclone-${VER}-linux-amd64.zip
TMP=$PROJECT_ROOT/tools/download_${VER}
rm -rf "$TMP"; mkdir -p "$TMP" "$PROJECT_ROOT/tools/bin" "$PROJECT_ROOT/tools/rclone"
curl -fsS -o "$TMP/$ZIP" "https://downloads.rclone.org/${VER}/${ZIP}"
curl -fsS -o "$TMP/SHA256SUMS" "https://downloads.rclone.org/${VER}/SHA256SUMS"
(cd "$TMP" && grep " ${ZIP}\$" SHA256SUMS | sha256sum -c -)
python -I -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$TMP/$ZIP" "$TMP"
install -m 755 "$TMP/rclone-${VER}-linux-amd64/rclone" "$PROJECT_ROOT/tools/bin/rclone"
rm -rf "$TMP"
chmod 700 "$PROJECT_ROOT/tools/rclone"
rclone version | head -1
echo "config file: $RCLONE_CONFIG"
