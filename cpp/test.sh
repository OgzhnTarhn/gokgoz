#!/bin/sh
# Docker icinde derler ve testleri kosar. Kullanim: cpp/test.sh [modul] [ek cmake secenekleri]
# Modul bos ("") ise her sey derlenir.
set -e
B=/tmp/build
ONLY="${1:-}"
[ $# -gt 0 ] && shift
cmake -S /src/cpp -B $B -G Ninja -DONLY="$ONLY" "$@" > /tmp/cmake.log 2>&1 || { cat /tmp/cmake.log; exit 1; }
ninja -C $B > /tmp/build.log 2>&1 || { grep -v "^\[" /tmp/build.log | head -80; exit 1; }
$B/gokgoz_tests
