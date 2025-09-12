#!/usr/bin/env python3
import argparse, time
import sys, os, yaml, random, subprocess

Verbose     = False
Dryrun      = False

AUTOCONFIG  = {}
CONFIG      = {}
NODES       = set()
NODES_NUM   = 0
AllServers  = ['ntp', 'base', 'fs', 'rgw', 'monitor']
AllClients  = ['linux', 'cifs', 'iscsi', 'tgt', 'cloud']
SERVERS     = []
CLIENTS     = []

JoyoVersion = os.environ.get("JoyoVersion")

if not JoyoVersion:
    print("Can't find joyostorage version")
    exit(1)

DBFile      = '/usr/lib/{}/db/hciceph.db'.format(JoyoVersion)
OrderKeys   = ['global', 'ntpserver', 'ntpclient', 'etcd', 'mon', 'mgr', 'mds', 'rgw', \
               'zbxserver', 'grafana', 'prometheus', 'zbxclient', 'client', 'cloudclient', 'nfs', 'keepalived', 
                'iscsigw', 'tgt']

def readyaml(inputfile):
    global AUTOCONFIG, NODES, SERVERS, CLIENTS, NODES_NUM, CONFIG
    try:
        with open(inputfile, "rt") as f:
            text = f.read()
        AUTOCONFIG = yaml.load(text, Loader=yaml.FullLoader)
    except IOError as err:
        msg = "Read Config File Error:" + str(err)
        print(msg)
        exit(1)

    global_sub = ['PUBLICNET', 'CLUSTERNET', 'master_vip', 'CLUSTERNAME']
    disknodes = set()
    for key, value in AUTOCONFIG.items():
        if key == 'disks':
            for host, disks in value.items():
                disknodes.add(host)
                for disk in disks:
                    if disk.find('/dev/') != 0:
                        print("not disk format for node={} disk={} in input file : {}".format(host, disk, inputfile))
                        exit(1)
        elif key == 'global':
            for subkey, subvalue in value.items():
                if subkey not in global_sub:
                    print("Error format for subkey={} in input file : {}".format(key, inputfile))
                    exit(1)
        elif key == 'server':
            SERVERS = value.split(',')
            for server in SERVERS:
                if server not in AllServers:
                    print("Error format for Servers={} in input file : {}".format(server, inputfile))
                    exit(1)
        elif key == 'client':
            CLIENTS = value.split(',')
            for client in CLIENTS:
                if client not in AllClients:
                    print("Error format for Clients={} in input file : {}".format(client, inputfile))
                    exit(1)
        elif key == 'hosts':
            NODES = value.split(',')
        else:
            print("Error format for key={} in input file : {}".format(key, inputfile))
            exit(1)

    for host in disknodes:
        if host not in NODES:
            print("Error format, some group disk host={} is not in hosts key for input file: {}".format(host, inputfile))
            exit(1)

    if 'base' not in SERVERS:
        print("You must specify the base server for input file: {}".format(inputfile))
        exit(1)

    CONFIG['global'] = {}
    CONFIG['global']['autorun'] = text
    NODES_NUM   = len(NODES)
    print("File {} format is OK".format(inputfile))

def run(cmdlist):
    for cmd in cmdlist:
        if Dryrun:
            print('cmd =', cmd, ' : skip run')
            continue
        if Verbose:
            print('cmd =', cmd)
        status = os.system(cmd)
        if status != 0:
            print("\n***************************************************************")
            print("Error to run command: {}".format(cmd))
            exit(1)

def checkssh():
    nodes = ','.join(NODES)
    cmdlist = []
    cmd = 'deploy init checkssh -s {}'.format(nodes)
    cmdlist.append(cmd)
    run(cmdlist)

def buildyaml(cfgfile, cfgosdfile):
    global CONFIG
    text = CONFIG['global']['autorun']
    CONFIG['global'] = AUTOCONFIG['global']
    CONFIG['global']['registryurl']      = 'reginst.hciceph.com:7500'
    CONFIG['global']['DefaultStoreType'] = 'lvm_blue'
    CONFIG['global']['OSDYmlFile'] = cfgosdfile

    if 'CLUSTERNAME' not in AUTOCONFIG['global']:
        CONFIG['global']['CLUSTERNAME'] = 'ceph'

    if 'master_vip' in AUTOCONFIG['global']:
        master_vip = AUTOCONFIG['global']['master_vip']
        del CONFIG['global']['master_vip']
    else:
        master_vip = None

    if len(NODES) < 3:
        if len(NODES) == 1:
            node1 = NODES[0]
            node2 = NODES[0]
        else:
            node1 = NODES[0]
            node2 = NODES[1]
        CONFIG['etcd']      = {node1: None}
        CONFIG['mon']       = {node1: None}
        CONFIG['mgr']       = {node1: None}

        if 'ntp' in SERVERS:
            if node1 == node2:
                CONFIG['ntpserver'] = {node1: None}
            else:
                CONFIG['ntpserver'] = {node1: None}
                CONFIG['ntpclient'] = {node2: None}
        if 'fs' in SERVERS:
            CONFIG['mds'] = {node2: None}
        if 'rgw' in SERVERS:
            CONFIG['rgw'] = {node2: None}
        if 'monitor' in SERVERS:
            CONFIG['zbxdb']     = {node2: None}
            CONFIG['zbxserver'] = {node2: None}
            if node1 == node2:
                CONFIG['zbxclient'] = {node1: None}
            else:
                CONFIG['zbxclient'] = {node1:None, node2:None}
            CONFIG['grafana']   = {node2: None}
            CONFIG['prometheus'] = {node2: None}
        if 'linux' in CLIENTS:
            if node1 == node2:
                CONFIG['client'] = {node1:None}
            else:
                CONFIG['client'] = {node1:None, node2:None}
        if 'cifs' in CLIENTS:
            CONFIG['nfs'] = {node2:None}
        if 'iscsi' in CLIENTS:
            CONFIG['iscsigw'] = {node2:None}
        if 'tgt' in CLIENTS:
            CONFIG['tgt'] = {node2:None}
        if 'cloud' in CLIENTS:
            if node1 == node2:
                CONFIG['cloudclient'] = {node1:None}
            else:
                CONFIG['cloudclient'] = {node1:None, node2:None}
    else:
        servdict = {}
        for server in SERVERS:
            if server == 'ntp':
                CONFIG['ntpserver'] = {NODES[0]:None}
                CONFIG['ntpclient'] = {}
                for host in NODES[1:]:
                    CONFIG['ntpclient'][host] = None
            if server == 'base':
                servdict['etcd'] = 3
                servdict['mon'] = 3
                servdict['mgr'] = 2
            elif server == 'fs':
                servdict['mds'] = 2
            elif server == 'rgw':
                servdict['rgw'] = 2
            elif server == 'monitor':
                servdict['zbxserver'] = 2
                CONFIG['zbxclient'] = {}
                for host in NODES[:]:
                    CONFIG['zbxclient'][host] = None

        for client in CLIENTS:
            if client == 'linux':
                CONFIG['client'] = {}
                for host in NODES[:]:
                    CONFIG['client'][host] = None
            elif client == 'cloud':
                CONFIG['cloudclient'] = {}
                for host in NODES[:]:
                    CONFIG['cloudclient'][host] = None
            elif client == 'cifs':
                servdict['nfs'] = 2
                if master_vip:
                    servdict['keepalived'] = 2
            elif client == 'iscsi':
                servdict['iscsigw'] = 2
            elif client == 'tgt':
                servdict['tgt'] = 2

        isVipMaster = False
        for key,value in servdict.items():
            CONFIG[key] = {}
            if key == 'zbxserver':
                CONFIG['zbxdb'] = {}
                CONFIG['grafana'] = {}
                CONFIG['prometheus'] = {}
            if key == 'nfs' and master_vip:
                CONFIG['keepalived'] = {}
            usehost = []
            times = 0
            while True:
                num = random.randint(0, NODES_NUM-1)
                host = NODES[num]
                if host in usehost:
                    continue
                usehost.append(host)
                CONFIG[key][host] = None
                if key == 'zbxserver':
                    CONFIG['zbxdb'][host] = None
                    CONFIG['grafana'][host] = None
                    CONFIG['prometheus'][host] = None
                if key == 'nfs' and master_vip:
                    if not isVipMaster:
                        CONFIG['keepalived'][host] = {'vip': master_vip, 'role': 'master'}
                        isVipMaster = True
                    else:
                        CONFIG['keepalived'][host] = {'vip': master_vip, 'role': 'backup'}
                times += 1
                if times == value:
                    break

    osddict = {}
    for key, value in AUTOCONFIG.items():
        if key == 'disks':
            for host, disks in value.items():
                if host not in osddict:
                    osddict[host] = []
                for disk in disks:
                    osddict[host].append({'disk':disk})

    CONFIG['osd'] =osddict

    for key, value in CONFIG.items():
        print(key, value)

    CONFIG['global']['autorun'] = text

def writeyaml(cfgfile, cfgosdfile):
    try:
        with open(cfgfile, "w") as f:
            for key in OrderKeys:
                if key not in CONFIG:
                    continue
                temp = {}
                temp[key] = CONFIG[key]
                yaml.dump(temp, f, indent=4, default_flow_style=False)
        with open(cfgosdfile, "w") as f:
            yaml.dump(CONFIG['osd'], f, indent=4, default_flow_style=False)

    except IOError as err:
        msg = "Write File Error:" + str(err)
        print(msg)
        exit(1)
    print('Finished to create config')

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

def get_autorun():
    global AUTOCONFIG
    cmd = 'deploy db get config -a autorun --format yaml'
    (status, text) = getstatusoutput(cmd)
    if status:
        print("Can't get autorun config in database, maybe you don't init. we will stop")
        exit(1)
    try:
        AUTOCONFIG = yaml.load(text, Loader=yaml.FullLoader)
    except Exception as E:
        print("Error: Analysis the autorun data in hciceph.db")
        exit(1)

    print("Check again autoconfig : OK")

def mainprocess(args):
    global Verbose, Dryrun
    Verbose = args.verbose
    Dryrun  = args.dryrun

    if args.command == 'export':
        if not os.path.exists(args.infile):
            print("autorun input file can't find : ", args.infile)
            exit(1)        
        readyaml(args.infile)

        nowdate     = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        cfgfile     = '/hciceph/data/export_{}.yml'.format(nowdate)
        cfgosdfile  = '/hciceph/data/exportosd_{}.yml'.format(nowdate)

        buildyaml(cfgfile, cfgosdfile)
        writeyaml(cfgfile, cfgosdfile)
        return

    elif args.command == 'init' or args.command == 'oldinit' or args.command == 'run':
        if not os.path.exists(args.infile):
            print("autorun input file can't find : ", args.infile)
            exit(1)        
        if os.path.exists(DBFile):
            print("hciceph has already finished init, we can't run init again")
            exit(1)        
        readyaml(args.infile)
        checkssh()

        nowdate     = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        cfgfile     = '/hciceph/data/autoconfig_{}.yml'.format(nowdate)
        cfgosdfile  = '/hciceph/data/autoconfigosd_{}.yml'.format(nowdate)
        buildyaml(cfgfile, cfgosdfile)
        writeyaml(cfgfile, cfgosdfile)

        cmdlist = []
        if args.command == 'oldinit' :
            cmd = 'deploy init oldinitdb -i {}'.format(cfgfile)
        else:
            cmd = 'deploy init initdb -i {}'.format(cfgfile)
        cmdlist.append(cmd)
        run(cmdlist)

    get_autorun()

    if args.command == 'prepare' or args.command == 'run':
        cmdlist = []
        cmd = 'deploy prepare all'
        cmdlist.append(cmd)
        run(cmdlist)
    if args.command == 'start' or args.command == 'run':
        cmdlist = []
        cmd = 'deploy run --really-run'
        #cmd = 'deploy tools reform-dbdata'
        cmdlist.append(cmd)
        run(cmdlist)

def main(argv):
    parser = argparse.ArgumentParser()

    parser.add_argument("-v", "--verbose", action="store_true", help="display verbose")
    parser.add_argument("-d", "--dryrun", action="store_true", help="only dryrun")
    parser.add_argument("-i", "--infile", default="/hciceph/data/autorun.yml", help="autorun input file")

    parser.add_argument('command', action='store', help='command for build', choices=['export', 'init', 'oldinit', 'prepare', 'start', 'run'])
    parser.set_defaults(func=mainprocess)

    args = parser.parse_args()

    if args.dryrun:
        args.verbose = True

    args.func(args)

if __name__ == "__main__":
   main(sys.argv[1:])


