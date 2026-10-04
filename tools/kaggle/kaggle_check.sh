#!/usr/bin/env bash
# Run at the start of each Kaggle account's first session; paste output into docs/COMPUTE.md.
echo "date:   $(date -u +%F)"
echo "nproc:  $(nproc)"
free -g | awk '/Mem:/{print "RAM_GB: "$2}'
python -c "import sys;print('python:', sys.version.split()[0])"
df -h /kaggle/working 2>/dev/null | tail -1 | awk '{print "disk:   "$2" total, "$4" free"}'
python - <<'EOF'
for m in ["momepy","networkx","geopandas","shapely","torch"]:
    try:
        mod=__import__(m); print(f"{m:10s} {getattr(mod,'__version__','?')}")
    except Exception: print(f"{m:10s} not installed")
EOF
