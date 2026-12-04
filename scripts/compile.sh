#!/bin/bash
# Compila lo traducido (build/lift) a build/obj y arma build/lib/nxmod_<modulo>.a.
# Mismas banderas que el port nativo de XC2 (NxRecomp.cmake, rama clang++), con -O2.
set -euo pipefail
cd "$(dirname "$0")/.."
INC=$PWD/recomp/include
export INC
J=${JOBS:-$(( $(nproc) - 1 ))}
MODULES=${MODULES:-"main sdk subsdk0 subsdk1 subsdk2 subsdk3 rtld"}
mkdir -p build/obj build/lib
: > build/obj/todo.txt
for m in $MODULES; do
  for s in build/lift/$m/*.cpp; do
    o=build/obj/$m/$(basename "${s%.cpp}").o
    mkdir -p "$(dirname "$o")"
    [ -f "$o" ] && [ "$o" -nt "$s" ] && continue
    echo "$s $o" >> build/obj/todo.txt
  done
done
echo "a compilar: $(wc -l < build/obj/todo.txt)"
c1() { set -- $1; ccache clang++ -std=c++20 -O2 -w -fno-exceptions -fno-rtti -fno-stack-protector -fno-strict-aliasing \
  -ffp-contract=off -fno-math-errno -mcx16 -I "$INC" -I "$(dirname "$1")" -c "$1" -o "$2" 2> "$2.err" || { echo "FALLO $1"; cat "$2.err" | head -20; return 255; }; rm -f "$2.err"; echo "ok $1"; }
export -f c1
xargs -a build/obj/todo.txt -d '\n' -P "$J" -I{} bash -c 'c1 "$@"' _ {}
for m in $MODULES; do
  rm -f build/lib/nxmod_$m.a
  ar rcs build/lib/nxmod_$m.a build/obj/$m/*.o
done
ls -la build/lib
echo COMPILE_OK
