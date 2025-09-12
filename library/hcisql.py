#!/usr/bin/env python3
import sys, os, json
import pickle
import sqlite3, logging
from library import hcicom, hciansrun, hcilock
from library.hcicom import logger, logger2
from library.sqlfunc import sqldb, SVCRow, OSDRow, Nodedata
import signal


def DBRowstolist(dbrows):
    result = []
    for dbrow in dbrows:
        result.append(dbrow.value)
    return result

class hcisql(sqldb):
    __svcskeylist = ['ID', 'TYPE', 'HNAME', 'CNAME', 'STATE', 'Process', 'PID', 'pos1', 'pos2', 'pos3', 'pos4']
    __osdskeylist = ['ID', 'TYPE', 'HNAME', 'CNAME', 'STATE', 'Process', 'PID', 'OSDNUM', 'OSDSTATE', 'disk', 'journal', 'bluedb', 'bluewal', 'storetype', 'pos1', 'pos2', 'pos3', 'pos4']

    def __init__(self):
        self.conn = None
        self.tempversion = ''
        self.imagedict = ''
        self.publicnet = ''
        self.clusternet = ''
        self.mds_meta_pg = 16
        self.mds_data_pg = 64
        self.operation_mode = False
        self.self_listen = True
        self.self_listen_prot = 'tcp'
        self.isopen = False
        self.use_osd_id = True
        self.cephversion = ''
        self.storetype = ''

        self.svcReserverKey = {
            'keepalived': ['vip', 'role'],
            'mon': ['IP'],
            'zbxdb': ['dbpassword']
            }
        self.osdReserverList = ['todo']

    def isinit(self, dbname=hcicom.dbname):
        return sqldb.isinit(self, dbname)
    
    def initdb(self, clustername, dbname=hcicom.dbname):
        sqldb.initdb(self, clustername, dbname)

    def writeauthfile(self, authfile):
        with open(authfile, 'rb') as f:  
            value = sqlite3.Binary(f.read())
            self.writeauth(value)

    def displayauth(self):
        print("auth info for this product:")
        for key, value in self._authdict.items():
            print('\t' + key + '=' + value)
        return self._authdict

    def opendb(self, dbname=hcicom.dbname):
        if self.isopen:
            return
        sqldb.opendb(self, dbname)
        self.tempversion = self.readglobalkey('templateversion')
        self.cephversion = self.readglobalkey('CEPHVERSION')
        self.imagedict = self.readglobalkeys('IMAGE-*')
        self.publicnet = self.readglobalkey('PUBLICNET')
        self.clusternet = self.readglobalkey('CLUSTERNET')
        if not self.clusternet:
            self.clusternet = self.publicnet
        self.operation_mode = self.readglobalkey('operation-async')
        self.self_listen = self.readglobalkey('self-listen')
        self.self_listen_prot = self.readglobalkey('self-listen-prot')

        self.storetype = self.readglobalkey('DefaultStoreType')
        if not self.storetype:
            self.storetype = 'lvm_blue'

        pgnum = self.readglobalkey('mds-meta-pg')
        if pgnum != '' and pgnum != None and pgnum != '0':
            self.mds_meta_pg = int(pgnum)
        pgnum = self.readglobalkey('mds-data-pg')
        if pgnum != '' and pgnum != None and pgnum != '0':
            self.mds_data_pg = pgnum
        self.isopen = True

    def liteopendb(self, dbname=hcicom.dbname):
        sqldb.opendb(self, dbname, False)

    def closedb(self):
        if self.isopen:
            sqldb.closedb(self)
        self.isopen = False

    def getonehost_svcstate(self, hcitype, host):
        dbrows = self.select_svchost(hcitype, host)
        for dbrow in dbrows:
            return dbrow.STATE

    #result 0 not row, 1 has
    #ID shouldn't to set for dbrow
    def row_operation(self, dbrow):
        inrow = self.selectonerow(dbrow)
        if inrow == []:
            self.insert(dbrow)
            logger.debug('insert dbrow {}'.format(dbrow.value))
            return 0
        return 1

    def changeReserveKey(self, keyType, parameter):
        if not parameter:
            return parameter

        if not isinstance(parameter, dict):
            msg = "For Type={} is unknown parameter : {}".format(keyType, parameter)
            hcilock.raiselock(msg=msg, func='changeReserveKey')

        svcMustKey = {
            'keepalived': ['vip', 'role']
            }

        if keyType == 'keepalived':
            mustKeyList = svcMustKey[keyType]
            for onekey in mustKeyList:
                if onekey not in parameter:
                    msg = "For Type={} must have parameter : {}".format(keyType, mustKeyList)
                    hcilock.raiselock(msg=msg, func='changeReserveKey')

        osdKey = ['disk', 'bluewal', 'bluedb', 'journal', 'storetype']
        valueRange = {'role': ['master', 'backup', 'MASTER', 'BACKUP'],
                      'storetype': ['raw_blue', 'raw_file', 'lvm_blue', 'lvm_file']
                     }

        newpara = {}
        if keyType == 'osd':
            for key, value in parameter.items():
                if key in osdKey:
                    newkey = key
                elif key in self.osdReserverList:
                    pos = self.osdReserverList.index(key)
                    if pos == 0:
                        newkey = 'pos1'
                    elif pos == 1:
                        newkey = 'pos2'
                    elif pos == 2:
                        newkey = 'pos3'
                    elif pos == 3:
                        newkey = 'pos4'
                else:
                    msg = "Not right key or value for key={} and value={} for Type: {}".format(key, value, keyType)
                    hcilock.raiselock(msg=msg, func='changeReserveKey')

                if key in valueRange:
                    if value not in valueRange[key]:
                        msg = "key={} and value={}, but this key only accept value : {}".format(key, value, valueRange[key])
                        hcilock.raiselock(msg=msg, func='changeReserveKey')

                newpara[newkey] = value

        elif keyType in self.svcReserverKey:
            reserver_list = self.svcReserverKey[keyType]
            for key, value in parameter.items():
                if key in reserver_list:
                    pos = reserver_list.index(key)
                    if pos == 0:
                        newkey = 'pos1'
                    elif pos == 1:
                        newkey = 'pos2'
                    elif pos == 2:
                        newkey = 'pos3'
                    elif pos == 3:
                        newkey = 'pos4'
                else:
                    msg = "Not right key or value for key={} and value={} for Type: {}".format(key, value, keyType)
                    hcilock.raiselock(msg=msg, func='changeReserveKey')

                if key in valueRange:
                    if value not in valueRange[key]:
                        msg = "key={} and value={}, but this key only accept value : {}".format(key, value, valueRange[key])
                        hcilock.raiselock(msg=msg, func='changeReserveKey')

                newpara[newkey] = value
        else:
            msg = "For Type={} is unknown parameter : {}".format(keyType, parameter)
            hcilock.raiselock(msg=msg, func='changeReserveKey')

        return newpara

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
            except:
                msg = "can't get real disk for row: {} {}".format(host, disks)
                hcilock.raisefail(msg=msg, func='get_id_disk')

        if not iddisks:
            msg = "can't get real disk for row: {} {}".format(host, disks)
            hcilock.raisefail(msg=msg, func='get_id_disk')

        return iddisks

    #just for initdb work
    def __insertosds(self, osditem):
        logger.debug('osditem:{}'.format(osditem))
        key = 'DefaultStoreType'
        storetype = self.readglobalkey(key)
        if not storetype:
            storetype = 'lvm_blue'

        hNameList = list(osditem.keys())
        hNameList.sort()
        #for host, hostosds in osditem.items():
        #for hname, parameter in groupvalue.items():
        for host in hNameList:
            hostosds = osditem[host]
            for parameter in hostosds:
                dbrow = OSDRow()
                dbrow.HNAME = host

                #dbrow.setdict(parameter)
                if parameter:            
                    newpara = self.changeReserveKey('osd', parameter)
                    dbrow.setdict(newpara)

                if not dbrow.storetype:
                    dbrow.storetype = storetype

                if dbrow.storetype != 'raw_file' and dbrow.storetype != 'raw_blue' and \
                   dbrow.storetype != 'lvm_file' and dbrow.storetype != 'lvm_blue':
                    msg = "storetype should be raw_blue, raw_file, lvm_file or lvm_blue, for line: {}-->{}".format(host, hostosds)
                    hcilock.raiselock(msg=msg, func='__insertosds')

                if (dbrow.storetype == 'raw_file' or dbrow.storetype == 'lvm_file') and (dbrow.bluedb or dbrow.bluewal):
                    msg = "Error bluedb or bluewal disk for raw_file or lvm_file in this line: {}-->{}".format(host, hostosds)
                    hcilock.raiselock(msg=msg, func='__insertosds')
           
                if (dbrow.storetype == 'raw_blue' or dbrow.storetype == 'lvm_blue') and dbrow.journal:
                    msg = "Error journal disk for raw_blue or lvm_blue in this line: {}-->{}".format(host, hostosds)
                    hcilock.raiselock(msg=msg, func='__insertosds')

                if self.use_osd_id:
                    disk_list = []
                    disk_list.append(dbrow.disk)
                    if dbrow.journal:
                        disk_list.append(dbrow.journal)
                    if dbrow.bluedb:
                        disk_list.append(dbrow.bluedb)
                    if dbrow.bluewal:
                        disk_list.append(dbrow.bluewal)
                    iddisks = self.get_id_disk(host, ','.join(disk_list))

                    if dbrow.disk in iddisks:
                        dbrow.disk = iddisks[dbrow.disk]
                    else:
                        msg = "host({}) doesn't find the disk: {}".format(host, dbrow.disk)
                        hcilock.raisefail(msg=msg, func='__insertosds')
                    if dbrow.journal:
                        if dbrow.journal in iddisks:
                            dbrow.journal = iddisks[dbrow.journal]
                        else:
                            msg = "host({}) doesn't find the journal: {}".format(host, dbrow.journal)
                            hcilock.raisefail(msg=msg, func='__insertosds')
                    if dbrow.bluedb:
                        if dbrow.bluedb in iddisks:
                            dbrow.bluedb = iddisks[dbrow.bluedb]
                        else:
                            msg = "host({}) doesn't find the bluedb: {}".format(host, dbrow.bluedb)
                            hcilock.raisefail(msg=msg, func='__insertosds')
                    if dbrow.bluewal:
                        if dbrow.bluewal in iddisks:
                            dbrow.bluewal = iddisks[dbrow.bluewal]
                        else:
                            msg = "host({}) doesn't find the bluewal: {}".format(host, dbrow.bluewal)
                            hcilock.raisefail(msg=msg, func='__insertosds')
                self.row_operation(dbrow)

                '''
                (status, diffrow) = self.rowintable(dbrow)
                if status == 2:
                    logger.debug('insertosds: row is already in tables. we will skip it for {}'.format(dbrow.value))
                    continue
                elif status == 0:
                    logger.debug('insert dbrow {}'.format(dbrow.value))
                    self.insert(dbrow)
                else:
                    logger.debug('update dbrow {}'.format(dbrow.value))
                    self.update(dbrow)
                '''

    #just for initdb work
    def __insertsvcs(self, groupkey, groupvalue):
        logger.debug('groupkey:' + groupkey)
        logger.debug('groupvalue:{}'.format(groupvalue))
        hNameList = list(groupvalue.keys())
        hNameList.sort()
        #for hname, parameter in groupvalue.items():
        for hname in hNameList:
            parameter = groupvalue[hname]
            dbrow = SVCRow()
            dbrow.HNAME = hname
            dbrow.TYPE = groupkey

            if parameter:            
                newpara = self.changeReserveKey(groupkey, parameter)
                dbrow.setdict(newpara)

            self.row_operation(dbrow)

    #just for initdb work
    def __writedbgroup(self, groupkey, groupvalue):
        if groupkey == 'osd' :
            self.__insertosds(groupvalue)
        else:
            self.__insertsvcs(groupkey, groupvalue)

    #just for initdb work
    def writedb(self, alldict):
        logger.info("Start to Initial sqlite DB")
        self.writeglobal(alldict['global'])
        self.commit()
        logger.info("Globaldata is writted to success")

        #for groupkey, groupvalue in alldict.items():
        #    if groupkey == 'global':
        #        continue
        #    self.__writedbgroup(groupkey, groupvalue)
        #control sequcenc for database id
        for groupkey in hcicom. allhcitypes:
            if groupkey in alldict:
                groupvalue = alldict[groupkey]
                self.__writedbgroup(groupkey, groupvalue)
        self.commit()
        logger.info("hciceph data is writted to success")

    #include osd
    def __readhostset(self, hcitypes):
        #result = self.select_svchost(hcitype, selcols='HNAME')
        result = self.select_svcosd_host(hcitypes, selcols='HNAME')
        result = DBRowstolist(result)
        resultset = set()
        for row in result:
            for col in row:
                resultset.add(col)
        return resultset

        '''
        if hcitype == 'osd' :
            sqlcmd = "select HNAME from '{}' ;".format(self.tosds)
        else :
            sqlcmd = "select HNAME from '{}' where TYPE = '{}';".format(self.tsvcs, hcitype)
        logger.debug('readhost - sqlcmd:' + sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        resultset = set()
        for row in cursor:
            resultset.add(row[0])
        return resultset
        '''

    #include osd
    def readhosts(self, hcitypes, mode='string'):
        resultset = self.__readhostset(hcitypes)
        if not resultset:
            if mode == 'string':
                return ''
            else:
                return []

        result = list(resultset)
        result.sort()
        if mode == 'string' :
            return ','.join(result)
        else:        
            return result

    def readallhosts(self, mode='string'):
        resultset = set()
        for hcitype in hcicom.allhcitypes:
            oneset = self.__readhostset(hcitype)
            resultset = resultset | oneset
        #hcitypes = hcicom.allhcitypes
        #hcitypes.remove('osd')
        #hcitype = ','.join(hcitypes)
        #resultset = self.__readhostset(hcitype)
        result = list(resultset)
        result.sort()
        logger.debug('result: {} and mode = {}'.format(result, mode))
        if mode == 'string' :
            return ','.join(result)
        else:        
            return result

    def readhost_svc(self, host, mode='string'):
        result = self.select_host_svc(host, selcols='TYPE,HNAME')
        result = DBRowstolist(result)
        resultset = set()
        for row in result:
            resultset.add(row[0])

        result = list(resultset)
        result.sort()
        if mode == 'string' :
            if result:
                return ','.join(result)
            else:
                return ''
        else:        
            if result:
                return result
            else:
                return []

    #only for onehost
    def readhost_osd(self, host, mode='string'):
        result = self.select_host_osd(host, selcols='TYPE,HNAME')
        if mode == 'string' :
            if result:
                return 'osd'
            else:
                return ''
        else:        
            if result:
                return ['osd']
            else:
                return []
       
    def readhost_svcosd(self, host, mode='string'):
        result = []
        oneresult = self.readhost_svc(host, mode='list')
        if oneresult:
            result = oneresult
        oneresult = self.readhost_osd(host, mode='list')
        if oneresult:
            result.extend(oneresult)
        if mode == 'string' :
            return ','.join(result)
        else:        
            return result
        
    def readsvclist(self, mode='display'):
        dbrows = self.select2('svc', selcols='TYPE')
        svclist = set()
        for row in dbrows:
            svclist.add(row[0])
        orderlist = []
        for onetype in hcicom.allsvcviewtypes:
            if onetype in svclist:
                if mode == 'display':
                    # web ui use the filter, and not use hcicom.allcmddisplay[onetype]
                    #orderlist.append([hcicom.allsvcdisplay[onetype], hcicom.allcmddisplay[onetype]])
                    orderlist.append([hcicom.allsvcdisplay[onetype], onetype])
                else:
                    orderlist.append(onetype)
        return orderlist

    #hostname is just one server
    def readsvc(self, svctype, hostname='all', mode='list'):
        if hostname == 'all' :
            sqlcmd = "select * from '{}' where TYPE = '{}';".format(self.tsvcs, svctype)
        else :
            sqlcmd = "select * from '{}' where TYPE = '{}' and HNAME = '{}';".format(self.tsvcs, svctype, hostname)
        logger.debug("readsvc from sqlcmd:%s" % sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        if mode == 'list' :
            result = []
            for row in cursor:
                #onerow = []
                #for col in row:
                #    onerow.append(col)
                #result.append(onerow)
                result.append(row)
            return result
        elif mode == 'dict' or mode == 'yaml' :
            result = {}
            for row in cursor:
                stype = str(row[1])
                if stype not in result.keys():
                    result[stype] = {}
                onedict = {}
                i = 0
                for col in row:
                    key = self.__svcskeylist[i]
                    if key == 'HNAME' :
                        host = str(col)
                    else:
                        onedict[key] = str(col)
                    i = i + 1
                result[stype][host] = onedict
            if mode == 'dict' :
                return result
            else:
                dumpresult = {}
                for groupkey, groupvalue in result.items():
                    if groupkey not in dumpresult.keys():
                        dumpresult[groupkey] = {} 
                    for host, hostvalues in groupvalue.items():
                        if groupkey not in self.svcReserverKey:
                            dumpresult[groupkey][host] = None
                            continue
                        if host not in dumpresult[groupkey].keys():
                            dumpresult[groupkey][host] = {}
                        for key, value in hostvalues.items():
                            if not value or value == 'None':
                                continue
                            if key != 'pos1' and key != 'pos2' and key != 'pos3' and key != 'pos4':
                                continue
                            if key == 'pos1':
                                key = self.svcReserverKey[groupkey][0]
                            if key == 'pos2':
                                key = self.svcReserverKey[groupkey][1]
                            if key == 'pos3':
                                key = self.svcReserverKey[groupkey][2]
                            if key == 'pos4':
                                key = self.svcReserverKey[groupkey][3]
                            dumpresult[groupkey][host][key] = value
                        if not dumpresult[groupkey][host]:
                            dumpresult[groupkey][host] = None
                return dumpresult
        else:
            logger.error("readsvc is Error parameter for mode")

    def readosd(self, hostname='all', disk='none', mode='list'):
        sqlcmd = ""
        if hostname == 'all' :
            if disk != 'none'  :
                sqlcmd = "select * from '{}' where disk = '{}' ;".format(self.tosds, disk)
            else :
                sqlcmd = "select * from '{}';".format(self.tosds)
        else:
            if disk != 'none' :
                sqlcmd = "select * from '{}' where HNAME = '{}' and disk = '{}' ;".format(self.tosds, hostname, disk)
            else :
                sqlcmd = "select * from '{}' where HNAME = '{}' ;".format(self.tosds, hostname)

        logger.debug("readosd from sqlcmd:%s" % sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        if mode == 'list' :
            result = []
            for row in cursor:
                #onerow = []
                #for col in row:
                #    onerow.append(col)
                #result.append(onerow)
                result.append(row)
            return result
        elif mode == 'dict' or mode == 'yaml' :
            result = {}
            onehost = {}
            for row in cursor:
                onedict = {}
                i = 0
                for col in row:
                    key = self.__osdskeylist[i]
                    if key == 'HNAME' :
                        host = str(col)
                        if host not in onehost.keys():
                            onehost[host] = []
                    else:
                        if col:
                            onedict[key] = str(col)
                        else:
                            onedict[key] = col
                    i = i + 1
                onehost[host].append(onedict)
                result['osd'] = onehost
            if mode == 'dict' :
                result['osd'] = onehost
                return result
            else:
                dumponehost = {}
                for host, hostvalues in onehost.items():
                    if host not in dumponehost.keys():
                        dumponehost[host] = []
                    for row in hostvalues:
                        onedict = {}
                        for key, value in row.items():
                            if not value or value == 'None':
                                continue
                            if key == 'disk' or key == 'journal' or key == 'bluedb' or key == 'bluewal' or key == 'storetype':
                                onedict[key] = value
                            if key != 'pos1' and key != 'pos2' and key != 'pos3' and key != 'pos4':
                                continue
                            if key == 'pos1':
                                key = self.osdReserverList[0]
                            if key == 'pos2':
                                key = self.osdReserverList[1]
                            if key == 'pos3':
                                key = self.osdReserverList[2]
                            if key == 'pos4':
                                key = self.osdReserverList[3]
                            onedict[key] = value
                        dumponehost[host].append(onedict)
                result['osd'] = dumponehost
                return result
        else:
            logger.error("readosd is Error parameter for mode")

    def readnodes(self, mode = 'list'):
        logger.debug('Start to Run readnodes, mode = %s' % mode)
        if mode == 'list' :
            result = []
            for hcitype in hcicom.allhcitypes :
                if hcitype == 'osd' :
                    oneresult = self.readosd('all', mode='list')
                else:
                    oneresult = self.readsvc(hcitype, mode='list')
                result.extend(oneresult)
            return result
        elif mode == 'dict' :
            result = {}
            for hcitype in hcicom.allhcitypes :
                if hcitype == 'osd' :
                    oneresult = self.readosd('all', mode='dict')
                else:
                    oneresult = self.readsvc(hcitype, mode='dict')
                result.update(oneresult)
            return result
        elif mode == 'yaml' :
            result = {}
            for hcitype in hcicom.allhcitypes :
                if hcitype == 'osd' :
                    oneresult = self.readosd('all', mode='dump')
                else:
                    oneresult = self.readsvc(hcitype, mode='dump')
                result.update(oneresult)
            return result
        else:
            logger.error("readosd is Error parameter for mode")
        logger.debug('Finished to Run sqlread')

    def __dbunlockpid(self, pid):
        result = False
        dbrow = SVCRow()
        dbrow.PID = pid
        dbrows = self.select(dbrow)
        for dbrow in dbrows:
            newrow = SVCRow()
            newrow.copy(dbrow)
            newrow.Process = None
            newrow.PID = None
            self.update(newrow, dbrow, allmode=True)
            result = True

        dbrow = OSDRow()
        dbrow.PID = pid
        dbrows = self.select(dbrow)
        for dbrow in dbrows:
            newrow = OSDRow()
            newrow.copy(dbrow)
            newrow.Process = None
            newrow.PID = None
            self.update(newrow, dbrow, allmode=True)
            result = True

        gpid = self.__getglobalpid()
        if gpid == pid:
            key = 'lock-global'
            value = ''
            self.insertglobaldata(key, value)
            result = True

        self.commit()
        return result

    #return = False, unlockpid failed
    #return = None, no need to unlock
    #return = str, unlockpid success and str represent the unlock level
    def __unlockpid(self, pid, level):
        if not pid:
            return False, "need pid value to run unlockpid"

        if not hcicom.isexist_hcicephproc(pid):
            result = self.__dbunlockpid(pid)
            if result:
                return 'safe', None
            else:
                return None, None
        if level == 'safe':
            return False, "process pid: {} is running, we can't unlock it".format(pid)
        elif level == 'break':
            hcicom.killproc(pid, signal=signal.SIGINT)
            result = self.__dbunlockpid(pid)
            if result:
                return 'break', None
            else:
                return None, None
        elif level == 'kill':
            hcicom.killproc(pid, signal=signal.SIGKILL)
            result = self.__dbunlockpid(pid)
            if result:
                return 'kill', None
            else:
                return None, None
        else:
            return False, "unlock level:{} is error".format(level)

    def __unlockIDtopid(self, ID, level):
        if not ID:
            return False, "need ID value to run unlockID"

        if int(ID) < hcicom.StartOSDID :
            pid = self.selectonepid('svc', ID)
        else:
            pid = self.selectonepid('osd', ID)
        if pid:
            result, msg = self.__unlockpid(pid, level=level)
        else:
            result, msg = None, None
        return result, msg

    def __getglobalpid(self):
        key = 'lock-global'
        value = self.readglobalkey(key)
        pid = None
        if value:
            pid = value.split(':')[1]
        return pid

    def __unlockglobalpid(self, level):
        pid = self.__getglobalpid()
        if not pid:
            return None, None

        if not hcicom.isexist_hcicephproc(pid):
            self.__unlockpid(pid, level='safe')
            result, msg = 'safe', None
        else:
            if level == 'safe':
                result, msg = False,  "process pid: {} is running, we can't unlock it".format(pid)
            elif level == 'break':
                hcicom.killproc(pid, signal=signal.SIGINT)
                self.__unlockpid(pid, level='safe')
                result, msg = 'break', None
            elif level == 'kill':
                hcicom.killproc(pid, signal=signal.SIGKILL)
                self.__unlockpid(pid, level='safe')
                result, msg = 'kill', None
            else:
                result, msg = False, "unlock level:{} is error".format(level)
        self.commit()
        return result, msg

    def __unlockallpid(self, level):
        result, msg = self.__unlockglobalpid(level=level)
        if result == False:
            return result, msg

        pidlist = self.selectallpid()
        for pid in pidlist:
            result, msg = self.__unlockpid(pid, level=level)
            if result == False:
                break
        return result, msg

    #return = False, unlockpid failed
    #return = None, no need to unlock
    #return = str, unlockpid success and str represent the unlock level
    def unlockmode(self, mode, number=None, level='safe'):
        if mode == 'PID':
            result, msg = self.__unlockpid(number, level)
        elif mode == 'ID':
            result, msg = self.__unlockIDtopid(number, level)
        elif mode == 'global':
            result, msg = self.__unlockglobalpid(level)
        elif mode == 'all':
            result, msg = self.__unlockallpid(level)
        else:
            result, msg = False, "unlock mode:{} is error".format(mode)
        return result, msg

    def lockglobal(self, cmd=None):
        key = 'lock-global'
        if cmd:
            value = cmd
        else:
            value = hcicom.currentcmd
        value = value + ':' + str(os.getpid())
        self.insertglobaldata(key, value)
        self.commit()

    def checklockglobal(self, cmd=None):
        result, msg = self.unlockmode(mode='global', level='safe')
        if result == False:
            key = 'lock-global'
            value = self.readglobalkey(key)
            logger.error('You can also use "clear lock" to clear the lock status')
            msg = "Maybe another global process({}) is in running, we can't continue".format(value)
            #result = {'Fail': {'function': 'checklockglobal', 'msg': msg}}
            result = {'function': 'checklockglobal', 'msg': msg}
            result['operation'] = cmd
            return result

        hcicom.global_lock = True
        if cmd:
            self.lockglobal(cmd=cmd)
        elif hcicom.currentcmd:
            self.lockglobal(cmd=hcicom.currentcmd)
        else:
            self.lockglobal(cmd='unknown')

    def checksvclock(self, hcitype, hosts, cmd):
        pidset, dbrows = self.select_svchost_pid(hcitype, hosts)
        for pid in pidset:
            result, msg = self.unlockmode(mode='pid', number=pid, level='safe')
            if result == False:
                msg = "this line is locked by another process: {}".format(pid)
                hcilock.raiselock(msg=msg, func='checksvclock')

        lockids = []
        for dbrow in dbrows:
            newrow = SVCRow()
            newrow.copy(dbrow)
            newrow.Process = cmd
            newrow.PID = str(os.getpid())
            if newrow != dbrow :
                self.update(newrow, dbrow)
            lockids.append(dbrow.ID)
        self.commit()
        hcicom.curlocktype = ('svc', ','.join(lockids))
        hcilock.refreshfile('setlock', 1)

    def checkosdlock(self, IDs, cmd):
        pidset, dbrows = self.selectID_pid('osd', IDs)
        for pid in pidset:
            result, msg = self.unlockmode(mode='pid', number=pid, level='safe')
            if result == False:
                msg = "this line is locked by another process: {}".format(pid)
                hcilock.raiselock(msg=msg, func='__checksvclock')

        lockids = []
        for dbrow in dbrows:
            newrow = OSDRow()
            newrow.copy(dbrow)
            newrow.Process = cmd
            newrow.PID = str(os.getpid())
            if newrow != dbrow :
                self.update(newrow, dbrow)
            lockids.append(dbrow.ID)
        self.commit()
        hcicom.curlocktype = ('osd', ','.join(lockids))
        hcilock.refreshfile('setlock', 1)

    def __unasyncrow(self, ID, pid, level):
        if not pid or not ID:
            return False, "need pid value to run unasyncrow"

        if level == 'safe':
            return False, "process pid: {} is running, we can't kill it".format(pid)
        elif level == 'break':
            hcicom.killproc(pid, signal=signal.SIGINT)
            self.clear_asyncdataID(ID)
            if hcicom.isexist_hcicephproc(pid):
                return 'break', 'break pid:{} ok'.format(pid)
            else:
                return False, 'can not break pid:{}'.format(pid)
        elif level == 'kill':
            hcicom.killproc(pid, signal=signal.SIGKILL)
            self.clear_asyncdataID(ID)
            if not hcicom.isexist_hcicephproc(pid):
                return 'kill', 'kill pid:{} ok'.format(pid)
            else:
                return False, 'can not kill pid:{}'.format(pid)
        else:
            return False, "unasync level:{} is error".format(level)

    def clear_asyncdata(self, mode, number=None, level='safe'):
        result = self.asyncstatus()
        if not result['asyncdata'] and not result['globaldata']:
            return None, None

        isinasync = False
        if mode == 'PID' or mode == 'ID':
            for row in result['asyncdata']:
                ID = int(row[0])
                PID = int(row[1])
                if mode == 'PID' and int(number) == PID:
                    isinasync = True
                    break
                if mode == 'ID' and int(number) == ID:
                    isinasync = True
                    break
        else:
            gdata = result['globaldata']
            if gdata:
                gID = int(gdata[0])
                gPID = int(gdata[1])
            else:
                gPID = None
            isinasync = True

        if not isinasync:
            return None, None

        if mode == 'PID' or mode == 'ID':
            result, msg = self.__unasyncrow(ID, PID, level)
        elif mode == 'global' and gPID:
            result, msg = self.__unasyncrow(gID, gPID, level)
        elif mode == 'all':
            if gPID:
                result2, msg = self.__unasyncrow(gID, gPID, level)
                if result2 == False:
                    return result2, msg

            for row in result['asyncdata']:
                ID = row[0]
                PID = row[1]
                result2, msg = self.__unasyncrow(ID, PID, level)
                if result2 == False:
                    return result2, msg
        else:
            result, msg = False, "unasync mode:{} is error".format(mode)
        return result, msg

    def updateonehost(self, host, commit=True):
        svclist = self.readhost_svc(host)
        svclist = svclist.replace(',', ' ')
        osdnum = len(self.select_host_osd(host))
        noderow = self.selectnode(host)
        if not noderow:
            return None
        oldsvclist = noderow.getvalue('svclist')
        oldosdnum = int(noderow.getvalue('osdnum') )
        if svclist != oldsvclist or osdnum != oldosdnum:
            newrow = Nodedata()
            newrow.setvalue('HNAME', host)
            newrow.setvalue('svclist', svclist)
            newrow.setvalue('osdnum', osdnum)
            newrow.setvalue('isolation', noderow.getvalue('isolation'))
            self.updatenode(newrow, noderow, allmode=True, commit=commit)

    def updateonehost_isolation(self, host, isolate, commit=True):
        noderow = self.selectnode(host)
        cond = noderow.cond()
        #cond = 'ID=' + str(noderow.getvalue('ID'))
        table = self.tnode
        if isolate:
            isolatestr = "isolation='True'"
        else:
            isolatestr = "isolation=NULL"
        
        sqlcmd = "UPDATE {} set {} where {} ;".format(table, isolatestr, cond)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()

    def updatehost_onecol(self, hosts, key, value, commit=True):
        for host in hosts.split(','):
            noderow = self.selectnode(host)
            if not noderow:
                return
            ID = noderow.getvalue('ID')
            table = self.tnode
            updatestr = "{}='{}'".format(key, value)
            cond = noderow.cond()
            #cond = 'ID=' + str(ID)
            sqlcmd = "UPDATE {} set {} where {} ;".format(table, updatestr, cond)
            logger2.debug('sqlcmd:' + sqlcmd)
            self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()
    
    def updateNodeList(self):
        host_list = self.readallhosts(mode = 'list')
        dbhost_rows = self.selectallnode()
        for row in dbhost_rows:
            host = row.getvalue('HNAME')
            if host not in host_list:
                ID = row.getvalue('ID')
                self.deletenodeID(ID, commit=False)
        self.conn.commit()

if  __name__ == "__main__":
    opendb()
    closedb()
