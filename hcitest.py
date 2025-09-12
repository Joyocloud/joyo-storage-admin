#!/usr/bin/env python3
import argparse
import sys, os
import logging
from library import hcicom
from library.hcicom import logger
from library import hcitestlib

def netprocess(args):
    result, status = hcitestlib.netprocess(args)
    print(result)
    sys.exit(status)

def ddprocess(args):
    result, status = hcitestlib.ddprocess(args)
    print(result)
    sys.exit(status)

def fioprocess(args):
    result, status = hcitestlib.fioprocess(args)
    print(result)
    sys.exit(status)

def radosprocess(args):
    result, status = hcitestlib.radosprocess(args)
    print(result)
    sys.exit(status)

def rbdprocess(args):
    result, status = hcitestlib.rbdprocess(args)
    print(result)
    sys.exit(status)

def cleanprocess(args):
    result, status = hcitestlib.cleanprocess(args)
    print(result)
    sys.exit(0)

def main(argv):
    parser = argparse.ArgumentParser(description='hcitest program for hcitest', add_help=True)

    parser.add_argument("-v", "--verbose", action="count", default=0,
                    help="increase output verbosity")

    subparsers = parser.add_subparsers(help='commands')

    net_parser = subparsers.add_parser('net', help='net test for hciceph system')
    net_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    net_parser.add_argument('-t', '--runtime', help='runtime for run')
    net_parser.set_defaults(func=netprocess)

    dd_parser = subparsers.add_parser('dd', help='dd test for hciceph system')
    dd_parser.add_argument('subcmd', action='store', help='subcommand for dd test', choices=['swrite', 'sread', 'lwrite', 'lread'])
    dd_parser.add_argument("-n", "--osdids", help="osdids for database")
    dd_parser.add_argument("-b", "--blocksize", help="blocksize for dd")
    dd_parser.add_argument("-c", "--count", help="count for dd")
    dd_parser.set_defaults(func=ddprocess)

    fio_parser = subparsers.add_parser('fio', help='fio test for hciceph system')
    fio_parser.add_argument('subcmd', action='store', help='subcommand for fio test', choices=['swrite', 'sread', 'lwrite', 'lread'])
    fio_parser.add_argument("-n", "--osdids", help="osdids for database")
    fio_parser.add_argument("-b", "--blocksize", help="blocksize for fio")
    fio_parser.add_argument("-t", "--runtime", help="runtime for fio")
    fio_parser.add_argument("-d", "--iodepth", help="iodepth for fio")
    fio_parser.add_argument("-j", "--jobs", help="jobs for fio")
    fio_parser.set_defaults(func=fioprocess)

    rados_parser = subparsers.add_parser('rados', help='rados bench test for hciceph system')
    rados_parser.add_argument('subcmd', action='store', help='subcommand for fio test', choices=['small', 'large'])
    rados_parser.add_argument("-p", "--poolname", help="poolname for test")
    rados_parser.add_argument("-b", "--blocksize", help="blocksize for rados bench")
    rados_parser.add_argument("-t", "--runtime", help="runtime for rados bench")
    rados_parser.add_argument("-j", "--jobs", help="jobs for rados bench")
    rados_parser.set_defaults(func=radosprocess)

    rbd_parser = subparsers.add_parser('rbd', help='rbd bench test for hciceph system')
    rbd_parser.add_argument('subcmd', action='store', help='subcommand for fio test', choices=['swrite', 'sread', 'lwrite', 'lread'])
    rbd_parser.add_argument("-i", "--image", help="image for rbd bench", required=True)
    rbd_parser.add_argument("-p", "--poolname", help="poolname for test")
    rbd_parser.add_argument("-b", "--blocksize", help="blocksize for rados bench")
    rbd_parser.add_argument("-a", "--allsize", help="allsize for rbd bench")
    rbd_parser.add_argument("-j", "--jobs", help="jobs for rbd bench")
    rbd_parser.set_defaults(func=rbdprocess)

    clean_parser = subparsers.add_parser('clean', help='client all test data for hciceph system')
    clean_parser.add_argument("-p", "--poolname", help="poolname for clean")
    clean_parser.set_defaults(func=cleanprocess)

    args = parser.parse_args(argv)

    if args.verbose >= 3 :
        TestLog(True)
        logger.setLevel(logging.DEBUG)
    elif args.verbose == 1 or args.verbose == 2 : 
        TestLog()
        logger.setLevel(logging.DEBUG)
    elif args.verbose == 0 :
        TestLog()
        hcicom.SetLog()
    elif args.verbose == -1 :
        TestLog()
        logger.setLevel(logging.WARNING)

    hcicom.ansverbose = args.verbose

    if hasattr(args, 'func'):
        args.func(args)

def TestLog(detail = False):
    logger.setLevel(logging.INFO)

    logfile = '/var/log/hcitest.log'
    fh = logging.FileHandler(logfile, mode='a')
    fh.setLevel(logging.DEBUG)

    formatter = logging.Formatter("%(filename)s[%(lineno)-3d] %(levelname)-7s: %(message)s")
    fh.setFormatter(formatter)

    logger.addHandler(fh)
    filter = logging.Filter('hcilog')
    fh.addFilter(filter)

if __name__ == "__main__":
    if len(sys.argv) == 1:
        pass
    argv = sys.argv[1:]
    if not argv:
        argv = ['-h']
    main(argv)
