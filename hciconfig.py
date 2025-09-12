#!/usr/bin/env python3
import argparse, json, yaml
import sys, logging
from library import hcicom
from library.hcicom import logger, logger2
from library import hciConfigLib

def resultView(args, result):
    if args.format == 'json':
        print(json.dumps(result))
    elif args.format == 'json-pretty':
        print(json.dumps(result, indent=4))
    elif args.format == 'yaml':
        print(yaml.dump(result))
    else:
        hcicom.resultview(result)

def groupProcess(args):
    result, status = hciConfigLib.groupProcess(args)
    resultView(args, result)
    exit(status)

def userProcess(args):
    result, status = hciConfigLib.userProcess(args)
    resultView(args, result)
    exit(status)

def shareDirProcess(args):
    result, status = hciConfigLib.shareDirProcess(args)
    resultView(args, result)
    exit(status)

def main(argv):
    parser = argparse.ArgumentParser(description='deploy program for hciceph', add_help=True)

    group = parser.add_mutually_exclusive_group()
    group.add_argument("-v", "--verbose", action="count", default=0,
                    help="increase output verbosity")
    group.add_argument("-q", "--quiet", help="display short message",
                    action="store_true")
    parser.add_argument("-d", "--debug", action="store_true", help="display exit trace")

    subparsers = parser.add_subparsers(help='commands')

    cmdList = ['create', 'remove', 'set', 'list']
    helpstr = 'subcommand is : ' + ','.join(cmdList)

    user_parser = subparsers.add_parser('user', help='manager user')
    user_parser.add_argument('subcmd', action='store', help=helpstr, choices=cmdList)
    user_parser.add_argument('username', action='store', help='operate for user name', nargs='?')
    user_parser.add_argument('-a', '--addon', help='extra parameter, only for create and set operation, \
                             key is : password, max_sizes, max_files')
    user_parser.add_argument('-k', '--kind', help='user kind for rbd, cephfs and rgw', default='cephfs')
    user_parser.add_argument('--fs', help='set operate for ceph filesystem name', default='cephfs')
    user_parser.add_argument('--format', help='output format', default='text', \
                                choices=['text','json','json-pretty', 'yaml'])
    user_parser.set_defaults(func=userProcess)

    cmdList = ['create', 'remove', 'set', 'list', 'adduser', 'rmuser']
    helpstr = 'subcommand is : ' + ','.join(cmdList)

    shareDir_parser = subparsers.add_parser('shareDir', help='manager shareDir for cephfs')
    shareDir_parser.add_argument('subcmd', action='store', help=helpstr, choices=cmdList)
    shareDir_parser.add_argument('dirname', action='store', help='operate for dir name', nargs='?')
    shareDir_parser.add_argument('-w', '--writeuser', help='auth for write user, @name is for group, \
                                 ALL is for all users, @ALL is for all group')
    shareDir_parser.add_argument('-r', '--readuser', help='auth for readd user, @name is for group, \
                                 ALL is for all users, @ALL is for all group')
    shareDir_parser.add_argument('-a', '--addon', help='extra parameter, only for create and set operation, \
                             key is : filemask, dirmask, browseable, max_sizes, max_files,public,writable')
    shareDir_parser.add_argument('-k', '--kind', help='user kind for rbd, cephfs and rgw', default='cephfs')
    shareDir_parser.add_argument('--fs', help='set operate for ceph filesystem name', default='cephfs')
    shareDir_parser.add_argument('--format', help='output format', default='text', \
                                choices=['text','json','json-pretty', 'yaml'])
    shareDir_parser.set_defaults(func=shareDirProcess)

    group_parser = subparsers.add_parser('group', help='manager group')
    group_parser.add_argument('subcmd', action='store', help=helpstr, choices=cmdList)
    group_parser.add_argument('groupname', action='store', help='operate for group name', nargs='?')
    group_parser.add_argument('-u', '--users', help='add or remove username, ALL is for all users')
    group_parser.add_argument('-k', '--kind', help='user kind for rbd, cephfs and rgw', default='cephfs')
    group_parser.add_argument('--fs', help='set operate for ceph filesystem name', default='cephfs')
    group_parser.add_argument('--format', help='output format', default='text', \
                                choices=['text','json','json-pretty', 'yaml'])
    group_parser.set_defaults(func=groupProcess)

    args = parser.parse_args(argv)

    if args.quiet :
        args.verbose = -1

    if args.verbose >= 3 :
        hcicom.SetLog(True)
        logger.setLevel(logging.DEBUG)
        logger2.setLevel(logging.DEBUG)
    elif args.verbose == 1 or args.verbose == 2 :
        hcicom.SetLog()
        logger.setLevel(logging.DEBUG)
    elif args.verbose == 0 :
        hcicom.SetLog()
    elif args.verbose == -1 :
        logger.setLevel(logging.WARNING)

    hcicom.ansverbose = args.verbose
    hcicom.debugmode = args.debug

    if hasattr(args, 'func'):
        args.func(args)

if __name__ == "__main__":
    if len(sys.argv) == 1:
        pass
    argv = sys.argv[1:]
    if not argv:
        argv = ['-h']
    main(argv)


