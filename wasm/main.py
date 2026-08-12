import sys
import os
from pathlib import Path
from argparse import ArgumentParser, Namespace
import wasm.pywasm_developer as pywasm_developer
import resource
# pywasm.on_debug()
sys.path.append(os.path.dirname(os.path.realpath(__file__))+"/evmopt/evmx")


def options_wasm(ap: ArgumentParser) -> None:
    input_options = ap.add_argument_group('Input options')
    group_input = input_options.add_mutually_exclusive_group()
    input_options.add_argument('input_file', help='Wasm file to analyze', action='store')
    group_input.add_argument('-bl', '--block', help='Parses the instructions from plain '
                                                      'representation instead of Wasm', action='store_true', dest='block')
    group_input.add_argument('-sfs', '--sfs', help='Uses the SFS representation from a JSON file',
                             action='store_true', dest='sfs')
    group_input.add_argument('-info', help='Prints the total number of instructions in the block', action='store_true', dest='info')

    output_options = ap.add_argument_group('Output options')
    output_options.add_argument('-o', '--output', help="Folder to store blocks' specification",
                                dest="final_folder", action='store')
    output_options.add_argument('-d', '--debug', help='Debug mode enabled. Prints extra information',
                                action='store_true', dest='debug_mode')
    output_options.add_argument('-c', '--csv', help="Folder to store blocks' specification",
                                dest="csv_file", action='store')

    optimization_options = ap.add_argument_group('Optimization options')
    group_opt = input_options.add_mutually_exclusive_group()

    group_opt.add_argument('-g', '--greedy', help='Enable greedy alone', action='store_true',
                           dest='greedy')
    group_opt.add_argument('-ub', '--ub-greedy', help='Enable using the bound from the greedy algorithm in '
                                                      'the optimization process', action='store_true', dest='ub_greedy')
    group_opt.add_argument('-usfs', '--ub-sfs', help='Compute an upper bound using the greedy algorithm and'
                                                     'stores the corresponding JSON file', action='store_true', dest='ub_sfs')

    optimization_options.add_argument('-sp', '--split', help='Split large sequences to ensure they have at most SPLIT instructions',
                                      action='store', type=int, dest='split', default=-1)
    optimization_options.add_argument('-w', '--wsouper-tout', help='Timeout of 300s per block',
                                      action='store_true', dest='direct_timeout')


    sat_options = ap.add_argument_group('SAT Options', 'Options for enabling flags in SAT')
    sat_options.add_argument('-sat-d', '--sat-dominance', action='store', dest='config_sat',
                             choices=['all', 'base', 'e', 'f', 'g', 'h', 'allbutf'], default='all')
    sat_options.add_argument('-ext', '--ext', action='store_true', dest='external')

    # Quantum solver parameters
    quantum_options = ap.add_argument_group('Quantum Options', 'Options for quantum-based optimization')
    quantum_options.add_argument("--quantum", action="store_true",
                        help="Enable quantum solver")
    quantum_options.add_argument("--quantum-approach", type=str, default="qaoa",
                        choices=["qaoa", "annealing"],
                        help="Quantum approach: qaoa or annealing")
    quantum_options.add_argument("--quantum-backend", type=str, default="simulator",
                        choices=["simulator", "ibm_quantum", "dwave"],
                        help="Quantum backend")
    quantum_options.add_argument("--quantum-token", type=str, default=None,
                        help="API token for quantum cloud service")
    quantum_options.add_argument("--qaoa-layers", type=int, default=1,
                        help="Number of QAOA layers (p)")
    quantum_options.add_argument("--shots", type=int, default=2048,
                        help="Number of measurement shots")
    quantum_options.add_argument("--num-reads", type=int, default=100,
                        help="Number of annealing reads")
    quantum_options.add_argument("--use-gpu", action="store_true",
                        help="Use GPU for quantum simulation")
    quantum_options.add_argument("--quantum-timeout", type=float, default=300.0,
                        help="Timeout for quantum solver (seconds)")


def parse_args_wasm(ap: ArgumentParser) -> Namespace:
    return ap.parse_args()


def initialize(arguments: Namespace) -> None:

    if arguments.final_folder is not None:
        pywasm_developer.global_params.FINAL_FOLDER = Path(arguments.final_folder)
        Path.mkdir(pywasm_developer.global_params.FINAL_FOLDER, exist_ok=True, parents=True)

    if arguments.csv_file is not None:
        pywasm_developer.global_params.CSV_FILE = arguments.csv_file
    else:
        pywasm_developer.global_params.CSV_FILE = pywasm_developer.global_params.FINAL_FOLDER.joinpath("statistics.csv")

    if arguments.greedy:
        pywasm_developer.global_params.OPTIMIZER = "greedy"

    if arguments.ub_greedy:
        pywasm_developer.global_params.GREEDY_BOUND = True

    pywasm_developer.global_params.DEBUG_MODE = arguments.debug_mode
    pywasm_developer.global_params.CONFIG_SAT = arguments.config_sat
    pywasm_developer.global_params.EXTERNAL_SOLVER = arguments.external
    pywasm_developer.global_params.UB_GREEDY = arguments.ub_greedy
    pywasm_developer.global_params.SPLIT_BLOCK = arguments.split
    pywasm_developer.global_params.UB_SFS = arguments.ub_sfs
    pywasm_developer.global_params.INFO = arguments.info
    pywasm_developer.global_params.DIRECT_TIMEOUT = arguments.direct_timeout


def main(parsed_args: Namespace) -> None:
    usage_start = resource.getrusage(resource.RUSAGE_SELF)

    if parsed_args.block:
        pywasm_developer.symbolic_exec_from_block(parsed_args.input_file)
    elif parsed_args.sfs:
        pywasm_developer.symbolic_exec_from_sfs(parsed_args.input_file)
    else:
        runtime = pywasm_developer.load(parsed_args.input_file)
        # r = runtime.exec('main', [5,6])
        runtime.all_symbolic_exec()

    usage_stop = resource.getrusage(resource.RUSAGE_SELF)
    total_time = usage_stop.ru_utime - usage_start.ru_utime + usage_stop.ru_stime - usage_start.ru_stime

    print("Non-search time: " + str(round(total_time, 2)) + " s")

    
if __name__ == "__main__":
    ap = ArgumentParser(description='Wasm Block Functional Specification tool')
    options_wasm(ap)
    parsed_args = parse_args_wasm(ap)
    initialize(parsed_args)
    main(parsed_args)
