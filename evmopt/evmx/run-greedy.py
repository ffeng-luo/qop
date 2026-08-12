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
import subprocess
import sys

# flags = [ ['-b', ''], ['-C', ''], ['-f', ''], ['-p', ''], ['-P', ''] ]
# flags = [ ['-T', ''], ['-L', ''], ['-C', ''] ]
flags = []

apps = [
        # '-vvv -o len -a sat -b -B -C -f -L -N -p -P -T',
        '-vvv -o len -a sat -A',
        '-i -vvv -o len -a sat -A',
        # '-vvv -o len -a rc2 -1 -N -b -f -p -P'
]

combs = [
        # '-e pw -s m22',
        # '-e seqc -s m22',
        # '-e cardn -s m22',
        # '-e bw -s m22',
        # '-e tot -s m22',
        # '-e kmtot -s m22',
        '-e pw -s g3',
        # '-e seqc -s g3',
        # '-e cardn -s g3',
        # '-e bw -s g3',
        # '-e tot -s g3',
        # '-e kmtot -s g3',
        # '-e native -s mc',
        '-e native -s gc3'
        ]

#
#==============================================================================
families = [
        'greedy_additional-examples',
        'greedy_simple_examples',
        'greedy_simple_examples_with_tag',
        'greedy_store_examples',
        'greedy_store_examples_with_tag',
        ]


#
#==============================================================================
if __name__ == '__main__':
    # if os.path.exists('logs'):
    #     shutil.rmtree('logs')

    if not os.path.exists('logs'):
        os.mkdir('logs')

    conf = 0
    for app in apps:
        for fs in itertools.product(*flags):
            fs = ' '.join(filter(lambda v: v != '', fs))
            for pair in combs:
                conf += 1

                if not os.path.exists('logs/{0}'.format(conf)):
                    os.mkdir('logs/{0}'.format(conf))

                cmd = ' '.join(['evmx.py', app, fs, pair])
                if not os.path.exists('logs/{0}/greedy/'.format(conf)):
                    os.mkdir('logs/{0}/greedy'.format(conf))

                descr = {
                    'prog_args':  ' '.join([app, fs, pair]),
                    'prog_alias': 'conf{0}'.format(conf),
                    'benchmark': 'all',
                    'program': 'conf{0}'.format(conf),
                    'runsolver_args': '',
                    'file_ext': [ '.json' ]
                }

                with open('logs/{0}/descr.json'.format(conf), 'w') as fp:
                    json.dump(descr, fp, indent=4, separators=(',', ': '))
                    print('', file=fp)

                for family in families:
                    # if os.path.exists(os.path.join('logs', str(conf), family)):
                    #     shutil.rmtree(os.path.join('logs', str(conf), family))
                    if not os.path.exists(os.path.join('logs', str(conf), 'greedy', family)):
                        os.mkdir(os.path.join('logs', str(conf), 'greedy', family))

                    for path, dirs, files in os.walk('../json/greedy/{0}/'.format(family)):
                        insts = glob.glob('{0}/{1}'.format(path, '*.json'))

                    for inst in insts:
                        out = os.path.splitext(os.path.basename(inst))[0]
                        # print(conf, inst, family, out)

                        os.system('ulimit -t 120 && {0} {1} 1> logs/{2}/greedy/{3}/{4}.out 2> logs/{2}/greedy/{3}/{4}.err'.format(cmd, inst, conf, family, out))
