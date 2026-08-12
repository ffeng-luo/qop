import sys
import os
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from smt_encoding.json_with_dependencies import extended_json_with_instr_dep_and_bounds


if __name__ == "__main__":

    if len(sys.argv) != 2 and len(sys.argv) != 3:
        raise ValueError('Wrong number of arguments. Expected only 1 or 2')

    with open(sys.argv[1], 'r') as path:
        old_sms = json.load(path)

    new_sms = extended_json_with_instr_dep_and_bounds(old_sms)

    # If only the json is provided, then the extended version is stored in the same file
    file = sys.argv[1] if len(sys.argv) == 2 else sys.argv[2]

    with open(file, "w") as json_file:
        json.dump(new_sms, json_file)
