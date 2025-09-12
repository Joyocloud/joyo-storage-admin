#!/usr/bin/env python3
import sys, argparse, os, time

def restoredb(args):
    endpoint_list = []
    for host in args.servers.split(','):
        onepoint = 'http://' + host + ':2379'
        endpoint_list.append(onepoint)
    endpoints = ','.join(endpoint_list)

    JoyoVersion = os.environ.get("JoyoVersion")

    if not JoyoVersion:
        print("Can't find joyostorage version")
        exit(1)

    dbdir = '/usr/lib/{}/db/'.format(JoyoVersion)
    dbname = dbdir + 'hciceph.db'
    if os.path.exists(dbname):
        nowdate = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        dbnamebak = dbname  + '.{}'.format(nowdate)
        os.rename(dbname, dbnamebak)

    if not os.path.exists(dbdir):
        os.makedirs(dbdir) 

    cluster_path = '/ceph-config/' + args.cluster
    cmd = 'etcdctl --endpoints ' + endpoints + ' get ' + cluster_path + '/hcicephdb | uudecode -o ' + dbname
    os.system(cmd)

    print("restore database file {} for hciceph system".format(dbname))
    cmd = 'deploy init outhost'
    os.system(cmd)
    #cmd = 'deploy init update-config'
    #os.system(cmd)
    cmd = 'deploy tools backup'
    os.system(cmd)

def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('-s', '--servers', help='hostname for running etcd', required=True)
    parser.add_argument('-c', '--cluster', help='cluster name for ceph', required=True)
    parser.set_defaults(func=restoredb)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main(sys.argv[1:])    
