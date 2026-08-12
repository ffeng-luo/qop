from pathlib import Path
import sys
import os
import subprocess
import shlex
import shutil


def run_command(cmd):
    solc_p = subprocess.Popen(shlex.split(cmd), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE)
    outs, err = solc_p.communicate()
    return outs.decode(), err.decode()


if __name__ == "__main__":
    executable = sys.argv[1]
    current_dir = Path(sys.argv[2])
    final_file_dir = Path(sys.argv[3])
    current_files = [file for _, _, files in os.walk(current_dir) for file in files]
    error_msg = "Expected pragma"
    flags = "--via-ir" if sys.argv[4] == "yul" else " "

    Path(final_file_dir).mkdir(parents=True, exist_ok=True)

    for i, file1 in enumerate(current_files):
        output, error = run_command(f"{executable} --optimize --combined-json asm {flags} {Path(os.path.join(current_dir, file1))} --pretty-json")
        if error_msg not in error:
            # shutil.copy2(current_dir.joinpath(file1).resolve(), final_file_dir.joinpath(file1).resolve())
            file_name = file1.split('.')[0] + ".json_solc"
            final_path = final_file_dir.joinpath(file_name).resolve()
            if output != '':
                print(f"Warning {error}")
                with open(final_path, 'w') as f:
                    f.write(output)
            else:
                print(f"Empty output. Error: {error}")
        else:
            print(error, file1)