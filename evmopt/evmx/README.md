# evmx

A set of Python scripts for computing shortest-length EVM programs using SAT
solving. The implementation supports a variety of SAT solvers and encodings
of cardinality constraints in propositional logic. Those are handled by
specifying the corresponding command-line options.

## Getting Started

The current implementation builds on the use of the [PySAT
toolkit](https://github.com/pysathq/pysat). So before using `evmx` please make
sure you have PySAT installed.

## Usage

`evmx` has a number of parameters, which can be set from the command line. To
see the list of options, run:

```
$ evmx.py -h
```

As can be seen in the output of the above command, the tool reports to support
a MaxSAT-based, MCS-based and pure SAT-based approaches. Although this is
indeed the case, the current implementation is *optimised in the SAT-based
mode only*. So please disregard the other `-a` approaches for now. This also
implies that the only optimisation criterion to consider so far is program
length, which can be set by using `-o len`.

Additionally, the tool has a large number of Boolean flags for enabling some
parts of the encoding aiming at improving the performance. In order to set all
the flags related to a particular approach, please use the option `-A` (or
`--all`).

A SAT solver should be selected by specifying option `-s solver_name` while a
cardinality encoding should be given in the `-e encoding` option. Both of
these options may significantly affect the performance of the approach.

The best solver tends to be Glucose3, i.e. use `-s g3` to select it, while a
couple of cardinality encodings can be tried: Either pairwise `-e pw` or
sequential counters `-e seqc`. Alternatively, a combination of `-s gc3 -e
native` can be also be tested.

Verbosity of the tool is handled with the use of option `-v`. The more it is
used the more verbose the tool becomes.

## Example

```
$ evmx.py -vv -o len -a sat -A -e pw -s g3 ../json/isolated_block_0_0_input.json
c mlen: 22; slen: 8
c len lb: 10
c e1 contrib: 21137
c ei contrib: 490
c op contrib: 126368 (4224 nop, 5302 pop, 15972 push, 7480 unary, 23012 binary, 40810 dup,
 29568 swap, 0 store, 0 zero)
c enc: 3000 vars, 152051 hard, 12 soft
c lb: 0
o 12; time: 0.0306s
o 11; time: 0.0313s
o 10; time: 0.0902s
o  9; time: 0.0959s
o  8; time: 0.0967s
o  6; time: 0.0979s
o  4; time: 0.0982s
c solving time: 0.1010
c cost: 14 len, 739 gas, 20 size
c result program:
c  0.         ## [  s(0),      ,      ,      ,      ,      ,      ,       ]
c  1.  PUSH_1 ## [ s(11),  s(0),      ,      ,      ,      ,      ,       ]
c  2.   SHL_1 ## [  s(5),      ,      ,      ,      ,      ,      ,       ]
c  3.  PUSH_2 ## [ s(12),  s(5),      ,      ,      ,      ,      ,       ]
c  4.  PUSH_1 ## [ s(11), s(12),  s(5),      ,      ,      ,      ,       ]
c  5.   SHL_0 ## [  s(4),  s(5),      ,      ,      ,      ,      ,       ]
c  6.  PUSH_0 ## [ s(10),  s(4),  s(5),      ,      ,      ,      ,       ]
c  7. SLOAD_0 ## [  s(9),  s(4),  s(5),      ,      ,      ,      ,       ]
c  8.    DUP2 ## [  s(4),  s(9),  s(4),  s(5),      ,      ,      ,       ]
c  9.   NOT_0 ## [  s(8),  s(9),  s(4),  s(5),      ,      ,      ,       ]
c 10.   AND_1 ## [  s(6),  s(4),  s(5),      ,      ,      ,      ,       ]
c 11.   SWAP2 ## [  s(5),  s(4),  s(6),      ,      ,      ,      ,       ]
c 12.   AND_0 ## [  s(3),  s(6),      ,      ,      ,      ,      ,       ]
c 13.    OR_0 ## [  s(2),      ,      ,      ,      ,      ,      ,       ]
c 14.  PUSH_0 ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 15.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 16.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 17.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 18.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 19.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 20.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 21.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
c 22.         ## [ s(10),  s(2),      ,      ,      ,      ,      ,       ]
```
