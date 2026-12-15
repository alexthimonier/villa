#!/bin/bash
set -eu
cd "$(dirname "$0")"
: "${BUILD:?Set BUILD to the absolute path of a configured Volume Cartographer build}"
: "${VILLA:?Set VILLA to the absolute path of the matching villa checkout}"
reader="$BUILD/reader"
compiler="${CXX:-/opt/homebrew/opt/llvm/bin/clang++}"
"$compiler" -I"$VILLA/vc_reader/third_party/volcomp" -I"$BUILD/_deps/vc_delta3d-src/include" -include float.h -std=c++20 -O0 -I"$VILLA/vc_reader/include" -I"$reader/include" -I/opt/homebrew/include -I/opt/homebrew/include/concurrentqueue -c sample.cpp -o sample.o
"$compiler" sample.o -L"$reader" -Wl,-rpath,"$reader" -lvc_reader_native -L/opt/homebrew/lib -lblosc -lblosc2 -lzstd -llz4 -L"$reader/third_party/volcomp" -lvc_reader_volcomp -lcurl -lsqlite3 -lz -o sample
