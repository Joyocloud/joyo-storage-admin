#!/usr/bin/env python3
import os, re, time, logging
from library import hcicom, hcilock, hcisql, hciansrun
from library.hcicom import logger, logger2
from library.sqlfunc import SVCRow, OSDRow, Nodedata

#start, stop, restart, rebuid, list, del, listdb, deldb, adddb

class hcibasetype:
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

        self.regurl = self.hcidb.readglobalkey('registryurl')
        if not self.regurl:
            self.regurl = hcicom.registryurl
        #if os.path.exists('/Joyo-HciWork.Container'):
        #    self.regurl = 'joyodev.hciceph.com:7500'

        self.pythonPath = self.hcidb.readglobalkey('pythonPath')
        if not self.pythonPath:
            self.pythonPath = '/usr/bin/python3'

        self.pipPath = self.hcidb.readglobalkey('pipPath')
        if not self.pipPath:
            self.pipPath = '/usr/bin/python3'

        self.pipconf = self.hcidb.readglobalkey('pipconf_url')
        if not self.pipconf:
            self.pipconf = 'lan'

        self.cclientVersion = self.hcidb.readglobalkey('cclient_version')
        self.etcdPort1 = self.hcidb.readglobalkey('etcdPort1')
        self.etcdPort2 = self.hcidb.readglobalkey('etcdPort2')
        self.alltempfile = hcilock.alltempfile(self.hcidb.tempversion)

    def close(self):
        if self.closedb:
            self.hcidb.closedb()

    def _filterhosts(self, hosts):
        if self.hcidb.isolate_hostlist:
            hostlist = hosts.split(',')
            newhostlist = []
            for host in hostlist:
                if host not in self.hcidb.isolate_hostlist:
                    newhostlist.append(host)
            if newhostlist:
                return ','.join(newhostlist)
            else:
                return ''
        else:
            return hosts

    def _tempcmdtype(self, hcitype):
        if hcitype == 'ntpserver':
            cmdtype = 'ntps'
        elif hcitype == 'ntpoutclient':
            cmdtype = 'ntpsc'
        elif hcitype == 'ntpclient':
            cmdtype = 'ntpc'
        elif hcitype == 'zbxserver':
            cmdtype = 'zbxs'
        elif hcitype == 'zbxclient':
            cmdtype = 'zbxc'
        elif hcitype == 'iscsigw':
            cmdtype = 'igw'
        elif hcitype == 'keepalived':
            cmdtype = 'vip'
        else:
            return hcitype
        return cmdtype

    def _givecname(self, hcitype):
        if hcitype != 'osd' :
            lastname = self._tempcmdtype(hcitype)
            cname = self.hcidb.cluster + '-' + lastname
            return cname

    def gethostip(self, host):
        noderow = self.hcidb.selectnode(host)
        defaultip = noderow.getvalue('PubIP')
        if not defaultip:
            nodeinfo = hciansrun.gethostinfo(host, mode='all', publicnet = self.hcidb.publicnet)
            defaultip = nodeinfo['hostinfo'][0]['defaultip']
            allips = nodeinfo['hostinfo'][0]['allipaddress']
            otherips = []
            for ip in allips:
                if ip != defaultip:
                    otherips.append(ip)
            newrow = Nodedata()
            newrow.setvalue('PubIP', defaultip)
            if otherips:
                newrow.setvalue('OtherIP', ','.join(otherips))
            self.hcidb.updatenode(newrow, noderow)
        return defaultip

    #hosts is a string
    def _checkindb(self, hcitype, hosts):
        if not hosts:
            return
        dbhosts = self.hcidb.readhosts(hcitype, mode='list')
        for host in hosts.split(','):
            if not host in dbhosts:
                result = 'host ({}) is not in hcitype({}) list. We will stop it'.format(host, hcitype)
                hcilock.raisefail(msg=result, func='_checkindb')

    def etcd_endpoints(self, check=True):
        etcdmember = self.hcidb.readglobalkey('etcd-member-list')
        endpointlist = []
        for onemember in  etcdmember.split(','):
            onepeerurl = onemember.split('=')[-1]
            oneclienturl = ':'.join(onepeerurl.split(':')[0:-1]) + ':' + self.etcdPort1
            endpointlist.append(oneclienturl)
        if endpointlist:
            endpoints = ','.join(endpointlist)
            if check:
                listcmd = 'etcdctl --endpoints ' + endpoints + ' cluster-health'
                for i in range(12):
                    (status, output) = hcicom.getstatusoutput(listcmd)
                    if not status:
                        return endpoints
                    logger.warning("etcd service is not ok: {}".format(output))
                    logger.warning("we will waiting some time ..........")
                    time.sleep(10)
                msg = "You don't have right etcd service. check it first"
                hcilock.raisefail(msg=msg, func='etcd_endpoints')
            else:
                return endpoints
        else:
            if check:
                msg = "You don't have right etcd service. check it first"
                hcilock.raisefail(msg=msg, func='etcd_endpoints')
            else:
                return ''

    def checkip(self, ip):  
        p = re.compile('^((25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(25[0-5]|2[0-4]\d|[01]?\d\d?)$')  
        if p.match(ip):  
            return True  
        else:  
            return False 

    def __updatemoninfo(self):
        hcitype = 'mon'
        dbrows = self.hcidb.select_svchost(hcitype)
        runmon_list = []
        protocol = self.hcidb.self_listen_prot
        Port = hcicom.allprobeport[hcitype]
        for dbrow in dbrows:
            if dbrow.STATE != 'running' and dbrow.STATE != 'exited':
                continue
            host = dbrow.HNAME
            status = hcicom.probedockerport(protocol, host, Port)
            if status and dbrow.STATE == 'running':
                runmon_list.append(host)
                continue
            elif status == 0 and dbrow.STATE == 'exited':
                continue
            else :
                runmmon_list = self.__updatemoninfo_list()
                return runmmon_list

        if not runmon_list:
            logger.warning("There are no mon list in db")
        return runmon_list

    def __updatemoninfo_list(self):
        hcitype = 'mon'
        cname = hcibasetype._givecname(self, hcitype)
        dbrows = self.hcidb.select_svchost(hcitype)
        hostlist= []
        runmon_list = []
        for dbrow in dbrows:
            hostlist.append(dbrow.HNAME)
        if not hostlist:
            logger.warning("There are no mon list in db")
            return runmon_list

        hosts = ','.join(hostlist)
        dinfo = hciansrun.dockerinfo()
        dinfo.getinspect2(hosts, cname)
        for dbrow in dbrows:
            host = dbrow.HNAME
            if dbrow.CNAME != None and cname != dbrow.CNAME:
                msg = "There are some error for get update info"
                hcilock.raisefail(msg=msg, func='__updatemoninfo')
            if dbrow.CNAME and dinfo.Status(host) == dbrow.STATE:
                if dbrow.STATE == 'running':
                    runmon_list.append(dbrow.HNAME)
                continue

            newrow = SVCRow()
            if dinfo.Status(host) == None:
                if dbrow.STATE == 'deleted':
                    newrow.STATE = dbrow.STATE
                else:
                    newrow.STATE = 'noexist'
            else:
                newrow.STATE = dinfo.Status(host)
            if newrow.STATE == 'running':
                runmon_list.append(newrow.HNAME)
            if newrow.STATE != dbrow.STATE:
                self.hcidb.update(newrow, dbrow)
                self.hcidb.commit()
            logger.debug("Update Moninfo Database for hcitype {} and host({}) : OK".format(hcitype, host))
        return runmon_list
 
    # return 0, can't find a mon for cluster
    # return 1, find one right mon
    # return 2, find two mon
    # return 3, find multimon
    # return -1, error
    def __checkmon(self, host=None):
        runmon_list = self.__updatemoninfo()
        if not runmon_list:
            logger.warning("no running moninor number")
            return 0, None

        mon_liststring = self.hcidb.readglobalkey('real-mon-list')
        if not mon_liststring:
            return 0, None
        mon_list = mon_liststring.split(',')
        for mon in runmon_list:
            if mon not in mon_list:
                msg = "error to get mon, some monitor is running, but it is not in mon-list {} and {}".format(mon_list, runmon_list)
                return -1, msg

        allmon = len(mon_list)
        runmon = len(runmon_list)

        if runmon == 0 or runmon * 2 <= allmon:
            logger.error("running moninor number is not satisfy the quorum: allmon:{}, runmon:{}".format(allmon, runmon))
            return -1, None

        if allmon == 1:
            return 1, runmon_list[0]

        num = len(runmon_list)
        for monhost in runmon_list:
            if monhost != host:
                return num, monhost

        msg = "Can't run here"
        return -1, msg

    def checkmon(self, host=None):
        for i in range(6):
            status, result = self.__checkmon(host)
            if status == -1:
                logger.info("monitor is not right, we will wait...")
                time.sleep(10)
            else:
                return status, result
        msg = result
        hcilock.raisefail(msg=msg, func='checkmon')

    def checkmon_wait(self, host=None):
        for i in range(6):
            status, result = self.__checkmon(host)
            if status == -1 or status == 0:
                logger.info("monitor is not right, we will wait...")
                time.sleep(10)
            else:
                return status, result
        if result:
            msg = result
        else:
            msg = "no running moninor number"
        hcilock.raisefail(msg=msg, func='checkmon_wait')

    def hc_operate(self, runmode, parameter=None):
        if runmode == 'version':
            command = 'hc --version'
        elif runmode == 'mdsstat':
            command = 'hc mds stat'
        elif runmode == 'delmds':
            parameter = str(parameter)
            mdsname = parameter
            command = 'hc mds fail ' + mdsname
        elif runmode == 'rmmdsfs':
            command = 'hc fs rm cephfs --yes-i-really-mean-it'
        elif runmode == 'poolsize':
            command = 'hc pool df'
        elif runmode == 'poolcreate':
            poolname = parameter[0]
            pgnum = parameter[1]
            pgpnum = parameter[2]
            command = 'hc pool create ' + poolname + ' ' + str(pgnum) + ' ' + str(pgpnum)
        elif runmode == 'set_allow_pool_delete':
            parameter = str(parameter)
            status = parameter
            command = 'hc config setany mon.* mon_allow_pool_delete ' + status
        elif runmode == 'pooldelete':
            parameter = str(parameter)
            poolname = parameter
            command = 'hc pool rm ' + poolname + ' -f'
        elif runmode == 'rmmon':
            parameter = str(parameter)
            hostname = parameter
            command = 'hc mon rm ' + hostname
        elif runmode == 'downosd':
            parameter = str(parameter)
            osdnum = parameter
            command = 'hc osd down ' + osdnum
        elif runmode == 'rmosd':
            parameter = str(parameter)
            osdnum = parameter
            command = 'hc tools rmosd ' + osdnum
        elif runmode == 'osdhost':
            parameter = str(parameter)
            osdnum = parameter
            command = 'hc osd find  ' + osdnum
        elif runmode == 'osdinfo':
            parameter = str(parameter)
            osdnum = parameter
            command = 'hc osd metadata  ' + str(osdnum) + ' 2>/dev/null'
        elif runmode == 'health':
            command = 'hc -s  '
        elif runmode == 'osdtree':
            command = 'hc osd tree  '
        elif runmode == 'diskinfo':
            command = 'hc df  '
        elif runmode == 'updatemonmap':
            command = 'hc config updatemonmap  '
        elif runmode == 'set_etcd_data':
            command = 'hc config set_etcd_data  '
        elif runmode == 'activemgr':
            command = 'hc tools activemgr  '
        elif runmode == 'tunshow':
            command = 'hc osd crush show-tunables -f json'
        elif runmode == 'tunlegacy':
            command = 'hc osd crush tunables legacy'
        elif runmode == 'tunoptimal':
            command = 'hc osd crush tunables optimal'
        elif runmode == 'strawversion':
            version = str(parameter)
            command = 'hc osd crush set-tunable straw_calc_version ' + str(version)
        elif runmode == 'createuser':
            parameter = str(parameter)
            if parameter == 'client':
                command = "hc auth get-or-create client.hciclient mon 'allow r' mds 'allow ' mgr 'allow r' osd 'allow *'"
            else:
                return None
        else:
            msg = "Not right comand ({}) for hciceph-cluster".format(runmode)
            logger.error(msg)
            return None

        myhost = os.environ.get("MY_HOST_NAME")
        if myhost:        
            command = "timeout 30 " + command
        logger.debug("hc command is : {}".format(command))
        try:
            (status, output) = hcicom.getstatusoutput(command)
            if status:
                if runmode == 'rmosd' and output.find('we will do nothing') >= 0:
                    return 1
                msg = "time is out or hciceph moninor is not right, we will wait some time"
                logger.error(msg)
                return None

            if runmode == 'version' or runmode == 'poolsize' or runmode == 'osdinfo' or \
               runmode == 'mdsstat' or runmode == 'delstat' or runmode == 'rmmdsfs' or \
               runmode == 'health' or runmode == 'osdtree' or runmode == 'activemgr' or runmode == 'diskinfo':
                return output
            else:
                return 1
        except Exception as E:
            if E.message:
                msg = E.message
            else:
                msg = str(E)
            logger.error(msg)
            return None
        except :
            msg = "hciceph moninor is not right, we can't continue"
            logger.error(msg)
            return None

    def hciceph_operate(self, runmode, parameter=None):
        for i in range(3):
            stat = self.hc_operate(runmode, parameter)
            if stat:
                break
            logger.info('waiting the hciceph monitor result: {} {}'.format(runmode, parameter))
            time.sleep(10)

        if stat == None:
            msg = "hciceph monitor is not right, we can't continue"
            hcilock.raisefail(msg=msg, func='hciceph_operate')
        return stat

    def verifyauth(self, hcitype, authdict=None):
        if hcitype not in hcicom.allhcitypes_profession:
            return

        if authdict == None:
            authdict = self.hcidb.getauthdict()

        if 'VERSIONLVL' in authdict:
            versionlvl = authdict['VERSIONLVL']
            if versionlvl != 'profession':
                if hcitype not in hcicom.allhcitypes_standard:
                    logger.error("INFO: version level = {}".format(authdict['VERSIONLVL']))
                    msg = "You have installed hciceph standard version , this version can't support the service : {}".format(hcitype)
                    hcilock.raisefail(msg=msg, func='verifyauth')

        user = self.hcidb.readglobalkey('USER')
        if user != "hciceph_user":
            if user != authdict['USER']:
                msg = "you have a wrong user, please contact hciceph"
                hcilock.raisefail(msg=msg, func='verifyauth')

        if authdict['VALIDTIME'] != '0':
            nowdate = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
            if nowdate > authdict['VALIDTIME'] :
                logger.error("INFO: current = {}  validtime = {}".format(nowdate, authdict['VALIDTIME']))
                msg = "You have installed time is expire , please contact hciceph to enlarge"
                hcilock.raisefail(msg=msg, func='verifyauth')

        noderows = self.hcidb.selectallnode(form=0)
        allnodes = len(noderows)

        if authdict['MAXNODES'] != '0' and allnodes > int(authdict['MAXNODES']):
            logger.info("Current nodes = {}         and         max nodes = {}".format(allnodes, authdict['MAXNODES']))
            msg = "you have installed server nodes more than MAX NODES, please contact hciceph to enlarge"
            hcilock.raisefail(msg=msg, func='verifyauth')

        sdbrow = OSDRow()
        sdbrow.STATE = 'running,exited'
        dbrows = self.hcidb.select(sdbrow)
        curosds = len(dbrows)

        if authdict['MAXOSDS'] != '0' and curosds > int(authdict['MAXOSDS']):
            logger.info("Current osds = {}         and         max osds = {}".format(curosds, authdict['MAXOSDS']))
            msg = "you have installed osd nodes more than MAX OSDS, please contact hciceph to enlarge"
            hcilock.raisefail(msg=msg, func='verifyauth')

    def verifyauthall(self):
        authdict = self.hcidb.getauthdict()
        self.verifyauth('osd', authdict)

        MAXSPACESIZE = int(authdict['MAXSPACESIZE']) * 1024
        if MAXSPACESIZE == 0 :
            return

        status, monhost = self.checkmon()
        if status == 0:
            msg = "Mon is not right, we do not continue"
            hcilock.raisefail(msg=msg, func='verifyauthall')

        hcinfo = self.hciceph_operate('version')
        if hcinfo.find('ceph version 12') >= 0 :
            hcversion="v12"
        else:
            hcversion="v10"

        poolinfo = self.hciceph_operate('poolsize')
        if hcversion == "v10":
            #TODO
            pass
        else:
            for line in poolinfo.split('\n'):
                if line.find('total_space') >= 0:
                    totalsize = line.split()[1]
                    totalsize = totalsize.strip()
                    break
            if totalsize == 0:
                return
            pos = 0
            for one in totalsize:
                if one not in '0123456789.':
                    break
                pos += 1
            sizeunit = totalsize[pos:].upper()
            totalsize = int(float(totalsize[0:pos]))

        if sizeunit == "KB" or sizeunit == "K" or sizeunit == "KIB":
            totalsize = totalsize/1024/1024
        elif sizeunit == "MB" or sizeunit == "M" or sizeunit == "MIB":
            totalsize = totalsize/1024
        elif sizeunit == "GB" or sizeunit == "G" or sizeunit == "GIB":
            totalsize = totalsize
        elif sizeunit == "TB" or sizeunit == "T" or sizeunit == "TIB":
            totalsize = totalsize * 1024
        elif sizeunit == "PB" or sizeunit == "P" or sizeunit == "PIB":
            totalsize = totalsize * 1024 * 1024
        elif sizeunit == "B" :
            totalsize = totalsize/1024/1024/1024
        else:
            msg = "can't found hciceph total space size. Auth failed"
            hcilock.raisefail(msg=msg, func='verifyauthall')

        if totalsize > MAXSPACESIZE :
            logger.info("Info: current total space size = {} GB    max space size = {} GB".format(totalsize, MAXSPACESIZE))
            msg = "you have installed large disk space more than MAX DISK SPACES, please contact hciceph to enlarge"
            hcilock.raisefail(msg=msg, func='verifyauthall')
