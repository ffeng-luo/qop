import sys
import multiprocessing as mp
from execute_benchmark import run_experiments
from benchmark1_subset import config1
from benchmark2_subset import config2_60_subset
from benchmark3_subset import config3_subset
from benchmark4_subset import config4_subset
from benchmark5_subset import config5_subset


if __name__ == "__main__":
    # Adjust the number of CPUs as desired
    if len(sys.argv) == 2:
        n_cpus = int(sys.argv[1])
    else:
        n_cpus = max(mp.cpu_count() - 1, 1)
    
    configurations = [config1(), config2_60_subset(), config3_subset(), config4_subset(), config5_subset()]
    run_experiments(configurations, n_cpus)
