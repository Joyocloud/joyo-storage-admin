#!/usr/bin/env python3
# encoding: utf-8
import sys, os, json, subprocess

def getstatusoutput(cmd, decode=True):
    p = subprocess.Popen([cmd], stdout=subprocess.PIPE,stderr=subprocess.PIPE, shell=True)
    stdout, stderr = p.communicate()
    if p.returncode:
        if decode:
            stderr = stderr.decode(encoding='utf-8')
        return p.returncode, stderr
    else:
        if decode:
            stdout = stdout.decode(encoding='utf-8')
        return p.returncode, stdout

def main(argv):
    cmd = 'deploy probe all --format json'
    status, output = getstatusoutput(cmd)
    if status:
        print("Error run: deploy probe all")
        exit(1)

    result = json.loads(output)
    if 'Success' not in result:
        print("Not Success run: deploy probe all")
        exit(1)

    if 'line-dict' not in result['Success']:
        print("Not Result run: deploy probe all")
        exit(1)

    IDs = []
    for line in result['Success']['line-dict']:
        if line['changed'] and line['ID']:
            IDs.append(line['ID'])
            print(line)

    if not IDs:
        print("Not need to update")
        exit(0)

    cmd = 'deploy list id -n {}'.format(','.join(IDs))
    os.system(cmd)

if __name__ == "__main__":
   main(sys.argv[1:])
