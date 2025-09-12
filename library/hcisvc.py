#!/usr/bin/env python3
import os, time, logging
from library import hcicom, hcilock, hcisql, hciansrun
from library.sqlfunc import SVCRow
from library.hcicom import logger, logger2
from library.hcibasetype import hcibasetype
import subprocess
import requests, sys, json

class Zbxapi:
    def __init__(self):
        self.headers = {'Content-Type': 'application/json-rpc'}
        self.cephgroup = "JoyoStorage Cluster"
        self.url = None
        self.token = None
        self.groupid = None
        self.templatesdict = {'mon': 'Template_Ceph_mon', 'mgr': 'Template_Ceph_mgr', 'mds': 'Template_Ceph_mds', 'osd': 'Template_Ceph_osd', \
                              'os': 'Linux by Zabbix agent', 'hostinfo': 'Templace_HciCeph_HostInfo'}

        self.templates = []
        for _, value in self.templatesdict.items():
            self.templates.append(value)
        self.templateids = None
        self.zbxserver = None
        self.maxtimes = 30
        self.sleeptime = 10
        self.username = None
        self.passwd = None

    def __runzbxapi(self, funcname, data):
        try:
            request = requests.post(url=self.url,headers=self.headers,data=json.dumps(data))
            data = json.loads(request.content)
            logger.info("run {} and result: {}".format(funcname, data))
            if 'result' in data:
                return data['result']
            else:
                return None
        except Exception as E:
            return None

    def __checkzbxapi(self):
        data = {
                "jsonrpc": "2.0",
                "method": "apiinfo.version",
                "params": {},
                "id": 1
              }
        return self.__runzbxapi(sys._getframe().f_code.co_name, data)

    def __getToken(self):
        data = {
                "jsonrpc": "2.0",
                "method": "user.login",
                "params": {
                    "username": self.username,
                    "password": self.passwd
                    },
                "id": 0
              }
        return self.__runzbxapi(sys._getframe().f_code.co_name, data)

    def __getCephGroup(self):
        data = {
                "jsonrpc": "2.0",
                "method": "hostgroup.get",
                "params": {
                    "output": "extend",
                    "filter": {
                        "name": [
                            self.cephgroup
                            ]
                        }
                    },
                "id": 1,
                "auth": self.token,
                }
        result = self.__runzbxapi(sys._getframe().f_code.co_name, data)
        if result:
            return result[0]['groupid']
        else:
            return None

    def __get_Ceph_template(self):
        data = {
             "jsonrpc": "2.0",
             "method": "template.get",
             "params": {
                 "output": "extend",
                 "filter": {
                    "host": self.templates
                 },
                 "output": [
                     "templateid",
                     "host"
                     ]
             },
             "id": 1,
             "auth": self.token,
             }
        result = self.__runzbxapi(sys._getframe().f_code.co_name, data)
        if result:
            templateids = {}
            for onetemp in result:
                templateids[onetemp['host']] = onetemp['templateid']
            return templateids
        else:
            return None

    def checkzbxserver(self, zbxserver, username, passwd, mode='all'):
        self.zbxserver = zbxserver
        #self.url = 'http://%s/zabbix/api_jsonrpc.php' %zbxserver
        self.url = 'http://{}:{}/zabbix/api_jsonrpc.php'.format(zbxserver, hcicom.zbxoutport)
        self.username = username
        self.passwd = passwd

        times = 0
        while True:
            if self.__checkzbxapi():
                break
            times += 1
            if times == self.maxtimes:
                msg = "not a right zbxserver: {}".format(self.zbxserver)
                logger.error(msg)
                return False
            logger.info("waiting zbxserver is ok")
            time.sleep(self.sleeptime)

        for i in range(10):
            self.token = self.__getToken()
            if self.token:
                break
            else:
                time.sleep(10)

        if not self.token:
            msg = "not have a right auth to login zbxserver : {}".format(self.zbxserver)
            logger.error(msg)
            return False

        self.groupid = self.__getCephGroup()
        if not self.groupid:
            msg = "not have a right ceph group to add host, Zbxserver: {} and cephgroup: {}".format(self.zbxserver, self.cephgroup)
            logger.error(msg)
            return False

        if mode != 'all':
            return True

        self.templateids = self.__get_Ceph_template()
        if not self.templateids:
            msg = "Error template for add ceph status in zabbix"
            logger.error(msg)
            return False

        return True

    def __get_agent_host(self, hostname):
        data = {
             "jsonrpc": "2.0",
             "method": "host.get",
             "params": {
                 "groupids": [ self.groupid ],
                 "filter": {
                    "host": [
                        hostname,
                    ]
                 },
                 "output": [
                     "hostid",
                     "host"
                     ]
                 },
             "id": 2,
             "auth": self.token,
             }
        result = self.__runzbxapi(sys._getframe().f_code.co_name, data)
        if result:
            return result
        else:
            return None

    def add_agenthost(self, agenthost, svclist):
        result = self.__get_agent_host(agenthost['name'])
        if result:
            logger.info("Agent Host ({}) has already in zabbix server ({})".format(agenthost, self.zbxserver))
            return

        templatelist = []
        for hcitype in svclist:
            if hcitype in self.templatesdict:
                tempname = self.templatesdict[hcitype]
                templatelist.append({"templateid": self.templateids[tempname]})

        tempname = self.templatesdict['hostinfo']
        templatelist.append({"templateid": self.templateids[tempname]})

        data = {
            "jsonrpc": "2.0",
            "method": "host.create",
            "params": {
                "host": agenthost['name'],
                "interfaces": [
                    {
                        "type": 1,
                        "main": 1,
                        "useip": 1,
                        "ip": agenthost['ip'],
                        "dns": "",
                        "port": "10050"
                    }
                ],
                "groups": [
                    {
                        "groupid": self.groupid
                    }
                ],
                "templates": templatelist
            },
            "auth": self.token,
            "id": 1
            }

        return self.__runzbxapi(sys._getframe().f_code.co_name, data)

    def __get_agent_hostlist(self, hostlist):
        data = {
             "jsonrpc": "2.0",
             "method": "host.get",
             "params": {
                 "groupids": [ self.groupid ],
                 "filter": {
                    "host": hostlist
                 },
                 "output": [
                     "hostid",
                     "host"
                     ]
                 },
             "id": 2,
             "auth": self.token,
             }
        result = self.__runzbxapi(sys._getframe().f_code.co_name, data)
        if result:
            return result
        else:
            return None

    def del_agenthost(self, hosts):
        result = self.__get_agent_hostlist(hosts.split(','))
        if not result:
            logger.info("Agent Host ({}) doesn't in zabbix server ({}), we will do nothing".format(hosts, self.zbxserver))
            return

        hostid_list = []
        for onehost in result:
            hostid_list.append(onehost['hostid'])

        data = {
            "jsonrpc": "2.0",
            "method": "host.delete",
            "params": hostid_list,
            "auth": self.token,
            "id": 1
        }

        return self.__runzbxapi(sys._getframe().f_code.co_name, data)


class hcisvc(hcibasetype):
    def __checkstop(self, hcitype, hosts):
        cname = self._givecname(hcitype)
        dinfo = hciansrun.dockerinfo()
        dinfo.getinspect(hosts, cname)
        for host in hosts.split(','):
            state = dinfo.Status(host)
            if state == 'running':
                logger.error("Can't delete container for running state: {}, {}".format(hcitype, hosts))
                return False
        return True

    #hosts is a string
    #opmode is for operation type, choices: [None, 'start', 'delete']
    def __updatedbinfo(self, hcitype, hosts, opmode=None):
        cname = self._givecname(hcitype)
        dinfo = hciansrun.dockerinfo()
        dinfo.getinspect(hosts, cname)
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        for dbrow in dbrows:
            host = dbrow.HNAME
            if dbrow.CNAME != None and cname != dbrow.CNAME:
                msg = 'There are some error for get update info, {} and {}'.format(cname, dbrow.value)
                hcilock.raisefail(msg, '__updatedbinfo')
            if dbrow.CNAME and dinfo.Status(host) == dbrow.STATE:
                continue

            newrow = SVCRow()
            newrow.copy(dbrow)
            newrow.CNAME = cname
            if dinfo.Status(host) == None:
                if opmode == 'delete':
                    if dbrow.STATE == None:
                        newrow.STATE = None
                    else:
                        newrow.STATE = 'deleted'
                else:
                    if dbrow.STATE == 'deleted':
                        newrow.STATE = dbrow.STATE
                    elif dbrow.STATE == None:
                        newrow.STATE = None
                    else:
                        newrow.STATE = 'noexist'
            else: 
                newrow.STATE = dinfo.Status(host)
            if newrow != dbrow :
                self.hcidb.update(newrow, dbrow)
                self.hcidb.commit()
            logger.debug("Update Database for hcitype {} and host({}) : OK".format(hcitype, host))
        return dinfo

    def __ntponestart(self, hcitype, hosts):
        logger.info('Run NTP Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['hcitype'] = hcitype
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-NTPD']

        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        if hcitype == 'ntpclient':
            ntps_list = self.hcidb.readhosts('ntpserver', mode='list')
            ntpc_server = ''
            for tmphost in ntps_list:
                ntpc_server = ntpc_server + 'server ' + tmphost + ' minpoll 4 iburst\n'
            var_dict['ntpclient_server'] = "'" + ntpc_server + "'"

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        hciansrun.RunFile(filename, var_dict)
        logger.debug('Run Host {} for NTP Server Container : OK'.format(hosts))
        return 1

    def __ntpstart(self, hcitype, hosts):
        if hcitype == 'ntpserver':
            self.__ntponestart(hcitype, hosts)
            ntpoutclient = self.hcidb.readglobalkey('ntpoutclient')
            if ntpoutclient == 'True':
                hcitype = 'ntpoutclient'
                self.__updatedbinfo(hcitype, hosts)
                dbrows = self.hcidb.select_svchost(hcitype, hosts)
                isntpout = True
                for dbrow in dbrows:
                    if dbrow.STATE != 'running':
                        isntpout = False
                if not isntpout:
                    self.__ntponestart(hcitype, hosts)
                    self.__updatedbinfo(hcitype, hosts, opmode='start')
        elif hcitype == 'ntpoutclient':
            self.__ntponestart(hcitype, hosts)
        else:
            self.__ntponestart(hcitype, hosts)
        return 1

    def __getetcdmember(self, endpoints, peerurl):
        self.etcdctlop('cluster-health', key=None, value=None, pkey=None, endpoints=endpoints)
        output = self.etcdctlop('member-list', key=None, value=None, pkey=None, endpoints=endpoints)
        memberid = None
        lines = output.strip().split('\n')
        for line in lines:
            if line.find(peerurl) >= 0:
                memberid = line.split(':')[0]
                memberid = memberid.split('[')[0]
                break
        return memberid

    def __etcdmemberfunc(self, operate, oldetcdmember, host):
        hostip = self.gethostip(host)
        clienturl = 'http://' + hostip + ':' + self.etcdPort1
        peerurl = 'http://' + hostip + ':' + self.etcdPort2
        mymember = host + '=' + peerurl

        if operate == 'add':
            if not oldetcdmember:
                etcdmember = mymember
            else:
                etcdmember = oldetcdmember
                endpointlist = []
                ismember = False
                for onemember in  oldetcdmember.split(','):
                    onepeerurl = onemember.split('=')[-1]
                    oneclienturl = ':'.join(onepeerurl.split(':')[0:-1]) + ':' + self.etcdPort1
                    endpointlist.append(oneclienturl)
                    if onemember == mymember:
                        ismember = True

                if not ismember:
                    endpoints = ','.join(endpointlist)
                    memberid = self.__getetcdmember(endpoints, peerurl)
                    if memberid == None:
                        etcdmember =  etcdmember + ',' + mymember
                        addcmd = 'etcdctl --endpoints ' + endpoints + ' member add ' + host + ' ' + peerurl
                        isOk = 0
                        for i in range(5):
                            status = os.system(addcmd)
                            if status:
                                time.sleep(10)
                            else:
                                isOk = 1
                                break
                        if not isOk:
                            logger.error("***********************************************************************")
                            logger.error("etcdcmd: {}".format(addcmd))
                            logger.error("we can't add this etcd member ({}) from etcd service".format(host))
                            msg = "etcd cluster is unhealth, there some error for etcd status"
                            hcilock.raisefail(msg=msg, func='__etcdmemberfunc')
                        logger.info("Finish to add the etcd memeber\n")
            return etcdmember

        elif operate == 'remove':
            if not oldetcdmember:
                return []
            endpointlist = []
            etcdmemberlist = []
            for onemember in  oldetcdmember.split(','):
                onepeerurl = onemember.split('=')[-1]
                oneclienturl = ':'.join(onepeerurl.split(':')[0:-1]) + ':' + self.etcdPort1
                endpointlist.append(oneclienturl)
                if onemember != mymember:
                    etcdmemberlist.append(onemember)

            etcdmember = ','.join(etcdmemberlist)
            endpoints = ','.join(endpointlist)
            memberid = self.__getetcdmember(endpoints, peerurl)
            if memberid: 
                removecmd = 'etcdctl --endpoints ' + endpoints + ' member remove ' + memberid
                status = os.system(removecmd)
                if status:
                    msg = "There some error to delete etcd {}".format(host)
                    hcilock.raisefail(msg=msg, func='__etcdmemberfunc')
                logger.info("Finish to remove the etcd memeber\n")
            return etcdmember

    def init_etcddata(self):
        defaultfile = self.hcidb.readglobalkey('DefaultFile')
        indefaultfile = '/hciceph/data/ceph.defaults'
        if not defaultfile and not os.path.exists(indefaultfile):
            initconfig = True
            self.hcidb.insertglobaldata('init-config', initconfig)
            self.hcidb.commit()
            result =  [{'OK': 'Using the default config'}]
            return result

        if not defaultfile:
            defaultfile = indefaultfile

        if not os.path.exists(defaultfile) :
            msg = "Can't find a default config file ({}) for hciceph cluster".format(defaultfile)
            hcilock.raisefail(msg=msg, func='init_etcddata')

        endpoints = self.etcd_endpoints()
        logger.info("etcd service is health")

        try:
            rootkey = '/ceph-config/' + self.hcidb.cluster + '/'
            with open(defaultfile, "r") as f:
                while True:
                    line = f.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line or line[0] == '#':
                        continue
                    key, value = line.split(' ', 1)
                    key = rootkey + key
                    cmd = 'etcdctl --endpoints ' + endpoints + ' set ' + key + '  ' + "'" + value + "'"
                    status, output = hcicom.getstatusoutput(cmd)
                    #status = os.system(cmd)
                    if status > 0:
                        msg = "etcdctl set data  Error: {} {}".format(key, value)
                        hcilock.raisefail(msg=msg, func='init_etcddata')

            initconfig = True
            self.hcidb.insertglobaldata('init-config', initconfig)
            self.hcidb.commit()
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='init_etcddata')
        except Exception as E:
            msg = 'some error occur in init ceph.defaults'
            hcilock.raisefail(msg=msg, func='init_etcddata')
        result =  'Finish to init etcd config'
        return result

    def start_initetcd(self):
        initconfig = self.hcidb.readglobalkey('init-config')
        if initconfig != 'True':
            key = '/ceph-config/' + self.hcidb.cluster + '/init_joyo_version'
            value = self.hcidb.readglobalkey('IMAGE-DEPLOY')
            endpoints = self.etcd_endpoints()
            cmd = 'etcdctl --endpoints ' + endpoints + ' set ' + key + '  ' + "'" + value + "'"
            hcicom.getstatusoutput(cmd)

            logger.info('Start to initial the ceph.default file')
            result = self.init_etcddata()
        else:
            result =  'Already init config'
        return result

    def out_etcd_endpoints(self, check=None):
        etcdfile = '/etc/hciceph/etcd_endpoints.conf'
        if check and os.path.exists(etcdfile):
            return
        
        endpoints = self.etcd_endpoints()
        try:
            with open(etcdfile, "w") as f:
                f.write(endpoints + '\n')
                f.write(self.hcidb.cluster + '\n')
        except Exception as err:
            logger.warning("Can't outpout the etcd_endpoints({}) for file : {}".format(endpoints, etcdfile))
        return

    def backupdb_to_etcd(self, endpoints=None, backup_key=None):
        if not endpoints:
            endpoints = self.etcd_endpoints(check=False)

        if not endpoints:
            stat = "etcd service is not right, we don't backup database now"
            logger.warning(stat)
            return

        listcmd = 'etcdctl --endpoints ' + endpoints + ' cluster-health'
        status, output = hcicom.getstatusoutput(listcmd)
        if status:
            stat = "etcd service is not right, we don't backup database now"
            logger.warning(stat)
            return

        CLUSTER_PATH = '/ceph-config/' + self.hcidb.cluster
        if not backup_key:
            backup_key = 'hcicephdb'
        cmd = 'uuencode ' + hcicom.dbname + ' - | etcdctl --endpoints ' + endpoints + ' set ' + CLUSTER_PATH + '/' + backup_key
        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            msg = "Find error for backup database to etcd"
            hcilock.raisefail(msg)
        logger.info("Backup hciceph database to etcd cluster")

    #return 0 is no change, 1 is start some etcd, 2 is create some etcd
    def __etcdstart(self, hcitype, hosts):
        logger.info('Run etcd service Container for type {} in HOSTS({})'.format(hcitype, hosts))
        self.__updatedbinfo(hcitype, hosts)
        cname = self._givecname(hcitype)
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        createdbrows = []
        isok = True
        starthosts = []
        createhosts = []
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        for dbrow in dbrows:
            if dbrow.STATE == 'running':
                continue
            isok = False
            if dbrow.STATE != 'exited':
                createdbrows.append(dbrow)
                createhosts.append(dbrow.HNAME)
                continue

            logger.info("etcd is stop, restart it :{}".format(dbrow.HNAME))
            var_dict = {}
            var_dict['hosts_string'] = dbrow.HNAME
            var_dict['pythonPath'] = self.pythonPath
            var_dict['cname'] = cname
            status, runresult = hciansrun.RunFile(filename, var_dict, isexit=False)
            if not status:
                createdbrows.append(dbrow)
                createhosts.append(dbrow.HNAME)
                self.__updatedbinfo(hcitype, dbrow.HNAME)
            else:
                starthosts.append(dbrow.HNAME)

        if isok:
            self.out_etcd_endpoints(check=True)
            return 0, None
        if not createdbrows:
            self.out_etcd_endpoints(check=True)
            return 1, ','.join(starthosts)

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'create')
        #for host in hosts.split(','):
        for dbrow in createdbrows:
            logger.info("Build new etcd service for host({}) and STATE({})".format(dbrow.HNAME, dbrow.STATE))
            host = dbrow.HNAME
            var_dict = {}
            var_dict['hosts_string'] = host
            var_dict['pythonPath'] = self.pythonPath
            var_dict['hcitype'] = hcitype
            var_dict['cname'] = cname
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-ETCD']
            hostip = self.gethostip(host)
            var_dict['hostip'] = hostip
            var_dict['hostport1'] = self.etcdPort1
            var_dict['hostport2'] = self.etcdPort2

            oldetcdmember = self.hcidb.readglobalkey('etcd-member-list')
            etcdmember = self.__etcdmemberfunc('add', oldetcdmember, host)
            if oldetcdmember and etcdmember != oldetcdmember:
                if etcdmember:
                    self.hcidb.insertglobaldata('etcd-member-list', etcdmember)
                    self.hcidb.commit()
                else:
                    msg = "there are some error for etcd start, etcdmember({}) shouldn't be empty".format(etcdmember)
                    hcilock.raisefail(msg=msg, func='__etcdstart')

            var_dict['initial_cluster'] = etcdmember
            if not oldetcdmember:
                cluster_state = 'new'
            else:
                cluster_state = 'existing'
            var_dict['initial_cluster_state'] = cluster_state
            status, runresult = hciansrun.RunFile(filename, var_dict, isexit=False)

            if not status:
                oldetcdmember = self.hcidb.readglobalkey('etcd-member-list')
                etcdmember = self.__etcdmemberfunc('remove', oldetcdmember, host)
                if etcdmember != oldetcdmember:
                    if etcdmember:
                        self.hcidb.insertglobaldata('etcd-member-list', etcdmember)
                        self.hcidb.commit()
                    else:
                        self.hcidb.deleteglobaldata('etcd-member-list')
                        self.hcidb.commit()
                msg = "there are some error to start etcd, runreslt {}".format(runresult)
                hcilock.raisefail(msg=msg, func='__etcdstart')

            if not oldetcdmember:
                if etcdmember:
                    self.hcidb.insertglobaldata('etcd-member-list', etcdmember)
                    self.hcidb.commit()
                else:
                    msg = "there are some error for etcd start, etcdmember({}) shouldn't be empty".format(etcdmember)
                    hcilock.raisefail(msg=msg, func='__etcdstart')

        self.out_etcd_endpoints()
        logger.debug('Run Host {} for ETCD Server Container : OK'.format(hosts))
        createhosts.extend(starthosts)
        self.start_initetcd()
        self.backupdb_to_etcd()
        return 2, ','.join(createhosts)

    def out_cephconf(self, endpoints=None):
        if not endpoints:
            endpoints = self.etcd_endpoints()
        if not endpoints:
            msg = "etcd service is not ok, can't get ceph conf and admin key"
            logger.warning(msg)
            return

        getcephconf = "/usr/bin/getcephconf.sh " + self.hcidb.cluster + ' ' + endpoints
        status, output = hcicom.getstatusoutput(getcephconf)
        if status != 0 :
            msg = "can't get ceph conf and admin key, you should copy it manually "
            logger.warning(msg)

        filename = '/etc/ceph/hciceph.cluster'
        with open(filename, "w") as f:
            f.write(self.hcidb.cluster)

    def crushtunable(self):
        status, monhost = self.checkmon_wait()
        try:
            cmd = 'hc osd crush show-tunables -f json'
            (status, output) = hcicom.getstatusoutput(cmd)
            if status:
                logger.warning("monitor can't get tunable, we will do nothing")
                return

            result = json.loads(output)
            value = result['legacy_tunables']
            tunemode = self.hcidb.readglobalkey('legacy_tunables')
            issettune = False
            if not tunemode or tunemode == 'True':
                if value != 1:
                    cmd = 'hc osd crush tunables legacy'
                    (status, output) = hcicom.getstatusoutput(cmd)
                    if status:
                        logger.warning("set tunables to legacy error, we will do nothing")
                        return
                    issettune = True
            else:
                if value == 1:
                    cmd = 'hc osd crush tunables optimal'
                    (status, output) = hcicom.getstatusoutput(cmd)
                    if status:
                        logger.warning("set tunables to optimal error, we will do nothing")
                        return
                    issettune = True

            if issettune:
                cmd = 'hc osd crush show-tunables -f json'
                (status, output) = hcicom.getstatusoutput(cmd)
                if status:
                    logger.warning("monitor can't get tunable, we will do nothing")
                    return
                result = json.loads(output)
            value = result['straw_calc_version']
            straw_version = self.hcidb.readglobalkey('straw_calc_version')

            if not straw_version or straw_version == '1':
                if value == 0:
                    cmd = 'hc osd crush set-tunable straw_calc_version 1'
                    (status, output) = hcicom.getstatusoutput(cmd)
                    if status:
                        logger.warning("set tunables to straw_calc_version error, we will do nothing")
                        return
            else:
                if value != 0:
                    cmd = 'hc osd crush set-tunable straw_calc_version 0'
                    (status, output) = hcicom.getstatusoutput(cmd)
                    if status:
                        logger.warning("set tunables to straw_calc_version error, we will do nothing")
                        return
        except:
            logger.warning("set crush tunable error, we will do nothing")
            return

    def __enableMgrv2(self, host):
        cmd = 'hc mon status'
        for i in range(10):
            (status, output) = hcicom.getstatusoutput(cmd)
            if not output:
                logger.info('Wait mon is finished to start')
                time.sleep(10)
                break

            result = json.loads(output)
            if not result or 'monmap' not in result or 'mons' not in result['monmap']:
                logger.info('Wait mon is finished to start')
                time.sleep(10)

            isFind =False
            for onemon in result['monmap']['mons']:
                if onemon['name'] == host:
                    isFind = True
                    break

            if isFind:
                cmd = 'hc mon enable-msgr2'
                (status, output) = hcicom.getstatusoutput(cmd)
                logger.info('mon is finished to start')
                break
            else:
                logger.info('Wait mon is finished to start')
                time.sleep(10)

    def __monstart(self, hcitype, hosts, isrestart=True):
        logger.info('Run MON Service Container for type {} in HOSTS({})'.format(hcitype, hosts))

        cname = self._givecname(hcitype)
        endpoints = self.etcd_endpoints()

        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        for dbrow in dbrows:
            host = dbrow.HNAME
            var_dict = {}
            var_dict['hosts_string'] = host
            var_dict['pythonPath'] = self.pythonPath

            monip = dbrow.pos1
            if monip:
                var_dict['monip'] = monip
            else:
                monip = self.gethostip(host)
                var_dict['monip'] = monip

            var_dict['cname'] = cname
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-MON']
            var_dict['public_network'] = self.hcidb.publicnet
            var_dict['cluster_network'] = self.hcidb.clusternet
            var_dict['endpoints'] = endpoints
            if isrestart:
                var_dict['restart_policy'] = 'unless-stopped'
            else:
                var_dict['restart_policy'] = 'no'

            if self.hcidb.self_listen == 'True':
                var_dict['checklisten'] = 'check'
                var_dict['checkprotol'] = self.hcidb.self_listen_prot
                var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
            else:
                var_dict['checklisten'] = 'nocheck'

            filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
            status, result = hciansrun.RunFile(filename, var_dict)

            oldmon_list = self.hcidb.readglobalkey('real-mon-list')
            isinlist = False
            if oldmon_list:
                for mon in oldmon_list.split(','):
                    if mon == host:
                        isinlist = True
            if not isinlist:
                if oldmon_list:
                    mon_list = oldmon_list + ',' + host
                else:
                    mon_list = host
                self.hcidb.insertglobaldata('real-mon-list', mon_list)
                self.hcidb.commit()
                #self.hciceph_operate('updatemonmap')
                #self.__enableMgrv2(host)

        logger.info("{} will update the database for host: {}".format(hcitype, hosts))
        self.__updatedbinfo(hcitype, hosts, opmode='start')
        self.out_cephconf(endpoints)
        #logger.info("{} will check crush map for ceph".format(hcitype))
        #self.crushtunable()
        logger.info('Run Host {} for Mon Service Container : OK'.format(hosts))
        return 0    #no need to recheck

    def __mgrstart(self, hcitype, hosts):
        logger.info('Run MGR Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        status, monhost = self.checkmon_wait()
        endpoints = self.etcd_endpoints()

        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-MGR']
        var_dict['endpoints'] = endpoints
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for MGR Server Container : OK'.format(hosts))
        return 1

    def __mdsstart(self, hcitype, hosts):
        logger.info('Run MDS Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        status, monhost = self.checkmon_wait()
        endpoints = self.etcd_endpoints()

        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['mds_meta_pool_pg'] = str(self.hcidb.mds_meta_pg)
        var_dict['mds_data_pool_pg'] = str(self.hcidb.mds_data_pg)
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-MDS']
        var_dict['endpoints'] = endpoints
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        oldcreatefs = self.hcidb.readglobalkey('cephfs-create')
        createfs = oldcreatefs
        if createfs != 'True':
            createfs = 'True'
            var_dict['cephfs_create'] = str(1)
        else:
            var_dict['cephfs_create'] = str(0)
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        hciansrun.RunFile(filename, var_dict)

        if createfs != oldcreatefs:
            self.hcidb.insertglobaldata('cephfs-create', True)
            self.hcidb.commit()

        logger.debug('Run Host {} for MDS Server Container : OK'.format(hosts))
        return 1

    def __creatergwpool(self, monhost):
        initrgwpool = self.hcidb.readglobalkey('init-rgwpool')
        if initrgwpool != 'True':
            logger.info("Create rgw pool .....")

            parameter = ['default.rgw.data.root', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.gc', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.lc', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.users.uid', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.users.email', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.users.keys', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.meta', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.users.swift', 8, 8]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.buckets.index', 16, 16]
            self.hciceph_operate('poolcreate', parameter)

            parameter = ['default.rgw.buckets.data', 32, 32]
            self.hciceph_operate('poolcreate', parameter)

            self.hcidb.insertglobaldata('init-rgwpool', True)
            self.hcidb.commit()
            time.sleep(10)
            logger.info("Create rgw pool ..... : Finished")

    def __rgwstart(self, hcitype, hosts):
        logger.info('Run RGW Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        status, monhost = self.checkmon_wait()
        endpoints = self.etcd_endpoints()

        self. __creatergwpool(monhost)
        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-RGW']
        var_dict['endpoints'] = endpoints
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for RGW Server Container : OK'.format(hosts))
        return 1

    def __getzbxs_containerIP(self, host):
        dinfo = hciansrun.dockerinfo()
        zbxsname = self._givecname('zbxserver')
        dinfo.getinspect(host, zbxsname)
        localip = dinfo.GetContainerIP(host)
        return localip
        #don't auto start zbxdb and zbxserver
        if not localip:
            self.__zbxdbstart('zbxdb', host)
            self.__updatedbinfo('zbxdb', host)
            self.__zbxstart('zbxserver', host)
            self.__updatedbinfo('zbxserver', host)
            dinfo.getinspect(host, zbxcname)
            localip = dinfo.GetContainerIP(host)
        return localip

    def __getdiskinfo(self, host):
        dbrows = self.hcidb.select_osdhost(host)
        diskinfo = []
        for dbrow in dbrows:
            osdnum  = dbrow.OSDNUM
            disk = dbrow.disk
            if disk:
                diskinfo.append(disk + ':' + 'osd' + ':' + str(osdnum))

            journal = dbrow.journal
            if journal:
                diskinfo.append(journal + ':' + 'other' + ':' + str(None))

            bluedb  = dbrow.bluedb
            if bluedb:
                diskinfo.append(bluedb + ':' + 'other' + ':' + str(None))

            bluewal = dbrow.bluewal
            if bluewal:
                diskinfo.append(bluewal + ':' + 'other' + ':' + str(None))
        return diskinfo

    def __zbxclientstart(self, hcitype, hosts):
        logger.info('Run ZBX Agent Container for type {} in HOSTS({})'.format(hcitype, hosts))

        zbxsrows = self.hcidb.select_svchost('zbxserver')
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        cname = self._givecname(hcitype)
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')

        for dbrow in dbrows:
            zbxserverlist = []
            for zbxsrow in zbxsrows:
                if zbxsrow.STATE == 'running' or zbxsrow.STATE == 'exited':
                    if zbxsrow.HNAME == dbrow.HNAME:
                        localip = self.__getzbxs_containerIP(dbrow.HNAME)
                        logger.debug('Local zbxserver({}) IP is : {}'.format(dbrow.HNAME, localip))
                        if localip:
                            zbxserverlist.append(localip)
                        else:
                            logger.warning("Local zbxserver({}) is a error to get ipaddress".format(dbrow.HNAME))
                    else:
                        zbxserverlist.append(zbxsrow.HNAME)
            if zbxserverlist:
                zbxservers = ','.join(zbxserverlist)
            else:
                zbxservers = ''

            var_dict = {}
            var_dict['hosts_string'] = dbrow.HNAME
            var_dict['pythonPath'] = self.pythonPath
            var_dict['hcitype'] = hcitype
            var_dict['cname'] = cname
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-ZBXAG']
            var_dict['zbx_server_host'] = zbxservers

            osd_disk_info = self.__getdiskinfo(dbrow.HNAME)
            if osd_disk_info:
                var_dict['osd_disk_info'] = ','.join(osd_disk_info)
            else:
                var_dict['osd_disk_info'] = ''

            if self.hcidb.self_listen == 'True':
                var_dict['checklisten'] = 'check'
                var_dict['checkprotol'] = self.hcidb.self_listen_prot
                var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
            else:
                var_dict['checklisten'] = 'nocheck'

            hciansrun.RunFile(filename, var_dict)

        self.__addhost_tozbxs(hosts)
        logger.debug('Run Host {} for ZBX Agent Container : OK'.format(hosts))
        return 1

    def __addhost_tozbxs(self, hosts):
        zbxsrows = self.hcidb.select_svchost('zbxserver')
        zbxserverlist = []
        cname = self._givecname('zbxserver')
        for zbxsrow in zbxsrows:
            shost = zbxsrow.HNAME
            dinfo = hciansrun.dockerinfo()
            dinfo.getinspect(shost, cname)
            onestate = dinfo.Status(shost)
            if onestate == 'running':
                zbxserverlist.append(shost)
            elif onestate == 'exited':
                logger.warning("zbxserver({}) is exited, we can't add zbxclient({}) for this sever".format(shost, hosts))

        logger.info('ZBX Server list is : {}'.format(zbxserverlist))
        svcdict = {}
        for host in hosts.split(','):
            svclist = self.hcidb.readhost_svcosd(host, mode='list')
            svclist.append('os')
            svcdict[host] = svclist

        zbxapi = Zbxapi()
        for zbxserver in zbxserverlist:
            username = 'hciceph'
            passwd = 'joyocloud'
            status = zbxapi.checkzbxserver(zbxserver, username, passwd)
            if not status:
                msg = "Zbxserver ({}) can't accept addhost request for agent({}), we will skip this step, \
                       you can login to zbx and add it by manual".format(zbxserver, hosts)
                logger.error(msg)
                continue

            for host in hosts.split(','):
                logger.info('ADD agent Host({}) to ZBX Server: {}'.format(host, zbxserver))
                hostip = self.gethostip(host)
                agenthost = {'name': host, 'ip': hostip}
                zbxapi.add_agenthost(agenthost, svcdict[host])

    def __zbxstart(self, hcitype, hosts):
        logger.info('Run ZBX Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        hcitype = 'zbxdb'
        self.__updatedbinfo(hcitype, hosts)
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        iszbxdb = True
        for dbrow in dbrows:
            if dbrow.STATE != 'running':
                iszbxdb = False
        if not iszbxdb:
            self.__zbxdbstart(hcitype, hosts)
            self.__updatedbinfo(hcitype, hosts, opmode='start')

        endpoints = self.etcd_endpoints()
        hcitype = 'zbxserver'
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        cname = self._givecname(hcitype)
        dbcname = self._givecname('zbxdb')
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        for dbrow in dbrows:
            var_dict = {}
            var_dict['hosts_string'] = dbrow.HNAME
            var_dict['pythonPath'] = self.pythonPath
            var_dict['cname'] = cname
            var_dict['dbcname'] = dbcname
            var_dict['hcitype'] = hcitype
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-ZABBIX']
            var_dict['endpoints'] = endpoints
            var_dict['zbxoutport'] = str(hcicom.zbxoutport)
            if self.hcidb.self_listen == 'True':
                var_dict['checklisten'] = 'check'
                var_dict['checkprotol'] = self.hcidb.self_listen_prot
                var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
            else:
                var_dict['checklisten'] = 'nocheck'

            dbpassword = dbrow.pos1
            if dbpassword:
                var_dict['MYSQL_ROOT_PASSWORD'] = dbpassword
            else:
                var_dict['MYSQL_ROOT_PASSWORD'] = 'joyocloud'
            myhost = os.environ.get("MY_HOST_NAME")
            if myhost:
                var_dict['hcideployaddr'] = myhost + ':8000'
            else:
                var_dict['hcideployaddr'] = ''

            hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for ZBX Server Container : OK'.format(hosts))
        return 1

    def __zbxdbstart(self, hcitype, hosts):
        logger.info('Run ZBX Server DB Container for type {} in HOSTS({})'.format(hcitype, hosts))

        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        cname = self._givecname(hcitype)
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        for dbrow in dbrows:
            var_dict = {}
            var_dict['hosts_string'] = dbrow.HNAME
            var_dict['pythonPath'] = self.pythonPath
            var_dict['hcitype'] = hcitype
            var_dict['cname'] = cname
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-ZBXDB']
            if self.hcidb.self_listen == 'True':
                var_dict['checklisten'] = 'check'
                var_dict['checkprotol'] = self.hcidb.self_listen_prot
                var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
            else:
                var_dict['checklisten'] = 'nocheck'

            dbpassword = dbrow.pos1
            if dbpassword:
                var_dict['MYSQL_ROOT_PASSWORD'] = dbpassword
            else:
                var_dict['MYSQL_ROOT_PASSWORD'] = 'joyocloud'
            hciansrun.RunFile(filename, var_dict)

        time.sleep(5)
        logger.debug('Run Host {} for ZBXDB Server Container : OK'.format(hosts))
        return 1

    def __iscsigwstart(self, hcitype, hosts):
        logger.info('Run ISCSIGW Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        endpoints = self.etcd_endpoints()
        cname = self._givecname(hcitype)

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['endpoints'] = endpoints
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-ISCSIGW']
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'
        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for ISCSIGW Server Container : OK'.format(hosts))
        return 1

    def __tgtstart(self, hcitype, hosts):
        logger.info('Run TGTD Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        endpoints = self.etcd_endpoints()
        cname = self._givecname(hcitype)

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['endpoints'] = endpoints
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-TGTD']
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'
        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for TGTD Server Container : OK'.format(hosts))
        return 1

    def __grafanastart(self, hcitype, hosts):
        logger.info('Run Grafana Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        zbxsrows = self.hcidb.select_svchost('zbxserver')
        zbxserverlist = []
        for zbxsrow in zbxsrows:
            zbxserverlist.append(zbxsrow.HNAME)

        promrows = self.hcidb.select_svchost('prometheus')
        prometheuslist = []
        for promrow in promrows:
            prometheuslist.append(promrow.HNAME)

        if not zbxserverlist and not prometheuslist:
            msg = "Can't find zbxserver or prometheus for Grafana"
            logger.error(msg)
            hcilock.raisefail(msg=msg, func='__grafanastart')

        for host in hosts.split(','):
            if zbxserverlist and host not in zbxserverlist:
                msg = "Grafana host ({}) doesn't have a zbxserver container, this Grafana can't connect to ceph cluster".format(host)
                logger.error(msg)
                hcilock.raisefail(msg=msg, func='__grafanastart')
            if prometheuslist and host not in prometheuslist:
                msg = "Grafana host ({}) doesn't have a prometheus container, this Grafana can't connect to ceph cluster".format(host)
                logger.error(msg)
                hcilock.raisefail(msg=msg, func='__grafanastart')

        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname

        zbxname = self._givecname('zbxserver')
        var_dict['zbxname'] = zbxname
        promname = self._givecname('prometheus')
        var_dict['promname'] = promname

        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-GRAFANA']
        var_dict['grafanaoutport'] = str(hcicom.grafanaoutport)
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        if zbxserverlist and prometheuslist:
            filename = hcilock.gettempfile(self.alltempfile, 'grafana', 'start')
        elif zbxserverlist:
            filename = hcilock.gettempfile(self.alltempfile, 'grafana1', 'start')
        else:
            filename = hcilock.gettempfile(self.alltempfile, 'grafana2', 'start')

        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for GRAFANA Server Container : OK'.format(hosts))
        return 1

    def __prometheusstart(self, hcitype, hosts):
        logger.info('Run Prometheus Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        cname = self._givecname(hcitype)
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        var_dict = {}
        #var_dict['hosts_string'] = hosts
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-PROMETHEUS']
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        var_dict['promoutport'] = str(hcicom.promoutport)

        #mgr prometheus grafana should deploy in the same host
        mgr_list = self.hcidb.readhosts('mgr', mode='list')
        cephmgr_exporter = ''
        for tmphost in mgr_list:
            hostIP = self.gethostip(tmphost)
            oneMgr = "'" + hostIP + ':' + str(9283) + "'"
            if not cephmgr_exporter:
                cephmgr_exporter = oneMgr
            else:
                cephmgr_exporter = cephmgr_exporter + ',' + oneMgr
        var_dict['cephmgr_exporter'] = cephmgr_exporter

        for host in hosts.split(','):
            var_dict['hosts_string'] = host
            var_dict['pythonPath'] = self.pythonPath
            hostip = self.gethostip(host)
            var_dict['host_ip'] = hostip
            #var_dict['cephmgr_exporter'] = "'" + hostip + ':' + str(9283) + "'"
            hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for Prometheus Server Container : OK'.format(hosts))
        return 1

    def gethostip_eth(self, host):
        nodeinfo = hciansrun.gethostinfo(host, mode='all', publicnet = self.hcidb.publicnet)
        defaultip = nodeinfo['hostinfo'][0]['defaultip']
        defaulteth = nodeinfo['hostinfo'][0]['defaulteth']
        return defaultip, defaulteth

    def __keepalivedstart(self, hcitype, hosts):
        logger.info('Run Keepalived Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        cname = self._givecname(hcitype)
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')

        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        for dbrow in dbrows:
            logger.info("Build new keepalived service for host({}) and STATE({})".format(dbrow.HNAME, dbrow.STATE))
            host = dbrow.HNAME
            var_dict = {}
            var_dict['hosts_string'] = host
            var_dict['pythonPath'] = self.pythonPath
            var_dict['cname'] = cname
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-KEEPALIVED']

            hostip, eth_name = self.gethostip_eth(host)
            var_dict['eth_name'] = eth_name

            master_vip = dbrow.pos1
            if not master_vip:
                msg = "not master vip, we don't continue"
                hcicom.raisefail(msg)
            var_dict['master_vip'] = master_vip

            master_role = dbrow.pos2

            if master_role:
                var_dict['prority'] = str(101)
                var_dict['keepalived_role'] = master_role.upper()
            else:
                var_dict['prority'] = str(100)
                var_dict['keepalived_role'] = master_role.upper()

            status, runresult = hciansrun.RunFile(filename, var_dict, isexit=False)

        logger.debug('Run Host {} for KEEPALIVED Server Container : OK'.format(hosts))
        return 1

    def __nfsstart(self, hcitype, hosts):
        logger.info('Run NFS Server Container for type {} in HOSTS({})'.format(hcitype, hosts))

        endpoints = self.etcd_endpoints()
        cname = self._givecname(hcitype)

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['endpoints'] = endpoints
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-NFS']
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'
        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for NFS Server Container : OK'.format(hosts))
        return 1

    def __clientstart(self, hcitype, hosts):
        logger.info('Run Client Container for type {} in HOSTS({})'.format(hcitype, hosts))

        endpoints = self.etcd_endpoints()
        status, monhost = self.checkmon()
        if status != 0 and status != -1:
            command = 'hc auth list | grep client.hciclient'
            (status, output) = hcicom.getstatusoutput(command)
            if status:
                stat = self.hc_operate('createuser', 'client')
                key = '/ceph-config/' + self.hcidb.cluster + '/clientKeyring'
                cmd = 'hc auth get client.hciclient | etcdctl --endpoints ' + endpoints + ' set ' + key
                (status, output) = hcicom.getstatusoutput(cmd)
                key = '/ceph-config/' + self.hcidb.cluster + '/clientKey'
                cmd = 'hc auth get-key client.hciclient | etcdctl --endpoints ' + endpoints + ' set ' + key
                (status, output) = hcicom.getstatusoutput(cmd)

        cname = self._givecname(hcitype)
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['endpoints'] = endpoints
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-CLIENT']
        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'
        hciansrun.RunFile(filename, var_dict)

        logger.debug('Run Host {} for Client Container : OK'.format(hosts))
        return 1

    def __cloudclientSimpStart(self, hcitype, hosts):
        logger.info('Run CloudClient Container for type {} in HOSTS({})'.format(hcitype, hosts))

        endpoints = self.etcd_endpoints()
        cname = self._givecname(hcitype)

        filename = hcilock.gettempfile(self.alltempfile, 'cloudclientSimp', 'start')

        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['endpoints'] = endpoints
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-CCLIENT']

        var_dict['cephversion'] = self.hcidb.cephversion
        var_dict['RegAddr'] = self.regurl.split(':')[0]
        if os.path.exists('/Joyo-HciWork.Container'):
            #var_dict['rpmport'] = str(8101)
            var_dict['rpmport'] = str(8001)
        else:
            var_dict['rpmport'] = str(8001)

        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        status, result = hciansrun.RunFile(filename, var_dict)
        logger.info("Finished to install cloudclient container in host({})".format(hosts))
        return 1

    def __cloudclientstart(self, hcitype, hosts):
        logger.info('Run Client Container for type {} in HOSTS({})'.format(hcitype, hosts))

        endpoints = self.etcd_endpoints()
        cname = self._givecname(hcitype)

        if self.pipconf == 'wan':
            filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        else:
            filename = hcilock.gettempfile(self.alltempfile, 'cloudclient2', 'start')

        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['endpoints'] = endpoints
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-CCLIENT']
        var_dict['cephversion'] = self.hcidb.cephversion
        var_dict['RegAddr'] = self.regurl.split(':')[0]
        if os.path.exists('/Joyo-HciWork.Container'):
            #var_dict['rpmport'] = str(8101)
            var_dict['rpmport'] = str(8001)
        else:
            var_dict['rpmport'] = str(8001)

        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport[hcitype])
        else:
            var_dict['checklisten'] = 'nocheck'

        try:
            status, result = hciansrun.RunFile(filename, var_dict)
            logger.info("Finished to install cloudclient container in host({})".format(hosts))
        except Exception as E:
            self.__cclient_error(hosts)
            raise E
        except:
            self.__cclient_error(hosts)
            sys.exit(1)

        if not status:
            logger.info("process the urllib3 for cloudclient")
            self.__cclient_error(hosts)
            sys.exit(1)

        logger.debug('Run Host {} for Client Container : OK'.format(hosts))
        return 1

    def __cclient_error(self, hosts):
        import signal
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath

        if self.pipconf == 'wan':
            filename = self.alltempfile.checkpythontemp
        else:
            filename = self.alltempfile.checkpython2temp

        anscmd = 'ansible-playbook ' + filename
        #if hcicom.ansverbose:
        #    anscmd += ' -v'
        for key, value in var_dict.items():
            anscmd = anscmd + ' -e ' + key + '=' + '"' + value + '"'
        if hcicom.ansverbose:
            anscmd += " &"
        else:
            anscmd += " 1>/dev/null 2>&1 &"
        logger.info(anscmd)
        os.system(anscmd)
        signal.signal(signal.SIGINT, signal.SIG_DFL)

    def __check_status(self, hcitype, hosts):
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        fail_hostlist = []
        for dbrow in dbrows:
            if dbrow.STATE != 'running':
                fail_hostlist.append(dbrow.HNAME)
        return ','.join(fail_hostlist)

    def __recheck(self, hcitype, hosts):
        if hcitype == 'etcd':
            logger.info("ReCheck etcd status for hosts({})".format(hosts))
            time.sleep(5)
            self.__updatedbinfo(hcitype, hosts, 'start')
            fail_hosts = self.__check_status(hcitype, hosts)
            if fail_hosts :
                self.__etcddelete(hcitype, fail_hosts)
                time.sleep(3)
                self.__etcdstart(hcitype, fail_hosts)
                self.__updatedbinfo(hcitype, hosts, 'start')
                fail_hosts = self.__check_status(hcitype, hosts)
                if fail_hosts:
                    msg = "Failt to start hcitype({}) and hosts({})".format(hcitype, fail_hosts)
                    hcilock.raisefail(msg=msg, func='__recheck')
        else:
            self.__updatedbinfo(hcitype, hosts, opmode='start')

    def __start(self, hcitype, hosts, **kwargs):
        logger.info('Start Hcitype({}) for Container in Host {} '.format(hcitype, hosts))

        if not hcitype or not hosts:
            msg = "hcitype or hosts is empty: we will do nothing"
            hcilock.raisefail(msg=msg, func='__start')

        self.verifyauth(hcitype)

        self.hcidb.checksvclock(hcitype, hosts, cmd='start')
         
        changehosts = hosts
        if hcitype == 'ntpserver' or hcitype == 'ntpoutclient' or hcitype == 'ntpclient' :
            status = self.__ntpstart(hcitype, hosts) 
        elif hcitype == 'etcd' :
            status, changehosts = self.__etcdstart(hcitype, hosts) 
        elif hcitype == 'mon' :
            status = self.__monstart(hcitype, hosts) 
        elif hcitype == 'mgr' :
            status = self.__mgrstart(hcitype, hosts) 
        elif hcitype == 'mds' :
            status = self.__mdsstart(hcitype, hosts) 
        elif hcitype == 'rgw' :
            status = self.__rgwstart(hcitype, hosts) 
        elif hcitype == 'zbxdb' :
            status = self.__zbxdbstart(hcitype, hosts) 
        elif hcitype == 'zbxserver' :
            status = self.__zbxstart(hcitype, hosts) 
        elif hcitype == 'zbxclient' :
            status = self.__zbxclientstart(hcitype, hosts) 
        elif hcitype == 'iscsigw' :
            status = self.__iscsigwstart(hcitype, hosts) 
        elif hcitype == 'tgt' :
            status = self.__tgtstart(hcitype, hosts) 
        elif hcitype == 'prometheus' :
            status = self.__prometheusstart(hcitype, hosts) 
        elif hcitype == 'grafana' :
            status = self.__grafanastart(hcitype, hosts) 
        elif hcitype == 'nfs' :
            status = self.__nfsstart(hcitype, hosts) 
        elif hcitype == 'client' :
            status = self.__clientstart(hcitype, hosts) 
        elif hcitype == 'cloudclient' :
            if self.cclientVersion == '1':
                status = self.__cloudclientstart(hcitype, hosts) 
            else:
                status = self.__cloudclientSimpStart(hcitype, hosts) 
        elif hcitype == 'keepalived' :
            status = self.__keepalivedstart(hcitype, hosts) 
        else:
            msg = "not support for hcitype {} now:".format(hcitype)
            hcilock.raisefail(msg=msg, func='__start')

        if status:
            self.__recheck(hcitype, changehosts)

        hcilock.checkunlock()
        logger.info('Start is OK for Hcitype({})  Container in Host {}\n'.format(hcitype, hosts))
        return True, 'OK'

    def get_stopanddel_newhosts(self, hcitype, hosts, mode):
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        newhost_list = []
        if mode == 'stop':
            for dbrow in dbrows:
               if dbrow.STATE == 'running': 
                    newhost_list.append(dbrow.HNAME)
        if mode == 'delete':
            for dbrow in dbrows:
                #if dbrow.STATE == 'noexist':
                #    if hcitype == 'etcd' and hcitype == 'mon':
                #        newhost_list.append(dbrow.HNAME)
                #    continue
                if dbrow.STATE == 'deleted' or not dbrow.STATE:
                    continue
                newhost_list.append(dbrow.HNAME)
        if newhost_list:
            return ','.join(newhost_list)
        else:
            return None

    #hosts is a string
    def __stop(self, hcitype, hosts, **kwargs):
        logger.info("Stop container for hcitype {} and hosts({})".format(hcitype, hosts))
        if not hcitype or not hosts:
            msg = "hcitype or hosts is empty: we will do nothing"
            hcilock.raisefail(msg=msg, func='__stop')

        if kwargs['quick']:
            newhosts = self.get_stopanddel_newhosts(hcitype, hosts, 'stop')
            if not newhosts:
                return True, 'OK'
            hosts = newhosts

        self.hcidb.checksvclock(hcitype, hosts, cmd='stop')

        var_dict = {}
        cname = self._givecname(hcitype)
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'stop')
        hciansrun.RunFile(filename, var_dict)
        self.__updatedbinfo(hcitype, hosts)

        hcilock.checkunlock()
        return True, 'OK'

    def __comdelete(self, hcitype, hosts):
        var_dict = {}
        cname = self._givecname(hcitype)
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cluster'] = self.hcidb.cluster
        if hcitype == 'zbxdb':
            var_dict['mvpath'] = 'mysql'
        elif hcitype == 'client':
            var_dict['mvpath'] = 'client'
        else:
            var_dict['mvpath'] = cname

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'delete')

        hciansrun.RunFile(filename, var_dict)

    def __etcddelete(self, hcitype, hosts):
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'delete')
        cname = self._givecname(hcitype)
        for host in hosts.split(','):
            oldetcdmember = self.hcidb.readglobalkey('etcd-member-list')
            etcdmember = self.__etcdmemberfunc('remove', oldetcdmember, host)
            if etcdmember != oldetcdmember:
                if etcdmember:
                    self.hcidb.insertglobaldata('etcd-member-list', etcdmember)
                    self.hcidb.commit()
                    self.out_etcd_endpoints()
                else:
                    self.hcidb.deleteglobaldata('etcd-member-list')
                    self.hcidb.commit()
                    etcdfile = '/etc/hciceph/etcd_endpoints.conf'
                    if os.path.exists(etcdfile):
                        os.remove(etcdfile)     

            var_dict = {}
            var_dict = {'cname': cname}
            var_dict['hosts_string'] = host
            var_dict['pythonPath'] = self.pythonPath
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['mvpath'] = cname

            hciansrun.RunFile(filename, var_dict)

    def __monrealdelete(self, hcitype, host, deldata=True):
        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'delete')
        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = host
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['mvpath'] = 'mon'
        if deldata:
            var_dict['deldata'] = 'deldata'
        else:
            var_dict['deldata'] = 'nodel'
        hciansrun.RunFile(filename, var_dict)

    def etcdctlop(self, operate, key=None, value=None, pkey=None, endpoints=None, isexit=True):
        if not endpoints:
            endpoints = self.etcd_endpoints()
        if operate == 'cluster-health':
            healthcmd = 'etcdctl --endpoints ' + endpoints + ' cluster-health'
            iserror = True
            if key:
                number = int(key)
            else:
                number = 10
            for i in range(number):
                status, output = hcicom.getstatusoutput(healthcmd)
                if status == 0 :
                    line = output.strip().split('\n')[-1]
                    if line.find("cluster is healthy") >= 0:
                        iserror = False
                        logger.info("etcd service is ok: {}".format(output))
                        break
                logger.warning("etcd service is not ok: {}".format(output))
                logger.warning("we will waiting some time ..........")
                time.sleep(10)

            if iserror:
                logger.error("***********************************************************************")
                logger.error("etcdcmd: {}".format(healthcmd))
                logger.error("we can't continue to etcd service")
                msg = "etcd cluster is unhealth, there some error for etcd status"
                hcilock.raisefail(msg=msg, func='etcdctlop')
            return None

        if operate == 'member-list':
            listcmd = 'etcdctl --endpoints ' + endpoints + ' member list'
            (status, output) = hcicom.getstatusoutput(listcmd)
            if status:
                logger.error("***********************************************************************")
                logger.error("etcdcmd: {}".format(listcmd))
                logger.error("we can't get this etcd member ({}) from etcd service")
                msg = "etcd cluster is unhealth, there some error for etcd status"
                hcilock.raisefail(msg=msg, func='__getetcdmember')
            return output

        if value:
            if pkey:
                etcdcmd = 'etcdctl --endpoints ' + endpoints + ' ' + operate + ' /ceph-config/' + \
                          self.hcidb.cluster + '/' + pkey + '/' + key + ' ' + value
            else:
                etcdcmd = 'etcdctl --endpoints ' + endpoints + ' ' + operate + ' /ceph-config/' + \
                          self.hcidb.cluster + '/' + key + ' ' + value
        else:
            if pkey:
                etcdcmd = 'etcdctl --endpoints ' + endpoints + ' ' + operate + ' /ceph-config/' + \
                          self.hcidb.cluster + '/' + pkey + '/' + key
            else:
                etcdcmd = 'etcdctl --endpoints ' + endpoints + ' ' + operate + ' /ceph-config/' + self.hcidb.cluster + '/' + key
        logger.debug(etcdcmd)
        (status, output) = hcicom.getstatusoutput(etcdcmd)
        if isexit and status:
            msg = "etcd cluster is unhealth, there some error for etcd status"
            hcilock.raisefail(msg=msg, func='etcdctlop')
        return output

    def change_norestart(self, hcitype, host):
        self.__monrealdelete(hcitype, host, deldata=False)
        self.__monstart(hcitype, host, isrestart=False) 
        self.__recheck(hcitype, host)

    def __mondelete(self, hcitype, hosts):
        for host in hosts.split(','):
            oldmon_list = self.hcidb.readglobalkey('real-mon-list')
            if not oldmon_list:
                self.__monrealdelete(hcitype, host)
                continue

            status, monhost = self.checkmon(host)
            if status == 0:
                msg = "Mon is not right, we do not continue to delete monhost:{}".format(host)
                hcilock.raisefail(msg=msg, func='__mondelete')
            elif status == 1:
                endpoints = self.etcd_endpoints()
                self.etcdctlop('rm', key=host, value=None, pkey='mon_host', endpoints=endpoints, isexit=False)

                self.hcidb.deleteglobaldata('real-mon-list')
                self.hcidb.commit()

                self.__monrealdelete(hcitype, host)

                cephconf = '/etc/ceph/' + self.hcidb.cluster + '.conf'
                if os.path.exists(cephconf):
                    os.remove(cephconf)
                keyring = '/etc/ceph/' + self.hcidb.cluster + '.client.admin.keyring'
                if os.path.exists(keyring):
                    os.remove(keyring)
                hcicephCluster = '/etc/ceph/hciceph.cluster'
                if os.path.exists(hcicephCluster):
                    os.remove(hcicephCluster)

            else :
                if status == 2:
                    self.change_norestart(hcitype, host)
                    logger.info("Remove host from quorum mon: {}".format(host))
                    self.hciceph_operate('rmmon', host)
                    self.hciceph_operate('updatemonmap')

                    logger.info("Remove mon container: {}".format(host))
                    self.__monrealdelete(hcitype, host)
                else:
                    logger.info("Remove mon container: {}".format(host))
                    self.__monrealdelete(hcitype, host)

                    logger.info("Remove host from quorum mon: {}".format(host))
                    self.hciceph_operate('rmmon', host)
                    self.hciceph_operate('updatemonmap')

                endpoints = self.etcd_endpoints()
                self.etcdctlop('rm', key=host, value=None, pkey='mon_host', endpoints=endpoints, isexit=False)

                newmon_list = []
                isinlist = False
                for mon in oldmon_list.split(','):
                    if mon != host:
                        newmon_list.append(mon)
                    else:
                        isinlist = True
                if isinlist:
                    if newmon_list:
                        mon_list = ','.join(newmon_list)
                        self.hcidb.insertglobaldata('real-mon-list', mon_list)
                        self.hcidb.commit()
                    else:
                        #self.etcdctlop('rm', key='monSetupComplete', value=None, pkey=None, endpoints=endpoints)
                        self.hcidb.deleteglobaldata('real-mon-list')
                        self.hcidb.commit()
                self.out_cephconf(endpoints)

            time.sleep(5) 
            logger.info('Delete Hcitype({}) for Container in Host {} : OK'.format(hcitype, host))

    def __cloudclientdelete(self, hcitype, hosts):
        if self.cclientVersion == '1':
            filename = hcilock.gettempfile(self.alltempfile, hcitype, 'delete')
        else:
            filename = hcilock.gettempfile(self.alltempfile, 'cloudclientSimp', 'delete')

        endpoints = self.etcd_endpoints(check=False)

        cname = self._givecname(hcitype)
        var_dict = {}
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['mvpath'] = hcitype
        hciansrun.RunFile(filename, var_dict)

    def __delete(self, hcitype, hosts, **kwargs):
        logger.info('Delete Hcitype({}) for Container in Host {} '.format(hcitype, hosts))

        if not hcitype or not hosts:
            msg = "hcitype or hosts is empty: we will do nothing"
            hcilock.raisefail(msg=msg, func='__delete')

        if kwargs['quick']:
            newhosts = self.get_stopanddel_newhosts(hcitype, hosts, 'delete')
            if not newhosts:
                return True, 'OK'
            hosts = newhosts

        if not kwargs['forcedel']:
            status = self.__checkstop(hcitype, hosts)
            if not status:
                result = "Can't delete the running service for hcitype({}) and hosts({})".format(hcitype, hosts)
                hcilock.raisefail(msg=result, func='operation')

        self.hcidb.checksvclock(hcitype, hosts, cmd='delete')

        if hcitype == 'etcd' :
            self.__etcddelete(hcitype, hosts) 
        elif hcitype == 'mon' :
            self.__mondelete(hcitype, hosts) 
        elif hcitype == 'cloudclient' :
            self.__cloudclientdelete(hcitype, hosts) 
        else:
            self.__comdelete(hcitype, hosts)
        logger.debug('Start to update dabase')
        self.__updatedbinfo(hcitype, hosts, opmode='delete')
        logger.info('Delete Hcitype({}) for Container in Host {} : OK'.format(hcitype, hosts))

        hcilock.checkunlock()

        if hcitype == 'zbxclient':
            self.__delhost_tozbxs(hosts)

        return True, 'OK'

    def __delhost_tozbxs(self, hosts):
        zbxsrows = self.hcidb.select_svchost('zbxserver')
        zbxserverlist = []
        cname = self._givecname('zbxserver')
        for zbxsrow in zbxsrows:
            shost = zbxsrow.HNAME
            dinfo = hciansrun.dockerinfo()
            dinfo.getinspect(shost, cname)
            onestate = dinfo.Status(shost)
            if onestate == 'running':
                zbxserverlist.append(shost)
            elif onestate == 'exited':
                logger.warning("zbxserver({}) is exited, we can't del zbxclient({}) for this sever".format(shost, hosts))

        zbxapi = Zbxapi()
        for zbxserver in zbxserverlist:
            username = 'hciceph'
            passwd = 'joyocloud'
            status = zbxapi.checkzbxserver(zbxserver, username, passwd, mode='simple')
            if not status:
                msg = "Zbxserver ({}) can't accept delhost request for agent({}), we will skip this step, \
                       you can login to zbx and add it by manual".format(zbxserver, hosts)
                logger.error(msg)
                continue

            logger.info('Del agent Host({}) to ZBX Server: {}'.format(hosts, zbxserver))
            zbxapi.del_agenthost(hosts)

            #for host in hosts.split(','):
            #    logger.info('Del agent Host({}) to ZBX Server: {}'.format(host, zbxserver))
            #    zbxapi.del_agenthost(host)


    def __listact(self, hcitype, hosts, **kwargs):
        logger.info("Get container info for hcitype {} and hosts({})".format(hcitype, hosts))

        if not hcitype or not hosts:
            logger.warning("hcitype or hosts is empty: we will do nothing")
            return []

        dinfo = self.__updatedbinfo(hcitype, hosts)
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
       
        #add imageversion for update info 
        if 'image' not in kwargs or not kwargs['image']:
            return dbrows

        for dbrow in dbrows:
            hcitype = dbrow.TYPE
            if hcitype == 'ntpserver' or hcitype == 'ntpoutclient' or hcitype == 'ntpclient':
                configImage = 'IMAGE-NTPD'
            elif hcitype == 'etcd':
                configImage = 'IMAGE-ETCD'
            elif hcitype == 'zbxdb':
                configImage = 'IMAGE-ZBXDB'
            elif hcitype == 'zbxserver':
                configImage = 'IMAGE-ZABBIX'
            elif hcitype == 'zbxclient':
                configImage = 'IMAGE-ZBXAG'
            elif hcitype == 'prometheus':
                configImage = 'IMAGE-PROMETHEUS'
            elif hcitype == 'grafana':
                configImage = 'IMAGE-GRAFANA'
            elif hcitype == 'iscsigw':
                configImage = 'IMAGE-ISCSIGW'
            elif hcitype == 'tgt':
                configImage = 'IMAGE-TGTD'
            elif hcitype == 'keepalived':
                configImage = 'IMAGE-KEEPALIVED'
            elif hcitype == 'mon':
                configImage = 'IMAGE-MON'
            elif hcitype == 'mgr':
                configImage = 'IMAGE-MGR'
            elif hcitype == 'osd':
                #need modify jinyb
                configImage = 'IMAGE-OSD'
            elif hcitype == 'mds':
                configImage = 'IMAGE-MDS'
            elif hcitype == 'rgw':
                configImage = 'IMAGE-RGW'
            elif hcitype == 'nfs':
                configImage = 'IMAGE-NFS'
            elif hcitype == 'client':
                configImage = 'IMAGE-CLIENT'
            elif hcitype == 'cloudclient':
                configImage = 'IMAGE-CCLIENT'
            else:
                msg = 'Error hcitype for list : {}'.format(hcitype)
                hcilock.raisefail(msg=msg, func='__listact')

            #configImage = self.regurl + '/' + self.hcidb.imagedict[configImage]
            configImage = self.hcidb.imagedict[configImage]
            newvalue = []
            newvalue.append(dbrow.ID)
            newvalue.append(dbrow.HNAME)
            newvalue.append(dbrow.TYPE)
            newvalue.append(dbrow.STATE)

            curImage = dinfo.Image(dbrow.HNAME)
            if curImage:
                curImage = curImage[len(self.regurl)+1:]
            newvalue.append(curImage)
            newvalue.append(configImage)
            if configImage == curImage:
                newvalue.append('Image Same')
            else:
                newvalue.append('Image not Same')
            dbrow.value = newvalue
        return dbrows

    def __oneviewlogs_apifollow(self, hcitype, host):
        cname = self._givecname(hcitype)
        host = host
        cmd = 'ssh {} docker logs -f {}  2>&1'.format(host, cname)
        popen=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=True)
        while True:
            line=popen.stdout.readline().strip()
            #line=popen.stderr.readline().strip()
            popen.poll()
            #popen.communicate()
            if line == None:
                break
            if line:
                yield line+'\n'
            else:
                time.sleep(0.01)

    def __oneviewlogs(self, hcitype, host, **kwargs):
        follow = kwargs['follow']
        cname = self._givecname(hcitype)
        if hcicom.runincmdmode and follow:
            cmd = 'ssh {} docker logs -f {} '.format(host, cname)
        else:
            cmd = 'ssh {} docker logs {} 2>&1 | tail -n {}'.format(host, cname, hcicom.logsmaxline)

        print("Host {} and containter {} logs is:".format(host, cname))
        print('*********************************************************************************************')
        if hcicom.runincmdmode and follow:
            status = os.system(cmd)
        else:
            (status, output) = hcicom.getstatusoutput(cmd)
            return output
        print('*********************************************************************************************')
        if status:
            msg = 'There some error in this command'
            hcilock.raisefail(msg=msg, func='__viewlogs')
        else:
            return 'Finish OK'

    def __viewlogs(self, hcitype, host, **kwargs):
        follow = kwargs['follow']
        if hcicom.runincmdmode or not follow:
            return self.__oneviewlogs(hcitype, host, **kwargs)
        else:
            return self.__oneviewlogs_apifollow(hcitype, host)

    def prepare_operation(self, operate, hcitypes, hosts):
        #hcilock.checkhcitypes(hcitypes)
        dbrows = []
        for hcitype in hcitypes.split(','):
            if hosts == None :
                acthosts = self.hcidb.readhosts(hcitype)
            else:
                acthosts = hosts
            if not acthosts:
                logger.warning("no host({}) for hcitype {} in cluster system".format(acthosts, hcitype))
                continue
            self._checkindb(hcitype, acthosts)
            onedbrow = SVCRow()
            onedbrow.TYPE = hcitype
            onedbrow.HNAME = acthosts
            dbrows.append(onedbrow)
        return dbrows

    def operation(self, operate, **kwargs):
        hcitypes = None
        hosts = None
        if 'hcitypes' in kwargs:
            hcitypes = kwargs.pop('hcitypes')
        if 'hosts' in kwargs:
            hosts = kwargs.pop('hosts')

        if operate == 'start' or operate == 'start_hosts' or operate == 'start_svcid' :
            opfunc = self.__start
        if operate == 'stop' or operate == 'stop_hosts' or operate == 'stop_svcid' :
            opfunc = self.__stop
        if operate == 'delete' or operate == 'delete_hosts' or operate == 'delete_svcid' :
            opfunc = self.__delete
        if operate == 'listact' or operate == 'listact_hosts' or operate == 'listact_svcid':
            opfunc = self.__listact
        if operate == 'logs' or operate == 'logs_svcid':
            opfunc = self.__viewlogs

        if operate == 'start' or operate == 'stop' or operate == 'delete' or operate == 'listact' or operate == 'logs':
            if hcitypes:
                dbrows = self.prepare_operation(operate, hcitypes, hosts)
            else:
                msg = "You should have hcitypes {} for operation {}".format(hcitypes, operate)
                hcilock.raisefail(msg=msg, func='operation')
        elif operate == 'start_hosts' or operate == 'stop_hosts' or \
             operate == 'delete_hosts' or operate =='listact_hosts':
            if hosts :
                dbrows = self.hcidb.select_host_svc(hosts)
                if dbrows:
                    row_dict = {}
                    for dbrow in dbrows:
                        if dbrow.TYPE == 'ntpoutclient' or dbrow.TYPE == 'zbxdb':
                            continue
                        if dbrow.TYPE not in row_dict:
                            row_dict[dbrow.TYPE] = []
                        row_dict[dbrow.TYPE].append(dbrow)
                    dbrows = []
                    for hcitype in hcicom.allsvctypes:
                        if hcitype in row_dict:
                            dbrows.extend(row_dict[hcitype])
            else:
                msg = "You should have hosts for operation {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
        elif operate == 'start_svcid' or operate == 'stop_svcid' or \
             operate == 'delete_svcid' or operate == 'listact_svcid' or operate == 'logs_svcid':
            if 'IDs' in kwargs:
                if operate == 'logs_svcid':
                    dbrows = self.hcidb.selectID('svc', kwargs['IDs'], composite=False)
                else:
                    dbrows = self.hcidb.selectID('svc', kwargs['IDs'])
            else:
                msg = "You should have IDs for operation {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
        else:
            msg = "Not a right operate {}".format(operate)
            hcilock.raisefail(msg=msg, func='operation')

        if not dbrows:
            msg = "Can't find any value for this {}".format(operate)
            logger.warning(msg)
            if operate == 'logs':
                hcilock.raisefail(msg=msg, func='operation')
            #return None

        if operate == 'logs' or operate == 'logs_svcid':
            if len(dbrows) > 1:
                msg = "list logs only support one container for operate {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
            for dbrow in dbrows:
                result = opfunc(dbrow.TYPE, dbrow.HNAME, **kwargs)
                return result
        elif operate == 'listact' or operate == 'listact_hosts' or operate == 'listact_svcid':
            result = []
            for dbrow in dbrows:
                oneresult = opfunc(dbrow.TYPE, dbrow.HNAME, **kwargs)
                if oneresult:
                    result.extend(oneresult)
            return result
        else:
            '''
            zbxdb = []
            zbxserver = []
            allrows = []
            for dbrow in dbrows:
                if dbrow.TYPE == 'zbxdb':
                    zbxdb.append(dbrow)
                elif dbrow.TYPE == 'zbxserver':
                    zbxserver.append(dbrow)
                else: 
                    allrows.append(dbrow)
            if zbxdb:
                allrows.extend(zbxdb)
            if zbxserver:
                allrows.extend(zbxserver)
            '''
            allrows = dbrows
            if not allrows:
                return None

            for dbrow in allrows:
                status, msg = opfunc(dbrow.TYPE, dbrow.HNAME, **kwargs)
                if not status:
                    return msg

            if kwargs['display']:
                result = []
                for dbrow in allrows:
                    dbrow.STATE = None
                    newrows = self.hcidb.select(dbrow)
                    if newrows:
                        result.extend(newrows)
                return result
            else:
                return None
           
    def clear_etcd_data(self):
        endpoints = self.etcd_endpoints()
        listcmd = 'etcdctl --endpoints ' + endpoints + ' rm -r /ceph-config/' + self.hcidb.cluster
        logger.info(listcmd)
        (status, output) = hcicom.getstatusoutput(listcmd)
        return 
        '''
        if status:
            logger.error("You should check etcd cluster-health, maybe you need to start some stop etcd container")
            msg = "etcd cluster is unhealth, or cluster key({}) is none. There some error for etcd status {}".format(self.hcidb.cluster, endpoints)
            hcilock.raisefail(msg=msg, func='clear_etcd_data')
        '''

    def delete_etcd(self):
        hcitype = 'etcd'
        hosts = self.hcidb.readhosts(hcitype)
        logger.info('Delete etcd for Container in all Host({})'.format(hosts))
        if not hosts:
            return

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'delete')
        cname = self._givecname(hcitype)

        var_dict = {}
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['mvpath'] = cname
        hciansrun.RunFile(filename, var_dict)

        self.__updatedbinfo(hcitype, hosts, opmode='delete')
        self.hcidb.deleteglobaldata('etcd-member-list')
        self.hcidb.insertglobaldata('cephfs-create', False)
        self.hcidb.insertglobaldata('init-rgwpool', False)
        initconfig = False
        self.hcidb.insertglobaldata('init-config', initconfig)
        self.hcidb.commit()

        etcdfile = '/etc/hciceph/etcd_endpoints.conf'
        if os.path.exists(etcdfile):
            os.remove(etcdfile)

        logger.info('Delete etcd for Container in all Host({}) : OK'.format(hosts))

    def delete_mon(self):
        hcitype = 'mon'
        hosts = self.hcidb.readhosts(hcitype)
        logger.info('Delete mon for Container in all Host({})'.format(hosts))
        if not hosts:
            return

        self.__monrealdelete(hcitype, hosts)
        self.__updatedbinfo(hcitype, hosts, opmode='delete')
        endpoints = self.etcd_endpoints(check=False)
        if endpoints :
            etcdcmd = 'etcdctl --endpoints ' + endpoints + ' rm -r /ceph-config/' + self.hcidb.cluster + '/mon_host'
            hcicom.getstatusoutput(etcdcmd)

        self.hcidb.deleteglobaldata('real-mon-list')
        self.hcidb.commit()

        cephconf = '/etc/ceph/' + self.hcidb.cluster + '.conf'
        if os.path.exists(cephconf):
            os.remove(cephconf)
        keyring = '/etc/ceph/' + self.hcidb.cluster + '.client.admin.keyring'
        if os.path.exists(keyring):
            os.remove(keyring)

        logger.info('Delete mon for Container in all Host({}) : OK'.format(hosts))

    def sync_time(self, hosts):
        hcitype = 'ntpclient'
        dbrows = self.hcidb.select_svchost(hcitype, hosts)
        if not dbrows:
            if hosts:
                msg = "no host({}) for hcitype {} in cluster system".format(hosts, hcitype)
            else:
                msg = "no host for hcitype {} in cluster system".format(hcitype)
            logger.error(msg)
            return None, msg

        newhosts = []
        for dbrow in dbrows:
            newhosts.append(dbrow.HNAME)

        dinfo = hciansrun.dockerinfo()
        hosts = ','.join(newhosts)
        cname = self._givecname(hcitype)
        dinfo.getinspect(hosts, cname)
        errorHost = []
        for host in newhosts:
            state = dinfo.Status(host)
            if state == 'running':
                errorHost.append(host)

        if errorHost:
            msg = 'some ntpclient containers are running in hosts({}), we can not run synctime'.format(','.join(errorHost))
            logger.error(msg)
            return None, msg

        cname = 'ntpdate-ntpc'
        var_dict = {}
        var_dict['hosts_string'] = ','.join(newhosts)
        var_dict['pythonPath'] = self.pythonPath
        var_dict['hcitype'] = 'ntpdate'
        var_dict['cname'] = cname
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-NTPD']

        ntps_list = self.hcidb.readhosts('ntpserver', mode='list')
        ntpserver = ''
        for tmphost in ntps_list:
            ntpserver = tmphost
            break
        if not ntpserver:
            msg = "no ntp server host in cluster system, we can not run sync time"
            logger.error(msg)
            return None, msg

        var_dict['ntpserver'] = ntpserver

        filename = hcilock.gettempfile(self.alltempfile, hcitype, 'start')
        hciansrun.RunFile(filename, var_dict)

        var_dict['cluster'] = self.hcidb.cluster
        var_dict['mvpath'] = cname
        delfilename = hcilock.gettempfile(self.alltempfile, 'ntpclient', 'delete')

        dinfo = hciansrun.dockerinfo()
        host_list1 = newhosts
        for i in range(6):
            hosts = ','.join(host_list1)
            dinfo.getinspect(hosts, cname)
            host_list2 = []
            for host in host_list1:
                state = dinfo.Status(host)
                if state == 'running':
                    host_list2.append(host)
                else:
                    logger.info("ntpdate is finished : {}".format(host))

            if host_list2:
                host_list1 = host_list2
                time.sleep(10)
            else:
                break

        hciansrun.RunFile(delfilename, var_dict)
        msg = "sync time to host({}) for hcitype {} in cluster system".format(newhosts, hcitype)
        return True, msg


