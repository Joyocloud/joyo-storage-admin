#!/usr/bin/env python3
import argparse, sys, os, json, subprocess

Verbose    = False
RemoteName    = 'remote'
LocalName   = 'local'

def getHciOpt(kind):
    hciOpt = '-c /etc/ceph/{}.conf --cluster {} --keyring /etc/ceph/{}.client.admin.keyring --id admin'.format(kind, kind, kind)
    return hciOpt

def runCMD(cmd):
    if Verbose:
        print(cmd)

    return os.system(cmd)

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

def runCMD2(cmd):
    if Verbose:
        print(cmd)

    (status, output) = getstatusoutput(cmd)
    return status, output

def oneConfigCeph(etcdHosts, clusterName, kind, isSet):
    endpoint_list = []
    for host in etcdHosts.split(','):
        onepoint = 'http://' + host + ':2379'
        endpoint_list.append(onepoint)

    cmd = 'sed -r "s/@CLUSTER@/' + kind + '/g" /etc/confd/conf.d/ceph.conf.toml.in > /etc/confd/conf.d/ceph.conf.toml'
    runCMD(cmd)

    nodelist=''
    for onenode in endpoint_list:
        nodelist += "-node " + onenode + ' '

    clusterPath = '/ceph-config/' + clusterName
    cmd = 'confd -onetime -backend etcd ' + nodelist + ' -prefix=' + clusterPath + '/ --confdir=/etc/confd/'
    runCMD(cmd)

    keyfile = '/etc/ceph/' + kind + '.client.admin.keyring'
    etcdctlOpts = '--endpoints ' + ','.join(endpoint_list)
    cmd = 'etcdctl ' + etcdctlOpts + ' get ' + clusterPath + '/adminKeyring > ' + keyfile
    runCMD(cmd)

    if isSet:
        hciOpt = getHciOpt(kind)
        cmd = 'ceph ' + hciOpt + ' tell mon.* injectargs --rbd_default_features 125'
        runCMD(cmd)
        cmd = 'ceph ' + hciOpt + ' tell osd.* injectargs --rbd_default_features 125'
        runCMD(cmd)

        cmd = 'etcdctl ' + etcdctlOpts + ' set ' + clusterPath + '/client/rbd_default_features 125'
        runCMD(cmd)

def configCeph(args):
    if (not args.retcd) or (not args.rname) or (not args.letcd) or (not args.lname):
        print("Error : getconf need parameter {} etcd,{} etcd, {} name, {} name".format(RemoteName, LocalName, \
               RemoteName, LocalName))
        print("usage: hcmirror config [-h] [--retcd RETCD] [--letcd LETCD] [--rname RNAME] [--lname LNAME] [--setrbd]")
        sys.exit(1)
    oneConfigCeph(args.retcd, args.rname, RemoteName, args.setrbd)
    print("--------------------------------------------------------------------------------------")
    oneConfigCeph(args.letcd, args.lname, LocalName, args.setrbd)

def oneRunCeph(kind, command):
    hciOpt = getHciOpt(kind)
    if command == ['tree']:
        print("Info : {} run ceph osd tree".format(kind))
        cmd = "ceph " + hciOpt + ' osd tree'
    elif command:
        print("Info : {} run ceph {}".format(kind, ' '.join(command)))
        cmd = "ceph " + hciOpt + ' ' + ' '.join(command)
    else:
        print("Info : {} ceph status".format(kind))
        cmd = "ceph " + hciOpt + ' -s'
    runCMD(cmd)

def runCeph(args):
    if args.kind == 'all':
        oneRunCeph(RemoteName, args.command)
        print("--------------------------------------------------------------------------------------")
        oneRunCeph(LocalName, args.command)
    else:
        oneRunCeph(args.kind, args.command)

def getrbd_json(cmd):
    cmd += ' --format json'
    if Verbose:
        print('\t', cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("Error : *****************************Not Finish the command, stop it****************************")
        print("Error : Find error for run command")
        sys.exit(1)

    return json.loads(output)

def onePoolFunc(kind, command, pool, mode):
    hciOpt = getHciOpt(kind)
    if command == 'enable':
        print("Info : {:6} will ceph {} the {} pool for mode={}".format(kind, command, pool, mode))
        cmd = '/usr/bin/rbd ' + hciOpt + ' mirror pool enable {} {}'.format(pool, mode)
        status , output = runCMD2(cmd)
        if output:
            print('Info :', output)
        else:
            print("Info : {:6} ceph {}d the {} pool for mode={}".format(kind, command, pool, mode))

    if command == 'disable':
        print("Info : {:6} ceph will {} the {} pool".format(kind, command, pool))
        cmd = '/usr/bin/rbd ' + hciOpt + ' mirror pool disable {}'.format(pool)
        status , output = runCMD2(cmd)
        if output:
            print('Info :', output)
        else:
            print("Info : {:6} ceph {}d the {} pool".format(kind, command, pool))
        if status:
            print("Error : *****************************Not Finish the command, stop it****************************")
            print("Error : Find error for run command, Can't disable for {} ceph and pool {}".format(kind, pool))
            print("INFO  : You can rerun set for restore the rbd-mirror config")
            sys.exit(1)

    if command == 'addpeer':
        if kind == RemoteName:
            peerName = LocalName
        else:
            peerName = RemoteName
        print("Info : {:6} ceph will add peer to the {:6} for pool : {}".format(kind, peerName, pool))
        cmd = '/usr/bin/rbd ' + hciOpt + ' mirror pool peer add {} client.admin@{}'.format(pool, peerName)
        status , output = runCMD2(cmd)
        if output:
            print('Info :', output)
        else:
            print("Info : {:6} ceph added peer to the {:6} for pool : {}".format(kind, peerName, pool))

    if command == 'rmpeer':
        print("Info : {:6} ceph will remove peer for pool : {}".format(kind, pool))
        cmd = '/usr/bin/rbd {} mirror pool info {}'.format(hciOpt, pool)
        result = getrbd_json(cmd)

        if 'peers' not in result or not result['peers']:
            print("Warning : Not any peer for {}, not do any thing".format(pool))
            return

        for onePeer in result['peers']:
            peerUUID = onePeer['uuid']
            cmd = '/usr/bin/rbd ' + hciOpt + ' mirror pool peer remove {} {}'.format(pool, peerUUID)
            status , output = runCMD2(cmd)
            if output:
                print('Info :', output)
            else:
                print("Info : {:6} ceph removed peer for pool : {}".format(kind, pool))

def poolFunc(args):
    modeCmd = ['enable', 'set']
    if args.mode and args.command not in modeCmd:
        print("Error : mode parameter is not used in the command except enable or set")
        sys.exit(1)
    if not args.mode and args.command in modeCmd:
        print("Error : mode parameter must be used in the enable or set")
        sys.exit(1)

    if args.command == 'set':
        onePoolFunc(RemoteName, 'enable',  args.poolname, args.mode)
        onePoolFunc(LocalName,  'enable',  args.poolname, args.mode)
        onePoolFunc(RemoteName, 'addpeer', args.poolname, args.mode)
        onePoolFunc(LocalName,  'addpeer', args.poolname, args.mode)
    elif args.command == 'del':
        onePoolFunc(RemoteName, 'rmpeer',  args.poolname, args.mode)
        onePoolFunc(LocalName,  'rmpeer',  args.poolname, args.mode)
        onePoolFunc(RemoteName, 'disable', args.poolname, args.mode)
        onePoolFunc(LocalName,  'disable', args.poolname, args.mode)
    else:
        if args.kind == 'all':
            onePoolFunc(RemoteName, args.command, args.poolname, args.mode)
            print("--------------------------------------------------------------------------------------")
            onePoolFunc(LocalName,  args.command, args.poolname, args.mode)
        else:
            onePoolFunc(args.kind, args.command, args.poolname, args.mode)

def imageFunc(args):
    if args.force and args.command != 'disable':
        print("force parameter is only for disable some image")
        sys.exit(1)

    hciOpt = getHciOpt(args.kind)
    image = args.imagename
    if len(image.split('/')) != 2:
        print("Error: Not right imagename, you should use pool/image for imageName")
        sys.exit(1)

    print("Info : {:6} ceph will {} the {}".format(args.kind, args.command, image))
    if args.force:
        cmd = '/usr/bin/rbd ' + hciOpt + ' mirror image {} {} --force'.format(args.command, image)
    else:
        cmd = '/usr/bin/rbd ' + hciOpt + ' mirror image {} {}'.format(args.command, image)
    runCMD(cmd)

def oneRunStatus(kind, image, verbose):
    hciOpt = getHciOpt(kind)    
    if image:
        print("Info : {} rbd mirror for the image {} status".format(kind, image))
        cmd = "/usr/bin/rbd " + hciOpt + ' mirror image status ' + image
    else:
        print("Info : {} rbd mirror for the pool status".format(kind))
        cmd = "/usr/bin/rbd " + hciOpt + ' mirror pool status'
    if not image and verbose:
        cmd += ' --verbose'
    runCMD(cmd)

def runStatus(args):
    if args.kind == 'all':
        oneRunStatus(RemoteName, args.image, args.verbose)
        print("--------------------------------------------------------------------------------------")
        oneRunStatus(LocalName,  args.image, args.verbose)
    else:
        oneRunStatus(args.kind, args.image, args.verbose)

def oneRunInfo(kind, pool):
    print("Info : {} rbd mirror info for {} pool".format(kind, pool))
    hciOpt = getHciOpt(kind)
    cmd = "/usr/bin/rbd " + hciOpt + ' mirror pool info ' + pool
    runCMD(cmd)

def runInfo(args):
    if not args.poolname:
        print("Error : Need pool name to view mirror info for this pool")
        sys.exit(1)
    if args.kind == 'all':
        oneRunInfo(RemoteName, args.poolname)
        print("--------------------------------------------------------------------------------------")
        oneRunInfo(LocalName, args.poolname)
    else:
        oneRunInfo(args.kind, args.poolname)

def getMirror(args):
    processname = 'rbd-mirror'
    result = {}
    for line in os.popen("ps xa"):
        fields = line.split()
        if fields[4] != 'rbd-mirror':
            continue
        if args.kind == RemoteName or args.kind == 'all':
            if RemoteName in fields:
                result[RemoteName] = fields[0]
                print('Info : {:6s} rbd-mirror is running'.format(RemoteName))
        if args.kind == LocalName or args.kind == 'all':
            if LocalName in fields:
                result[LocalName] = fields[0]
                print('Info : {:6s} rbd-mirror is running'.format(LocalName))
    if not result:
        print('Info : Not any rbd-mirror is running')
    return result

def startMirror(args):
    state = getMirror(args)

    if args.kind == RemoteName or args.kind == 'all':
        if RemoteName not in state:
            hciOpt = getHciOpt(RemoteName)
            cmd = 'rbd-mirror ' + hciOpt
            runCMD(cmd)
            print("{:6s} ceph started rbd-mirror daemon --------------------------------".format(RemoteName))

            oldtxt = 'hcmirror get -k {}'.format(RemoteName)
            newtxt = '  hcmirror start -k {}'.format(RemoteName)
            cmd = "sed -i 's/^.*{}.*$/{}/' /start_client.sh".format(oldtxt, newtxt)
            runCMD(cmd)

    if args.kind == LocalName or args.kind == 'all':
        if LocalName not in state:
            hciOpt = getHciOpt(LocalName)
            cmd = 'rbd-mirror ' + hciOpt
            runCMD(cmd)
            print("{:6s} ceph started rbd-mirror daemon --------------------------------".format(LocalName))

            oldtxt = 'hcmirror get -k {}'.format(LocalName)
            newtxt = '  hcmirror start -k {}'.format(LocalName)
            cmd = "sed -i 's/^.*{}.*$/{}/' /start_client.sh".format(oldtxt, newtxt)
            runCMD(cmd)

def stopMirror(args):
    state = getMirror(args)

    if args.kind == RemoteName or args.kind == 'all':
        if RemoteName in state:
            cmd = 'kill -2 {} '.format(state[RemoteName])
            runCMD(cmd)
            print("{:6s} ceph stopped rbd-mirror daemon --------------------------------".format(RemoteName))

            oldtxt = 'hcmirror start -k {}'.format(RemoteName)
            newtxt = '  hcmirror get -k {}'.format(RemoteName)
            cmd = "sed -i 's/^.*{}.*$/{}/' /start_client.sh".format(oldtxt, newtxt)
            runCMD(cmd)

        else:
            print("{:6s} rbd-mirror daemon doesn't run, we will do nothing".format(RemoteName))

    if args.kind == LocalName or args.kind == 'all':
        if LocalName in state:
            cmd = 'kill -2 {} '.format(state[LocalName])
            runCMD(cmd)
            print("{:6s} ceph stopped rbd-mirror daemon --------------------------------".format(LocalName))

            oldtxt = 'hcmirror start -k {}'.format(LocalName)
            newtxt = '  hcmirror get -k {}'.format(LocalName)
            cmd = "sed -i 's/^.*{}.*$/{}/' /start_client.sh".format(oldtxt, newtxt)
            runCMD(cmd)
        else:
            print("{:6s} rbd-mirror daemon doesn't run, we will do nothing".format(LocalName))

def main(argv):
    parser = argparse.ArgumentParser(description='hcmirror program for', add_help=True)
    subparsers = parser.add_subparsers(help='commands')
    config_parser = subparsers.add_parser('config', help='get remote and local ceph config')
    config_parser.add_argument('--retcd', help='etcd services for remote ceph')
    config_parser.add_argument('--letcd', help='etcd services for local ceph')
    config_parser.add_argument('--rname', help='cluster name for remote ceph')
    config_parser.add_argument('--lname', help='cluster name for local ceph')
    config_parser.add_argument('--setrbd', help='set rb dfeature 125', action='store_true')
    config_parser.set_defaults(func=configCeph)

    kindType = [RemoteName, LocalName, 'all']
    ceph_parser = subparsers.add_parser('ceph', help='status for remote and local ceph')
    ceph_parser.add_argument('command', action='store', help='ceph command for run', nargs='*')
    ceph_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, default='all')
    ceph_parser.set_defaults(func=runCeph)

    pool_parser = subparsers.add_parser('pool', help='set config some pool for mirror')
    pool_parser.add_argument('command', action='store', help='command for pool operation in mirror',  \
                             choices=['enable','disable', 'addpeer', 'rmpeer', 'set', 'del'])
    pool_parser.add_argument('poolname', action='store', help='pool for operate')
    pool_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, required=True)
    pool_parser.add_argument('-m', '--mode', help='pool mirror mode, not for addpeer and rmpeer', \
                              choices=['pool', 'image'])
    pool_parser.set_defaults(func=poolFunc)

    image_parser = subparsers.add_parser('image', help='set config for image to mirror')
    image_parser.add_argument('command', action='store', help='command for image operation in mirror',  \
                             choices=['enable','disable', 'promote', 'demote', 'resync'])
    image_parser.add_argument('imagename', action='store', help='image for operate, using pool/image format')
    image_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=[RemoteName, LocalName], required=True)
    image_parser.add_argument('--force', help="only for disable command. After that, Image can't be enabled", action='store_true')
    image_parser.set_defaults(func=imageFunc)

    status_parser = subparsers.add_parser('status', help='status for remote and local ceph')
    status_parser.add_argument('image', action='store', help='image name for status', nargs='?')
    status_parser.add_argument("-v", "--verbose", action="store_true", help="increase output verbosity")
    status_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, default='all')
    status_parser.set_defaults(func=runStatus)

    info_parser = subparsers.add_parser('info', help='info for remote and local ceph')
    info_parser.add_argument('poolname', action='store', help='pool for operate')
    info_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, default='all')
    info_parser.set_defaults(func=runInfo)

    start_parser = subparsers.add_parser('start', help='start for remote and local rbd-mirror in backend')
    start_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, required=True)
    start_parser.set_defaults(func=startMirror)

    stop_parser = subparsers.add_parser('stop', help='stop for remote and local rbd-mirror')
    stop_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, required=True)
    stop_parser.add_argument('-y', '--yes', help='confirm', required=True, action='store_true')
    stop_parser.set_defaults(func=stopMirror)

    get_parser = subparsers.add_parser('get', help='get run mirror for remote and local rbd-mirror')
    get_parser.add_argument('-k', '--kind', help='ceph cluster target', choices=kindType, default='all')
    get_parser.set_defaults(func=getMirror)

    global Verbose
    verbose = os.environ.get("MR_VERBOSE")
    if verbose == 'true':
        Verbose = True

    args = parser.parse_args()
    if hasattr(args, 'func'):
        args.func(args)

if __name__ == "__main__":
    if len(sys.argv) == 1:
        pass
    argv = sys.argv[1:]
    if not argv:
        argv = ['-h']
    main(argv)

