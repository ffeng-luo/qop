#!/usr/bin/env python
#-*- coding:utf-8 -*-
##
## run.py
##
##  Created on: Nov 5, 2022
##      Author: Alexey Ignatiev
##      E-mail: alexey.ignatiev@monash.edu
##

#
#==============================================================================
import glob
import json
import itertools
import os
import shutil
import sys

#
#==============================================================================
families = [
        # 'greedy',
        # 'isolated',
        # 'simple_examples',
        # 'simple_examples_with_tag',
        # 'store_examples',
        # 'store_examples_with_tag',
        # 'additional-examples',
        'greedy/greedy_additional-examples',
        'greedy/greedy_simple_examples',
        'greedy/greedy_simple_examples_with_tag',
        'greedy/greedy_store_examples',
        'greedy/greedy_store_examples_with_tag',
        ]


#
#==============================================================================
def process_inst(filename, stats):
    """
        Process a single log file.
    """

    print('processing', filename)

    with open(filename, 'r') as fp:
        lines = fp.readlines()

    # taking the name of the instance
    diry = os.path.split(os.path.split(filename)[0])[1]
    inst = os.path.splitext(os.path.basename(filename))[0]
    inst = os.path.join(diry, inst)

    stats[inst] = {}
    stats[inst]['status'] = True
    stats[inst]['mempeak'] = '0'

    # parsing the output
    for line in lines:
        line = line.strip()

        if line.startswith('c solving time'):
            stats[inst]['rtime'] = float(line.split(': ')[1])
        elif line.startswith('c cost:') and 'len' in line:
            words = line.split()
            stats[inst]['len'] = int(words[2])
            stats[inst]['gas'] = int(words[4])
            stats[inst]['size'] = int(words[6])
        elif line.startswith('c mlen:'):
            stats[inst]['pub'] = int(line.split(';')[0].split()[2])
            stats[inst]['sub'] = int(line.split(';')[1].split()[1])

    if 'rtime' not in stats[inst] or 'len' not in stats[inst]:
        stats[inst]['status'] = False


#
#==============================================================================
if __name__ == '__main__':
    if os.path.exists('stats'):
        shutil.rmtree('stats')
    os.mkdir('stats')

    # for path, dirs, files in os.walk('logs'):
    #     print(path, dirs)
    confs = glob.glob('{0}/{1}'.format('logs', '*'))

    for conf in confs:
        print('processing configuration', conf)
        # reading the preamble
        with open(os.path.join(conf, 'descr.json'), 'r') as fp:
            preamble = json.load(fp)

        # collecting the stats
        stats = {}
        cid = os.path.basename(conf)

        for family in families:
            insts = glob.glob(os.path.join(conf, family, '*.out'))

            for inst in insts:
                process_inst(inst, stats)

        # dumping the stats
        with open('stats/{0}.json'.format(cid), 'w') as fp:
            descr = {'preamble': preamble, 'stats': stats}
            json.dump(descr, fp, indent=4, separators=(',', ': '))
            print('', file=fp)
