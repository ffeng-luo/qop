import sys
import os
import argparse

sys.path.append(os.path.dirname(os.path.realpath(__file__))+"/evm")

from wasm.main import initialize, main, options_wasm
from evm.gasol_asm import options_gasol, execute_gasol, init

if __name__ == "__main__":
    main_parser = argparse.ArgumentParser("SuperStack, the Superoptimization tool")
    subparser = main_parser.add_subparsers(help="Enable the corresponding parser for EVM or Wasm", dest="language")

    subparser_wasm = subparser.add_parser("wasm")
    subparser_evm = subparser.add_parser("evm")

    options_wasm(subparser_wasm)
    options_gasol(subparser_evm)

    parsed_args = main_parser.parse_args()

    if parsed_args.language == "wasm":
        initialize(parsed_args)
        main(parsed_args)
    elif parsed_args.language == "evm":
        init()
        execute_gasol(parsed_args)
    else:
        raise ValueError("Unrecognized language")
