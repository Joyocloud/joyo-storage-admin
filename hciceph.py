#!/usr/bin/env python3
import argparse, json, yaml
import sys, os
import logging
from library import hcicom
from library.hcicom import logger, logger2
from library import hcimodule

def resultview(args, result):
    if args.format == 'json':
        print(json.dumps(result))
    elif args.format == 'json-pretty':
        print(json.dumps(result, indent=4))
    elif args.format == 'yaml':
        print(yaml.dump(result))
    else:
        hcicom.resultview(result)

def initprocess(args):
    result, status = hcimodule.initprocess(args)
    resultview(args, result)
    exit(status)

def prepareprocess(args):
    result, status = hcimodule.checkprocess(args)
    resultview(args, result)
    exit(status)

def dbprocess(args):
    if ((args.subcmd == 'set' or args.subcmd == 'get') and args.subcmd2 != 'config') or \
        (args.subcmd != 'set' and args.subcmd != 'get' and args.subcmd2 == 'config'):
        logger.error("db set operation is only for config globaldata")
        exit(1)
    if ((args.subcmd == 'addimport' or args.subcmd == 'delimport') and args.subcmd2 != 'any') or \
        (args.subcmd != 'addimport' and args.subcmd != 'delimport' and args.subcmd2 == 'any'):
        logger.error("add and del import only support any for subcmd2")
        exit(1)
    result, status = hcimodule.dbprocess(args)
    resultview(args, result)
    exit(status)

def checkargs(args):
    if args.number and (args.subcmd != 'osdnum' and args.subcmd != 'svcid' and args.subcmd != 'osdid' and \
       args.subcmd != 'asyncdata' and args.subcmd != 'logs' and args.subcmd != 'id' and \
       args.subcmd != 'unasyncdata' and args.subcmd != 'refreshinfo' and \
       args.subcmd != 'rdisknum' and args.subcmd != 'rdiskid')  :
        logger.error("number parameter is only for osdnum, svcid, osdid, now is {}".format(args.subcmd))
        exit(1)
    if args.addon and (args.subcmd != 'mon' and args.subcmd != 'zbxs' and args.subcmd != 'osd' and \
       args.subcmd != 'zaposd' and args.subcmd != 'logs' and args.subcmd != 'refreshinfo') :
        logger.error("addon parameter is only for mon, zbxs, osd, now is {}".format(args.subcmd))
        exit(1)
    if args.servers and (args.subcmd == 'osdnum' or args.subcmd == 'svcid' or args.subcmd == 'osdid' or \
       args.subcmd == 'id' or args.subcmd == 'rdisknum' or args.subcmd == 'rdiskid')  :
        logger.error("servers parameter is not for osdnum, svcid, osdid, id, rdisknum, rdiskid now is {}".format(args.subcmd))
        exit(1)

def listprocess(args):
    checkargs(args)

    notImageCmd = ['auth', 'lock', 'isglobal', 'asyncdata', 'asyncglobal', 'unasyncdata',
                   'asyncstatus', 'refreshinfo', 'rdisk', 'rdiskid', 'rdisknum']
    if args.image and args.subcmd in notImageCmd:
        logger.error("image parameter is not for {}".format(args.subcmd))
        exit(1)

    result, status = hcimodule.listprocess(args)
    resultview(args, result)
    exit(status)

def probeprocess(args):
    checkargs(args)
    result, status = hcimodule.probeprocess(args)
    resultview(args, result)
    exit(status)

def logsprocess(args):
    checkargs(args)
    result = hcimodule.logsprocess(args)
    hcicom.resultview(result)
    #resultview(args, result)
    exit()

def startprocess(args):
    checkargs(args)
    result, status = hcimodule.startprocess(args)
    resultview(args, result)
    exit(status)

def stopprocess(args):
    args.quick=False
    checkargs(args)
    result, status = hcimodule.stopprocess(args)
    resultview(args, result)
    exit(status)

def restartprocess(args):
    args.quick=False
    checkargs(args)
    result, status = hcimodule.restartprocess(args)
    resultview(args, result)
    exit(status)

def deleteprocess(args):
    checkargs(args)
    result, status = hcimodule.deleteprocess(args)
    resultview(args, result)
    exit(status)

def rebuildprocess(args):
    checkargs(args)
    result, status = hcimodule.rebuildprocess(args)
    resultview(args, result)
    exit(status)

def clearprocess(args):
    if (args.subcmd == 'allmon' or args.subcmd == 'alletcd' or args.subcmd == 'etcddata' or args.subcmd == 'alldata') and not args.really_clear:
        logger.error("This operation is very import, the cluster will lost, you should input --really-clear")
        exit(1)

    if args.subcmd == 'zaposd' and args.servers and not args.addon and not args.really_clear:
        logger.error("This operation will zap all osd in host({}), you should input --really-clear".format(args.servers))
        exit(1)

    result, status = hcimodule.clearprocess(args)
    resultview(args, result)
    exit(status)

def runprocess(args):
    if not args.really_run:
        logger.error("This operation is very import, you should input --really-run")
        exit(1)
    result, status = hcimodule.runprocess(args)
    resultview(args, result)
    exit(status)
 
def stopcluster(args):
    if not args.really_stop or not args.really_really_stop:
        logger.error("This operation is very dangerous, you should input --really-stop and --really-really-stop it")
        exit(1)
    args.quick=False
    result, status = hcimodule.stopcluster(args)
    resultview(args, result)
    exit(status)

def delcluster(args):
    if not args.really_delete or not args.really_really_delete:
        logger.error("This operation is very dangerous, you should input --really-delete and --really-really-delete it")
        exit(1)
    result, status = hcimodule.delcluster(args)
    resultview(args, result)
    exit(1)

def toolsprocess(args):
    if args.number and args.subcmd != 'mvosd' :
        logger.error("number parameter is only for mvosd, now is {}".format(args.subcmd))
        exit(1)

    if args.subcmd == 'mvosd':
        if not args.number or not args.servers:
            logger.error("number and servers parameter is needed for mvosd")
            exit(1)

    if args.subcmd == 'saveimages' and not args.servers:
        logger.error("servers parameter must be in saveimages")
        logger.error("Format: deploy tools saveiamges -s hostname")
        exit(1)

    result, status = hcimodule.toolsprocess(args)
    resultview(args, result)
    exit(1)

def dashprocess(args):
    result, status = hcimodule.dashprocess(args)
    resultview(args, result)
    exit(1)

def main(argv):
    parser = argparse.ArgumentParser(description='deploy program for hciceph', add_help=True)

    group = parser.add_mutually_exclusive_group()
    group.add_argument("-v", "--verbose", action="count", default=0,
                    help="increase output verbosity")
    group.add_argument("-q", "--quiet", help="display short message",
                    action="store_true")
    parser.add_argument("-d", "--debug", action="store_true", help="display exit trace")

    subparsers = parser.add_subparsers(help='commands')
    init_parser = subparsers.add_parser('init', help='Init hciceph system')
    init_parser.add_argument('subcmd', action='store', help='subcommand for init',
                            choices=['checkssh', 'setssh', 'initdb', 'oldinitdb', 'outhost', 'collectauth', \
                                     'writeauth', 'dumpdb', 'checkyml', 'cephdefaults', 'update-config', 'first'])
    init_parser.add_argument("-i", "--infile", default="/hciceph/data/config.yml", help="config input file")
    init_parser.add_argument("-M", "--mode", choices=['all', 'main', 'osd'], default='all', help="mode initdb for all, main, osd")
    init_parser.add_argument("-A", "--authfile", default="/hciceph/data/hcicephauth.crt", help="auth file for hciceph cluster")
    init_parser.add_argument("-o", "--outfile", help="output file for collectauth or outhost and dumpdb")
    init_parser.add_argument("-m", "--dumpmode", choices=['list', 'yaml', 'dict'], default='yaml', help="dumpfile mode list, yaml or dict")
    init_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    init_parser.add_argument('-p', '--password', help='password for setssh operation')
    init_parser.add_argument('--cluster', help='cluster name for init first operation')
    init_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    init_parser.set_defaults(func=initprocess)

    prepare_parser = subparsers.add_parser('prepare', help='Prepare some work for system')
    prepare_parser.add_argument('subcmd', action='store', help='subcommand for prepare',
                choices=['checkssh', 'setssh', 'checknet', 'hostinfo', 'checkdocker', 'checkpython', 'checkimage', 'hosts', 'all', 'hostsysinfo', 'hostdiskinfo'])
    prepare_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    prepare_parser.add_argument('-p', '--password', help='password for setssh operation')
    prepare_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    prepare_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    prepare_parser.set_defaults(func=prepareprocess)

    db_parser = subparsers.add_parser('db', help='list the database info')
    db_parser.add_argument('subcmd', action='store', help='subcommand for list function',
                            choices=['list', 'add', 'del', 'addimport', 'delimport', 'set', 'get', 'getID', 'isolate', 'delisolate', 'node', 'setmin'])
    db_parser.add_argument('subcmd2', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hosts, svc, all, status, set/get(config), addimport/delimport(any), isolate(get, add, remove, clear), delisolate((host,all), node(list)')
    db_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    db_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    db_parser.add_argument('-a', '--addon', help='extra parameter for add and del operaton, or for set and get config')
    db_parser.add_argument('-i', '--infile', help='import file for add and del database')
    db_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    db_parser.set_defaults(func=dbprocess)

    list_parser = subparsers.add_parser('list', help='list the container status')
    list_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hosts, svc, all, auth, lock, isglobal, asyncdata, asyncglobal, unasyncdata, asyncstatus, refreshinfo, rdisk, rdiskid, rdisknum')
    list_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    list_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    list_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton and refreshinfo(svcconfig, osdconfig, check, svcmgr, osdmgr, asyncp, lock, all)')
    list_parser.add_argument("--image", action="store_true", help="extra parameter for view image version info")
    list_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    list_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    list_parser.set_defaults(func=listprocess)

    probe_parser = subparsers.add_parser('probe', help='probe the container status')
    probe_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, svcid, osdid, hosts, svc, all, cluster-health, osdtree, etcd-health, svcurl')
    probe_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    probe_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    probe_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    probe_parser.add_argument("-c", "--concise", help="extra parameter for osd operaton", action="store_true")
    probe_parser.add_argument("--updatedb", action="store_true", help="update database it")
    probe_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    probe_parser.set_defaults(func=probeprocess)

    logs_parser = subparsers.add_parser('logs', help='view the logs only, for one container')
    logs_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hcilog')
    logs_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    logs_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    logs_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    logs_parser.add_argument('-f', '--follow', action="store_true", help='like tail -f mode')
    #logs_parser.add_argument('-l', '--linenum', help='like tail -f mode')
    logs_parser.set_defaults(func=logsprocess)

    start_parser = subparsers.add_parser('start', help='start the service and container')
    start_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hosts')
    start_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    start_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    start_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    start_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    start_parser.add_argument("--custom", help="custom command for this hcitype container, value=watch, repairosd")
    start_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    start_parser.set_defaults(func=startprocess)

    stop_parser = subparsers.add_parser('stop', help='stop the service and container')
    stop_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana,  prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hosts')
    stop_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    stop_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    stop_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    #stop_parser.add_argument("--quick", action="store_true", help="confirm it")
    stop_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    stop_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    stop_parser.set_defaults(func=stopprocess)

    restart_parser = subparsers.add_parser('restart', help='restart the service and container')
    restart_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hosts')
    restart_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    restart_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    restart_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    #restart_parser.add_argument("--quick", action="store_true", help="confirm it")
    restart_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    restart_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    restart_parser.set_defaults(func=restartprocess)

    delete_parser = subparsers.add_parser('delete', help='delete the service and container')
    delete_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafan, igw, tgt, nfs, vip, client, cclient, osd, osdnum, id, svcid, osdid, hosts')
    delete_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    delete_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    delete_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    delete_parser.add_argument("-f", "--force", help="delete the data force", action="store_true")
    delete_parser.add_argument("-z", "--zaposd", help="zap the osd disk or journal", action="store_true")
    delete_parser.add_argument("-r", "--rmosdnum", help="remove osdnum where delete osd", action="store_true")
    delete_parser.add_argument("--quick", action="store_true", help="confirm it")
    delete_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    delete_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    delete_parser.set_defaults(func=deleteprocess)

    rebuild_parser = subparsers.add_parser('rebuild', help='rebuild the service and container')
    rebuild_parser.add_argument('subcmd', action='store', help='subcommand is ntps, ntpc, etcd, mon, mgr, mds, rgw, zbxs, zbxc, grafana, prom, igw, tgt, nfs, vip, client, cclient, osd, id, svcid, osdid, hosts')
    rebuild_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    rebuild_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    rebuild_parser.add_argument('-n', '--number', help='extra parameter for osdnum operaton')
    rebuild_parser.add_argument("-f", "--force", help="delete the data force", action="store_true")
    rebuild_parser.add_argument("-z", "--zaposd", help="zap the osd disk or journal", action="store_true")
    rebuild_parser.add_argument("--quick", action="store_true", help="confirm it")
    rebuild_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    rebuild_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    rebuild_parser.set_defaults(func=rebuildprocess)

    clear_parser = subparsers.add_parser('clear', help='clear some config and system data')
    clear_parser.add_argument('subcmd', action='store', help='subcommand for clear data', \
                    choices=['zaposd', 'zaposdid', 'alletcd', 'allmon', 'mdspool', 'rgwpool', 'etcddata', 'alldata', \
                             'auth', 'lock', 'pid', 'asyncdata'])
    clear_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    clear_parser.add_argument('-a', '--addon', help='extra parameter for osd operaton')
    clear_parser.add_argument('-m', '--mode', choices=['advance', 'PID', 'ID', 'global', 'all'], \
                              help='mode={advance} is for zaposd \
                                    mode={all, ID, PID, global} is for lock and pid')
    clear_parser.add_argument('-n', '--number', help='parameter for zaposdid or \
                                extra parameter for mode=ID, mode=PID operaton')
    clear_parser.add_argument("-l", "--level", choices=['safe', 'break', 'kill'], default='safe', \
                              help="level=None, safe, break, kill")
    clear_parser.add_argument("--really-clear", action="store_true", help="confirm it")
    clear_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    clear_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    clear_parser.set_defaults(func=clearprocess)

    run_parser = subparsers.add_parser('run', help='create or start all service and container')
    #run_parser.add_argument("-f", "--file", help="layout file")
    run_parser.add_argument("--really-run", action="store_true", help="confirm it")
    run_parser.add_argument("--skip", action="store_true", help="skip prepare work")
    run_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    run_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    run_parser.set_defaults(func=runprocess)

    stopc_parser = subparsers.add_parser('stopcluster', help='stop all service and container')
    stopc_parser.add_argument("--really-stop", action="store_true", help="confirm it")
    stopc_parser.add_argument("--really-really-stop", action="store_true", help="confirm it")
    #stopc_parser.add_argument("--quick", action="store_true", help="confirm it")
    stopc_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    stopc_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    stopc_parser.set_defaults(func=stopcluster)

    del_parser = subparsers.add_parser('delcluster', help='delete cluster and destroy all data')
    del_parser.add_argument("-c", "--cleardb", action="store_true", help="clear db")
    del_parser.add_argument("-z", "--zaposd", help="zap the osd disk or journal", action="store_true")
    del_parser.add_argument("-f", "--force", help="delete etcd and mon force", action="store_true")
    del_parser.add_argument("--really-delete", action="store_true", help="confirm it")
    del_parser.add_argument("--really-really-delete", action="store_true", help="confirm it")
    del_parser.add_argument("--quick", action="store_true", help="confirm it")
    del_parser.add_argument("--alldata", action="store_true", help="confirm it")
    del_parser.add_argument("--asyncp", action="store_true", help="confirm it")
    del_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    del_parser.set_defaults(func=delcluster)

    tools_parser = subparsers.add_parser('tools', help='tools function')
    tools_parser.add_argument('subcmd', action='store', help='subcommand is for some advance func', \
                       choices=['initinfo', 'svclist', 'setetcdmember', 'setmonmember', 'mvosd', 'display-etcd', \
                                'backup-etcd', 'restore-etcd', 'reform-dbdata', 'reform-etcddata', 'backup', \
                                'backupdb', 'synctime', 'saveimages', 'igwinit', 'igwconfig', 'igwbatch', 'igwview'])
    tools_parser.add_argument('-s', '--servers', help='hostname or hostlist or all')
    tools_parser.add_argument('-n', '--number', help='extra parameter for mvosd operate, this for osdid')
    tools_parser.add_argument('-i', '--infile', help='import file for igwbatch')
    tools_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    tools_parser.set_defaults(func=toolsprocess)

    dash_parser = subparsers.add_parser('dash', help='dash func')
    dash_parser.add_argument('subcmd', action='store', help='subcommand is for some dashboard func', \
                       choices=['init', 'start', 'stop', 'status', 'initrgw', 'initnfs', \
                                'initigw', 'initall'])
    dash_parser.add_argument('-u', '--user', help='username for some operation')
    dash_parser.add_argument('-p', '--passwd', help='password')
    dash_parser.add_argument('-s', '--server', help='hostname for grafana')
    dash_parser.add_argument('--view', help='not really run, only view runcmd', action="store_true")
    dash_parser.add_argument('--format', help='output format', default='text', choices=['text','json','json-pretty', 'yaml'])
    dash_parser.add_argument("-f", "--force", help="force to reinit again or force to igw anything", action="store_true")
    dash_parser.set_defaults(func=dashprocess)

    #cluster_parser = subparsers.add_parser('tools', help='tools function')
    #cluster_parser.add_argument('subcmd', action='store', help='subcommand is switch,current', \
    #                           choices=['list_cluster', 'switch_cluster', 'clear_current_cluster'])
    #cluster_parser.add_argument("-c", "--cluster", help="cluster name")
    #cluster_parser.add_argument("--really-delete", action="store_true", help="confirm it")
    #cluster_parser.add_argument("--really-really-delete", action="store_true", help="confirm it")
    #cluster_parser.set_defaults(func=clusterprocess)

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


