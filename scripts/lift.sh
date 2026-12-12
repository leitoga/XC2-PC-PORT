#!/bin/bash
# Traduce los 7 modulos de Xenoblade Chronicles 2 (Switch 2 Edition 3.0.1) a C++ (build/lift/<modulo>).
# Uso: bash scripts/lift.sh [modulo...]      (sin argumentos: todos)
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
export PYTHONPATH=$ROOT/recomp
J=${JOBS:-$(( $(nproc) - 2 ))}
# Low-RAM guard (e.g. 16 GB APU systems): cap parallel jobs so the build never runs out of memory. Only when JOBS is unset and RAM < 20 GB.
if [ -z "${JOBS:-}" ]; then
  _MEMG=$(awk '/^MemTotal:/{print int($2/1048576)}' /proc/meminfo 2>/dev/null || echo 0)
  if [ "${_MEMG:-0}" -gt 0 ] && [ "${_MEMG:-0}" -lt 20 ]; then
    _CAP=$(( _MEMG * 2 / 5 )); [ "$_CAP" -lt 2 ] && _CAP=2
    [ "$J" -gt "$_CAP" ] && { echo "RAM ${_MEMG} GB: limiting parallel jobs $J -> $_CAP"; J=$_CAP; }
  fi
fi
BUCKET=${BUCKET:-0x40000}

module_base() {
  case $1 in
    main)    echo 0x7100000000;;
    sdk)     echo 0x7500000000;;
    subsdk0) echo 0x7600000000;;
    subsdk1) echo 0x7640000000;;
    subsdk2) echo 0x7680000000;;
    subsdk3) echo 0x76C0000000;;
    rtld)    echo 0x7700000000;;
    *) echo "modulo desconocido: $1" >&2; exit 1;;
  esac
}

MODULES=("$@")
if [ ${#MODULES[@]} -eq 0 ]; then
  MODULES=(main sdk subsdk0 rtld subsdk1 subsdk2 subsdk3)
fi

for m in "${MODULES[@]}"; do
  b=$(module_base "$m")
  s=$ROOT/sites/sites-$m.txt; [ -f "$s" ] || s=
  if [ -f "build/lift/$m/module_$m.cpp" ]; then echo "$m ya traducido"; continue; fi
  echo "== $m ($b) $(date +%H:%M:%S)"
  .venv/bin/python -u -c "
import sys; from nxrecomp.program import lift_module
spec={'kind':'nso','path':sys.argv[1],'base':int(sys.argv[2],16),'name':sys.argv[3],'game':'xc2ns2','patches':None,
      'sites':sys.argv[4] or None,'census':None,'counters':None,'fps_sites':None,'index':None}
lift_module(spec, sys.argv[5], jobs=int(sys.argv[6]), bucket=int(sys.argv[7], 0))
" dump/exefs/$m "$b" "$m" "$s" build/lift/$m "$J" "$BUCKET"
  echo "-- $m listo $(date +%H:%M:%S)"
done
echo LIFT_OK
