#!/usr/bin/env bash
# C++ testlerini Docker imajinda kosar: tools/cpp_test.sh camera (bos: hepsi)
KOK="$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd))"
MSYS_NO_PATHCONV=1 docker run --rm -v "$KOK:/src:ro" gokgoz-cpp sh /src/cpp/test.sh "$@"
