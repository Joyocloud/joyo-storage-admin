#!/usr/bin/env python3
import os, yaml, base64, json
import socket, logging
from library import hcicom, hcilock, hcisql, hcisvc, hciosd, hciansrun, hciinit
from library.hcicom import logger, logger2
from library.sqlfunc import SVCRow, OSDRow
import time, configparser

class hcicluster:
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
        self.hciosd = hciosd.hciosd(self.hcidb)
    
        self.igwServerIqn = self.hcidb.readglobalkey('igwServerIqn')
        if not self.igwServerIqn:
            self.igwServerIqn = "iqn.2018-06.com.zscloud.iscsi:iscsi-igw"

        self.tgtServerIqn = self.hcidb.readglobalkey('tgtServerIqn')
        if not self.tgtServerIqn:
            self.tgtServerIqn = "iqn.2018-06.com.zscloud.iscsi:iscsi-tgt"

    def close(self):
        if self.closedb:
            self.hcidb.closedb()

    def readauth(self):
        self.hcidb.readauth()

    def displayauth(self):
        return self.hcidb.displayauth()

    def deleteauth(self):
        self.hcidb.deleteauth()

    def __pdict_to_osd(self, host, paradict):
        dbrow = OSDRow()
        dbrow.HNAME = host

        if not paradict:
            return dbrow

        newpara = self.hcidb.changeReserveKey('osd', paradict)
        dbrow.setdict(newpara)
        if not dbrow.storetype:
            dbrow.storetype = self.hcidb.storetype

        if dbrow.storetype != 'raw_file' and dbrow.storetype != 'raw_blue' and \
           dbrow.storetype != 'lvm_file' and dbrow.storetype != 'lvm_blue':
            msg = "storetype should be raw_file, raw_blue, lvm_file or lvm_blue, but now is:{}".format(dbrow.storetype)
            hcilock.raiselock(msg=msg, func='__pdict_to_osd')

        if (dbrow.storetype == 'raw_file' or dbrow.storetype == 'lvm_file') and (dbrow.bluedb or dbrow.bluewal):
            msg = "Error bluedb or bluewal disk for raw_file, lvm_file in this operate"
            hcilock.raiselock(msg=msg, func='__pdict_to_osd')

        if (dbrow.storetype == 'raw_blue' or dbrow.storetype == 'lvm_blue') and dbrow.journal:
            msg = "Error journal disk for raw_blue, lvm_blue in this operate"
            hcilock.raiselock(msg=msg, func='__pdict_to_osd')

        return dbrow

    def __pdict_to_svcdbrow(self, onetype, host, paradict):
        dbrow = SVCRow()
        dbrow.HNAME = host
        dbrow.TYPE = onetype

        if not paradict:
            return dbrow
        newpara = self.hcidb.changeReserveKey(onetype, paradict)
        dbrow.setdict(newpara)
        return dbrow

    def getrealtypes(self, cmdtypes, islogs=False):
        svctypelist = []
        osdtype = []
        for onetype in cmdtypes.split(','):
            if onetype == 'osd':
                osdtype = 'osd'
            elif onetype == 'ntps':
                if islogs:
                    svctypelist.extend(['ntpserver'])
                else:
                    svctypelist.extend(['ntpserver' ,'ntpoutclient'])
            elif onetype == 'ntpc':
                svctypelist.append('ntpclient')
            elif onetype == 'zbxs' :
                if islogs:
                    svctypelist.extend(['zbxserver'])
                else:
                    svctypelist.extend(['zbxdb', 'zbxserver'])
            elif onetype == 'zbxc' :
                svctypelist.append('zbxclient')
            elif onetype == 'igw' :
                svctypelist.append('iscsigw')
            elif onetype == 'tgt' :
                svctypelist.append('tgt')
            elif onetype == 'grafana' :
                svctypelist.append('grafana')
            elif onetype == 'prom' :
                svctypelist.append('prometheus')
            elif onetype == 'cclient' :
                svctypelist.append('cloudclient')
            elif onetype == 'vip' :
                svctypelist.append('keepalived')
            elif onetype in hcicom.allcmdtypes:
                svctypelist.append(onetype)
            else:
                msg = "Not right hcitype for cmdtypes: {}".format(onetype)
                hcilock.raisefail(msg=msg, func='getrealtypes')
        return ','.join(svctypelist), osdtype

    def __listdb(self, svctypes, osdtype, hosts, paradict):
        result = []
        if svctypes:
            if paradict:
                msg = "Not accept paradict({}) for Type({})".format(paradict, svctypes)
                hcilock.raisefail(msg=msg, func='__listdb')

            oneresult = self.hcidb.select_svchost(svctypes, hosts)
            if oneresult:
                result.extend(oneresult)
        if osdtype:
            dbrow = self.__pdict_to_osd(hosts, paradict)
            oneresult = self.hcidb.select(dbrow)
            #oneresult = self.hcidb.select_osdhost(hosts, dbrow.disk)
            if oneresult:
                result.extend(oneresult)
        return result

    #def dboperation(self, operate, cmdtypes=None, hosts=None, parameters=None, IDs=None, osdnums=None):
    def dboperation(self, operate, **kwargs):
        hosts = None
        if 'hosts' in kwargs:
            hosts = kwargs.pop('hosts')
        IDs = None
        if 'IDs' in kwargs:
            IDs = kwargs.pop('IDs')
        osdnums = None
        if 'osdnums' in kwargs:
            osdnums = kwargs.pop('osdnums')
        parameters = None
        if 'parameters' in kwargs:
            parameters = kwargs.pop('parameters')
        cmdtypes = None
        if 'cmdtypes' in kwargs:
            cmdtypes = kwargs.pop('cmdtypes')

        if operate == 'listdb':
            svctypes, osdtype = self.getrealtypes(cmdtypes)
            paradict = self.readparameter(parameters)
            return self.__listdb(svctypes=svctypes, osdtype=osdtype, hosts=hosts, paradict=paradict)
        elif operate == 'listdb_hosts':
            result = []
            oneresult = self.hcidb.select_host_svc(hosts)
            if oneresult:
                result.extend(oneresult)
            oneresult = self.hcidb.select_host_osd(hosts)
            if oneresult:
                result.extend(oneresult)
            return result
        elif operate == 'listdb_svcid':
            return self.hcidb.selectID('svc', IDs)
        elif operate == 'listdb_osdid':
            return self.hcidb.selectID('osd', IDs)
        elif operate == 'listdb_osdnum':
            if osdnums :
                return self.hcidb.select_osdnum(osdnums)
            else:
                msg = "You should have osdnums {} for operation {}".format(osdnums, operate)
                hcilock.raisefail(msg=msg, func='dboperation')
        elif operate == 'listdb_svc':
            result = self.hcidb.selecttable('svc')
            return result
        elif operate == 'listdb_all':
            result = self.hcidb.selectall()
            return result        
        elif operate == 'getID':
            svctypes, osdtype = self.getrealtypes(cmdtypes)
            paradict = self.readparameter(parameters)
            result = self.__listdb(svctypes=svctypes, osdtype=osdtype, hosts=hosts, paradict=paradict)
            IDs = []
            for dbrow in result:
                IDs.append(dbrow.ID)
            return ','.join(IDs)
            #return IDs

    def __checkcmdtypes(self, cmdtypes):
        for cmdtype in cmdtypes.split(','):
            if cmdtype not in hcicom.allcmdtypes:
                msg = "Not a right cmdtype({})".format(cmdtype)
                hcilock.raisefail(msg=msg, func='__checkcmdtypes')

    def __adddb(self, onetype, host, paradict):
        logger.debug('adddbprocess: {} {} {}'.format(onetype, host, paradict))
        if not onetype or not host:
            msg = "onetype({}) or hosts({}) can't be None".format(onetype, host)
            hcilock.raisefail(msg=msg, func='__adddb')

        if ',' in onetype or ',' in  host:
            msg = "onetype({}) or hosts({}) can't be Multi value".format(onetype, host)
            hcilock.raisefail(msg=msg, func='__adddb')

        if onetype in hcicom.allsvctypes:
            dbrow = self.__pdict_to_svcdbrow(onetype, host, paradict)
            result = self.hcidb.select(dbrow)
            if result:
                logger.warning("It has already in database for {} {} {}".format(onetype, host, paradict))
                return False
            else:
                self.hcidb.insert(dbrow, commit=False)
                return True
        elif onetype == 'osd':
            if not paradict:
                msg = "must give paradict({}) for Type({})".format(paradict, onetype)
                hcilock.raisefail(msg=msg, func='__adddb')
            dbrow = self.__pdict_to_osd(host, paradict)
            result = self.hcidb.select(dbrow)
            if result:
                logger.warning("It has already in database for {} {} {}".format(onetype, host, paradict))
                return False
            else:
                self.hcidb.insert(dbrow, commit=False)
                return True
        else:
            msg = "there are some error paradict({}) for Type({})".format(paradict, onetype)
            hcilock.raisefail(msg=msg, func='__adddb')

    def __adddb_osd(self, host, paradict, use_osd_id):
        logger.debug('add osd dbprocess: {} {}'.format(host, paradict))
        if not host:
            msg = "hosts({}) can't be None".format(host)
            hcilock.raisefail(msg=msg, func='__adddb_osd')

        if not paradict:
            msg = "must give paradict({}) for Type({})".format(paradict, onetype)
            hcilock.raisefail(msg=msg, func='__adddb_osd')

        dbrow   = self.__pdict_to_osd(host, paradict)
        if use_osd_id:
            disk    = dbrow.disk
            journal = dbrow.journal
            bluewal = dbrow.bluewal
            bluedb  = dbrow.bluedb
            storetype = dbrow.storetype

            disk_list = []
            disk_list.append(disk)
            if journal:
                disk_list.append(journal)
            if bluedb:
                disk_list.append(bluedb)
            if bluewal:
                disk_list.append(bluewal)
            iddisks = self.hcidb.get_id_disk(host, ','.join(disk_list))
            if disk in iddisks:
                disk = iddisks[disk]
            else:
                msg = "host({}) doesn't find the disk: {}".format(host, disk)
                hcilock.raisefail(msg=msg, func='__adddb_osd')
            if journal:
                if journal in iddisks:
                    journal = iddisks[journal]
                else:
                    msg = "host({}) doesn't find the journal: {}".format(host, journal)
                    hcilock.raisefail(msg=msg, func='__adddb_osd')
            if bluedb:
                if bluedb in iddisks:
                    bluedb = iddisks[bluedb]
                else:
                    msg = "host({}) doesn't find the bluedb: {}".format(host, bluedb)
                    hcilock.raisefail(msg=msg, func='__adddb_osd')
            if bluewal:
                if bluewal in iddisks:
                    bluewal = iddisks[bluewal]
                else:
                    msg = "host({}) doesn't find the bluewal: {}".format(host, bluewal)
                    hcilock.raisefail(msg=msg, func='__adddb_osd')

            dbrow.disk = disk
            dbrow.journal = journal
            dbrow.bluedb = bluedb
            dbrow.bluewal = bluewal
            dbrow.storetype = storetype

        result = self.hcidb.select(dbrow)
        if result:
            logger.warning("It has already in database for {} {} {}".format('osd', host, paradict))
            return False
        else:
            self.hcidb.insert(dbrow, commit=False)
            return True

    def checkssh(self, hosts):
        from library import sshfunc
        port = 22
        username = 'root'
        filename = hcilock.alltempfile('v2').sshpasstemp
        result = {}
        for host in hosts.split(','):
            logger.info('Check Host %s for SSH Login no password' % host)
            oneresult = sshfunc.sshconnect(host, port, username, filename)
            hcicom.mergeresult(result, oneresult)
            if hcicom.runincmdmode:
                logger.info('Check Host %s for SSH Login no password : OK' % host)
        return result

    def adddb(self, cmdtype, host, parameters):
        logger.info("Add to db for: {} {} {}".format(cmdtype, host, parameters))
        use_osd_id = True
        if cmdtype == 'oldosd':
            use_osd_id = False
            cmdtype = 'osd'
        self.__checkcmdtypes(cmdtype)
        svctypes, osdtype = self.getrealtypes(cmdtype)
        if svctypes:
            realtypes = svctypes
        else:
            realtypes = osdtype
        paradict = self.readparameter_add(parameters)

        self.checkssh(host)

        addrows = []
        for onetype in realtypes.split(','):
            if onetype == 'ntpoutclient':
                continue
            elif onetype == 'zbxdb':
                continue
            elif onetype == 'osd':
                status = self.__adddb_osd(host, paradict, use_osd_id)
            else:
                status = self.__adddb(onetype, host, paradict)
            if status:
                onerow = {}
                onerow['state'] = 'OK'
                onerow['host'] = host
                if parameters:
                    onerow['parameter'] = parameters
                addrows.append(onerow)

        self.hcidb.commit()
       
        hinit = hciinit.initsystem()
        hostfile = '/etc/ansible/hosts'
        hinit.outhosts(hostfile)
        hinit.close()
        self.hcidb.updateNodeList()
        hcilock.refreshfile('setconfig', 1)
        self.backupdb_to_etcd()
 
        if addrows:
            result = {'add_db': addrows}
            return result, 3
        else:
            result = "not row need to add or some row has already in cluster"
            return result, 1

    def __deldb(self, onetype, host, paradict):
        logger.debug('deldbprocess: {} {} {}'.format(onetype, host, paradict))
        if not onetype or not host:
            msg = "onetype({}) or hosts({}) can't be None".format(onetype, host)
            hcilock.raisefail(msg=msg, func='__deldb')
        if ',' in onetype or ',' in  host:
            msg = "onetype({}) or hosts({}) can't be Multi value".format(onetype, host)
            hcilock.raisefail(msg=msg, func='__deldb')

        if onetype == 'osd':
            if not paradict:
                msg = "must give paradict({}) for Type({})".format(paradict, onetype)
                hcilock.raisefail(msg=msg, func='__deldb')


            dbrow = self.__pdict_to_osd(host, paradict)
            result = self.hcidb.select(dbrow)
            if not result:
                msg = "Can't find host ({}) paradict({}) and Type({})".format(host, paradict, onetype)
                logger.warning(msg)
                #return False
                hcilock.raisefail(msg=msg, func='__deldb')
            status = result[0].STATE
            if status == None or status == 'deleted':
                self.hcidb.delete(dbrow, commit=False)
            else:
                msg = "Can't delete for running or exited state({}) host ({}) and Type({})".format(status, host, onetype)
                hcilock.raisefail(msg=msg, func='__deldb')
        else:
            dbrow = self.__pdict_to_svcdbrow(onetype, host, paradict)
            result = self.hcidb.select(dbrow)
            if not result:
                msg = "Can't find host ({}) paradict({}) and Type({})".format(host, paradict, onetype)
                logger.warning(msg)
                #return False
                hcilock.raisefail(msg=msg, func='__deldb')

            status = result[0].STATE
            if status == None or status == 'deleted':
                self.hcidb.delete(dbrow, commit=False)
            else:
                msg = "Can't delete for running or exited state({}) host ({}) and Type({})".format(status, host, onetype)
                hcilock.raisefail(msg=msg, func='__deldb')
        return True

    def deldb(self, cmdtype, host, parameters):
        logger.info("Del in  db for: {} {} {}".format(cmdtype, host, parameters))
        self.__checkcmdtypes(cmdtype)
        svctypes, osdtype = self.getrealtypes(cmdtype)
        if svctypes:
            realtypes = svctypes
        else:
            realtypes = osdtype
        paradict = self.readparameter(parameters)

        delrows = []
        for onetype in realtypes.split(','):
            if onetype == 'ntpoutclient':
                continue
            elif onetype == 'zbxdb':
                continue
            else:
                status = self.__deldb(onetype, host, paradict)
            if status:
                onerow = {}
                onerow['state'] = 'OK'
                onerow['host'] = host
                if parameters:
                    onerow['parameter'] = parameters
                delrows.append(onerow)
        self.hcidb.commit()

        hinit = hciinit.initsystem()
        hostfile = '/etc/ansible/hosts'
        hinit.outhosts(hostfile)
        hinit.close()
        self.hcidb.updateNodeList()
        hcilock.refreshfile('setconfig', 1)
        self.backupdb_to_etcd()

        if delrows:
            result = {'del_db': delrows}
            return result, 3
        else:
            result = "not row need to del"
            return result, 1

    def deldbid(self, idtype, numbers):
        logger.info("Del in  db for: {} {}".format(idtype, numbers))

        if idtype == 'svcid':
            delrows = self.hcidb.selectID('svc', numbers)
            '''
            for onerow in delrows:
                if onerow.TYPE == 'ntpserver':
                    addrows = self.hcidb.select_svchost('ntpoutclient', onerow.HNAME)
                elif onerow.TYPE == 'zbxserver':
                    addrows = self.hcidb.select_svchost('zbxdb', onerow.HNAME)
                else:
                    continue
                for row in addrows:
                    delrows.append(row)
            '''
        #elif idtype == 'osdid':
        else:
            delrows = self.hcidb.selectID('osd', numbers)

        if not delrows:
            result = "no row need to del for ids:{}".format(numbers)
            logger.warning(result)
            return result, 1

        errorrows = []
        for onerow in delrows:
            status = onerow.STATE
            if status != None and status != 'deleted':
                errorrows.append(onerow)

        if errorrows:
            result = self.DBtoResultForm(errorrows)
            #msg = "Can't delete for running or exited state for rows:\n {})".format(result)
            hcilock.raisefail(msg=result, func='deldbid')

        realrows = []

        for onerow in delrows:
            if idtype == 'svcid':    
                newrow = SVCRow()
            else:
                newrow = OSDRow()
            newrow.copy(onerow)
            realrows.append(newrow)
            self.hcidb.delete(onerow, commit=False)
        self.hcidb.commit()

        hinit = hciinit.initsystem()
        hostfile = '/etc/ansible/hosts'
        hinit.outhosts(hostfile)
        hinit.close()
        self.hcidb.updateNodeList()
        hcilock.refreshfile('setconfig', 1)
        self.backupdb_to_etcd()

        result = self.DBtoResultForm(realrows)
        return result, 4

    def addfile(self, inputfile):
        logger.info("Read yaml file: %s" % inputfile)
        try:
            with open(inputfile, "rt") as f:
                text = f.read()
        except IOError as err:
            msg = 'File Error:'+str(err)
            hcilock.raisefail(msg=msg, func='addfile')

        redict = yaml.load(text, Loader=yaml.FullLoader)
        hosts_list = []
        for hcitype, values in redict.items():
            for host, paradicts in values.items():
                if host not in  hosts_list:
                    hosts_list.append(host)
                    self.checkssh(host)

                if hcitype == 'osd':
                    for paradict in paradicts:
                        self.__adddb_osd(host, paradict, use_osd_id=True)
                else:
                    self.__adddb(hcitype, host, paradicts)
        self.hcidb.commit()
        hinit = hciinit.initsystem()
        hostfile = '/etc/ansible/hosts'
        hinit.outhosts(hostfile)            
        hinit.close()
        self.hcidb.updateNodeList()
        hcilock.refreshfile('setconfig', 1)
        self.backupdb_to_etcd()
        return "Finish to add import"

    def __find_real_osd_disk(self, host, paradict):
        newParadict = {}
        disk_list = []
        for key, value in paradict.items():
            if key == 'disk' or key == 'journal' or key == 'bluewal' or key == 'bluedb':
                disk_list.append(str(value))
           
        realdisk_dict = self.hcidb.get_id_disk(host, ','.join(disk_list))
        for key, value in paradict.items():
            if value in realdisk_dict:
                newParadict[key] = realdisk_dict[value]
            else:
                newParadict[key] = value
        return newParadict

    def delfile(self, inputfile):
        logger.info("Read yaml file: %s" % inputfile)
        try:
            with open(inputfile, "rt") as f:
                text = f.read()
        except IOError as err:
            msg = 'File Error:'+str(err)
            hcilock.raisefail(msg=msg, func='delfile')

        redict = yaml.load(text, Loader=yaml.FullLoader)
        for hcitype, values in redict.items():
            for host, paradicts in values.items():
                if hcitype == 'osd':
                    for paradict in paradicts:
                        paradict = self.__find_real_osd_disk(host, paradict)
                        self.__deldb(hcitype, host, paradict)
                else:
                    self.__deldb(hcitype, host, paradicts)
        self.hcidb.commit()
        hinit = hciinit.initsystem()
        hostfile = '/etc/ansible/hosts'
        hinit.outhosts(hostfile)
        hinit.close()
        self.hcidb.updateNodeList()
        hcilock.refreshfile('setconfig', 1)
        self.backupdb_to_etcd()
        return "Finish to del import"

    def readparameter_add(self, parameters):
        pdict = {}
        if parameters:
            try:
                for parameter in parameters.split(','):
                    values = parameter.split('=')
                    pdict[values[0]] = values[1]
            except:
                msg = "Not right parameter format ({}) ".format(parameters)
                hcilock.raisefail(msg=msg, func='readparameter_add')
        return pdict

    def readparameter(self, parameters):
        pdict = {}
        if parameters:
            try:
                diskList = ['disk', 'journal', 'bluewal', 'bluedb']
                for parameter in parameters.split(','):
                    values = parameter.split('=')
                    # for osd record, the disk col will be added /dev/disk/by-id/
                    if values[0] in diskList and values[1].find('/dev/') != 0:
                        pdict[values[0]] = '/dev/disk/by-id/' + values[1]
                    else:
                        pdict[values[0]] = values[1]
            except:
                msg = "Not right parameter format ({}) ".format(parameters)
                hcilock.raisefail(msg=msg, func='readparameter')
        return pdict

    def __operation(self, operate, svctypes, osdtype, paradict, **kwargs):
        result = []
        if svctypes:
            if paradict:
                msg = "Not accept paradict({}) for Type({})".format(paradict, svctypes)
                hcilock.raisefail(msg=msg, func='__operation')
            kwargs['hcitypes'] = svctypes
            temp = self.hcisvc.operation(operate=operate, **kwargs)
            if temp:
                result.extend(temp)
        if osdtype:
            dbrow = self.__pdict_to_osd(None, paradict)
            kwargs['disk'] = dbrow.disk
            kwargs['journal'] = dbrow.journal
            kwargs['bluedb'] = dbrow.bluedb
            kwargs['bluewal'] = dbrow.bluewal
            kwargs['storetype'] = dbrow.storetype
            temp = self.hciosd.operation(operate=operate, **kwargs)
            if temp:
                result.extend(temp)
        return result
   
    def __operationlist(self, operate, svctypes, osdtype, paradict, **kwargs):
        result = []
        if svctypes:
            if paradict:
                msg = "Not accept paradict({}) for Type({})".format(paradict, svctypes)
                hcilock.raisefail(msg=msg, func='__operationlist')
            kwargs['hcitypes'] = svctypes
            temp = self.hcisvc.operation(operate=operate, **kwargs)
            if operate == 'logs':
                return temp
            if temp:
                result.extend(temp)
        if osdtype:
            dbrow = self.__pdict_to_osd(None, paradict)
            kwargs['disk'] = dbrow.disk
            kwargs['journal'] = dbrow.journal
            kwargs['bluedb'] = dbrow.bluedb
            kwargs['bluewal'] = dbrow.bluewal
            kwargs['storetype'] = dbrow.storetype
            temp = self.hciosd.operation(operate=operate, **kwargs)
            if operate == 'logs':
                return temp
            if temp:
                result.extend(temp)
        return result

    def probedockerport(self, protocol, IP, Port):
        if protocol == 'tcp':
            try:
                sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sk.settimeout(2)
                sk.connect((IP,int(Port)))
                return 1
            except Exception as E:
                return 0
            sk.close()
        else:
            try:
                sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sk.settimeout(2)
                BUFSIZ = 128
                data = 'check'
                ADDR = (IP, Port)
                sk.sendto(data,ADDR)
                data, addr = sk.recvfrom(BUFSIZ)
                return 1
            except Exception:
                return 0
            sk.close()

    def probeoperation(self, operate, cmdtypes, paradict, **kwargs):
        hosts = None
        if 'hosts' in kwargs:
            hosts = kwargs.pop('hosts')
        IDs = None
        if 'IDs' in kwargs:
            IDs = kwargs.pop('IDs')
        osdnums = None
        if 'osdnums' in kwargs:
            osdnums = kwargs.pop('osdnums')
        concise = False
        if 'concise' in kwargs:
            concise = kwargs.pop('concise')
        if 'update' in kwargs:
            update = kwargs.pop('update')

        if operate == 'probe':
            svctypes, osdtype = self.getrealtypes(cmdtypes)
            result = self.__listdb(svctypes=svctypes, osdtype=osdtype, hosts=hosts, paradict=paradict)
        elif operate == 'probe_hosts':
            result = []
            oneresult = self.hcidb.select_host_svc(hosts)
            if oneresult:
                result.extend(oneresult)
            oneresult = self.hcidb.select_host_osd(hosts)
            if oneresult:
                result.extend(oneresult)
        elif operate == 'probe_svcid':
            if IDs :
                result = self.hcidb.selectID('svc', IDs)
            else:
                msg = "You should have IDs {} for operation {}".format(IDs, operate)
                hcilock.raisefail(msg=msg, func='dboperation')
        elif operate == 'probe_osdid':
            if IDs :
                result = self.hcidb.selectID('osd', IDs)
            else:
                msg = "You should have IDs {} for operation {}".format(IDs, operate)
                hcilock.raisefail(msg=msg, func='dboperation')
        elif operate == 'probe_osdnum':
            if osdnums :
                result = self.hcidb.select_osdnum(osdnums)
            else:
                msg = "You should have osdnums {} for operation {}".format(osdnums, operate)
                hcilock.raisefail(msg=msg, func='dboperation')
        elif operate == 'probe_svc':
            result = self.hcidb.selecttable('svc')
        elif operate == 'probe_all':
            result = self.hcidb.selectall()
        else:
            msg = "Not a valid operation {}".format(operate)
            hcilock.raisefail(msg=msg, func='dboperation')
        protocol = self.hcidb.self_listen_prot
        allstatus = []
        ischanged = 0
        isallok = 1
        isallerror = 1
        isexist = 0
        oknum = 0
        errornum = 0
        allnum = 0
        for row in result:
            if row.STATE != 'running' and row.STATE != 'exited':
                continue
            isexist = 1
            IP = row.HNAME
            if row.TYPE == 'keepalived':
                continue
            elif row.TYPE == 'osd':
                Port = hcicom.allprobeport['startosd'] + int(row.ID)
            elif row.TYPE == 'etcd':
                Port = self.hcisvc.etcdPort1
            else:
                Port = hcicom.allprobeport[row.TYPE]

            if row.TYPE == 'etcd':
                status = self.probedockerport('tcp', IP, Port)
            else:
                status = self.probedockerport(protocol, IP, Port)

            if status == 1 and row.STATE != 'running':
                ischanged = 1
                changed = 1
            elif status == 0 and row.STATE != 'exited':
                ischanged = 1
                changed = 1
            else:
                changed = 0
            if status == 1:
                isallerror = 0
                oknum += 1
            else:
                errornum += 1
                isallok = 0
            allnum += 1
            allstatus.append({'ID':row.ID, 'status':status, 'host':row.HNAME, 'port':Port, 'changed':changed, 'hcitype':row.TYPE})
            #update db list 
            if update and changed:
                if row.TYPE != 'osd':
                    updatecmd = "deploy list svcid -n " + row.ID + ' &'
                else: 
                    updatecmd = "deploy list osdid -n " + row.ID + ' &'
                #updatecmd += ' --asyncp 2>&1 > /dev/null'
                os.system(updatecmd)

        if isexist: 
            if isallok:
                status = 1
            elif isallerror:
                status = 0 
            else:
                status = -1
            allstatus.append({'ID':None, 'status':status, 'host':None, 'port':None, 'changed':ischanged, 'hcitype':'all', 'OK': oknum, 'Exited':errornum, 'All':allnum})
        if concise:
            return {'OK': oknum, 'Exited':errornum, 'All':allnum}
        else:
            return allstatus

    def operation(self, operate, **kwargs):
        cmdtypes = None
        if 'cmdtypes' in kwargs:
            cmdtypes = kwargs.pop('cmdtypes')
        paradict = None
        if 'parameters' in kwargs:
            paradict = self.readparameter(kwargs.pop('parameters'))
        if 'display' not in kwargs:
            kwargs['display'] = True

        if operate == 'start_hosts' or operate == 'stop_hosts' or operate == 'delete_hosts':
            result = []
            temp = self.hcisvc.operation(operate=operate, **kwargs)
            if temp:
                result.extend(temp)
            temp = self.hciosd.operation(operate=operate, **kwargs)
            if temp:
                result.extend(temp)
            return result
        elif operate == 'start_svcid' or operate == 'stop_svcid' or operate == 'delete_svcid':
            result = self.hcisvc.operation(operate=operate, **kwargs)
            return result
        elif operate == 'start_osdid' or operate == 'stop_osdid' or operate == 'delete_osdid':
            result = self.hciosd.operation(operate=operate, **kwargs)
            return result
        elif operate == 'start_osdnum' or operate == 'stop_osdnum' or operate == 'delete_osdnum':
            result = self.hciosd.operation(operate=operate, **kwargs)
            return result
        elif operate == 'zaposd' :
            if kwargs['IDs']:
                msg = "clear zaposd can't use a number parameter"
                hcilock.raisefail(msg=msg, func='operation')
            if not kwargs['hosts']:
                msg = "clear zaposd need a servers parameter"
                hcilock.raisefail(msg=msg, func='operation')
            result = self.__operation(operate, svctypes=None, osdtype='osd', paradict=paradict, **kwargs)
            return result
        elif operate == 'zaposdid' :
            if kwargs['hosts']:
                msg = "clear zaposd can't use a servers parameter"
                hcilock.raisefail(msg=msg, func='operation')
            if not kwargs['IDs']:
                msg = "clear zaposd need a number parameter"
                hcilock.raisefail(msg=msg, func='operation')
            result = self.hciosd.operation(operate='zaposd', **kwargs)
            return result
        elif operate == 'start' or operate == 'stop' or operate == 'delete':
            svctypes, osdtype = self.getrealtypes(cmdtypes)
            result = self.__operation(operate, svctypes=svctypes, osdtype=osdtype, paradict=paradict, **kwargs)
            return result
        elif operate == 'start_svc' or operate == 'stop_svc' or operate == 'delete_svc' or operate == 'delete_svc':
            svctypes = ','.join(hcicom.allsvctypes)
            osdtype = None
            result = self.__operation(operate, svctypes=svctypes, osdtype=osdtype, paradict=None, hosts=None)
            return result
        elif operate == 'listact' or operate == 'listact_hosts' or operate == 'listact_svcid' or  \
             operate == 'listact_osdid' or operate == 'listact_osdnum' or operate == 'listact_svc' or operate == 'listact_all':
            if operate == 'listact':
                svctypes, osdtype = self.getrealtypes(cmdtypes)
                result = self.__operationlist(operate='listact', svctypes=svctypes, osdtype=osdtype, paradict=paradict, **kwargs)
            elif operate == 'listact_hosts':
                result = []
                temp = self.hcisvc.operation(operate=operate, **kwargs)
                if temp:
                    result.extend(temp)
                temp = self.hciosd.operation(operate=operate, **kwargs)
                if temp:
                    result.extend(temp)
            elif operate == 'listact_svcid':
                result = self.hcisvc.operation(operate=operate, **kwargs)
            elif operate == 'listact_osdid':
                result = self.hciosd.operation(operate=operate, **kwargs)
            elif operate == 'listact_osdnum':
                result = self.hciosd.operation(operate=operate, **kwargs)
            elif operate == 'listact_svc':
                svctypes = ','.join(hcicom.allsvctypes)
                osdtype = None
                result = self.__operationlist(operate='listact', svctypes=svctypes, osdtype=osdtype, paradict=None, hosts=None, image=kwargs['image'])
            elif operate == 'listact_all':
                svctypes = ','.join(hcicom.allsvctypes)
                osdtype = 'osd'
                result = self.__operationlist(operate='listact', svctypes=svctypes, osdtype=osdtype, paradict=None, hosts=None, image=kwargs['image'])
            return result
        elif operate == 'listdisk' or operate == 'listdisk_hosts' or operate == 'listdisk_id' or  operate == 'listdisk_num':
            if operate == 'listdisk':
                result = self.__operationlist(operate='listdisk', svctypes=None, osdtype='osd', paradict=paradict, **kwargs)
            elif operate == 'listdisk_hosts':
                result = self.hciosd.operation(operate=operate, **kwargs)
            elif operate == 'listdisk_id':
                result = self.hciosd.operation(operate=operate, **kwargs)
            elif operate == 'listdisk_num':
                result = self.hciosd.operation(operate=operate, **kwargs)
            return result
        elif operate == 'probe' or operate == 'probe_svcid'  or operate == 'probe_hosts'  or\
             operate == 'probe_osdid' or operate == 'probe_osdnum' or operate == 'probe_svc' or operate == 'probe_all':
            result = self.probeoperation(operate, cmdtypes, paradict, **kwargs)
            return result
        elif operate == 'logs' or operate == 'logs_svcid'  or \
             operate == 'logs_osdid' or operate == 'logs_osdnum':
            if operate == 'logs':
                svctypes, osdtype = self.getrealtypes(cmdtypes, islogs=True)
                result = self.__operationlist(operate='logs', svctypes=svctypes, osdtype=osdtype, paradict=paradict, **kwargs)
            elif operate == 'logs_svcid':
                result = self.hcisvc.operation(operate=operate, **kwargs)
            elif operate == 'logs_osdid':
                result = self.hciosd.operation(operate=operate, **kwargs)
            elif operate == 'logs_osdnum':
                result = self.hciosd.operation(operate=operate, **kwargs)
            return result
        elif operate == 'start_config':
            result = self.hcisvc.start_initetcd()
            return result
        elif operate == 'clear_config':
            self.clear_config()
        elif operate == 'clear_alldata':
            self.clear_alldata()
        elif operate == 'delete_etcd':
            self.hcisvc.delete_etcd()
        elif operate == 'delete_mon':
            self.hcisvc.delete_mon()
        elif operate == 'clear_mdspool':
            self.clear_pool('mdspool')
        elif operate == 'clear_rgwpool':
            self.clear_pool('rgwpool')
        else:
            msg = "Not a right operate {}".format(operate)
            hcilock.raisefail(msg=msg, func='operation')

    def clear_pool(self, mode):
        if mode == 'mdspool':
            hcitype = 'mds'
            self.hcidb.insertglobaldata('cephfs-create', False)
        elif mode == 'rgwpool':
            hcitype = 'rgw'
            self.hcidb.insertglobaldata('init-rgwpool', False)
        self.hcidb.commit()
       
        status, monhost = self.hcisvc.checkmon()
        if status == 0:
            msg = "Mon is not right, we do not continue"
            hcilock.raisefail(msg=msg, func='clear_pool')

        dbrows = self.hcidb.select_svchost(hcitype)
        isexist = False
        for dbrow in dbrows:
            if dbrow.STATE == 'running' or dbrow.STATE == 'exited':
                isexist = True
                break
        if isexist :
            msg = "Some mds service is existed, we do not continue"
            hcilock.raisefail(msg=msg, func='clear_pool')

        if mode == 'mdspool':
            stat = self.hcisvc.hciceph_operate('mdsstat')
            mdsstat = stat.split('{')
            if len(mdsstat) > 1:
                templist = mdsstat[1].split('=')
                mdsnum = templist[0]
                stat = self.hcisvc.hciceph_operate('delmds', mdsnum)
            
            logger.info("Delete mds filesystem and pool .....")
            stat = self.hcisvc.hciceph_operate('rmmdsfs')
            self.hcisvc.hciceph_operate('set_allow_pool_delete', 'true')
            self.hcisvc.hciceph_operate('pooldelete', 'cephfs_data')
            self.hcisvc.hciceph_operate('pooldelete', 'cephfs_metadata')
            self.hcisvc.hciceph_operate('set_allow_pool_delete', 'false')
            logger.info("Delete mds filesystem and pool .....: Finished")

        elif mode == 'rgwpool':
            return
            logger.info("Delete rgw pool .....")
            self.hcisvc.hciceph_operate('set_allow_pool_delete', 'true')
            self.hcisvc.hciceph_operate('pooldelete', '.rgw.root')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.data.root')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.control')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.gc')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.lc')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.log')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.users.uid')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.users.email')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.users.keys')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.users.swift')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.meta')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.buckets.index')
            self.hcisvc.hciceph_operate('pooldelete', 'default.rgw.buckets.data')
            self.hcisvc.hciceph_operate('set_allow_pool_delete', 'false')
            logger.info("Delete rgw pool .....: Finished")

    def start_config2(self):
        logger.info('Start to initial the ceph.default file')
        initconfig = self.hcidb.readglobalkey('init-config')
        if initconfig != 'True':
            defaultfile = self.hcidb.readglobalkey('DefaultFile')
            if defaultfile:
                if not os.path.exists(defaultfile) :
                    msg = "Can't find a default config file ({}) for hciceph cluster".format(defaultfile)
                    hcilock.raisefail(msg=msg, func='start_config')
                filename = self.hcisvc.alltempfile.initconfigtemp
            else:
                initconfig = True
                self.hcidb.insertglobaldata('init-config', initconfig)
                self.hcidb.commit()
                time.sleep(5)
                result =  [{'OK': 'Using the default config'}]
                return result

            endpoints = self.hcisvc.etcd_endpoints()
            hosts = self.hcidb.readhosts('mon', mode='list')
            if not hosts :
                msg = "Can't find a mon host for run init-config"
                hcilock.raisefail(msg=msg, func='start_config')
            monhost = hosts[0]
            var_dict = {}
            var_dict['hosts_string'] = monhost
            var_dict['cname'] = 'initconfig'
            var_dict['cluster'] = self.hcidb.cluster
            var_dict['image_name'] = self.hcidb.imagedict['IMAGE-MON']
            var_dict['defaultfile'] = defaultfile
            var_dict['endpoints'] = endpoints
            var_dict['mvpath'] = 'initconfig'

            hciansrun.RunFile(filename, var_dict)

            initconfig = True
            self.hcidb.insertglobaldata('init-config', initconfig)
            self.hcidb.commit()
            time.sleep(5)
            result =  'Finish to init config'
        else:
            result =  'Already init config'
        logger.info('Finished to initial the ceph.default file')
        return result

    def clear_config(self):
        logger.info('Start to delete the cluster config data')
        #initconfig = self.hcidb.readglobalkey('init-config')
        #if initconfig == 'True':
        self.hcisvc.clear_etcd_data()
        initconfig = False
        self.hcidb.insertglobaldata('init-config', initconfig)

        self.hcidb.insertglobaldata('cephfs-create', False)
        self.hcidb.insertglobaldata('init-rgwpool', False)
        self.hcidb.commit()

    def clear_alldata(self):
        logger.info('Start to delete the cluster all data')
        initconfig = self.hcidb.readglobalkey('init-config')
        if initconfig == 'True':
            initconfig = False
            self.hcidb.insertglobaldata('init-config', initconfig)

        self.hcidb.insertglobaldata('cephfs-create', False)
        self.hcidb.insertglobaldata('init-rgwpool', False)
        self.hcidb.commit()

        allhosts = self.hcidb.readallhosts()
        var_dict = {}
        var_dict['hosts_string'] = allhosts
        var_dict['cluster'] = self.hcidb.cluster
        filename = self.hcisvc.alltempfile.delalldatatemp
        hciansrun.RunFile(filename, var_dict)

        logger.info('Finished to delete all data in /var/lib/hciceph/<clustername>')

    def setconfmin(self, parameter):
        strList = ['PUBLICNET', 'CLUSTERNET']
        for onePair in parameter.split(','):
            key = onePair.split('=')[0]
            if key not in strList:
                msg = "Error data type for key={}, you should use right key for it".format(key)
                hcilock.raisefail(msg=msg, func='setconfmin')
            value = onePair.split('=')[1]
            key = key.strip()
            value = value.strip()
            self.hcidb.insertglobaldata(key, value)

        self.hcidb.commit()

    def setconfdb(self, parameter):
        key = parameter.split('=')[0]
        value = parameter.split('=')[1]
        key = key.strip()
        value = value.strip()

        strlist = ['dockerversion', 'dockerpackage', 'IMAGE-NTPD', 'IMAGE-ETCD', 'IMAGE-ZBXDB', 'IMAGE-HCIBASE', \
                   'IMAGE-ZABBIX', 'IMAGE-ZBXAG', 'IMAGE-ISCSIGW', 'IMAGE-TGTD', 'IMAGE-GRAFANA', 'IMAGE-KEEPALIVED', \
                   'IMAGE-MON', 'IMAGE-MGR', 'IMAGE-OSD', 'IMAGE-MDS', 'IMAGE-RGW', \
                   'IMAGE-NFS', 'IMAGE-CLIENT', 'IMAGE-CCLIENT', 'IMAGE-PROMETHEUS', 'igwServerIqn', 'tgtServerIqn', \
                   'registryurl', 'self-listen-prot', 'MAXOSD_ONEOP', 'pythonPath', 'pipPath', 'pipconf_url', \
                    'cclient_version', 'etcdPort1', 'etcdPort2']
        boollist = ['ntpoutclient', 'autocorrect', 'operation-async', 'progress-image', 'self-listen']

        value = str(value)
        if key in strlist:
            self.hcidb.insertglobaldata(key, value)
            self.hcidb.commit()
            result = {key: value}
            return result

        if key in boollist:
            if value == 'True' or value == 'False':
                self.hcidb.insertglobaldata(key, value)
                self.hcidb.commit()
                result = {key: value}
                return result
            else:
                msg = "Error data type for {}, you should user True or False for it".format(key)
                hcilock.raisefail(msg=msg, func='setconfdb')
        else:
            msg = "not valid key({}) for setconfigdb: {}".format(key, strlist + boollist)
            hcilock.raisefail(msg=msg, func='setconfdb')

    def getconfdb(self, parameter=None):
        keylist1 = ['ntpoutclient', 'dockerversion', 'dockerpackage', 'IMAGE-NTPD', 'IMAGE-ETCD', 'IMAGE-HCIBASE', \
                    'IMAGE-ZBXDB', 'IMAGE-ZABBIX', 'IMAGE-ZBXAG', 'IMAGE-ISCSIGW',  'IMAGE-TGTD', 'IMAGE-GRAFANA', \
                    'IMAGE-MON', 'IMAGE-MGR', 'IMAGE-OSD', 'IMAGE-PROMETHEUS', \
                    'IMAGE-MDS', 'IMAGE-RGW', 'IMAGE-NFS', 'IMAGE-CLIENT', 'IMAGE-CCLIENT', 'IMAGE-KEEPALIVED', \
                    'igwServerIqn', 'tgtServerIqn', 'registryurl', 'autocorrect', 'operation-async', 'progress-image', \
                    'self-listen', 'self-listen-prot', 'MAXOSD_ONEOP', 'pythonPath', 'pipPath', 'pipconf_url', \
                    'cclient_version', 'etcdPort1', 'etcdPort2']
        keylist2 = ['USER', 'DefaultStoreType', 'init-config', 'etcd-member-list', 'real-mon-list', \
                    'cephfs-create', 'PUBLICNET', 'CLUSTERNET', 'CLUSTERNAME', 'CEPHVERSION']

        if parameter:
            key = parameter
            if key == 'autorun':
                #this is special key
                value = self.hcidb.readglobalkey(key)
                value = yaml.load(value, Loader=yaml.FullLoader)
                return value
            if key in keylist1:
                editable = 'True'
            elif key in keylist2:
                editable = 'False'
            else:
                msg = "Not a valid key for parameter: {}".format(key)
                hcilock.raisefail(msg=msg, func='getconfdb')

            value = self.hcidb.readglobalkey(key)
            result = []
            result.append({key: value, 'editable': editable})
            return result

        result = []
        for key in keylist1:
            value = self.hcidb.readglobalkey(key)
            result.append({key: value, 'editable': 'True'})
        for key in keylist2:
            value = self.hcidb.readglobalkey(key)
            result.append({key: value, 'editable': 'False'})
        return result

    def isolatehosts(self, mode, hosts):
        key = 'isolate-hosts'
        if mode == 'get':
            form = 7
            value = self.hcidb.readglobalkey(key)
            return {key: value}, form
        elif mode == 'add':
            if not hosts:
                msg = "can't run without servers parameters"
                hcilock.raisefail(msg=msg)
            oldhosts = self.hcidb.readglobalkey(key)
            if oldhosts:
                oldhostset = set(oldhosts.split(','))
            else:
                oldhostset = set()

            allhost_list = self.hcidb.readallhosts(mode='list')
            goodhost_list = []
            errorhost_list = []
            hostlist = hosts.split(',')
            for host in hostlist:
                if host not in allhost_list:
                    errorhost_list.append(host)
                else:
                    goodhost_list.append(host)

            if errorhost_list:
                msg = "some hosts({}) are not in the cluster".format(errorhost_list)
                hcilock.raisefail(msg=msg)

            isadd = False
            for host in goodhost_list:
                if host not in oldhostset:
                    isadd = True
                    oldhostset.add(host)
                    self.hcidb.updateonehost_isolation(host, True, commit=False)

            if isadd:
                newhosts = ','.join(oldhostset)
                self.hcidb.insertglobaldata(key, newhosts)
                self.hcidb.commit()
                msg = 'add the host:{} to isolate'.format(hosts)
            else:
                msg = 'already add the host:{} to isolate, nothing to do'.format(hosts)

            form = 1
            return msg, form

        elif mode == 'remove':
            if not hosts:
                msg = "can't run without servers parameters"
                hcilock.raisefail(msg=msg)

            form = 1
            oldhosts = self.hcidb.readglobalkey(key)
            if not oldhosts:
                msg = 'empty isolate hosts, nothing to do'.format(hosts)
                return msg, form
            oldhostset = set(oldhosts.split(','))

            hostlist = hosts.split(',')
            isdel = False
            for host in hostlist:
                if host in oldhostset:
                    isdel = True
                    oldhostset.remove(host)
                    self.hcidb.updateonehost_isolation(host, False, commit=False)

            if isdel:
                newhosts = ','.join(oldhostset)
                self.hcidb.insertglobaldata(key, newhosts)
                self.hcidb.commit()
                msg = 'remove the host:{} to isolate'.format(hosts)
            else:
                msg = 'not in isolate foo the host:{}, nothing to do'.format(hosts)
            return msg, form

        elif mode == 'clear':
            iso_hosts = self.hcidb.readglobalkey(key)
            if iso_hosts:
                hostset = set(iso_hosts.split(','))
                for host in hostset:
                    self.hcidb.updateonehost_isolation(host, False, commit=False)
            self.hcidb.insertglobaldata(key, str(''))
            self.hcidb.commit()
            msg = 'clear the all isolate hosts'
            return msg, 1
        else:
            msg = "isolate just support get,add,remove,clear parameters"
            hcilock.raisefail(msg=msg)

    def delisolatedata(self, mode, hosts):
        key = 'isolate-hosts'
        isohosts = self.hcidb.readglobalkey(key)
        if isohosts:
            isohostlist = isohosts.split(',')
        else:
            isohostlist = []

        if mode == 'host':
            if not hosts:
                msg = "must have a servers parameter for this operation"
                hcilock.raisefail(msg=msg)

            goodhost_list = []
            errorhost_list = []
            for host in hosts.split(','):
                if host in isohostlist:
                    goodhost_list.append(host)
                else:
                    errorhost_list.append(host)

            if errorhost_list:
                msg = "some hosts({}) are not in the isolate hosts".format(','.join(errorhost_list))
                hcilock.raisefail(msg=msg)

            if not goodhost_list:
                msg = "no value hosts for the isolate hosts"
                hcilock.raisefail(msg=msg)

            newhosts = ','.join(goodhost_list)
            self.isolatehosts(mode='remove', hosts=newhosts)
            self.hcidb.delete_host_svcosd(newhosts, commit=False)
            self.hcidb.commit()
            hinit = hciinit.initsystem()
            hostfile = '/etc/ansible/hosts'
            hinit.outhosts(hostfile)
            hinit.close()
            self.hcidb.updateNodeList()
            hcilock.refreshfile('setisolate', 1)
            
            msg = 'remove the all database data for hosts:{} in isolate'.format(newhosts)
            return msg
        elif mode == 'all':
            if not isohostlist:
                msg = "not any isolate hosts in database, we will do nothing".format()
                hcilock.raisefail(msg=msg)

            newhosts = ','.join(isohostlist)
            self.isolatehosts(mode='clear', hosts=newhosts)
            self.hcidb.delete_host_svcosd(newhosts, commit=False)
            self.hcidb.commit()
            hinit = hciinit.initsystem()
            hostfile = '/etc/ansible/hosts'
            hinit.outhosts(hostfile)
            hinit.close()
            self.hcidb.updateNodeList()
            hcilock.refreshfile('setisolate', 1)

            msg = 'remove the all database data for hosts({}) in isolate'.format(newhosts)
            return msg
        else:
            msg = "delisolate just support host and all parameters"
            hcilock.raisefail(msg=msg)

    def display(self, dbrows):
        if dbrows == None:
            return
        self.hcidb.display(dbrows)

    def nodedbop(self, operate, server=None):
        if operate == 'list':
            if not server:
                dbhost_rows = self.hcidb.selectallnode(form=0)
            else:
                dbhost_rows = self.hcidb.selectnode(server, form=0)
            return dbhost_rows
        else:
            msg = "db node doen't support this command: {}".format(operate)
            hcilock.raisefail(msg=msg)

    def getclusterstatus(self, operate):
        if operate == 'etcd-health':
            endpoints = self.hcisvc.etcd_endpoints(check=False)
            if endpoints:
                listcmd = 'etcdctl --endpoints ' + endpoints + ' cluster-health'
                status, output = hcicom.getstatusoutput(listcmd)
                if status:
                    stat = "etcd service is not right, can't display health info"
                else:
                    stat = output
            else:
                stat = "etcd service is not right, can't display health info"
            return stat
        else:
            status, monhost = self.hcisvc.checkmon()
            if status == 0:
                stat = "mon server is not right, can't display health info"
                return stat
            if operate == 'cluster-health':
                stat = self.hcisvc.hciceph_operate('health')
            elif operate == 'osdtree':
                stat = self.hcisvc.hciceph_operate('osdtree')
            else:
                stat = self.hcisvc.hciceph_operate('diskinfo')
            return stat

    def dashStatus(self):
        cmd = "hc mgr services -f json"
        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            return False

        isDash = False
        result = json.loads(output)
        for key, values in result.items():
            if key == 'dashboard':
                isDash = True
                break

        if not isDash:
            return False

        cmd = "hc mgr module ls -f json"
        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            return False

        result = json.loads(output)
        isEnable = False
        for key, values in result.items():
            if key == 'enabled_modules':
                for onevalue in values:
                    if onevalue == 'dashboard':
                        isEnable = True
                        break

        if not isEnable:
            return False

        cmd = "hc dashboard ac-user-show admin"
        status, output = hcicom.getstatusoutput(cmd)
        if status:
            return False

        return True


    def getmiscinfo(self, operate, concise):
        if operate == 'svcurl':
            if not concise:
                status, monhost = self.hcisvc.checkmon()
                if status == 0 :
                    msg = "mon server is not right"
                    hcilock.raisefail(msg=msg)
                activemgr = self.hcisvc.hciceph_operate('activemgr')
                activemgr = activemgr.strip()
            else:
                activemgr = ''

            if not activemgr:
                return [{}]

            if not self.dashStatus():
                return [{}]

            urls = []
            dbrows = self.hcidb.select_svchost('mgr,zbxserver,rgw,grafana,nfs,iscsigw,tgt,keepalived')
            vip_proxy_ip = {}

            for dbrow in dbrows:
                if dbrow.STATE == 'running':
                    ip = self.hcisvc.gethostip(dbrow.HNAME)
                    if dbrow.TYPE == 'zbxserver':
                        url = {'zbx_url':'http://' + ip + ':' + str(hcicom.zbxoutport) + '/zabbix'}
                    elif dbrow.TYPE == 'rgw':
                        url = {'rgw_url':'http://' + ip + ':' + str(hcicom.rgwoutport)}
                    elif dbrow.TYPE == 'grafana':
                        url = {'grafana_url':'http://' + ip + ':' + str(hcicom.grafanaoutport)}
                    elif dbrow.TYPE == 'nfs':
                        url = {'nfs_cifs_ip':ip}
                    elif dbrow.TYPE == 'iscsigw':
                        url = {'iscsi_ip':ip}
                    elif dbrow.TYPE == 'tgt':
                        url = {'tgt_ip':ip}
                    elif dbrow.TYPE == 'keepalived':
                        master_vip = dbrow.pos1
                        if master_vip not in vip_proxy_ip:
                            vip_proxy_ip[master_vip] = []
                        vip_proxy_ip[master_vip].append(ip)
                        continue
                    else:
                        if activemgr:
                            if dbrow.HNAME == activemgr:
                                url = {'mgr_url':'http://' + ip + ':' + str(hcicom.mgroutport), 'status': 'active'}
                            else:
                                url = {'mgr_url':'http://' + ip + ':' + str(hcicom.mgroutport), 'status': 'standby'}
                        else:
                            url = {'mgr_url':'http://' + ip + ':' + str(hcicom.mgroutport), 'status': 'unknown'}
                    urls.append(url)
            if vip_proxy_ip:
                for key, value in vip_proxy_ip.items():
                    vip_url = {'master_vip': key}
                    vip_url['status'] = ','.join(vip_proxy_ip[key])
                    urls.append(vip_url)
            return urls

    def igw_system(self, command=None):
        hostList = self.hcidb.readhosts("iscsigw", "list")
        if not hostList:
            return False, "Error : not any iscsigw service"

        igwMainHost = hostList[0]

        logger.info("We will enter the iscsigw config gwcli command, we config the iscsi")

        if not command:
            gwCmd = "ssh -t " + igwMainHost + " docker exec -ti " + self.hcidb.cluster + "-igw gwcli"
        else:
            gwCmd = "ssh -t " + igwMainHost + " docker exec " + self.hcidb.cluster + "-igw gwcli " + command

        os.system(gwCmd)
        
        return True, hostList

    def igw_Command(self, igwMainHost, path, command):
        gwCmd = "ssh -t " + igwMainHost + " docker exec " + self.hcidb.cluster + "-igw "
        inCmd = "gwcli " + path + " " + command
        logger.debug("run gwcli command :" + inCmd)
        gwCmd += inCmd

        status, output = hcicom.getstatusoutput(gwCmd)
        logger.debug("result status : {} and output : {}".format(status, output))

        return status, output
        #return 0, ""
 
    def igw_init(self):
        hostList = self.hcidb.readhosts("iscsigw", "list")
        if not hostList:
            return False, "Error : not any iscsigw service"

        igwMainHost = hostList[0]
        gatewayPath = "/iscsi-targets/" + self.igwServerIqn + "/gateways/"

        status, output = self.igw_Command(igwMainHost, gatewayPath, "ls")
        
        isExist = True
        if status:
            isExist = False
        else :
            for hostName in hostList:
                if output.find(hostName) < 0 :
                    isExist = False
                    break

        if isExist:
            msg = "iscsigw have already inited"
            logger.info(msg)
            return True, msg


        cmd = "create " + self.igwServerIqn
        status, output = self.igw_Command(igwMainHost, "/iscsi-targets/", cmd)

        for hostName in hostList:
            ip = self.hcisvc.gethostip(hostName)
            cmd = "create {} {} skipchecks=true".format(hostName, ip)

            logger.info("config iscsigw node :{}".format(hostName))
            status, output = self.igw_Command(igwMainHost, gatewayPath, cmd)
            time.sleep(3)

        status, output = self.igw_Command(igwMainHost, gatewayPath, "ls")
        logger.info("Finish to init iscsigw, you can config the igw client info")
  
        return not status, output

    def igw_batch(self, infile):
        try:
            with open(infile, "rt") as f:
                text = f.read()
        except IOError as err:
            msg = "Read File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='checkyml')

        try:
            result = yaml.load(text, Loader=yaml.FullLoader)
            clientList = result['clients']
        except Exception as e:
            msg = "Yaml format error :" + str(err)
            hcilock.raisefail(msg=msg, func='checkyml')

        hostList = self.hcidb.readhosts("iscsigw", "list")
        if not hostList:
            return False, "Error : not any iscsigw service"

        igwMainHost = hostList[0]
        hostsPath = "/iscsi-targets/" + self.igwServerIqn + "/hosts/"

        for oneClient in clientList:
            if 'iqn' not in oneClient:
                msg = "every client should have a IQN : {}".format(oneClient)
                hcilock.raisefail(msg=msg, func='igw_batch')

            iqnName = oneClient['iqn']

            if 'user' in oneClient:
                user = oneClient['user']
                if len(user) < 8:
                    msg = "iscsigw username at least have 8 char, now : {}".format(user)
                    hcilock.raisefail(msg=msg, func='igw_batch')
            else:
                user = None

            if 'password' in oneClient:
                password = oneClient['password']
                if len(password) < 12:
                    msg = "iscsigw password at least have 12 char, now : {}".format(user)
                    hcilock.raisefail(msg=msg, func='igw_batch')
            else:
                password = None

            logger.info("add client iqn and disks: {}".format(iqnName))

            cmd = "create " + iqnName
            status, output = self.igw_Command(igwMainHost, hostsPath, cmd)

            if user and password:
                authPath = hostsPath + iqnName + "/"
                #cmd = "auth chap=" + user + "/" + password
                cmd = "auth " + user + " " + password
                status, output = self.igw_Command(igwMainHost, authPath, cmd)

              
            if 'disks' not in oneClient:
                continue

            disksPath = hostsPath + iqnName + "/"
            for oneDisk in oneClient['disks']:
                if 'name' not in oneDisk or 'size' not in oneDisk:
                    msg = "every disk should have name and size : {}".format(oneDisk)
                    hcilock.raisefail(msg=msg, func='igw_batch')

                cmd = "disk add " + oneDisk['name'] + " " + oneDisk['size']
                status, output = self.igw_Command(igwMainHost, disksPath, cmd)

        return True, "OK"

    def sync_time(self, hosts):
        status, msg = self.hcisvc.sync_time(hosts)
        return status, msg

    def save_images(self, hosts):
        savePath = '/tmp/hciceph_images'
        logger.info('Start to save images to {}:/{} for deploy'.format(hosts, savePath))
        var_dict = {}
        var_dict['hosts_string'] = hosts
        var_dict['save_path'] = savePath
        filename = self.hcisvc.alltempfile.saveimagestemp

        imageList = ['IMAGE-NTPD', 'IMAGE-ETCD', 'IMAGE-HCIBASE', 'IMAGE-ZBXDB', \
                     'IMAGE-MON', 'IMAGE-MGR', 'IMAGE-OSD', 'IMAGE-MDS', 'IMAGE-RGW', 'IMAGE-NFS', 'IMAGE-CLIENT', \
                     'IMAGE-ZABBIX', 'IMAGE-ZBXAG', 'IMAGE-ISCSIGW', 'IMAGE-TGTD', 'IMAGE-GRAFANA', 'IMAGE-KEEPALIVED']
        loadfile = '/tmp/loadimages.sh'
        try:
            with open(loadfile, "w") as f:
                f.write('#!/bin/bash \n')
                for oneImage in imageList:
                    imageName = self.hcisvc.regurl + '/' + self.hcidb.imagedict[oneImage]
                    var_dict['image_name'] = imageName
                    saveName = self.hcidb.imagedict[oneImage].split('/')[-1]
                    f.write('docker load -i ' + saveName + '\n')
                    var_dict['save_name'] = saveName
                    logger.info('Save images : {}'.format(saveName))
                    hciansrun.RunFile(filename, var_dict)
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='save_images')
        except Exception as E:
            msg = 'some error occur in save images'
            hcilock.raisefail(msg=msg, func='save_images')

        filename = self.hcisvc.alltempfile.loadimagestemp
        logger.info('put load image : loadimages.sh')
        hciansrun.RunFile(filename, var_dict)

        logger.info('Finished to save images to {}:/{} for deploy'.format(hosts, savePath))
        status = True
        msg = 'save images: OK'
        return status, msg

    def etcd_mon_member(self, membername, servers):
        if membername == 'setetcdmember':
            hostlist = servers.split(',')
            memberlist = []            
            for host in hostlist:
                hostip = self.hcisvc.gethostip(host)
                peerurl = host + '=http://' + hostip + ':' + self.hcisvc.etcdPort2
                memberlist.append(peerurl)
            if memberlist:
                memberstr = ','.join(memberlist)
                self.hcidb.insertglobaldata('etcd-member-list', memberstr)
                self.hcidb.commit()            
                return 'set etcd member to {}'.format(memberstr)
            else:
                hcilock.raisefail(msg='No valid servers', func='etcd_mon_member')
        else: 
            self.hcidb.insertglobaldata('real-mon-list', servers)
            self.hcidb.commit()            
            return 'set mon member to {}'.format(servers)

    def moveosd(self, osdid, server):
        kwargs = {}
        kwargs['IDs'] = osdid
        dbrows = self.dboperation('listdb_osdid', **kwargs)
        if not dbrows:
            msg = "Not a valid IDs for move"
            hcilock.raisefail(msg=msg)

        if len(dbrows) != 1:
            msg = "You have use multi IDs, we don't support multi IDs to move"
            hcilock.raisefail(msg=msg)

        dbrow = dbrows[0]
        if dbrow.storetype == 'raw_file':
            disk = dbrow.disk
            journal = dbrow.journal
            parameters = "disk=" + disk
            if journal:
                parameters = parameters + ',' + "journal=" + journal
        elif dbrow.storetype == 'raw_blue':
            disk = dbrow.disk
            bluedb = dbrow.bluedb
            bluewal = dbrow.bluewal
            parameters = "disk=" + disk
            if bluedb:
                parameters = parameters + ',' + "bluedb=" + bluedb
            if bluewal:
                parameters = parameters + ',' + "bluewal=" + bluewal
        else:
            #TODO by jinyb
            msg = "do not support lvm_file and lvm_blue for mvosd"
            hcilock.raisefail(msg=msg)

        kwargs = {}
        kwargs['IDs'] = osdid
        kwargs['rmosdnum'] = False
        kwargs['middle'] = False
        kwargs['zaposd'] = False
        kwargs['hosts'] = None
        kwargs['quick'] = False
        kwargs['asyncp'] = False
        kwargs['display'] = False
        kwargs['forcedel'] = False
        result = self.operation('delete_osdid', **kwargs)
        result = self.deldbid('osdid', numbers=osdid)
        result = self.adddb(cmdtype='oldosd', host=server, parameters=parameters)
        return

    def change_etcd_mon_host(self):
        monKey = '/ceph-config/' + self.hcidb.cluster + '/mon_host'
        endpoints = self.hcisvc.etcd_endpoints()
        cmd = 'etcdctl --endpoints ' + endpoints + ' get ' + monKey
        status, output = hcicom.getstatusoutput(cmd)
        if status == 0:
            return

        cmd = 'etcdctl --endpoints ' + endpoints + ' -o json ls ' + monKey
        status, output = hcicom.getstatusoutput(cmd)
        if status != 0:
            return

        monHost = []
        try:
            result = json.loads(output)
            if 'node' not in result:
                return
            if 'nodes' not in result['node']:
                return
            for onevalue in result['node']['nodes']:
                if 'value' in onevalue and onevalue['value']:
                    monHost.append(str(onevalue['value']))
        except:
            logger.error("Error change etcd mon_host key")
            return
       
        if monHost:
            cmd = 'etcdctl --endpoints ' + endpoints + ' rm -r ' + monKey
            status, output = hcicom.getstatusoutput(cmd)
            cmd = 'etcdctl --endpoints ' + endpoints + ' set ' + monKey + '  ' + "'" + ','.join(monHost) + "'"
            status, output = hcicom.getstatusoutput(cmd)

    def reform_dbdata(self):
        self.operation('listact', cmdtypes='ntps')
        self.operation('listact', cmdtypes='ntpc')
        dbrows = self.operation('listact', cmdtypes='etcd')
        host_list = []
        for dbrow in dbrows:
            if dbrow.STATE == 'running' or dbrow.STATE == 'exited' or dbrow.STATE == 'noexist':
                host_list.append(dbrow.HNAME)
        if host_list:
            self.etcd_mon_member('setetcdmember', ','.join(host_list))
            self.hcisvc.out_etcd_endpoints()

        #compatible old deploy3.4.29 for old mon_host format
        self.change_etcd_mon_host()

        dbrows = self.operation('listact', cmdtypes='mon')
        host_list = []
        for dbrow in dbrows:
            if dbrow.STATE == 'running' or dbrow.STATE == 'exited' or dbrow.STATE == 'noexist':
                host_list.append(dbrow.HNAME)
        if host_list:
            self.etcd_mon_member('setmonmember', ','.join(host_list))
            self.hcidb.insertglobaldata('init-config', True)
            self.hcisvc.out_cephconf()

        self.operation('listact', cmdtypes='mgr')
        self.operation('listact', cmdtypes='osd', image=None)

        dbrows = self.operation('listact', cmdtypes='mds')
        for dbrow in dbrows:
            if dbrow.STATE == 'running' or dbrow.STATE == 'exited' or dbrow.STATE == 'noexist':
                self.hcidb.insertglobaldata('cephfs-create', True)
                break

        dbrows = self.operation('listact', cmdtypes='rgw')
        for dbrow in dbrows:
            if dbrow.STATE == 'running' or dbrow.STATE == 'exited' or dbrow.STATE == 'noexist':
                self.hcidb.insertglobaldata('init-rgwpool', True)
                break

        self.operation('listact', cmdtypes='nfs')
        self.operation('listact', cmdtypes='igw')
        self.operation('listact', cmdtypes='tgt')
        self.operation('listact', cmdtypes='zbxs')
        self.operation('listact', cmdtypes='zbxc')
        self.operation('listact', cmdtypes='prom')
        self.operation('listact', cmdtypes='grafana')
        self.operation('listact', cmdtypes='vip')
        self.operation('listact', cmdtypes='client')
        self.operation('listact', cmdtypes='cclient')
        msg = 'Finish to reform database data'
        return msg

    def reform_etcddata(self):
        endpoints = self.hcisvc.etcd_endpoints()
        self.hcisvc.etcdctlop('cluster-health', key=2, pkey=None, endpoints=None)
        status, monhost = self.hcisvc.checkmon()
        if status == 0 :
            msg = "mon server is not right, can't continue to using monitor data for reform etcd"
            hcilock.raisefail(msg, func='reform_etcddata')
        logger.info('Using monitor:{}'.format(monhost))
        self.hcisvc.init_etcddata()
        #TODO
        #result = self.hcisvc.hciceph_operate('set_etcd_data') 
        cmd = "ssh {} docker exec {}-mon hc config set_etcd_data".format(monhost, self.hcidb.cluster)
        os.system(cmd)
        mon_liststring = self.hcidb.readglobalkey('real-mon-list')
        if mon_liststring:
            monHost = []
            for host in mon_liststring.split(','):
                hostip = self.hcisvc.gethostip(host)
                monHost.append(hostip)

            self.hcisvc.etcdctlop('set', key='mon_host', value=','.join(monHost), pkey=None, endpoints=endpoints)
            self.hcisvc.etcdctlop('set', key='monSetupComplete', value='true', pkey=None, endpoints=endpoints)

    def backupdb_to_etcd(self, endpoints=None, backup_key=None):
        self.hcisvc.backupdb_to_etcd(endpoints, backup_key)

    def display_etcd(self):
        endpoints = self.hcisvc.etcd_endpoints()
        self.hcisvc.etcdctlop('cluster-health', key=2, pkey=None, endpoints=None)
        cmd = 'etcdctl --endpoints ' + endpoints + ' ls -r /ceph-config/' + self.hcidb.cluster
        status, output = hcicom.getstatusoutput(cmd)

        alldata = []
        binkey = ['hcicephdb', 'hcicephrundb', 'monmap', 'newcephconf']
        for key in output.split('\n'):
            lastkey = key.split('/')[-1]
            if lastkey in binkey:
                value = "*** This is Binary value ***"
            else:
                cmd = 'etcdctl --endpoints ' + endpoints + ' get ' + key
                status, value = hcicom.getstatusoutput(cmd)
                if status > 0:
                    continue
            print(key, value)
            alldata.append({key:value})
        return alldata
       
    def backup_etcd(self):
        endpoints = self.hcisvc.etcd_endpoints()
        self.hcisvc.etcdctlop('cluster-health', key=2, pkey=None, endpoints=None)
        cmd = 'etcdctl --endpoints ' + endpoints + ' ls -r /ceph-config/' + self.hcidb.cluster
        status, output = hcicom.getstatusoutput(cmd)

        filename = '/hciceph/data/etcddata.dump'
        try:
            with open(filename, "w") as f:
                for key in output.split('\n'):
                    cmd = 'etcdctl --endpoints ' + endpoints + ' get ' + key
                    status, value = hcicom.getstatusoutput(cmd)
                    if status > 0:
                        continue
                    bvalue = base64.b64encode(value.strip().encode('utf-8'))
                    bvalue = str(bvalue, 'utf-8')
                    f.write(key + ' ' + bvalue + '\n')
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='backup_etcd')
        except Exception as E:
            msg = 'some error occur in backup etcd data'
            hcilock.raisefail(msg=msg, func='backup_etcd')

    def restore_etcd(self):
        endpoints = self.hcisvc.etcd_endpoints()
        self.hcisvc.etcdctlop('cluster-health', key=2, pkey=None, endpoints=None)

        encodekey = ['monKeyring', 'adminKeyring', 'bootstrapMdsKeyring', 'bootstrapOsdKeyring', 'bootstrapRgwKeyring', \
                     'bootstrapRbdKeyring', 'monmap']
        filename = '/hciceph/data/etcddata.dump'
        try:
            for etcddir in ['auth', 'global', 'mon', 'mds', 'osd', 'client']:
                cmd = 'etcdctl --endpoints ' + endpoints + ' mkdir ' + '/ceph-config/' + self.hcidb.cluster + '/' + \
                      etcddir + ' > /dev/null 2>&1  || echo ' + etcddir + ' key already exists'
                os.system(cmd)

            monmapkey = '/ceph-config/' + self.hcidb.cluster + '/monmap'
            hcicephdb = '/ceph-config/' + self.hcidb.cluster + '/hcicephdb'
            hcicephrundb = '/ceph-config/' + self.hcidb.cluster + '/hcicephrundb'
            with open(filename, "r") as f:
                while True:
                    line = f.readline()
                    if not line:
                        break
                    key, bvalue = line.split(' ', 1)
                    key = key.strip()
                    bvalue = bvalue.strip()
                    value = base64.b64decode(bvalue)

                    if key == monmapkey or key == hcicephdb or key == hcicephrundb:
                        logger.info('Set key:{} for binary data'.format(key))
                        tmpfile = '/tmp/.hcicephtmp'
                        fw = open(tmpfile, 'wb')
                        fw.write(value)
                        fw.close()
                        cmd = 'etcdctl --endpoints ' + endpoints + ' set ' + key + ' < ' + tmpfile
                        status = os.system(cmd)
                        os.remove(tmpfile)
                    else:
                        logger.info('Set key:{} to value:{}'.format(key, value))
                        cmd = 'etcdctl --endpoints ' + endpoints + ' set ' + key + '  ' + "'" + value + "'"
                        #status, value2 = hcicom.getstatusoutput(cmd)
                        status = os.system(cmd)

                    if status > 0:
                        msg = "etcdctl set data  Error: {} {}".format(key, value)
                        hcilock.raisefail(msg=msg, func='restore_etcd')
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='restore_etcd')
        except Exception as E:
            msg = 'some error occur in restore etcd data'
            hcilock.raisefail(msg=msg, func='restore_etcd')

    @staticmethod
    def displayresult(result):
        if result == None:
            return
        for key, arrays in result.items():
            print(key + ' is :')
            for onerow in arrays:
                print('\t', onerow)

    @staticmethod
    def DBtoResultForm(results):
        if results:
            dbresult = []
            for dbrow in results:
                if hcicom.runincmdmode:
                    if hcicom.ansverbose > 0:
                        dbresult.append(dbrow.value)
                    else:
                        dbresult.append(dbrow.viewvalue)
                else:
                    dbresult.append(dbrow.value)
            return dbresult
        else:
            hcilock.raisefail(msg='Result is None', func='DBtoResultForm')

class hciclsop:
    def __init__(self, hcidb=None):
        if hcidb == None:
            if not os.path.exists(hcicom.dbname) :
                msg = "can't run program without database file"
                hcilock.raisefail(msg=msg)
            self.hcidb = hcisql.hcisql()
            self.hcidb.liteopendb(hcicom.dbname)
            self.closedb = True
        else:
            self.hcidb = hcidb
            self.closedb = False

    def close(self):
        if self.closedb:
            self.hcidb.commit()
            self.hcidb.closedb()

    def list_cluster(self, display=True):
        clusters = self.hcidb.list_cluster()
        current = ''
        listcls = []
        for row in clusters:
            if row[1] != 'Current':
                listcls.append(row[1])
            else:
                current = row[2]
        if display:
            for cluster in listcls:
                print('ClusterName = {}'.format(cluster))
            print('Current Cluster = {}'.format(current))
        return current, listcls

    def switch_cluster(self, clustername):
        current, listcls = self.list_cluster(False)
        if current == clustername:
            print('Same cluster with current, Current Cluster is no change')
        else:
            if clustername in listcls:
                self.hcidb.switch_cluster(clustername)
                current = self.hcidb.read_Current_cluster()
                print('Current Cluster = {}'.format(current))
            else:
                msg = "Doesn't find a clustername: {}".format(clustername)
                hcilock.raisefail(msg=msg, func='switch_cluster')

    def clear_current_cluster(self):
        cluster = self.hcidb.read_Current_cluster()
        if cluster == '' or cluster == 'None' or not cluster:
            logger.info("Current cluster name is None, we don't do nothing")
        else:
            self.hcidb.clear_current_cluster()
            logger.info('Clear all data for clustername:{}'.format(cluster))
