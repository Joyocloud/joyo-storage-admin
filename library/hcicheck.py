#!/usr/bin/env python3
import sys, yaml, os, time, logging, json
from library import hcicom, hcilock, hcisql, hciansrun
from library.sqlfunc import Nodedata
from library.hcicom import logger, logger2
import IPy, multiprocessing

def downloadimage(queue, filename, host, pythonPath, imageurl, imagetag):
    var_dict = {}
    var_dict['hosts_string'] = host
    var_dict['pythonPath'] = pythonPath
    var_dict['imageurl'] = imageurl
    var_dict['imagetag'] = imagetag
    status, result = hciansrun.RunFile(filename, var_dict, isexit=False)
    queue.put(result)

class check:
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

        self.pipconf = self.hcidb.readglobalkey('pipconf_url')
        if not self.pipconf:
            self.pipconf = 'lan'

        self.progressimage = self.hcidb.readglobalkey('progress-image')
        self.alltempfile = hcilock.alltempfile(self.hcidb.tempversion)

    def close(self):
        if self.closedb:
            self.hcidb.closedb()

    def __checkdb(self, hosts):
        dbhosts = self.hcidb.readallhosts()
        for host in hosts.split(','):
            if not host in dbhosts:
                msg = "can't find host({}) in cluster system".format(host)
                hcilock.raisefail(msg=msg, func='__checkdb')

    def checkonessh(self, hosts, checkdb=True):
        from library import sshfunc
        port = 22
        username = 'root'
        filename = self.alltempfile.sshpasstemp
        if checkdb:
            self.__checkdb(hosts)

        result = {}
        for host in hosts.split(','):
            logger.info('Check Host %s for SSH Login no password' % host)
            oneresult = sshfunc.sshconnect(host, port, username, filename)
            hcicom.mergeresult(result, oneresult)
            if hcicom.runincmdmode:
                logger.info('Check Host %s for SSH Login no password : OK' % host)
        return result

    def setuponessh(self, host, password):
        from library import sshfunc
        port = 22
        username = 'root'
        filename = self.alltempfile.sshpasstemp
        self.__checkdb(host)
        result = sshfunc.sshconnect2(host, port, username, password, filename)
        return result

    def checkssh(self):
        host_list = self.hcidb.readallhosts(mode = 'list')
        host_list.sort()
        result = {}
        for host in host_list:
            oneresult = self.checkonessh(host, checkdb=False)
            hcicom.mergeresult(result, oneresult)
        if hcicom.runincmdmode:
            logger.info('All Host is OK for SSH Login no password\n')
        return result

    def checkonenetwork(self, hosts, isosdnet=True, checkdb=True):
        logger.info("Check host netowrk for host({})".format(hosts))
        if checkdb:
            self.__checkdb(hosts)

        publicnet = self.hcidb.readglobalkey('PUBLICNET') 
        clusternet = self.hcidb.readglobalkey('CLUSTERNET')
        logger.info("The pulicnet is {}".format(publicnet))
        if not clusternet  or clusternet == publicnet :
            logger.info("You don't have a cluster net for hciceph")
            clusternet = publicnet
        else:
            logger.info("The clusternet is {}".format(clusternet))

        publicips = IPy.IP(publicnet)
        clusterips = IPy.IP(clusternet)
        var_dict = {}
        var_dict['hosts_string'] = hosts
        filename = hcicom.checkhostinfotemp
        status_ok, status_fail, status_unreachable = hciansrun.RunAPIFile2(filename, var_dict)

        allresult = []
        result = hciansrun.statustoresult(status_ok, mode='ok', publicnet=self.hcidb.publicnet)
        for ipinfo in result:
            hostpubip = ''
            hostclsip = ''
            haveclsip = False   
            host = ipinfo['host']
            hostip = ''
            allips = ''
            for ipname, ipvalue in ipinfo.items():
                if ipname == 'defaultip':
                    hostip = ipvalue
                    if hostip:
                        if hostip in publicips:
                            hostpubip = hostip
                            logger.info("Host {} default ipv4 address ({}) in public  net: OK".format(host, hostip))
                        else:
                            logger.error("Host {} default ipv4 address ({}) in public net : ERROR".format(host, hostip))
                    else:
                        logger.error("Host {} one ipv4 address must be in public net : ERROR".format(host))

                if ipname == 'allipaddress':
                    if isosdnet:
                        if checkdb:
                            hcitype = self.hcidb.readhost_osd(host)
                            if hcitype != 'osd':
                                continue
                        haveclsip = True
                        allips = ipvalue
                        for oneip in allips:
                            if oneip in clusterips:
                                hostclsip = oneip
                                logger.info("Host {} cluster ipv4 address ({}) in cluster net: OK".format(host, oneip))
                        if not hostclsip:
                            logger.info("Host {} cluster ipv4 address ({}) in cluster net: ERROR".format(host, oneip))
            if haveclsip:
                if hostpubip and hostclsip:
                    hostvalue = {'host': host, 'state': 'OK', 'publicip': hostpubip, 'hostclsip': hostclsip}
                elif hostpubip:
                    isok = False
                    hostvalue = {'host': host, 'state': 'Fail', 'publicip': hostpubip, 'hostclsip': allips}
                else:
                    isok = False
                    hostvalue = {'host': host, 'state': 'Fail', 'publicip': hostip, 'hostclsip': allips}
            else:
                if hostpubip:
                    hostvalue = {'host': host, 'state': 'OK', 'publicip': hostpubip}
                else:
                    host
                    isok = False
                    hostvalue = {'host': host, 'state': 'Fail', 'publicip': hostip}
            allresult.append(hostvalue)

        result = hciansrun.statustoresult(status_fail, mode='fail', publicnet=self.hcidb.publicnet)
        if result:
            allresult.extend(result)
        result = hciansrun.statustoresult(status_unreachable, mode='unreachable', publicnet=self.hcidb.publicnet)
        if result:
            allresult.extend(result)

        allresult.append({'host':'netinfo', 'state':'OK', 'publicnet': publicnet, 'clusternet': clusternet})

        for oneresult in allresult:
            if oneresult['state'] == 'Fail':
                allresult.append({'Message': 'Check network is error'})
                hcilock.raisefail(msg=allresult, func='checkonenetwork', cmd='checknet', form=True)

        return {'checknetwork': allresult}

    def checknetwork(self):
        logger.info("Check host network for all hosts")
        #hosts = self.hcidb.readhosts(','.join(hcicom.allsvctypes))
        hosts = self.hcidb.readallhosts()
        result =  self.checkonenetwork(hosts, isosdnet=True, checkdb=True)
        logger.info("Check host network is OK for all hosts\n")
        return result

    def checkonehostinfo(self, hosts, checkdb=True):
        logger.info("Check host information for host({})".format(hosts))
        if checkdb:
            self.__checkdb(hosts)
        result = hciansrun.gethostinfo(hosts, mode='all', publicnet = self.hcidb.publicnet) 
        for onenodeinfo in result['hostinfo']:
            host = onenodeinfo['host']
            noderow = self.hcidb.selectnode(host)
            defaultip =  onenodeinfo['defaultip']
            allips =  onenodeinfo['allipaddress']
            dbdefaultip = noderow.getvalue('PubIP')
            tmpips = noderow.getvalue('OtherIP')
            if tmpips:
                dbotherips = tmpips.split(',')
            else:
                dbotherips = []
            isupdatedb = False
            if defaultip == dbdefaultip:
                for oneip in allips:
                    if (oneip not in dbotherips) and oneip != defaultip :
                        isupdatedb = True
            elif defaultip:
                isupdatedb = True

            if isupdatedb:
                otherips = []
                for ip in allips:
                    if ip != defaultip:
                        otherips.append(ip)
                newrow = Nodedata()
                newrow.setvalue('PubIP', defaultip)
                if otherips:
                    newrow.setvalue('OtherIP', ','.join(otherips))
                self.hcidb.updatenode(newrow, noderow)
        return result

    def checkhostinfo(self):
        logger.info("Check host info for all hosts")
        hosts = self.hcidb.readallhosts()
        result = self.checkonehostinfo(hosts, checkdb=False)
        logger.info("Check host info is OK for all hosts\n")
        return result

    def checkonehostsysinfo(self, hosts, checkdb=True):
        logger.info("Check host system information for host({})".format(hosts))
        if checkdb:
            self.__checkdb(hosts)
        result = hciansrun.gethostallinfo(hosts) 
        return result

    def checkhostsysinfo(self):
        logger.info("Check host system info for all hosts")
        hosts = self.hcidb.readallhosts()
        result = self.checkonehostsysinfo(hosts, checkdb=False)
        logger.info("Check host system info is OK for all hosts\n")
        return result

    def get_id_disk(self, host, disks):
        var_dict = {}
        var_dict['hosts_string'] = host
        var_dict['osd_disks'] = disks

        filename = hcicom.osdiddisktemp
        result = hciansrun.RunAPIFile(filename, var_dict)
        values = result[host]

        iddisks = None

        if 'stdout' in values[0]['osd_iddisk']:
            output = values[0]['osd_iddisk']['stdout']
            try:
                iddisks = json.loads(output)
            except Exception as e:
                print(e)
                msg = "can't get real disk for row: {} {}".format(host, disks)
                hcilock.raisefail(msg=msg, func='get_id_disk')

        if not iddisks:
            msg = "can't get real disk for row: {} {}".format(host, disks)
            hcilock.raisefail(msg=msg, func='get_id_disk')

        return iddisks

    def getDiskInfo(self, ansInfo):
        diskInfo = {}
        for hostName, hostValue in ansInfo.items():
            if not isinstance(hostValue, dict) or 'ansible_devices' not in hostValue:
                msg = "can't find host({}) disk infomation".format(hostName)
                hcilock.raisefail(msg=msg, func='__getDiskInfo')

            diskList = []
            for diskName, diskValue in hostValue['ansible_devices'].items():
                if 'removable' in diskValue and diskValue['removable'] == 1:
                    continue

                if 'partitions' in diskValue:
                    for partName in diskValue['partitions'].keys():
                        diskList.append("/dev/" + partName)

                diskList.append("/dev/" + diskName)

            diskInfo[hostName] = diskList

        allDiskInfo = {}
        for hostName, diskList in diskInfo.items():
            idDisks = self.get_id_disk(hostName, ','.join(diskList))
            allDiskInfo[hostName] = idDisks

        return allDiskInfo
        

    def checkonehostdiskinfo(self, hosts, checkdb=True):
        logger.info("Check host disk information for host({})".format(hosts))
        if checkdb:
            self.__checkdb(hosts)
        result = hciansrun.gethostallinfo(hosts) 
        result = self.getDiskInfo(result)
        print(result)
        return result
        return {"Success": "OK"}

    def checkhostdiskinfo(self):
        logger.info("Check host system info for all hosts")
        hosts = self.hcidb.readallhosts()
        result = self.checkonehostdiskinfo(hosts, checkdb=False)
        logger.info("Check host system info is OK for all hosts\n")
        return result

    def checkonedocker(self, hosts, checkdb=True):
        logger.info("Check docker service for host({}) and add hciceph registry for docker".format(hosts))
        if checkdb:
            self.__checkdb(hosts)
 
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['dockerversion'] = self.hcidb.readglobalkey('dockerversion')
        logger.debug("checkdocker-var_dictis : {}".format(var_dict))

        result = []
        logger.info("Check docker service is installed")
        filename = self.alltempfile.checkdockertemp
        status, result = hciansrun.RunFile(filename, var_dict, isexit=False)
        if not status:
            hcilock.raisefail(msg=result, func='checkonedocker', cmd='checkdocker', form=True)

        logger.info("Check docker service is installed : OK")

        filename = self.alltempfile.dockerconftemp
        var_dict['regurl'] = self.regurl
        logger.info("Check private registory is added:{}".format(self.regurl))
        status, result = hciansrun.RunFile(filename, var_dict, isexit=False)
        if not status:
            hcilock.raisefail(msg=result, func='checkonedocker', cmd='checkdocker', form=True)
        logger.info("Check private registory is added:{} : OK".format(self.regurl))
        logger.info("Check docker service for hosts({}) and add hciceph registry for docker : OK".format(hosts))
        if result:
            return {'checkdocker': result}
        else:
            msg = "there are some error'"
            return {'checkdocker':{'state': 'Fail', 'msg': msg}}

    def checkdocker(self):
        logger.info("Check docker service for all hosts and add hciceph registry for docker")
        hosts = self.hcidb.readallhosts()
        logger.debug("checkdocker-host list is : {}".format(hosts))
        result = self.checkonedocker(hosts, checkdb=False)
        logger.info("Check docker service is OK for all hosts\n")
        return result

    def checkonepython(self, hosts, pythonPath, pipPath, checkdb=True):
        logger.info("Check pip and docker for hosts:({})".format(hosts))
        if checkdb:
            self.__checkdb(hosts)

        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['pythonPath'] = pythonPath
        var_dict['pipPath'] = pipPath
        logger.debug("checkpython-var_dictis : {}".format(var_dict))

        if self.pipconf == 'wan':
            filename = self.alltempfile.checkpythontemp
        elif self.pipconf == 'lan':
            filename = self.alltempfile.checkpython2temp
        elif self.pipconf == 'none':
            return {'checkpython': "no check python"}
        else:
            return {'checkpython': "no check python"}

        status, result = hciansrun.RunFile(filename, var_dict, isexit=False)
        if not status:
            hcilock.raisefail(msg=result, func='checkonepython', cmd='checkpython', form=True)
        logger.info("Check pip and docker for hosts({}) : OK".format(hosts))
        return {'checkpython': result}
 
    def checkpython(self):
        logger.info("Check ansbile docker for python for all hosts")
        hosts = self.hcidb.readallhosts()
        pythonPath = self.hcidb.readglobalkey('pythonPath')
        pipPath = self.hcidb.readglobalkey('pipPath')
        result = self.checkonepython(hosts, pythonPath, pipPath, checkdb=False)
        logger.info("Check ansbile docker for python is OK for all hosts\n")
        return result

    def checkoneimage(self, hosts, checkdb=True):
        result = []
        pythonPath = self.hcidb.readglobalkey('pythonPath')
        for host in hosts.split(','):
            oneresult = self.checkonehostimage(host, pythonPath, checkdb=checkdb)
            result.extend(oneresult)
        return {'checkimage': result}

    def getoneimage(self, filename, host, imageurl, imagetag):
        queue = multiprocessing.Queue()
        p = multiprocessing.Process(target=downloadimage, args=(queue, filename, host, imageurl, imagetag))
        p.start()
        result = None

        times = 0
        result = []
        while True:
            try:
                times += 1
                if times % 10 == 0:
                    print('Check or Download image {} for host {}, please waiting ......'.format(imageurl+':'+imagetag, host))
                time.sleep(1)
                result = queue.get(False)
                break
            except Exception as e:  
                pass

        p.terminate()

        if isinstance(result, list):
            for oneresult in result:
                if isinstance(oneresult, dict):
                    oneresult['image'] = imageurl + ':' + imagetag
                if oneresult['state'] == 'Fail':
                    hcilock.raisefail(msg=result, func='getoneimage', cmd='checkimage', form=True)
        return result

    def checkonehostimage(self, host, pythonPath, checkdb=True):
        if checkdb:
            self.__checkdb(host)

        imagelist = self.hcidb.readglobalkeys('IMAGE-*')
        logger.debug('imageurl:{}'.format(imagelist))
        filename = self.alltempfile.checkimagetemp
        hcitypes = self.hcidb.readhost_svcosd(host, mode='list')
        imagetypes = {}
        if 'ntpserver' in hcitypes:
            imagetypes['IMAGE-NTPD'] = True
        if 'ntpclient' in hcitypes:
            imagetypes['IMAGE-NTPD'] = True
        if 'ntpoutclient' in hcitypes:
            imagetypes['IMAGE-NTPD'] = True
        if 'etcd' in hcitypes:
            imagetypes['IMAGE-ETCD'] = True
        if 'zbxdb' in hcitypes:
            imagetypes['IMAGE-ZBXDB'] = True
        if 'zbxserver' in hcitypes:
            imagetypes['IMAGE-ZABBIX'] = True
        if 'zbxclient' in hcitypes:
            imagetypes['IMAGE-ZBXAG'] = True
        if 'iscsigw' in hcitypes:
            imagetypes['IMAGE-ISCSIGW'] = True
        if 'tgt' in hcitypes:
            imagetypes['IMAGE-TGTD'] = True
        if 'grafana' in hcitypes:
            imagetypes['IMAGE-GRAFANA'] = True
        if 'keepavlied' in hcitypes:
            imagetypes['IMAGE-KEEPALIVED'] = True

        if 'mon' in hcitypes:
            imagetypes['IMAGE-MON'] = True
        if 'mgr' in hcitypes:
            imagetypes['IMAGE-MGR'] = True
        if 'osd' in hcitypes:
            imagetypes['IMAGE-OSD'] = True
        if 'mds' in hcitypes:
            imagetypes['IMAGE-MDS'] = True
        if 'rgw' in hcitypes:
            imagetypes['IMAGE-RGW'] = True
        if 'nfs' in hcitypes:
            imagetypes['IMAGE-NFS'] = True
        if 'client' in hcitypes:
            imagetypes['IMAGE-CLIENT'] = True
        if 'cloudclient' in hcitypes:
            imagetypes['IMAGE-CCLIENT'] = True
        if 'prometheus' in hcitypes:
            imagetypes['IMAGE-PROMETHEUS'] = True

        imagetypes['IMAGE-HCIBASE'] = True
        if not imagetypes:
            logger.info("no hcitypes in this host:{}".format(host))
            return

        allresult = []
        for imagekey in imagetypes.keys():
            image = imagelist[imagekey].split(':')
            imagetag = image[-1]
            imageurl = self.regurl + '/' + ':'.join(image[0:-1])
            logger.info("Check docker image {}:{} for host:{}".format(imageurl, imagetag, host))

            if hcicom.runincmdmode and self.progressimage == 'True' :
                oneresult = self.getoneimage(filename, host, pythonPath, imageurl, imagetag)
                allresult.extend(oneresult)
            else:
                var_dict = {}
                var_dict['hosts_string'] = host
                var_dict['pythonPath'] = pythonPath

                var_dict['imageurl'] = imageurl
                var_dict['imagetag'] = imagetag
                logger.debug("checkimage-var_dictis : {}".format(var_dict))

                status, result = hciansrun.RunFile(filename, var_dict, isexit=False)
                if result == 'OK':
                    continue

                if not result:
                    msg = "image not found for : {}:{}".format(imageurl, imagetag)
                    hcilock.raisefail(msg=msg, func='checkoneimage', cmd='checkimage', form=True)

                for oneresult in result:
                    if isinstance(oneresult, dict):
                        oneresult['image'] = imageurl + ':' + imagetag
                    if oneresult['state'] == 'Fail':
                        hcilock.raisefail(msg=result, func='checkoneimage', cmd='checkimage', form=True)

                allresult.extend(result)

            logger.info("Check docker image {}:{} for host:{} : OK\n".format(imageurl, imagetag, host))

        return allresult

    def checkimage(self):
        imagelist = self.hcidb.readglobalkeys('IMAGE-*')
        logger.debug('imageurl:{}'.format(imagelist))
        imagetypes = [
            {'IMAGE-NTPD':       ['ntpserver', 'ntpoutclient', 'ntpclient']},
            {'IMAGE-ETCD':       ['etcd']},
            {'IMAGE-MON':        ['mon']},
            {'IMAGE-MGR':        ['mgr']},
            {'IMAGE-OSD':        ['osd']},
            {'IMAGE-MDS':        ['mds']},
            {'IMAGE-RGW':        ['rgw']},
            {'IMAGE-NFS':        ['nfs']},
            {'IMAGE-CLIENT':     ['client']},
            {'IMAGE-CCLIENT':    ['cloudclient']},
            {'IMAGE-ZABBIX':     ['zbxserver']},
            {'IMAGE-ZBXDB':      ['zbxdb']},
            {'IMAGE-ZBXAG':      ['zbxclient']},
            {'IMAGE-ISCSIGW':    ['iscsigw']},
            {'IMAGE-TGTD':       ['tgt']},
            {'IMAGE-GRAFANA':    ['grafana']},
            {'IMAGE-PROMETHEUS': ['prometheus']},
            {'IMAGE-KEEPALIVED': ['keepalived']}
            ]

        filename = self.alltempfile.checkimagetemp

        allresult = []
        pythonPath = self.hcidb.readglobalkey('pythonPath')
        logger.info("Check Docker Image for all hosts")

        for imagetype in imagetypes:
            for imagekey, hcitypes in imagetype.items():
                host_list = []
                for hcitype in hcitypes:
                    onehost_list = self.hcidb.readhosts(hcitype, mode='list')
                    if onehost_list:
                        host_list.extend(onehost_list)
                if not host_list:
                    continue
                host_list = set(host_list)
                image = imagelist[imagekey].split(':')
                imagetag = image[-1]
                imageurl = self.regurl + '/' + ':'.join(image[0:-1])
                logger.info("Check docker image {}:{} for hosts:{}".format(imageurl, imagetag, host_list))
                logger.debug("checkimage host:{} and image: {}:{}".format(host_list, imageurl, imagetag))

                if hcicom.runincmdmode and self.progressimage == 'True' :
                    hosts = ','.join(host_list)
                    oneresult = self.getoneimage(filename, hosts, imageurl, imagetag)
                    allresult.extend(oneresult)
                else:
                    hosts = ','.join(host_list)
                    var_dict = {}
                    var_dict['hosts_string'] = hosts
                    var_dict['pythonPath'] = pythonPath
                    var_dict['imageurl'] = imageurl
                    var_dict['imagetag'] = imagetag
                    status, result = hciansrun.RunFile(filename, var_dict, isexit=False)
                    if result == 'OK':
                        continue
                    for oneresult in result:
                        if isinstance(oneresult, dict):
                            oneresult['image'] = imageurl + ':' + imagetag
                        if oneresult['state'] == 'Fail':
                            hcilock.raisefail(msg=result, func='checkimage', cmd='checkimage', form=True)
                    allresult.extend(result)

                logger.info("Check docker image {}:{} for hosts:{} : OK".format(imageurl, imagetag, hosts))
        logger.info("Check Docker Image is OK for all hosts\n")
        return {'checkimage': allresult}

def main(argv):
    hcicom.SetLog()
    logger.setLevel(logging.DEBUG)
    logger2.setLevel(logging.DEBUG)
    self.hcidb = hcisql.hcisql()
    hcidb.opendb()
    checkdocker()
    hcidb.closedb()

if __name__ == "__main__":
   main(sys.argv[1:])
