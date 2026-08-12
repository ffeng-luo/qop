#!/bin/bash
export PYTHONPATH=/home/fengluo/qop
export PYTHONSTARTUP=/home/fengluo/qop/_fix_pandas.py
cd /home/fengluo/qop/evm
exec python3 ../evm/gasol_asm.py "$@"
