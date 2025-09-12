#!/usr/bin/env python3
import os, yaml, json, logging
from library import hcicom, hcilock, hcisql, hcisvc
from library.hcicom import logger, logger2
from library.sqlfunc import SVCRow, OSDRow

class hcidash:
    def __init__(self, hcidb=None):
        if hcidb == None:
            if not os.path.exists(hcicom.dbname) :
                msg = "can't run program without database file"
                hcilock.raisefail(msg=msg)
            self.hcidb = hcisql.hcisql()
            self.hcidb.opendb()
            self.closedb = True
        else:
            self.hcidb = hcidb
            self.closedb = False
        self.hcisvc = hcisvc.hcisvc(self.hcidb)

        clusterOpt = "--cluster " + self.hcidb.cluster
        user = "--name client.admin"
        self.hciopt = clusterOpt + ' ' + user

        self.dashInit = False
        self.dashInitFile = 'dashboard_init_sign'
        self.dashIgwInit = False
        self.dashIgwInitFile = 'dashboard_igw_init_sign'
        self.dashRgwInit = False
        self.dashRgwInitFile = 'dashboard_rgw_init_sign'
        self.dashNfsInit = False
        self.dashNfsInitFile = 'dashboard_nfs_init_sign'
        self.dashMirrorInit = False
        self.dashMirrorInitFile = 'dashboard_mirror_init_sign'
        self.dashGrafanaInit = False
        self.dashGrafanaInitFile = 'dashboard_grafana_init_sign'

        self.dashPool = 'dashboard-info'
        self.allInitInfoFile = '/etc/hciceph/dashinitinfo'

    def close(self):
        if self.closedb:
            self.hcidb.closedb()

    def runcmd(self, cmds, verbose, dryrun):
        if dryrun:
            print("next command will run:")
            for cmd in cmds:
                print('\t', cmd)
            return

        if verbose:
            print("next command will run:")
        for cmd in cmds:
            if verbose:
                print('\t', cmd)
            (status, output) = hcicom.getstatusoutput(cmd)
            if status:
                print("ERROR : *****************************Not Finish the command, stop it****************************")
                print("ERROR : Find error for run command")
                print(output)
                hcilock.raisefail(msg=output)
            if output:
                print(output)

    def getcmd_json(self, cmd, verbose):
        cmd += ' --format json'
        if verbose:
            print('\t', cmd)

        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            print("ERROR : *****************************Not Finish the command, stop it****************************")
            print("ERROR : Find error for run command")
            msg = "can't run {} : {}".format(cmd, output)
            hcilock.raisefail(msg=msg)

        return json.loads(output)

    def getcmd(self, cmd, verbose):
        if verbose:
            print('\t', cmd)

        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            print("ERROR : *****************************Not Finish the command, stop it****************************")
            print("ERROR : Find error for run command")
            sys.exit(1)

        return output

    def getDashInfo(self, verbose):
        cmd = "ceph {} osd pool ls".format(self.hciopt)
        result = self.getcmd_json(cmd, verbose)
       
        isPool = False
        for onePool in result:
            if onePool == self.dashPool:
                isPool = True
        if not isPool:
            cmd = "ceph {} osd pool create {} 1 1".format(self.hciopt, self.dashPool)
            self.getcmd(cmd, verbose)
            cmd = "ceph {} osd pool set {} pg_autoscale_mode off".format(self.hciopt, self.dashPool)
            self.getcmd(cmd, verbose)
            cmd = "ceph {} osd pool application enable {} hciceph --yes-i-really-mean-it".format(self.hciopt, self.dashPool)
            self.getcmd(cmd, verbose)
            result = {'dashInit': self.dashInit, 'dashIgwInit': self.dashIgwInit, 'dashRgwInit': self.dashRgwInit,
               'dashNfsInit': self.dashNfsInit, 'dashMirrorInit': self.dashMirrorInit, 'dashGrafanaInit': self.dashGrafanaInit}
            return result

        cmd = "rados {} -p {} ls".format(self.hciopt, self.dashPool)
        result = self.getcmd(cmd, verbose)
        result = result.split()
        if self.dashInitFile in result:
            self.dashInit = True
        if self.dashIgwInitFile in result:
            self.dashIgwInit = True
        if self.dashRgwInitFile in result:
            self.dashRgwInit = True
        if self.dashNfsInitFile in result:
            self.dashNfsInit = True
        if self.dashMirrorInitFile in result:
            self.dashMirrorInit = True
        if self.dashGrafanaInitFile in result:
            self.dashGrafanaInit = True

        result = {'dashInit': self.dashInit, 'dashIgwInit': self.dashIgwInit, 'dashRgwInit': self.dashRgwInit,
               'dashNfsInit': self.dashNfsInit, 'dashMirrorInit': self.dashMirrorInit, 'dashGrafanaInit': self.dashGrafanaInit}
        return result

    def updateDashInfo(self, fileName, verbose, dryrun):
        cmds = []
        dashInitInfoFile = '/etc/hciceph/dashinitinfo'

        cmd = "rados {} -p {} put {} {}".format(self.hciopt, self.dashPool, fileName, dashInitInfoFile)
        cmds.append(cmd)

        self.runcmd(cmds, verbose, dryrun)

    def dashStatus(self, verbose):
        cmd = "ceph " + self.hciopt + " mgr module ls"
        result = self.getcmd_json(cmd, verbose)
        isEnable = False
        for key, values in result.items():
            if key == 'enabled_modules':
                for onevalue in values:
                    if onevalue == 'dashboard':
                        isEnable = True
                        break

        if not isEnable:
            msg = "DashBoard is not started"
            return True, msg

        cmd = "ceph " + self.hciopt + " dashboard ac-user-show admin"
        status, output = hcicom.getstatusoutput(cmd)
        if status != 0 :
            msg = "DashBoard is not init"
            return True, msg

        if not self.dashInit:
            msg = "DashBoard is not init"
            return True, msg

        cmd = "ceph " + self.hciopt + " mgr services"
        result = self.getcmd_json(cmd, verbose)
        dashUrl = None
        for key, values in result.items():
            if key != 'dashboard':
                continue
            substr = '0.0.0.0'
            dashUrl = '\t' + key + 'url\t' + values
            print(dashUrl)

        msg = "dashboard Status " + dashUrl
        return True, msg

    def initRgw(self, verbose, dryrun):
        adminUser = 'admin'
        cmd = "radosgw-admin " + self.hciopt + " user list"
        result = self.getcmd_json(cmd, verbose)

        accessKey = None
        secretKey = None

        if adminUser in result:
            #print("You have already inited the rgw service, we will stop")
            #return True, "Nothing to Do"
            cmd = "radosgw-admin " + self.hciopt + " user info --uid=" + adminUser
        else:
            cmd = "radosgw-admin " + self.hciopt + " user create --uid=" + adminUser + " --display-name=administrator --system"

        result = self.getcmd_json(cmd, None)
        for key, values in result.items():
            if key == 'keys':
                for onevalues in values:
                    for subkey, subvalue in onevalues.items():
                        if subkey == 'access_key':
                            accessKey = subvalue
                        if subkey == 'secret_key':
                            secretKey = subvalue
            if accessKey and secretKey:
                break

        if not accessKey or not secretKey:
            print("RGW admin user can't find the accessKey or secretKey, we will stop")
            return False, "RGW admin user can't find the accessKey or secretKey, we will stop"

        cmds = []
        tempFile = "/tmp/rgwKey.tmp"
        cmd = "echo " + accessKey + " > " + tempFile
        cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-access-key -i " + tempFile
        cmds.append(cmd)
        cmd = "echo " + secretKey + " > " + tempFile
        cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-secret-key -i " + tempFile
        cmds.append(cmd)
        cmd = "rm -f " + tempFile
        cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-ssl-verify False"
        cmds.append(cmd)
        #cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-admin-resource http "
        #cmds.append(cmd)
        #cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-user-id " + adminUser
        #cmds.append(cmd)
        #cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-host "
        #cmds.append(cmd)
        #cmd = "ceph " + self.hciopt + " dashboard set-rgw-api-port 8080"
        #cmds.append(cmd)
        self.runcmd(cmds, verbose, dryrun)

        self.dashRgwInit = True
        self.updateDashInfo(self.dashRgwInitFile, verbose, dryrun)

        if dryrun:
            msg = "Dryrun View"
        else:
            msg = "Finished init rgw"
        return True, msg

    def initNfs(self, verbose, dryrun):
        dbrows = self.hcidb.select_svchost('nfs')
        nfs_list = []
        for dbrow in dbrows:
            if dbrow.STATE == 'running':
                nfs_list.append(dbrow.HNAME)

        if not nfs_list:
            msg = "can't find nfs service. You should start nfs service first"
            hcilock.raisefail(msg=msg)

        cmds = []
        exportId = '1'
        ganeshaConf = "/etc/hciceph/ganesha.conf"
        if self.hcidb.cluster != 'ceph':
            cmd = 'sed -i "s/ceph.conf/' + self.hcidb.cluster + '.conf/" ' + ganeshaConf
            cmds.append(cmd)

        cmd = "rados {} -p {} put export-{} {}".format(self.hciopt, self.dashPool, exportId, ganeshaConf)
        cmds.append(cmd)
        
        #content = '%url "rados://{}/export-1"'.format(self.dashPool)
        #confFile = '/etc/hciceph/conf-content'
        #with open(confFile, "w") as f:
        #    f.write(content)

        confFile = '/etc/hciceph/conf-content'
        for host in nfs_list:
            cmd = "rados {} -p {} put conf-{} {}".format(self.hciopt, self.dashPool, host, confFile)
            cmds.append(cmd)
        cmd = "ceph dashboard set-ganesha-clusters-rados-pool-namespace {}".format(self.dashPool)
        cmds.append(cmd)

        self.runcmd(cmds, verbose, dryrun)

        self.dashNfsInit = True
        self.updateDashInfo(self.dashNfsInitFile, verbose, dryrun)

        if dryrun:
            msg = "Dryrun View"
        else:
            msg = "Finished init nfs"
        return True, msg

    def initDash(self, verbose, dryrun):
        cmds = []

        cmd = "ceph {} dashboard ac-user-show".format(self.hciopt)
        result = self.getcmd_json(cmd, verbose)
        if 'admin' not in result:
            # cmd = "ceph " + self.hciopt + " dashboard ac-user-create admin hciceph administrator"
            cmd = "ceph " + self.hciopt + " dashboard ac-user-create admin administrator -i /root/pass.txt"
            cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " config set mgr mgr/dashboard/ssl_server_port 8004"
        cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " config set mgr mgr/dashboard/server_port 8004"
        cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " dashboard create-self-signed-cert"
        cmds.append(cmd)
        cmd = "ceph " + self.hciopt + " config set mgr mgr/dashboard/ssl false"
        cmds.append(cmd)

        cmd = "rados {} -p {} put {} {}".format(self.hciopt, self.dashPool, self.dashInitFile, self.allInitInfoFile)
        cmds.append(cmd)

        self.runcmd(cmds, verbose, dryrun)

        self.dashInit = True
        self.updateDashInfo(self.dashInitFile, verbose, dryrun)

        if dryrun:
            msg = "Dryrun View"
        else:
            msg = "init dashboard"
        return True, msg

    def initIgw(self, verbose, dryrun, username, passwd, force):
        dbrows = self.hcidb.select_svchost('iscsigw')
        igw_list = []
        for dbrow in dbrows:
            if dbrow.STATE == 'running':
                igw_list.append(dbrow.HNAME)

        if not igw_list:
            msg = "can't find iscsigw running service. You should start iscsigw service first"
            hcilock.raisefail(msg=msg)

        cmd = "rados {} -p {} ls".format(self.hciopt, 'rbd')

        try:
            result = self.getcmd(cmd, verbose)
        except:
            msg = "rbd pool is not exist, or iscsigw not init."
            hcilock.raisefail(msg=msg)

        result = result.split()
        igwGateway = 'gateway.conf'
        if not force and igwGateway not in result:
            msg = "iscsigw not init. You should run: deploy tools igwinit"
            hcilock.raisefail(msg=msg)

        cmds = []
        cmd =  "ceph " + self.hciopt + " dashboard iscsi-gateway-list"
        result = self.getcmd_json(cmd, verbose)
        finishIgw = []
        if result and 'gateways' in result:
            for host, value in result['gateways'].items():
                finishIgw.append(host)

        for host in igw_list:
            hostIP = self.hcisvc.gethostip(host)
            tempFile = "/tmp/iscsigw.tmp"
            cmd = "echo http://{}:{}@{}:5000  > {}".format(username, passwd, hostIP, tempFile)
            cmds.append(cmd)
            #cmd = "ceph " + self.hciopt + " dashboard iscsi-gateway-add http://{}:{}@{}:5000".format(username, passwd, hostIP)
            cmd = "ceph " + self.hciopt + " dashboard iscsi-gateway-add -i " + tempFile
            cmds.append(cmd)
            cmd = "rm -f " + tempFile
            cmds.append(cmd)

        if not cmds:
            msg = "already finished, Nothing to do"
            return True, msg

        self.runcmd(cmds, verbose, dryrun)

        self.dashIgwInit = True
        self.updateDashInfo(self.dashIgwInitFile, verbose, dryrun)

        if dryrun:
            msg = "Dryrun View"
        else:
            msg = "Finished init iscsigw"
        return True, msg

    def initMirror(self, verbose, dryrun):
        return True, "Mirror"

    def initGrafana(self, verbose, dryrun, server, passwd):
        dbrows = self.hcidb.select_svchost('prometheus')
        prom_list = []
        for dbrow in dbrows:
            if dbrow.STATE == 'running':
                prom_list.append(dbrow.HNAME)

        if not prom_list:
            msg = "can't find prometheus service. You should start prometheus service first"
            hcilock.raisefail(msg=msg)

        dbrows = self.hcidb.select_svchost('grafana')
        grafana_list = []
        for dbrow in dbrows:
            if dbrow.STATE == 'running':
                grafana_list.append(dbrow.HNAME)

        if not grafana_list:
            msg = "can't find grafana service. You should start grafana service first"
            hcilock.raisefail(msg=msg)

        cmds = []
        cmd = "ceph {} mgr module enable prometheus".format(self.hciopt)
        cmds.append(cmd)
            
        hostGrafana = None
        if server:
            if server in grafana_list:
                hostGrafana = server
        else:
            for host in grafana_list:
                hostGrafana = host
                break

        if not hostGrafana:
            msg = "can't find grafana service for the server : " + server
            hcilock.raisefail(msg=msg)

        hostIP = self.hcisvc.gethostip(hostGrafana)
        cmd = "ceph {} dashboard set-grafana-api-url  http://{}:{}".format(self.hciopt, hostIP, hcicom.grafanaoutport)
        cmds.append(cmd)

        cmd = "ceph {} dashboard set-grafana-api-ssl-verify False".format(self.hciopt)
        cmds.append(cmd)

        if not passwd:
            passwd = 'hciceph'
        cmd = "ceph {} dashboard set-grafana-api-password {}".format(self.hciopt, passwd)
        cmds.append(cmd)

        cmd = " ceph {} dashboard grafana dashboards update".format(self.hciopt)
        cmds.append(cmd)

        self.runcmd(cmds, verbose, dryrun)

        self.dashGrafanaInit = True
        self.updateDashInfo(self.dashGrafanaInitFile, verbose, dryrun)

        if dryrun:
            msg = "Dryrun View"
        else:
            msg = "Finished init grafana"
        return True, msg

    def operation(self, kwargs):
        command = kwargs['subcmd']
        if hcicom.ansverbose :
            verbose = True
        else:
            verbose = False
        dryrun = kwargs['view']
        result = self.getDashInfo(verbose)

        cmds = []
        if command == 'init':
            if self.dashInit and not kwargs['force']:
                msg = "dashboard has already inited"
                return True, msg

            return self.initDash(verbose, dryrun)

        elif command == 'start':
            cmd = "ceph " + self.hciopt + " mgr module enable dashboard"
            cmds.append(cmd)
            self.runcmd(cmds, verbose, dryrun)
            if dryrun:
                msg = "Dryrun View"
            else:
                msg = "dashboard start"
            return True, msg

        elif command == 'stop':
            cmd = "ceph " + self.hciopt + " mgr module disable dashboard"
            cmds.append(cmd)
            self.runcmd(cmds, verbose, dryrun)
            if dryrun:
                msg = "Dryrun View"
            else:
                msg = "dashboard stop"
            return True, msg

        elif command == 'status':
            return self.dashStatus(verbose)

        elif command == 'initrgw':
            if self.dashRgwInit and not kwargs['force']:
                msg = "dashboard for radosgw has already inited"
                return True, msg

            return self.initRgw(verbose, dryrun)

        elif command == 'initigw':
            if self.dashIgwInit and not kwargs['force']:
                msg = "dashboard for iscsigw has already inited"
                return True, msg

            if kwargs['user']:
                username = kwargs['user']
            else:
                username = 'admin'
            if kwargs['passwd']:
                passwd = kwargs['passwd']
            else:
                passwd = 'admin'

            return self.initIgw(verbose, dryrun, username, passwd, kwargs['force'])

        elif command == 'initnfs':
            if self.dashNfsInit and not kwargs['force']:
                msg = "dashboard for nfs-ganesha has already inited"
                return True, msg

            return self.initNfs(verbose, dryrun)

        elif command == 'initmirror':
            if self.dashMirrorInit and not kwargs['force']:
                msg = "dashboard for rbd mirror has already inited"
                return True, msg

            return self.initMirror(verbose, dryrun)

        elif command == 'initgrafana':
            if self.dashGrafanaInit and not kwargs['force']:
                msg = "dashboard for grafana has already inited"
                return True, msg

            return self.initGrafana(verbose, dryrun, kwargs['server'], kwargs['passwd'])

