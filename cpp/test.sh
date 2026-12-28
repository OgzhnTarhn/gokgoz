#!/bin/sh
# Docker icinde derler ve testleri kosar. Kullanim: cpp/test.sh [etiket] [ek cmake secenekleri]
set -e
B=/tmp/build
FILTER="${1:-}"
[ $# -gt 0 ] && shift
cmake -S /src/cpp -B $B -G Ninja "$@" > /tmp/cmake.log || { cat /tmp/cmake.log; exit 1; }
cmake --build $B --target gokgoz_tests gokgoz_run 2>&1 | tail -60
[ -x $B/gokgoz_tests ] || exit 1
ninja -C $B gokgoz_tests gokgoz_run > /dev/null
$B/gokgoz_tests $FILTER
