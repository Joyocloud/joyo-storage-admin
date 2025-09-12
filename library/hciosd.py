#!/usr/bin/env python3
import sys, os, json, logging
from library import hcicom, hcilock, hciansrun, hcisql, hcibasetype
from library.hcicom import logger, logger2
from library.sqlfunc import OSDRow
import uuid, time
import subprocess

class hciosd(hcibasetype.hcibasetype):
    def __init__(self, hcidb=None):
        hcibasetype.hcibasetype.__init__(self, hcidb)
        #super(hciosd, self).__init__(hcidb)
        self.__osdwaittimes = int(self.hcidb.readglobalkey('osdwaittimes'))
        self.__shortsleep = int(self.hcidb.readglobalkey('shortsleep'))
        self.__osdretrytimes = int(self.hcidb.readglobalkey('osdretrytimes'))
        self.__autocorrect = os.environ.get("AUTO_CORRECT_OSD")
        if not self.__autocorrect:
            self.__autocorrect = self.hcidb.readglobalkey('autocorrect')

        self.__MAXOSD_ONEOP = self.hcidb.readglobalkey('MAXOSD_ONEOP')
        if not self.__MAXOSD_ONEOP:
            self.__MAXOSD_ONEOP = 100
        else:
            self.__MAXOSD_ONEOP = int(self.__MAXOSD_ONEOP)

    def _givecname(self, disk):
        if not disk:
            return None
        diskid = disk.split('/')[-1]
        cname = self.hcidb.cluster + '-osd-' + diskid
        return cname

    def __checkstop(self, osdrow, oldcname):
        if oldcname:
            cname = oldcname
        else:
            cname = self.__givecname(osdrow.disk)

        if osdrow.CNAME != None and osdrow.CNAME != cname:
            msg = "it is't right container name for {} diff {}".format(cname, osdrow.CNAME)
            hcilock.raisefail(msg=msg, func='__checkstop')

        dinfo = hciansrun.dockerinfo()
        host = osdrow.HNAME
        dinfo.getinspect(host, cname)
        state = dinfo.Status(host)
        if state == 'running':
            logger.error("Can't delete osd container for running state: {}".format(host))
            return False
        return True

    def __getosdinfo_onetime(self, osdrow):
        host = osdrow.HNAME
        var_dict = {}
        var_dict['hosts_string'] = host
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = osdrow.CNAME
        var_dict['osd_disk'] = osdrow.disk

        filename = hcicom.osdinfotemp
        result = hciansrun.RunAPIFile(filename, var_dict)
        values = result[host]

        stat = None
        if 'stdout' in values[0]['osd_status']:
            stat = values[0]['osd_status']['stdout']

        if stat:
            if stat.find('Error response from daemon: No such container') == 0 :
                return None

            hcicephpath='/var/lib/ceph/osd/' + self.hcidb.cluster
            if stat.find(hcicephpath) >= 0:
                return stat

        logger.debug("waiting the osdstate for host({}) and disk({})..........................".format(host, osdrow.disk))
        return 'waiting'

    def __get_real_disk(self, host, cname, disk):
        var_dict = {}
        var_dict['hosts_string'] = host
        var_dict['pythonPath'] = self.pythonPath
        if cname:
            var_dict['cname'] = cname
        else:
            var_dict['cname'] = 'test_cname'
        var_dict['osd_disk'] = disk

        filename = hcicom.osdrealdisktemp
        result = hciansrun.RunAPIFile(filename, var_dict)
        values = result[host]

        realdisk = None

        if 'stdout' in values[0]['osd_realdisk']:
            realdisk = values[0]['osd_realdisk']['stdout']

        realdisk = realdisk.strip()
        if not realdisk:
            msg = "can't get real disk for row: {} {} {}".format(host, cname, disk)
            hcilock.raisefail(msg=msg, func='__get_real_disk')

        return realdisk

    #0, OK osdnum
    #1, no find osdnum ,waiting
    #2, no found mon, unknown
    def __checkosdnum(self, osdrow, osdnum):
        #start and list method use this, we don't use checkmon_wait function for long time in list
        status, monhost = self.checkmon()
        if status <= 0 :
            logger.warning("Can't find right monitor, unknown the osd status, for osdrow:{}".format(osdrow.value))
            return 2

        stat = self.hciceph_operate('osdinfo', osdnum) 
        if stat.find('Error ENOENT') >= 0:
            logger.warning("Can't find osdnum ({}) in mon, status is: {}".format(osdnum, stat))
            return 1
        try:
            result = json.loads(stat)
        except:
            msg = "hciceph monitor can't get osdnum, we will wait some time, status is : {}".format(stat)
            logger.warning(msg)
            return 1

        realdisk = self.__get_real_disk(osdrow.HNAME, osdrow.CNAME, osdrow.disk)
        if osdrow.storetype == 'raw_file':
            if realdisk.find('nvme') > -1:
                dbdiskpart = realdisk + 'p1'
            elif realdisk.find('loop') > -1:
                dbdiskpart = realdisk + 'p1'
            else:
                dbdiskpart = realdisk + '1'
            if 'backend_filestore_partition_path' in result:
                diskpart = result['backend_filestore_partition_path']
            elif 'bluestore_bdev_partition_path' in result:
                msg = "you specify the storetype(filestore), but the osd has already bluestore mode: {}".format(osdrow.value)
                hcilock.raisefail(msg=msg, func='__checkosdnum')
            else:
                msg = "don't know the right storetype for this osd: {}".format(osdrow.value)
                hcilock.raisefail(msg=msg, func='__checkosdnum')
        else:
            if realdisk.find('nvme') > -1:
                dbdiskpart = realdisk + 'p2'
            elif realdisk.find('loop') > -1:
                dbdiskpart = realdisk + 'p2'
            else:
                dbdiskpart = realdisk + '2'
            if 'bluestore_bdev_partition_path' in result:
                diskpart = result['bluestore_bdev_partition_path']
            elif 'backend_filestore_partition_path' in result:
                msg = "you specify the storetype(bluestore), but the osd has already runniig in filestore mode: {}".format(osdrow.value)
                hcilock.raisefail(msg=msg, func='__checkosdnum')
            else:
                msg = "don't know the right storetype for this osd: {}".format(osdrow.value)
                hcilock.raisefail(msg=msg, func='__checkosdnum')

        hostaddr = result['back_addr']
        if len(hostaddr.split(',')) > 1:
            hostaddr = hostaddr.split(',')[0]
            if len(hostaddr.split(':')) > 1:
                hostip = hostaddr.split(':')[1]
            else:
                hostip = hostaddr.split(':')[0]
        else:
            hostip = hostaddr.split(':')[0]

        dbhostip = self.gethostip(osdrow.HNAME)
        if hostip != dbhostip or diskpart != dbdiskpart:
            logger.error('dbrow: {}'.format(osdrow.value))
            logger.error("__checkosdnum: hostip={} dbhostip={} diskpart={} dbdiskpart={}".format(hostip, dbhostip, diskpart, dbdiskpart))
            msg = "hciceph osd is not right"
            hcilock.raisefail(msg=msg, func='__checkosdnum')

        return 0

    #return osdnum, osdstate
    #osdstate: waiting, good, unknown
    def __getOriginOsdInfo(self, osdrow):
        stat = self.__getosdinfo_onetime(osdrow)
        logger.debug('host({}) and disk=({})  stat info is : {}'.format(osdrow.HNAME, osdrow.disk, stat))
        if stat == None:
            return None, 'unknown'

        if stat == 'waiting':
            return None, stat

        osdnum = None
        osdstate = None
        logger.debug("__getosdinfo: osd stat:{}".format(stat))
        for line in stat.split('\n'):
            hcicephpath='/var/lib/ceph/osd/' + self.hcidb.cluster
            if line.find(hcicephpath) >= 0 :
                osdpath = line.split(' ')[2]
                lastpath = osdpath.split('/')[-1]
                osdnum = int(lastpath.split('-')[-1])
                break

        status = self.__checkosdnum(osdrow, osdnum)
        if status == 0:
            osdstate = 'good'
        elif status == 1:
            osdstate = 'waiting'
        else:
            osdstate = 'unknown'
        return osdnum, osdstate

    def __getLVMosdinfo_onetime(self, osdrow):
        host = osdrow.HNAME
        var_dict = {}
        var_dict['hosts_string'] = host
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cname'] = osdrow.CNAME
        var_dict['osd_disk'] = osdrow.disk

        filename = hcicom.osdLVMinfotemp
        result = hciansrun.RunAPIFile(filename, var_dict)
        values = result[host]

        stat = None
        if 'stdout' in values[0]['osd_status']:
            stat = values[0]['osd_status']['stdout'].strip()

        if stat:
            if stat.find('Error response from daemon: No such container') == 0 :
                return None

            hcicephpath='/var/lib/ceph/osd/' + self.hcidb.cluster
            if stat.find(hcicephpath) >= 0:
                return stat

        logger.debug("waiting the osdstate for host({}) and disk({})..........................".format(host, osdrow.disk))
        return 'waiting'

    #0, OK osdnum
    #1, no find osdnum ,waiting
    #2, no found mon, unknown
    def __checkLVMosdnum(self, osdrow, osdnum):
        #start and list method use this, we don't use checkmon_wait function for long time in list
        status, monhost = self.checkmon()
        if status <= 0 :
            logger.warning("Can't find right monitor, unknown the osd status, for osdrow:{}".format(osdrow.value))
            return 2

        stat = self.hciceph_operate('osdinfo', osdnum)
        if stat.find('Error ENOENT') >= 0:
            logger.warning("Can't find osdnum ({}) in mon, status is: {}".format(osdnum, stat))
            return 1
        try:
            result = json.loads(stat)
        except:
            msg = "hciceph monitor can't get osdnum, we will wait some time, status is : {}".format(stat)
            logger.warning(msg)
            return 1

        realdisk = self.__get_real_disk(osdrow.HNAME, osdrow.CNAME, osdrow.disk)
        diskpart = result['devices']
        if 'devices' in result:
            diskpart = result['devices']
        else:
            msg = "don't know the right disk osdnum({}) for this osd: {}".format(osdnum, osdrow.value)
            hcilock.raisefail(msg=msg, func='__checkosdnum')

        hostaddr = result['hb_front_addr']
        if len(hostaddr.split(',')) > 1:
            hostaddr = hostaddr.split(',')[0]
            if len(hostaddr.split(':')) > 1:
                hostip = hostaddr.split(':')[1]
            else:
                hostip = hostaddr.split(':')[0]
        else:
            hostip = hostaddr.split(':')[0]
        dbhostip = self.gethostip(osdrow.HNAME)

        diskpart = '/dev/' + diskpart
        if hostip != dbhostip or diskpart != realdisk:
            logger.error('dbrow: {}'.format(osdrow.value))
            logger.error("__checkLVMosdnum: hostip={} dbhostip={} diskpart={} dbdiskpart={}".format(hostip, dbhostip, diskpart, realdisk))
            msg = "hciceph osd is not right"
            hcilock.raisefail(msg=msg, func='__checkLVMosdnum')

        return 0

    def __getLvmOsdInfo(self, osdrow):
        stat = self.__getLVMosdinfo_onetime(osdrow)
        logger.debug('host({}) and disk=({})  stat info is : {}'.format(osdrow.HNAME, osdrow.disk, stat))
        if stat == None:
            return None, 'unknown'

        if stat == 'waiting':
            return None, stat

        osdnum = None
        osdstate = None
        logger.debug("__getosdinfo: osd stat:{}".format(stat))
        for line in stat.split('\n'):
            hcicephpath='/var/lib/ceph/osd/' + self.hcidb.cluster
            if line.find(hcicephpath) >= 0 :
                osdpath = line.split(' ')[2]
                lastpath = osdpath.split('/')[-1]
                osdnum = int(lastpath.split('-')[-1])
                break

        status = self.__checkLVMosdnum(osdrow, osdnum)
        if status == 0:
            osdstate = 'good'
        elif status == 1:
            osdstate = 'waiting'
        else:
            osdstate = 'unknown'
        return osdnum, osdstate

    #return osdnum, osdstate
    #osdstate: waiting, good, unknown
    def __getosdinfo(self, osdrow):
        if osdrow.storetype == 'raw_file' or osdrow.storetype == 'raw_blue':
            return self.__getOriginOsdInfo(osdrow)
        else:
            return self.__getLvmOsdInfo(osdrow)

    def __updatestartinfo(self, osdrow):
        if osdrow.CNAME:
            cname = osdrow.CNAME
        else:
            cname = self._givecname(osdrow.disk)

        host = osdrow.HNAME
        newrow = OSDRow()
        newrow.copy(osdrow)
        newrow.CNAME = cname

        osdnum, osdstate = self.__getosdinfo(osdrow)
        if osdnum != None and osdnum >= 0:
            newrow.OSDNUM = osdnum
        newrow.OSDSTATE = osdstate

        dinfo = hciansrun.dockerinfo()
        dinfo.getinspect(host, cname)
        newrow.STATE = dinfo.Status(host)
        if newrow.STATE != 'running':
            newrow.OSDSTATE = 'unknown'

        if newrow != osdrow :
            self.hcidb.update(newrow, osdrow)
            self.hcidb.commit()
            logger.debug("Update Database for Row : {}".format(newrow.value))
        else:
            logger.debug("Status is no change for Row : {}".format(newrow.value))

        return newrow

    #hosts is a string
    def __updatedbinfo(self, osdrow, opmode):
        if osdrow.CNAME:
            cname = osdrow.CNAME
        else:
            cname = self._givecname(osdrow.disk)

        host = osdrow.HNAME

        dinfo = hciansrun.dockerinfo()
        dinfo.getinspect(host, cname)

        newrow = OSDRow()
        newrow.copy(osdrow)
        newrow.CNAME = cname
        if dinfo.Status(host) == None:
            if opmode == 'delete':
                if osdrow.STATE == None:
                    newrow.STATE = None
                else:
                    newrow.STATE = 'deleted'
            else:
                if osdrow.STATE == 'deleted':
                    newrow.STATE = osdrow.STATE
                elif osdrow.STATE == None:
                    newrow.STATE = None
                else:
                    newrow.STATE = 'noexist'
        else:
            newrow.STATE = dinfo.Status(host)

        if opmode == 'start' or opmode == 'listact':
            osdnum, osdstate = self.__getosdinfo(newrow)
            if osdnum != None and osdnum >= 0:
                newrow.OSDNUM = osdnum
            newrow.OSDSTATE = osdstate
        else:
            newrow.OSDSTATE = 'unknown'

        if  opmode == 'delete':
            newrow.OSDNUM = None

        if newrow != osdrow :
            self.hcidb.update(newrow, osdrow, allmode=True)
            self.hcidb.commit()
            logger.debug("Update Database for Row : {}".format(newrow.value))
        else:
            logger.debug("Status is no change for Row : {}".format(newrow.value))

        return newrow, dinfo

    def __zapdisk(self, osdrow, **kwargs):
        logger.info('Zap for row : {}'.format(osdrow.value))

        cname = self._givecname(osdrow.disk)
        status = self.__checkstop(osdrow, cname)
        if not status:
            msg = "Can't zapdisk the running osd:\n {}".format(osdrow.value)
            hcilock.raisefail(msg=msg, func='__zapdisk')

        #cname = str(uuid.uuid1())
        cname = 'zap-osd-' +  osdrow.disk.split('/')[-1]
        var_dict = {}
        var_dict['hosts_string'] = osdrow.HNAME
        var_dict['pythonPath'] = self.pythonPath
        var_dict['zapdisk'] = osdrow.disk
        var_dict['forcezap'] = str(1)
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-OSD']

        if osdrow.storetype == 'raw_blue' or osdrow.storetype == 'lvm_blue':
            var_dict['osd_filestore'] = str(0)
            var_dict['osd_bluestore'] = str(1)
        else:
            var_dict['osd_filestore'] = str(1)
            var_dict['osd_bluestore'] = str(0)

        var_dict['zap_mode'] = 'normal'
        if 'zapmode' in kwargs:
            if kwargs['zapmode'] == 'advance':
                    var_dict['zap_mode'] = 'advance'

        var_dict['cname'] = cname
        zapfilename = hcilock.gettempfile(self.alltempfile, 'osd', 'zapdisk')

        hciansrun.RunFile(zapfilename, var_dict)

        var_dict['mvpath'] = cname
        delfilename = hcilock.gettempfile(self.alltempfile, 'osd', 'delete')
        delinfo = os.environ.get("KEEP_TEMP_CONTAINER")
        dinfo = hciansrun.dockerinfo()
        if delinfo != '1':
            host = osdrow.HNAME
            dinfo = hciansrun.dockerinfo()
            for i in range(60):
                logger.info("Waiting zap disk is finished ... ")
                dinfo.getinspect(host, cname)
                state = dinfo.Status(host)
                if state == 'running':
                    time.sleep(10)
                else:
                    logger.info("Zap disk is finished : {}".format(osdrow.disk))
                    break

            hciansrun.RunFile(delfilename, var_dict)

        if osdrow.journal:
            var_dict['zapdisk'] = osdrow.journal
            var_dict['forcezap'] = str(0)
            cname = 'zap-journal-' +  osdrow.journal.split('/')[-1]
            var_dict['cname'] = cname
            hciansrun.RunFile(zapfilename, var_dict)
            if delinfo != '1':
                host = osdrow.HNAME
                dinfo = hciansrun.dockerinfo()
                for i in range(60):
                    logger.info("Waiting zap disk is finished ... ")
                    dinfo.getinspect(host, cname)
                    state = dinfo.Status(host)
                    if state == 'running':
                        time.sleep(10)
                    else:
                        logger.info("Zap disk is finished : {}".format(osdrow.journal))
                        break
                hciansrun.RunFile(delfilename, var_dict)

        if osdrow.bluedb:
            var_dict['zapdisk'] = osdrow.bluedb
            var_dict['forcezap'] = str(0)
            cname = 'zap-bluedb-' +  osdrow.bluedb.split('/')[-1]
            var_dict['cname'] = cname
            hciansrun.RunFile(zapfilename, var_dict)
            if delinfo != '1':
                host = osdrow.HNAME
                dinfo = hciansrun.dockerinfo()
                for i in range(60):
                    logger.info("Waiting zap disk is finished ... ")
                    dinfo.getinspect(host, cname)
                    state = dinfo.Status(host)
                    if state == 'running':
                        time.sleep(10)
                    else:
                        logger.info("Zap disk is finished : {}".format(osdrow.bluedb))
                        break
                hciansrun.RunFile(delfilename, var_dict)

        if osdrow.bluewal:
            var_dict['zapdisk'] = osdrow.bluewal
            var_dict['forcezap'] = str(0)
            cname = 'zap-bluewal-' +  osdrow.bluewal.split('/')[-1]
            var_dict['cname'] = cname
            hciansrun.RunFile(zapfilename, var_dict)
            if delinfo != '1':
                host = osdrow.HNAME
                dinfo = hciansrun.dockerinfo()
                for i in range(60):
                    logger.info("Waiting zap disk is finished ... ")
                    dinfo.getinspect(host, cname)
                    state = dinfo.Status(host)
                    if state == 'running':
                        time.sleep(10)
                    else:
                        logger.info("Zap disk is finished : {}".format(osdrow.bluewal))
                        break
                hciansrun.RunFile(delfilename, var_dict)

        return True, 'OK'

    def __start(self, osdrow, **kwargs):
        logger.info('Start for osdrow: {}'.format(osdrow.value))

        if not osdrow:
            msg = "Can't find osd record: we will do nothing"
            hcilock.raisefail(msg=msg, func='__start')

        self.verifyauth('osd')

        status, monhost = self.checkmon_wait()
        endpoints = self.etcd_endpoints()

        #newrow = self.__updatedbinfo(osdrow, 'start')
        #if newrow.STATE == None or newrow.STATE == 'noexist':
        #    self.__zapdisk(newrow)

        var_dict = {}
        var_dict['hosts_string'] = osdrow.HNAME
        var_dict['pythonPath'] = self.pythonPath
        var_dict['endpoints'] = endpoints
        var_dict['osd_disk'] = osdrow.disk
        if osdrow.CNAME:
            var_dict['cname'] = osdrow.CNAME
        else:
            cname = self._givecname(osdrow.disk)
            var_dict['cname'] = cname
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['hostname'] = var_dict['cname'][0:63]

        if self.hcidb.self_listen == 'True':
            var_dict['checklisten'] = 'check'
            var_dict['checkprotol'] = self.hcidb.self_listen_prot
            var_dict['checkport'] = str(hcicom.allprobeport['startosd'] + int(osdrow.ID))
        else:
            var_dict['checklisten'] = 'nocheck'

        if osdrow.journal:
            var_dict['osd_journal'] = osdrow.journal
        else:
            var_dict['osd_journal'] = ''
        if osdrow.bluedb:
            var_dict['osd_bluedb'] = osdrow.bluedb
        else:
            var_dict['osd_bluedb'] = ''
        if osdrow.bluewal:
            var_dict['osd_bluewal'] = osdrow.bluewal
        else:
            var_dict['osd_bluewal'] = ''

        var_dict['image_name'] = self.regurl + '/' + self.hcidb.imagedict['IMAGE-OSD']

        if osdrow.storetype == 'raw_blue' or osdrow.storetype == 'lvm_blue':
            var_dict['osd_filestore'] = str(0)
            var_dict['osd_bluestore'] = str(1)
        else:
            var_dict['osd_filestore'] = str(1)
            var_dict['osd_bluestore'] = str(0)

        filename = hcilock.gettempfile(self.alltempfile, 'osd', 'start')
        hciansrun.RunFile(filename, var_dict)
      
        newrow, _ = self.__updatedbinfo(osdrow, 'start')
        return True, 'OK'

    def __stop(self, osdrow, **kwargs):
        logger.info('Stop for osdrow: {}'.format(osdrow.value))

        if not osdrow:
            msg = "Can't find osd record: we will do nothing"
            hcilock.raisefail(msg=msg, func='__stop')

        if osdrow.STATE == None or osdrow.STATE == 'noexist':
            return True, 'OK'

        if kwargs['quick']:
            if osdrow.STATE != 'running':
                return True, 'OK'

        var_dict = {}
        cname = self._givecname(osdrow.disk)
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = osdrow.HNAME
        var_dict['pythonPath'] = self.pythonPath

        filename = hcilock.gettempfile(self.alltempfile, 'osd', 'stop')
        hciansrun.RunFile(filename, var_dict)

        status, monhost = self.checkmon()
        if status > 0 and osdrow.OSDNUM:
            stat = self.hciceph_operate('downosd', parameter=osdrow.OSDNUM)

        newrow, _ = self.__updatedbinfo(osdrow, 'stop')
        logger.info('Stop Result is: {}'.format(newrow.value))
        return True, 'OK'

    def __delete(self, osdrow, **kwargs):
        logger.info('Delete for osdrow: {}'.format(osdrow.value))

        if not osdrow:
            msg = "Can't find osd record: we will do nothing"
            hcilock.raisefail(msg=msg, func='__delete')

        #if osdrow.STATE == None or osdrow.STATE == 'noexist':
        #if osdrow.STATE == None:
        #    return True, 'OK'

        if kwargs['quick']:
            if not osdrow.STATE or osdrow.STATE == 'deleted':
                return True, 'OK'

        #oldstate = osdrow.STATE
        #if oldstate == 'deleted' and zaposd == False:
        #    logger.info("host({}) and disk({}) is already deleted".format(osdrow.HNAME, osdrow.disk))
        #    return True, 'OK'

        cname = self._givecname(osdrow.disk)

        if not kwargs['forcedel']:
            status = self.__checkstop(osdrow, cname)
            if not status:
                msg = "Can't delete the running osd for {}".format(osdrow.value)
                hcilock.raisefail(msg=msg, func='__delete')
        else:
            self.__stop(osdrow, **kwargs)
            IDs = osdrow.ID
            osdrows = self.hcidb.selectID('osd', IDs)
            if not osdrows:
                msg = "There some error for OSD ID {} and row:{}".format(IDs, osdrows.value)
                hcilock.raisefail(msg=msg, func='__delete')
            osdrow = osdrows[0]

        var_dict = {}
        var_dict = {'cname': cname}
        var_dict['hosts_string'] = osdrow.HNAME
        var_dict['pythonPath'] = self.pythonPath
        var_dict['cluster'] = self.hcidb.cluster
        var_dict['mvpath'] = cname

        filename = hcilock.gettempfile(self.alltempfile, 'osd', 'delete')
        hciansrun.RunFile(filename, var_dict)

        if kwargs['rmosdnum'] and  (osdrow.OSDNUM != None and int(osdrow.OSDNUM) >= 0):
            status, monhost = self.checkmon()
            if status > 0 :
                self.hciceph_operate('rmosd', parameter=osdrow.OSDNUM)

        #if zaposd and oldstate != 'deleted':
        if kwargs['zaposd'] :
            logger.info("zapdisk for osd:{}".format(osdrow.value))
            self.__zapdisk(osdrow)

        newrow, _ = self.__updatedbinfo(osdrow, 'delete')
        logger.info('Delete Result is : {}'.format(newrow.value))
        return True, 'OK'

    def __listact(self, osdrow, **kwargs):
        if not osdrow:
            msg = "Can't find osd record: we will do nothing"
            hcilock.raisefail(msg=msg, func='__listact')

        logger.info('Listact for osdrow: {}'.format(osdrow.value))
        newrow, dinfo = self.__updatedbinfo(osdrow, 'listact')
        dbrows = self.hcidb.select(newrow)

        #add imageversion for update info
        if 'image' not in kwargs or not kwargs['image']:
            return dbrows

        for dbrow in dbrows:
            configImage = 'IMAGE-OSD'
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

            newvalue.append(dbrow.OSDNUM)
            newvalue.append(dbrow.OSDSTATE)

            dbrow.value = newvalue

        return dbrows

    def __listrealdisk(self, osdrow, **kwargs):
        if not osdrow:
            msg = "Can't find osd record: we will do nothing"
            hcilock.raisefail(msg=msg, func='__listrealdisk')

        rowstate, _ = self.__updatedbinfo(osdrow, 'listact')
        newrow = [osdrow.ID, rowstate.HNAME, rowstate.OSDNUM, rowstate.STATE, rowstate.OSDSTATE]
        if osdrow.disk:
            disk = self.__get_real_disk(osdrow.HNAME, osdrow.CNAME, osdrow.disk)
            newrow.append(osdrow.disk)
            newrow.append(str(disk))
        if osdrow.journal:
            journal = self.__get_real_disk(osdrow.HNAME, osdrow.CNAME, osdrow.journal)
            newrow.append(osdrow.journal)
            newrow.append(journal)
        if osdrow.bluedb:
            bluedb = self.__get_real_disk(osdrow.HNAME, osdrow.CNAME, osdrow.bluedb)
            newrow.append(osdrow.bluedb)
            newrow.append(bluedb)
        if osdrow.bluewal:
            bluewal = self.__get_real_disk(osdrow.HNAME, osdrow.CNAME, osdrow.bluewal)
            newrow.append(osdrow.bluewal)
            newrow.append(bluewal)
        logger.info('List Realdisk for newrow: {}'.format(newrow))
        return [newrow]

    def __oneviewlogs_apifollow(self, osdrow):
        cname = self._givecname(osdrow.disk)
        host = osdrow.HNAME
        cmd = 'ssh {} docker logs -f {} 2>&1'.format(host, cname)
        popen=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=True)
        while True:
            line=popen.stdout.readline().strip()
            #line=popen.stderr.readline().strip()
            popen.poll()
            if line == None:
                break
            if line:
                yield line+'\n'
            else:
                time.sleep(0.01)

    def __oneviewlogs(self, osdrow, **kwargs):
        follow = kwargs['follow']
        host = osdrow.HNAME
        cname = self._givecname(osdrow.disk)
        if hcicom.runincmdmode and follow:
            cmd = 'ssh {} docker logs -f {}'.format(host, cname)
        else:
            cmd = 'ssh {} docker logs {} 2>&1 | tail -n {} '.format(host, cname, hcicom.logsmaxline)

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

    def __viewlogs(self, osdrow, **kwargs):
        follow = kwargs['follow']
        if hcicom.runincmdmode or not follow:
            return self.__oneviewlogs(osdrow, **kwargs)
        else:
            return self.__oneviewlogs_apifollow(osdrow)

    def prepare_operation(self, operate, **kwargs):
        hosts = None
        disk = None
        journal = None
        bluedb = None
        bluewal = None
        if 'hosts' in kwargs:
            hosts = kwargs.pop('hosts')
        if 'disk' in kwargs:
            disk = kwargs.pop('disk')
        if 'journal' in kwargs:
            journal = kwargs.pop('journal')
        if 'bluedb' in kwargs:
            bluedb = kwargs.pop('bluedb')
        if 'bluewal' in kwargs:
            bluewal = kwargs.pop('bluewal')

        if not hosts and not disk and not journal and not bluedb and not bluewal:
            dbrows = self.hcidb.selecttable('osd')
        elif not hosts:
            dbrows = self.hcidb.select_host_osd(hosts, disk)
        else:
            self._checkindb('osd', hosts)
            dbrows = []
            for host in hosts.split(','):
                onedbrows = self.hcidb.select_host_osd(host, disk)
                if onedbrows:
                    dbrows.extend(onedbrows)
                else:
                    if operate == 'listact':
                        continue
                    else:
                        logger.warning("Not osd for hosts {} disk {}".format(hosts, disk))
                        return []
        return dbrows

    def operation(self, operate, **kwargs):
        lockcmd = ''
        if operate == 'start' or operate == 'start_hosts' or \
           operate == 'start_osdid' or operate == 'start_osdnum':
            opfunc = self.__start
            lockcmd = 'start'

        elif operate == 'stop' or operate == 'stop_hosts' or \
           operate == 'stop_osdid' or operate == 'stop_osdnum':
            opfunc = self.__stop
            lockcmd = 'stop'

        elif operate == 'delete' or operate == 'delete_hosts' or \
           operate == 'delete_osdid' or operate == 'delete_osdnum':
            opfunc = self.__delete
            lockcmd = 'delete'

        elif operate == 'listact' or operate == 'listact_hosts' or \
           operate == 'listact_osdid' or operate == 'listact_osdnum':
            opfunc = self.__listact

        elif operate == 'listdisk' or operate == 'listdisk_hosts' or \
           operate == 'listdisk_id' or operate == 'listdisk_num':
            opfunc = self.__listrealdisk

        elif operate == 'logs' or operate == 'logs_osdid' or operate == 'logs_osdnum':
            opfunc = self.__viewlogs

        elif operate == 'zaposd' :
            opfunc = self.__zapdisk
            lockcmd = 'zapdisk'

        if operate == 'start' or operate == 'stop' or operate == 'delete' or operate == 'listact' or \
           operate == 'logs' or operate == 'listdisk':
            dbrows = self.prepare_operation(operate, **kwargs)
        elif operate == 'start_hosts' or operate == 'stop_hosts' or \
             operate == 'delete_hosts' or operate =='listact_hosts' or operate == 'listdisk_hosts':
            if 'hosts' in kwargs:
                dbrows = self.hcidb.select_host_osd(kwargs['hosts'])
            else:
                msg = "You should have hosts for operation {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
        elif operate == 'start_osdid' or operate == 'stop_osdid' or \
             operate == 'delete_osdid' or operate == 'listact_osdid' or \
             operate == 'logs_osdid' or operate == 'listdisk_id':
            if 'IDs' in kwargs:
                dbrows = self.hcidb.selectID('osd', kwargs['IDs'])
            else:
                msg = "You should have ID for operation {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
        elif operate == 'start_osdnum' or operate == 'stop_osdnum' or \
             operate == 'delete_osdnum' or operate == 'listact_osdnum' or operate == 'logs_osdnum' or operate == 'listdisk_num':
            if 'osdnums' in kwargs:
                dbrows = self.hcidb.select_osdnum(kwargs['osdnums'])
            else:
                msg = "You should have osdnums for operation {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
        elif operate == 'zaposd':
            if kwargs['IDs'] :
                dbrows = self.hcidb.selectID('osd', kwargs['IDs'])
            else:
                dbrows = self.prepare_operation(operate, **kwargs)
        else:
            msg = "Not a right operate {}".format(operate)
            hcilock.raisefail(msg=msg, func='operation')

        if not dbrows:
            msg = "Can't find any osd value for this {}".format(operate)
            logger.warning(msg)
            if operate == 'logs' or operate == 'logs_osdid' or operate == 'logs_osdnum' or operate == 'zaposd':
                hcilock.raisefail(msg=msg, func='operation')
            return None

        if operate == 'logs' or operate == 'logs_osdid' or operate == 'logs_osdnum':
            if len(dbrows) > 1:
                msg = "list logs only support one container for operate {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
            for dbrow in dbrows:
                #display is different mean in this condition
                result = opfunc(dbrow, **kwargs)
                return result
        elif operate == 'listact' or operate == 'listact_hosts' or operate == 'listact_osdid' or operate == 'listact_osdnum' or \
             operate == 'listdisk' or operate == 'listdisk_hosts' or operate == 'listdisk_id' or operate == 'listdisk_num':
            result = []
            for dbrow in dbrows:
                oneresult = opfunc(dbrow, image=kwargs['image'])
                if oneresult:
                    result.extend(oneresult)
            return result
        else:
            result = []

            MAXOP_OSD = self.__MAXOSD_ONEOP
            curpos = 0
            dbrows_len = len(dbrows)
            while curpos < dbrows_len:
                temprows = dbrows[curpos:curpos+MAXOP_OSD]
                curpos += MAXOP_OSD
                IDlist = []
                for dbrow in temprows:
                    IDlist.append(dbrow.ID)
                IDs = ','.join(IDlist)
                self.hcidb.checkosdlock(IDs, lockcmd)

                for dbrow in temprows:
                    status, msg = opfunc(dbrow, **kwargs)
                    if not status:
                        return msg

                if operate == 'start' or operate == 'start_hosts' or \
                   operate == 'start_osdid' or operate == 'start_osdnum':
                    logger.info("start to waiting OSD state ..............................")
                    failrows = self.recheck_runstatus(IDs)
                    if failrows:
                        retvalue = []
                        logsmsg = ''
                        for dbrow in failrows:
                            if dbrow.STATE != 'running' or dbrow.OSDSTATE != 'good':
                                logger.error("Start osd {} is ERROR".format(dbrow.value) )
                            dinfo = hciansrun.dockerinfo()
                            host = dbrow.HNAME
                            cname = dbrow.CNAME
                            dinfo.getlogsinfo(host, cname)
                            logsinfo = dinfo.logsinfo(host)
                            logsmsg = "row:{} , logs is :".format(host)
                            logsmsg += '\n'.join(logsinfo.split('\n')[-3:-1])
                            logger.error(logsmsg)
                            #logger.error("row:{} , logs is :".format(host))
                            #logger.error('\n'.join(logsinfo.split('\n')[-3:-1]))
                            retvalue.append({host:cname})

                        msg = "Start osd {} is ERROR".format(retvalue)
                        if logsmsg:
                            hcilock.raisefail(msg=msg, func='operation', logs=logsmsg)
                        else:
                            hcilock.raisefail(msg=msg, func='operation')
                    self.verifyauthall()
                    logger.info("start osd is OK ..............................")

                hcilock.checkunlock()

                if kwargs['display']:
                    for dbrow in temprows:
                        newrows = self.hcidb.selectID('osd', dbrow.ID)
                        if newrows:
                            result.extend(newrows)

            if result:
                return result
            else:
                return None

    def waiting_runstatus(self, IDs):
        for i in range(self.__osdwaittimes):
            newrows = self.hcidb.selectID('osd', IDs)
            isfinished = True
            for newrow in newrows:
                if newrow.STATE != 'running':
                    continue
                if newrow.OSDSTATE != 'good':
                    newrow = self.__updatestartinfo(newrow)
                    tmprows = self.hcidb.selectID('osd', newrow.ID)
                    newrow = tmprows[0]
                    if newrow.OSDSTATE == 'waiting':
                        isfinished = False
            if isfinished:
                break
            time.sleep(self.__shortsleep) 
            logger.info("waiting {} times for the osd start to finished ......".format(i))
            for newrow in newrows:
                logger.info("Row state: {}".format(newrow.value))
            logger.debug("Current state is :")
            for newrow in newrows:
                logger.debug(newrow.value)

    def restartosd(self, exitrows):
        restartrows = exitrows
        for i in range(self.__osdretrytimes):
            failrows = []
            for dbrow in restartrows:
                self.__start(dbrow)
                self.waiting_runstatus(dbrow.ID)
                tmprows = self.hcidb.selectID('osd', dbrow.ID)
                newrow = tmprows[0]
                if newrow.STATE == 'running' and newrow.OSDSTATE == 'good':
                    logger.info("Start osd {} is OK".format(newrow.value) )
                else:
                    failrows.append(newrow)
            restartrows = failrows
        return restartrows

    def rebuildosd(self, restartrows):
        isdelete = False
        if restartrows:
            logger.warning("***************************************************")
            logger.warning("There are some error for osd:")
            for dbrow in restartrows:
                dinfo = hciansrun.dockerinfo()
                host = dbrow.HNAME
                cname = dbrow.CNAME
                dinfo.getlogsinfo(host, cname)
                logsinfo = dinfo.logsinfo(host)
                logger.warning(dbrow.value)
                logger.error("row:{} , logs is :".format(host))
                logger.error('\n'.join(logsinfo.split('\n')[-3:-1]))
            logger.warning("We can delete this osd and zap disk and rebuild it")
            logger.warning("**************************************************")
            confirm = ''
            if hcicom.runincmdmode :
                try:
                    while True:
                        confirm = raw_input("Do you want to do it, please confirm it(Y/N):")
                        if confirm == 'Y' or confirm =='N':
                            break
                except Exception as E:
                    confirm = 'N'
            else:
                confirm = 'N'

            if confirm == 'Y':
                kwargs = {}
                kwargs['forcedel'] = True
                kwargs['zaposd'] = True
                kwargs['quick'] = False
                kwargs['rmosdnum'] = True
                for dbrow in restartrows:
                    self.__delete(dbrow, **kwargs)
                    isdelete = True
        if isdelete:
            restartrows = self.restartosd(restartrows)
        return restartrows

    def recheck_runstatus(self, IDs):
        self.waiting_runstatus(IDs)
        isok = True
        dbrows = self.hcidb.selectID('osd', IDs)
        for dbrow in dbrows:
            if dbrow.STATE == 'running' and dbrow.OSDSTATE == 'good':
                logger.info("Start osd {} is OK".format(dbrow.value) )
            else:
                isok = False
        if isok:
            return []

        exitrows = []
        waitrows = []
        errorrows= []
        goodrows = []
        for dbrow in dbrows:
            if dbrow.STATE == 'exited':
                exitrows.append(dbrow)
            elif dbrow.STATE == 'restarting':
                exitrows.append(dbrow)
                #waitrows.append(dbrow)
            elif dbrow.STATE == 'running':
                if dbrow.OSDSTATE == 'waiting':
                    waitrows.append(dbrow)
                elif dbrow.OSDSTATE == 'good':
                    goodrows.append(dbrow)
                else:
                    errorrows.append(dbrow)
            else:
                errorrows.append(dbrow)

        if goodrows:
            for dbrow in goodrows:
                logger.info("Start osd {} is OK".format(dbrow.value) )

        if waitrows:
            for dbrow in waitrows:
                logger.info("Start osd {} is still in waiting state, we don't check it, maybe you need to check later".format(dbrow.value) )

        if errorrows:
            retvalue = []
            for dbrow in errorrows:
                print("this is strange for start osd:{}".format(dbrow.value))
                retvalue.append({dbrow.HNAME: dbrow.CNAME})
            msg = "Start osd {} is ERROR".format(retvalue)
            hcilock.raisefail(msg=msg, func='recheck_runstatus')

        if exitrows:
            restartrows = self.restartosd(exitrows)
            if restartrows and self.__autocorrect == 'True':
                logger.info("Some osds are error, we will try to correct it ")
                restartrows = self.rebuildosd(restartrows)
            return restartrows
        else:
            return []
