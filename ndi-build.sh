#!/bin/bash
set -eu
clang -O2 -I"${NDI_INCLUDE:-/usr/local/include}" ndi.c -L/usr/local/lib -lndi -Wl,-rpath,/usr/local/lib -o REWIND.app/Contents/Resources/runtime/rw-ndi
