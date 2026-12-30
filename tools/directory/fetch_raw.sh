#!/bin/sh
# Download everything prepare_data.py needs into $1. Usage: sh fetch_raw.sh RAW_DIR
set -e
RAW="$1"; mkdir -p "$RAW/lgd" "$RAW/geo"; cd "$RAW"
B=https://github.com/ramSeraph/indian_admin_boundaries/releases/download
for f in states/SOI_States districts/SOI_Districts districts/LGD_Districts constituencies/LGD_Parliament_Constituencies constituencies/LGD_Assembly_Constituencies subdistricts/LGD_Subdistricts blocks/LGD_Blocks; do
  n=$(basename $f).parquet; [ -s "geo/$n" ] || curl -fsSL -o "geo/$n" "$B/$f.parquet"; done
for f in SBM_ULBs SBM_Wards LivingAtlas_Wards WB_AMRUT_ULBs; do [ -s "geo/$f.parquet" ] || curl -fsSL -o "geo/$f.parquet" "$B/urban/$f.parquet"; done
# LGD snapshot: bump TAG when a newer monthly release is wanted (see the repository's docs/DOWNLOADS.md)
TAG=${LGD_TAG:-v2026.12.24}; L=https://github.com/ashutoshsinghai/lgd-india/releases/download/$TAG
[ -s lgd/man.json ] || curl -fsSL -o lgd/man.json "$L/lgd-$TAG-manifest.json"
if [ ! -s lgd/uttar-pradesh.zip ]; then curl -fsSL -o lgd/z.tgz "$L/lgd-$TAG-zips.tar.gz"; tar -xzf lgd/z.tgz -C lgd --strip-components=1; rm lgd/z.tgz; fi
[ -d results ] || GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 https://github.com/sameerumralkar/india-lok-sabha-results results
pip install --break-system-packages -q geopandas pyarrow shapely pyogrio lxml 2>/dev/null || true
[ -d node_modules/mapshaper ] || npm i --silent --prefix "$RAW" mapshaper
echo "raw data ready in $RAW"
