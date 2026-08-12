#!/usr/bin/env python3

import json
import os
import sys
import traceback
from typing import Any, Dict
sys.path.append(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import itertools

def split_ops(words):
    split_words = words.split()
    ops = []
#    print(split_words)
    while len(split_words) > 0:
        op = split_words.pop(0)
        if "PUSH" not in op:
            ops.append(op)
        elif "[" in split_words[0] or "data" in split_words[0]:
            op += " " + split_words.pop(0)
            ops.append(op)
        else:
            ops.append(op)
#    print(ops)
    return ops

def get_ops_map(instructions,op):
    res = {}
    for ins in instructions:
        if ins['disasm'] == op:
            res[ins['outpt_sk'][0]] = ins['id']
    return res

def get_ops_id(instructions,op):
    res = []
    for ins in instructions:
        if ins['disasm'] == op:
            res += [ins['id']]
    return res

def get_deps(e,instr_map,op):
    if e not in instr_map: []
    else:
        if instr_map[e]['disasm'] == op:
            return [instr_map[e]['outpt_sk'][0]]
        else:
            l = []
            for v in instr_map[e]['inpt_sk']:
                l += get_deps(v,instr_map,op)
            return l

class SMS:

    def __init__(self, json_format):
        self._bs = json_format['max_sk_sz']
        self._user_instr = json_format['user_instrs']
        self._b0 = json_format["init_progr_len"]
        self._initial_stack = json_format['src_ws']
        self._final_stack = json_format['tgt_ws']
        self._variables = json_format['vars']
        self._current_cost = json_format['current_cost']
        self._mem_sto_order = json_format['memory_dependences']+json_format['storage_dependences']
        self._original_instrs = json_format['original_instrs']
        self._disasm_instr_map = {}
        for ins in self._user_instr:
            if ins['disasm'] not in self._disasm_instr_map:
                self._disasm_instr_map[ins['disasm']] = [ins]
            else:
                self._disasm_instr_map[ins['disasm']] += [ins]
        self._var_instr_map = {}
        for ins in self._user_instr:
            if len(ins['outpt_sk']) == 1:
                self._var_instr_map[ins['outpt_sk'][0]] = ins
        self._opid_instr_map = {}
        for ins in self._user_instr:
            self._opid_instr_map[ins['id']] = ins
        self._opid_times_used = {}
        for o in self._opid_instr_map:
            if len(self._opid_instr_map[o]['outpt_sk']) == 0:
                self._opid_times_used[o] = 1
            else:
                assert(len(self._opid_instr_map[o]['outpt_sk']) == 1)
                out = self._opid_instr_map[o]['outpt_sk'][0]
                n = self._final_stack.count(out)
                for ins in self._user_instr:
                    if out in ins['inpt_sk']:
                        n += 1
                self._opid_times_used[o] = n

    def meets_order(self,opid,opsid):
        for p in self._mem_sto_order:
            if p[0] == opid and p[1] in opsid:
                return False
            if p[1] == opid and p[0] not in opsid:
                return False
        return True
                
    def generate_code(self,stack,ops):
        cstack = stack.copy()
        opcodes = ops.copy()
        opsid = []
        while opcodes != []:
            op = opcodes.pop(0)
            if 'ADDRESS' in op:
                if op not in self._disasm_instr_map or len(self._disasm_instr_map[op]) != 1:
                    print(op)
                    assert(False)
                i = self._disasm_instr_map[op][0]
                if len(i['inpt_sk']) != 0:
                    print(op)
                    assert(False)                    
                cstack = i['outpt_sk'] + cstack[len(i['inpt_sk']):]
                opsid += [i['id']]
#                print(opsid[-1], cstack)
            elif 'PUSH' in op and 'PUSHSIZE' not in op:
                if 'tag' not in op:
                    arg = int(opcodes.pop(0),16)
                else:
                    arg = int(opcodes.pop(0))
                if op not in self._disasm_instr_map:
                    print(op)
                    assert(False)
                ins = self._disasm_instr_map[op]
                for i in ins:
                    if arg == i['value'][0]:
                        cstack = [i['outpt_sk'][0]] + cstack
                        opsid += [i['id']]
#                        print(opsid[-1], cstack)
                        break
                else:
                    if opcodes[0] == 'POP':
                        opcodes.pop(0)
                    else:
                        print(op,arg)
#                        print(op,ins)
                        assert(False)
            elif 'POP' in op:
                cstack.pop(0)
                opsid += [op]
#                print(op, cstack)
            elif 'SWAP' in op:
                pos = int(op[4:])
                cstack = [cstack[pos]] + cstack[1:pos] + [cstack[0]] + cstack[pos+1:]
                opsid += [op]
#                print(op, cstack)
            elif 'DUP' in op:
                pos = int(op[3:])
                cstack = [cstack[pos-1]] + cstack
                if cstack[0] in self._var_instr_map and self.small_zeroary(cstack[0]):
#                    print(op, cstack, self._var_instr_map[cstack[0]])
                    opsid += [self._var_instr_map[cstack[0]]['id']]
                else:
                    opsid += [op]
#                print(op, cstack)
            else:
                if op not in self._disasm_instr_map:
                    print(op)
                    assert(False)
                ins = self._disasm_instr_map[op]
                for i in ins:
#                    print(cstack[:len(i['inpt_sk'])],i['inpt_sk'])
                    if cstack[:len(i['inpt_sk'])] == i['inpt_sk']:
                        if self.meets_order(i['id'],opsid):
                            cstack = i['outpt_sk'] + cstack[len(i['inpt_sk']):]
                            opsid += [i['id']]
#                            print(opsid[-1], cstack)
                            pins = i
                            break
                else:
                    print(op)
#                    print(op,ins)
                    assert(False)
                if pins['commutative']:
                    last = len(opsid)-1
                    if 'DUP' in opsid[last-1] and self.small_zeroary(pins['inpt_sk'][1]) and 'SWAP' not in opsid[last-1]:
                        pos = int(opsid[last-1][3:])
                        opsid[last-1] = opsid[last-2]
                        opsid[last-2] = 'DUP'+str(int(pos-1))
                        print('DUP swapped')
                    elif 'SWAP' in opsid[last-1] and self.small_zeroary(pins['inpt_sk'][1]) and 'SWAP' not in opsid[last-1]:
                        pos = int(opsid[last-1][4:])
                        opsid[last-1] = opsid[last-2]
                        opsid[last-2] = 'SWAP'+str(int(pos-1))
                        print('SWAP swapped')
        if cstack != self._final_stack:
            print(cstack,self._final_stack)
            assert(False)
        return opsid

    def small_zeroary(self,op):
#        print(op, op in self._var_instr_map,len(self._var_instr_map[op]['inpt_sk']) == 0, self._var_instr_map[op]['size']<=2)
        return op in self._var_instr_map and len(self._var_instr_map[op]['inpt_sk']) == 0 and self._var_instr_map[op]['size'] <= 2

    def correct(self,l):
        for i in range(len(l)):
            if l[i] in self._opid_instr_map:
                if len(self._opid_instr_map[l[i]]['outpt_sk']) == 1:
                    v = self._opid_instr_map[l[i]]['outpt_sk'][0]
                else:
                    v = ""
                if len(self._opid_instr_map[l[i]]['inpt_sk']) >= 1 or not self.small_zeroary(v):
                    if l.count(l[i]) > 1:
#                        print("Cas1:",l[i])
                        return False
                if len(self._opid_instr_map[l[i]]['inpt_sk']) == 1:
                    arg1 = self._opid_instr_map[l[i]]['inpt_sk'][0]
                    if arg1 in self._var_instr_map:
                        assert(i > 0)
                        o1 = self._var_instr_map[arg1]['id']
                        if self._opid_times_used[o1] == 1 and l[i-1] != o1:
#                            print("Cas2",l[i])
                            return False
                        if self.small_zeroary(arg1) and l[i-1] != o1:
#                            print("Cas3",l[i])
                            return False
                elif len(self._opid_instr_map[l[i]]['inpt_sk']) == 2:
#                    print(l[i])
                    arg1 = self._opid_instr_map[l[i]]['inpt_sk'][0]
                    arg2 = self._opid_instr_map[l[i]]['inpt_sk'][1]
#                    print(l[i],arg1,arg2)
                    if arg1 in self._var_instr_map:
                        o1 = self._var_instr_map[arg1]['id']
                    else:
                        o1 = ""
                    if arg2 in self._var_instr_map:
                        o2 = self._var_instr_map[arg2]['id']
                    else:
                        o2 = ""
                    if self._opid_instr_map[l[i]]['commutative']:
#                        print('commutative')
                        if o1 != "" and o2 != "":
                            assert(i > 1)
                            if self._opid_times_used[o1] == 1 and self._opid_times_used[o2] == 1:
                                if l[i-1] != o1 and l[i-1] != o2:
#                                print("Cas4",l[i])
                                    return False
                        if o1 != "" and self.small_zeroary(arg1):
                            if l[i-1] != o1:
#                                print("Cas5",l[i])
                                return False
                            if o2 != "" and self.small_zeroary(arg2):
                                if l[i-2] != o2:
#                                print("Cas6",l[i])
                                    return False
                        elif o2 != "" and self.small_zeroary(arg2):
                            if l[i-1] != o2:
#                                print("Cas7",l[i])
                                return False
                    else:
                        if o1 != "" and self.small_zeroary(arg1):
                            if l[i-1] != o1:
#                                print("Cas8",l[i])
                                return False
                            if o2 != "" and (self.small_zeroary(arg2) or self._opid_times_used[o2] == 1):
                                if l[i-2] != o2:
#                                print("Cas9",l[i])
                                    return False
                        elif o1 != "" and self._opid_times_used[o1] == 1:
                            if l[i-1] != o1:
#                                print("Cas10",l[i])
                                return False
        return True


def generate_ids_for_initial_seq(json_data: Dict[str, Any]) -> Dict[str, Any]:
    new_json_data = json_data.copy()
    try:
        mySMS = SMS(new_json_data.copy())
        opcodes = split_ops(mySMS._original_instrs)
        opcodesid = mySMS.generate_code(mySMS._initial_stack, opcodes)
        #        print(mySMS._disasm_instr_map)
        #        print(opcodesid)
        if len(opcodesid) <= mySMS._b0:
            if mySMS.correct(opcodesid):
                new_json_data["original_code_with_ids"] = opcodesid
            else:
                print("Initial solution cannot be passed")
        else:
            print("Too long", len(opcodesid), mySMS._b0)

    except AssertionError:
        #        _, _, tb = sys.exc_info()
        #        traceback.print_tb(tb)
        print("ERROR")

    return new_json_data


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        json_data = json.load(f)

    name = sys.argv[1]
    if '/' in name:
        p = len(name)-1-list(reversed(name)).index('/')
        name = name[p+1:]

    final_json = generate_ids_for_initial_seq(json_data)
    json_result = json.dumps(final_json)
    if len(sys.argv) > 2:
        output_name = sys.argv[2] + "/" + name
        with open(output_name,'w') as fw:
            fw.write(json_result)
    else:
        print(json_result)
