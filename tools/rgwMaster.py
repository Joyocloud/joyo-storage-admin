#!/usr/bin/env python3
import json, argparse
import sys, os

HostName = os.environ.get("HOSTNAME")
Cluster = os.environ.get("CLUSTER")
Port = "8080"
Endpoint = "http://" + HostName + ":" + Port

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

MasterFinished = "rgwMultSiteMasterFinish"
SlaveFinished = "rgwMultSiteSlaveFinish"
def checkIsMirror():
    cmd = "hc obj .rgw.root get {} /tmp/{}".format(MasterFinished, MasterFinished)
    (status, output) = getstatusoutput(cmd)
    if not status:
        print("this operation has already finished")
        exit(1)


def getcmdJson(cmd, verbose):
    cmd += ' -f json'
    if verbose:
        print('\t', cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)

    return json.loads(output)

def runCMD(cmd, verbose):
    if verbose:
        print(cmd)

    return
    (status, output) = getstatusoutput(cmd)
    if status:
        print("Error to run : {}".format(cmd))
        print(output)
        exit(1)

def masterSite(args):
    print(args)
    if not args.zone:
        print("you must specify the zone parameter")
        exit(1)

    checkIsMirror()

    cmd = "radosgw-admin --cluster {} realm create --rgw-realm={} --default".format(Cluster, args.realm)
    runCMD(cmd, args.verbose)

    cmd = "radosgw-admin --cluster {} zonegroup create --rgw-zonegroup={} --endpoints={} --rgw-realm={} --master --default".format(Cluster, args.zonegroup, Endpoint, args.realm)
    runCMD(cmd, args.verbose)

    cmd = "radosgw-admin --cluster {} zone create --rgw-zonegroup={} --rgw-zone={} --master --default --endpoints={}".format(Cluster, args.zonegroup, args.zone, Endpoint)
    runCMD(cmd, args.verbose)

    cmd = "radosgw-admin --cluster {} realm create --rgw-realm={} --default".format(Cluster, args.realm)
    runCMD(cmd, args.verbose)

    periodUpdate =  "radosgw-admin --cluster {} period update --commit".format(Cluster)
    if args.deldefault:
        cmd = "radosgw-admin --cluster {} zonegroup remove --rgw-zonegroup=default --rgw-zone=default".format(Cluster)
        runCMD(cmd, args.verbose)
        runCMD(periodUpdate, args.verbose)
        cmd = "radosgw-admin --cluster {} zone delete --rgw-zone=default".format(Cluster)
        runCMD(cmd, args.verbose)
        runCMD(periodUpdate, args.verbose)
        cmd = "radosgw-admin --cluster {} zonegroup delete --rgw-zonegroup=default".format(Cluster)
        runCMD(cmd, args.verbose)
        runCMD(periodUpdate, args.verbose)

        cmd = "hc config setany mon.* mon_allow_pool_delete true"
        runCMD(cmd, args.verbose)

        cmd = "ceph --cluster {} osd pool ls -f json".format(Cluster)
        poolList = getcmdJson(cmd, args.verbose)

        for pool in poolList:
            if pool.find("default") >= 0:
                cmd = "hc pool rm {} -f".format(pool)
                runCMD(cmd, args.verbose)

        cmd = "hc config setany mon.* mon_allow_pool_delete false"
        runCMD(cmd, args.verbose)

    fileName = "/etc/ceph/{}.conf".format(Cluster)
    try:
        with open(fileName, "r") as f:
            textLines = f.readlines()
    except IOError as err:
        msg = "Read File Error:" + str(err)
        print(msg)
        exit(1)

    textLines.append("\n")
    textLines.append("[client.rgw.{}]\n".format(HostName))
    textLines.append("host = {}\n".format(HostName))
    textLines.append('rgw frontends = "civetweb port=8080"\n')
    textLines.append("rgw_zone={}\n".format(args.zone))
    textLines.append("\n")

    #try:
    #    with open(fileName, "w") as f:
    #        f.writelines(textLines)
    #except IOError as err:
    #    msg = "Write File Error:" + str(err)
    #    print(msg)
    #    exit(1)

    cmd = "touch /tmp/.noUpdateCephConf"
    runCMD(cmd, args.verbose)

    cmd = 'radosgw-admin --cluster {} user create --uid="synchronization-user" --display-name="Synchronization User" --system'.format(Cluster)
    runCMD(cmd, args.verbose)

    cmd = "radosgw-admin --cluster {} user info --uid=synchronization-user".format(Cluster)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)

    try:
        userInfo = json.loads(output)
        keys = userInfo['keys']
        accessKey = keys[0]['access_key']
        secretKey = keys[0]['secret_key']
    except Exception as e:
        print("error get keys: {}"  + str(e))
        exit(1)

    cmd = "radosgw-admin zone modify --rgw-zone={} --access-key={} --secret={}".format(args.zone, accessKey, secretKey)
    runCMD(cmd, args.verbose)

    runCMD(periodUpdate, args.verbose)

def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--realm', default='joyostorage', help='realm Name')
    parser.add_argument('--zonegroup', default='cn', help='zonegroup Name')
    parser.add_argument('--zone', help='zone Name')
    parser.add_argument("-v", "--verbose", help="display verbose message", action="store_true")
    parser.add_argument("--deldefault", help="delete default zone and zonegroup, you must pay attention", action="store_true")
    parser.set_defaults(func=masterSite)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
   main(sys.argv[1:])
