#!/usr/bin/env python3
# encoding: utf-8
import argparse
import sys
import os
import requests, json

hcideployurl = os.environ.get("HCIDEPLOY_ADDR")
ip = hcideployurl
if not ip or ip == ':8000':
    ip = '127.0.0.1:8000'

def checkargs(args):
    if args.number and (args.subcmd != 'osdnum' and args.subcmd != 'svcid' and args.subcmd != 'osdid' and args.subcmd != 'asyncdata' and args.subcmd != 'logs' and args.subcmd != 'id' ) :
        print("number parameter is only for osdnum, svcid, osdid, now is {}".format(args.subcmd))
        exit(1)
    if args.addon and (args.subcmd != 'mon' and args.subcmd != 'zbxs' and args.subcmd != 'osd' and args.subcmd != 'zaposd' and args.subcmd != 'logs') :
        print("addon parameter is only for mon, zbxs, zbxc, osd, now is {}".format(args.subcmd))
        exit(1)

def probeprocess(args):
    url = 'http://' + ip + '/probe/' + args.subcmd
    params = {'servers': args.servers,'number': args.number,'addon': args.addon, 'concise':args.concise}
    checkargs(args)
    r = requests.get(url=url,params=params)
    if args.concise:
        if r.status_code == 200:
            result = json.loads(r.text)
            if args.format == 'all':
                print(result['All'])
            elif args.format == 'ok':
                print(result['OK'])
            elif args.format == 'exit':
                print(result['Exited'])
            else:
                print(r.text)
        else:
            print(0)
    else:
        print(r.status_code)
        print(r.text)


def main(argv):
    parser = argparse.ArgumentParser()

    subparsers = parser.add_subparsers(help='commands')
    probe_parser = subparsers.add_parser('probe', help='probe the status')
    probe_parser.add_argument('subcmd', action='store', help='subcommand is ntps, nptc, etcd, mon, mds, rgw, zbxs, zbxc, nfs, client, osd, osdnum, svcid, osdid, hosts, svc, all')
    probe_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    probe_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    probe_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    probe_parser.add_argument("-c", "--concise", help="extra parameter for osd operaton", action="store_true")
    probe_parser.add_argument("-f", "--format", help="extra parameter for osd operaton")
    probe_parser.set_defaults(func=probeprocess)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
   main(sys.argv[1:])

