#!/usr/bin/env python -u
#-*- coding:utf-8 -*-
##
## evmx.py
##
##  Created on: Oct 26, 2022
##      Author: Alexey Ignatiev
##      E-mail: alexey.ignatiev@monash.edu
##

#
#==============================================================================
from bcode import ByteCode
from enc import Encoding
from options import Options
from oracle import Optimizer
import sys


#
#==============================================================================
if __name__ == '__main__':
    # parsing command-line options
    options = Options(sys.argv[1:])

    if options.files:
        # parsing the input file
        bcode = ByteCode(options, from_filename=options.files[0])

        # updating the values of max len and stack size if required
        if options.mlen:
            bcode.mlen = options.mlen
        if options.sksz:
            bcode.sksz = options.sksz
        if options.wasm and options.rgsz:
            bcode.rgsz = options.rgsz

        if options.verbose:
            if not options.wasm:
                print('c mlen: {0}; slen: {1}'.format(bcode.mlen, bcode.sksz))
            else:
                print('c mlen: {0}; slen: {1}; rlen: {2}'.format(bcode.mlen, bcode.sksz, bcode.rgsz))

        # encoding the byte code
        enc = Encoding(bcode, options)

        if options.verbose:
            print('c enc: {0} vars, {1} hard, {2} soft'.format(enc.formula.nv,
                len(enc.formula.hard) + len(enc.formula.atms), len(enc.formula.soft)))

        # dumping the formula into an external file if required
        if options.dump:
            print(enc, file=sys.stderr)

        # otherwise, calling the optimizer
        else:
            with Optimizer(enc, enc.vpool, options) as opt:
                model = opt.compute()

            # printing the solution
            enc.solution(model)
