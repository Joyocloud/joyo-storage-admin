#!/usr/bin/env python3
import os, time
from library import hcicom, hcisql, sqlfunc
from library.hcicom import logger, logger2
from library.sqlfunc import SVCRow, OSDRow
from library.sqlfunc import Asyncdata
import signal

class LockException(Exception):  
    def __init__(self,err):
        Exception.__init__(self, err)
        #self.message=message  

def raiselock(msg=None, func=None):
    logger.error(msg)

    result = {'function': func, 'msg': msg, 'datakey': 'msg'}
    if hcicom.currentcmd:
        result['operation'] = hcicom.currentcmd

    raise LockException(result)

def checkunlock():
    sqlfunc.dbcheckunlock()

def unlockglobal():
    sqlfunc.dbunlockglobal()

def raisefail(msg, func=None, host=None, ret=False, cmd=None, form=None, logs=None):
    if ret:
        if cmd:
            ccmd = cmd
        elif hcicom.currentcmd:
            ccmd = hcicom.currentcmd
        else:
            ccmd = 'Unknown'
        result = {ccmd: {'message':msg, 'state':'Fail'}}
        if func:
            result[ccmd]['function'] = func
        if host:
            result[ccmd]['host'] = host
        return result
    else:
        checkunlock()
        unlockglobal()
        if logs:
            realresult = hcicom.resultform(msg=msg, func=func, host=host, cmd=cmd, form=9, logs=logs)
        else:
            if form:
                realresult = hcicom.resultform(msg=msg, func=func, host=host, cmd=cmd, form=8)
            else:
                realresult = hcicom.resultform(msg=msg, func=func, host=host, cmd=cmd, form=1)
        #result = {'Fail': realresult}
        hcicom.raisefail(realresult)

def islockglobal(cmd):
    hcidb = hcisql.hcisql()
    hcidb.opendb()
    result, msg = unlockmode(mode='all', number=None, level='safe', hcidb=hcidb)
    if result == False:
        key = 'lock-global'
        value = hcidb.readglobalkey(key)
        hcidb.closedb()
        logger.error('You can also use "clear lock" to clear the lock status')
        msg = "Maybe another global process({}) is in running, we can't continue".format(value)
        #result = {'Fail': {'function': 'checklockglobal', 'msg': msg}}
        result = {'function': 'checklockglobal', 'msg': msg}
        result['operation'] = cmd
        return result
    hcidb.closedb()

def getlockall(hcidb=None):
    if hcidb == None:
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        closedb = True
    else:
        closedb = False

    key = 'lock-global'
    unlockmode(mode='all', number=None, level='safe', hcidb=hcidb)
    gpid = hcidb.readglobalkey(key)

    svcids = []
    dbrow = SVCRow()
    dbrow.Process = 'start,stop,delete' 
    dbrows = hcidb.select(dbrow)
    for dbrow in dbrows:
        svcids.append({dbrow.ID:dbrow.PID})

    osdids = []
    dbrow = OSDRow()
    dbrow.Process = 'start,stop,delete,zapdisk' 
    dbrows = hcidb.select(dbrow)
    for dbrow in dbrows:
        osdids.append({dbrow.ID:dbrow.PID})

    if closedb:
        hcidb.closedb()

    result = {}
    if gpid or svcids or osdids:
        result['status'] = 'lock'
    else:
        result['status'] = None

    result['global'] = gpid
    result['svcids'] = svcids
    result['osdids'] = osdids

    return result

def refreshfile(kind, value):
    #lastdata[0] is svcconfig
    #lastdata[1] is osdconfig
    #lastdata[2] is hostlist
    #lastdata[3] is svcmgr
    #lastdata[4] is osdmgr
    #lastdata[5] is asyncp
    #lastdata[6] is lock
    #kind=setconfig, setisolate, setcheck, setcontainer, setlock
    #kind=svconfig, osdconfig, check, svcmgr, osdmgr, asyncp, lock, all

    datafile = "/dev/shm/hciceph_refresh"
    if not os.path.exists(datafile):
        with open(datafile, "w") as f:
            f.write('0000000')

    lastalldata = None
    isupdate = None
    newvalue = None
    with open(datafile, "r+") as f:
        lastalldata = f.read()
        arraydata = list(lastalldata)
        if value == 1:
            strvalue = '1'
        else:
            strvalue = '0'
        isupdate = 0
        newvalue = [0, 0, 0, 0, 0, 0, 0]
        if kind == 'setconfig' or kind == 'setisolate':
            if arraydata[0] != strvalue:
                arraydata[0] = strvalue
                isupdate = 1
            if arraydata[1] != strvalue:
                arraydata[1] = strvalue
                isupdate = 1
            if arraydata[2] != strvalue:
                arraydata[2] = strvalue
                isupdate = 1
            if arraydata[3] != strvalue:
                arraydata[3] = strvalue
                isupdate = 1
            if arraydata[4] != strvalue:
                arraydata[4] = strvalue
                isupdate = 1
        elif kind == 'setcheck':
            if arraydata[2] != strvalue:
                arraydata[2] = strvalue
                isupdate = 1
            if arraydata[5] != strvalue:
                arraydata[5] = strvalue
                isupdate = 1
        elif kind == 'setcontainer':
            if arraydata[0] != strvalue:
                arraydata[0] = strvalue
                isupdate = 1
            if arraydata[1] != strvalue:
                arraydata[1] = strvalue
                isupdate = 1
            if arraydata[3] != strvalue:
                arraydata[3] = strvalue
                isupdate = 1
            if arraydata[4] != strvalue:
                arraydata[4] = strvalue
                isupdate = 1
            if arraydata[5] != strvalue:
                arraydata[5] = strvalue
                isupdate = 1
        elif kind == 'setlock':
            if arraydata[6] != strvalue:
                arraydata[6] = strvalue
                isupdate = 1
        elif kind == 'svcconfig':
            if arraydata[0] != strvalue:
                arraydata[0] = strvalue
                isupdate = 1
        elif kind == 'osdconfig':
            if arraydata[1] != strvalue:
                arraydata[1] = strvalue
                isupdate = 1
        elif kind == 'check':
            if arraydata[2] != strvalue:
                arraydata[2] = strvalue
                isupdate = 1
        elif kind == 'svcmgr':
            if arraydata[3] != strvalue:
                arraydata[3] = strvalue
                isupdate = 1
        elif kind == 'osdmgr':
            if arraydata[4] != strvalue:
                arraydata[4] = strvalue
                isupdate = 1
        elif kind == 'asyncp':
            if arraydata[5] != strvalue:
                arraydata[5] = strvalue
                isupdate = 1
        elif kind == 'lock':
            if arraydata[6] != strvalue:
                arraydata[6] = strvalue
                isupdate = 1
        elif kind == 'all':
            for i in range(0, 7):
                oneisupdate = 0
                if arraydata[i] != str(value[i]):
                    arraydata[i] = str(value[i])
                    isupdate = 1
                    oneisupdate = 1
                if value[i]:
                    newvalue[i] = value[i]
                else:
                    newvalue[i] = oneisupdate
        else:
            result = "Not a right kind({}) for refreshfile".format(kind)
            raisefail(msg=result, func='refreshfile')

        if isupdate:
            newdata = str(arraydata[0]) + str(arraydata[1]) + str(arraydata[2]) + str(arraydata[3]) + str(arraydata[4]) + \
                      str(arraydata[5]) + str(arraydata[6]) 
            f.seek(0)
            f.write(newdata)

    result = 1
    if isupdate == None:
        if kind == 'all':
            #result = [0, 0, 0, 0, 0, 0, 0]
            result = newvalue
        else:
            result = value
    elif kind == 'all':
        result = newvalue
    else:
        if value:
            result = value
        else:
            result = isupdate
    return result
    
def refreshlock(hcidb=None):
    if hcidb == None:
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        closedb = True
    else:
        closedb = False

    islock = 0
    svcids = []
    dbrow = SVCRow()
    dbrow.Process = 'start,stop,delete' 
    dbrows = hcidb.select(dbrow)
    for dbrow in dbrows:
        islock = 1
        break

    if islock == 0 :
        osdids = []
        dbrow = OSDRow()
        dbrow.Process = 'start,stop,delete,zapdisk' 
        dbrows = hcidb.select(dbrow)
        for dbrow in dbrows:
            islock = 1
            break

    if closedb:
        hcidb.closedb()
    return islock

def refreshinfo(kind, hcidb=None):
    if kind != 'svcconfig' and kind != 'osdconfig' and kind != 'check' and kind != 'svcmgr' and kind != 'osdmgr' and \
       kind != 'asyncp' and kind != 'lock' and kind != 'all':
        return 0

    if kind == 'svcconfig' or kind == 'osdconfig':
        value = 0
        asyncvalue = hcidb.quick_asyncstatusall()
        if asyncvalue[1] or asyncvalue[2]:
            value = 1
        isrefresh = refreshfile(kind, value)
        return isrefresh

    if hcidb == None:
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        closedb = True
    else:
        closedb = False

    if kind == 'all':
        value = [0, 0, 0, 0, 0, 0, 0]
        asyncvalue = hcidb.quick_asyncstatusall()
        if asyncvalue[1] or asyncvalue[2]:
            value[0] = 1
            value[1] = 1
        value[2] = asyncvalue[0]
        value[3] = asyncvalue[1]
        value[4] = asyncvalue[2]
        value[5] = asyncvalue[3]
        islock = refreshlock(hcidb)
        value[6] = islock
        isrefresh = refreshfile(kind, value)
    elif kind == 'lock':
        islock = refreshlock(hcidb)
        isrefresh = refreshfile('lock', islock)
    else:
        value = hcidb.quick_asyncstatus(kind)
        isrefresh = refreshfile(kind, value)

    if closedb:
        hcidb.closedb()

    return isrefresh

def unlockmode(mode, number, level, hcidb=None):
    if not os.path.exists(hcicom.dbname) :
        return None, None

    if hcidb == None:
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        closedb = True
    else:
        closedb = False

    result, msg = hcidb.unlockmode(mode, number, level)

    if closedb:
        hcidb.closedb()
    return result, msg

class alltempfile:
    def __init__(self, version):
        self.sshpasstemp = hcicom.temppath + "sshpass.yml"
        self.checkdockertemp = hcicom.temppath + "checkdocker.yml"
        self.dockerconftemp = hcicom.temppath + "dockerconf.yml"

        if version == 'v1':
            self.checkimagetemp = hcicom.temppath + "v1/checkimage.yml"
            self.addntptemp = hcicom.temppath + "v1/ntp/addservice.yml"
            self.delntptemp = hcicom.temppath + "v1/ntp/delservice.yml"
        elif version == 'v2':
            self.checkpythontemp = hcicom.temppath + "v2/checkpython.yml"
            self.checkpython2temp = hcicom.temppath + "v2/checkpython2.yml"
            self.checkimagetemp = hcicom.temppath + "v2/checkimage.yml"
            self.stoptemp = hcicom.temppath + "v2/stopservice.yml"
            self.stoptemp2 = hcicom.temppath + "v2/stopservice2.yml"
            self.deletetemp = hcicom.temppath + "v2/delservice.yml"
            self.delalldatatemp = hcicom.temppath + "v2/delalldata.yml"
            self.initconfigtemp = hcicom.temppath + "v2/initconfig.yml"
            self.saveimagestemp = hcicom.temppath + "v2/saveimages/saveimages.yml"
            self.loadimagestemp = hcicom.temppath + "v2/saveimages/loadimages.yml"

            self.start_ntptemp = hcicom.temppath + "v2/ntp/startservice.yml"
            self.start_etcdtemp = hcicom.temppath + "v2/etcd/startservice.yml"
            self.create_etcdtemp = hcicom.temppath + "v2/etcd/createservice.yml"

            self.start_montemp = hcicom.temppath + "v2/mon/startservice.yml"
            self.delete_montemp = hcicom.temppath + "v2/mon/delservice.yml"
            self.start_mgrtemp = hcicom.temppath + "v2/mgr/startservice.yml"

            JoyoVersion = os.environ.get("JoyoVersion")
            if JoyoVersion.find('aarch64') != -1:
                self.zap_disktemp = hcicom.temppath + "v2/osd/zapdiskAarch64.yml"
                self.start_osdtemp = hcicom.temppath + "v2/osd/startserviceAarch64.yml"
            else:
                self.zap_disktemp = hcicom.temppath + "v2/osd/zapdisk.yml"
                self.start_osdtemp = hcicom.temppath + "v2/osd/startservice.yml"

            self.start_mdstemp = hcicom.temppath + "v2/mds/startservice.yml"
            self.start_rgwtemp = hcicom.temppath + "v2/rgw/startservice.yml"

            self.start_zbxtemp = hcicom.temppath + "v2/zbx/startservice.yml"
            self.start_igwtemp = hcicom.temppath + "v2/igw/startservice.yml"
            self.start_tgttemp = hcicom.temppath + "v2/tgt/startservice.yml"

            self.start_grafanatemp = hcicom.temppath + "v2/grafana/startservice.yml"
            self.start_grafana1temp = hcicom.temppath + "v2/grafana/startservice1.yml"
            self.start_grafana2temp = hcicom.temppath + "v2/grafana/startservice2.yml"

            self.start_prometheustemp = hcicom.temppath + "v2/prometheus/startservice.yml"
            self.start_keepalivedtemp = hcicom.temppath + "v2/vip/startservice.yml"
            #self.create_keepalivedtemp = hcicom.temppath + "v2/vip/createservice.yml"
            self.start_nfstemp = hcicom.temppath + "v2/nfs/startservice.yml"
            self.start_clienttemp = hcicom.temppath + "v2/client/startservice.yml"
            self.delete_clienttemp = hcicom.temppath + "v2/client/delservice.yml"
            self.start_cloudclienttemp  = hcicom.temppath + "v2/cclient/startservice.yml"
            self.start_cloudclient2temp  = hcicom.temppath + "v2/cclient/startservice2.yml"
            self.start_cloudclient_simp_temp  = hcicom.temppath + "v2/cclient/startserviceSimp.yml"
            self.delete_cloudclienttemp = hcicom.temppath + "v2/cclient/delservice.yml"
            self.delete_cloudclient_simp_temp = hcicom.temppath + "v2/cclient/delserviceSimp.yml"
        else:
            result = "don't know the template version : {}".format(version)
            raisefail(msg=result, func='alltempfile')

def gettempfile(alltempfile, hcitype, operation):
    filename = ''
    if operation == 'start':
        if hcitype == 'ntpserver' or hcitype == 'ntpoutclient' or hcitype == 'ntpclient' :
            filename = alltempfile.start_ntptemp
        elif hcitype == 'etcd' :
            filename = alltempfile.start_etcdtemp
        elif hcitype == 'mon' :
            filename = alltempfile.start_montemp
        elif hcitype == 'mgr' :
            filename = alltempfile.start_mgrtemp
        elif hcitype == 'mds' :
            filename = alltempfile.start_mdstemp
        elif hcitype == 'rgw' :
            filename = alltempfile.start_rgwtemp
        elif hcitype == 'zbxdb' or hcitype == 'zbxserver' or hcitype == 'zbxclient' :
            filename = alltempfile.start_zbxtemp
        elif hcitype == 'iscsigw' :
            filename = alltempfile.start_igwtemp
        elif hcitype == 'tgt' :
            filename = alltempfile.start_tgttemp
        elif hcitype == 'grafana' :
            filename = alltempfile.start_grafanatemp
        elif hcitype == 'grafana1' :
            filename = alltempfile.start_grafana1temp
        elif hcitype == 'grafana2' :
            filename = alltempfile.start_grafana2temp
        elif hcitype == 'prometheus' :
            filename = alltempfile.start_prometheustemp
        elif hcitype == 'keepalived' :
            filename = alltempfile.start_keepalivedtemp
        elif hcitype == 'nfs' :
            filename = alltempfile.start_nfstemp
        elif hcitype == 'client' :
            filename = alltempfile.start_clienttemp
        elif hcitype == 'cloudclient' :
            filename = alltempfile.start_cloudclienttemp
        elif hcitype == 'cloudclient2' :
            filename = alltempfile.start_cloudclient2temp
        elif hcitype == 'cloudclientSimp' :
            filename = alltempfile.start_cloudclient_simp_temp
        elif hcitype == 'osd' :
            filename = alltempfile.start_osdtemp

    elif operation == 'create':
        if hcitype == 'etcd' :
            filename = alltempfile.create_etcdtemp
        elif hcitype == 'keepalived' :
            filename = alltempfile.create_keepalivedtemp
    elif operation == 'delete':
        if hcitype == 'mon' :
            filename = alltempfile.delete_montemp
        elif hcitype == 'client' :
            filename = alltempfile.delete_clienttemp
        elif hcitype == 'cloudclient' :
            filename = alltempfile.delete_cloudclienttemp
        elif hcitype == 'cloudclientSimp' :
            filename = alltempfile.delete_cloudclient_simp_temp
        else:
            filename = alltempfile.deletetemp
    elif operation == 'stop':
        if hcitype == 'osd' or hcitype == 'client' or hcitype == 'cloudclient' or hcitype == 'zbxclient' or \
           hcitype == 'iscsigw' or hcitype == 'tgt' or hcitype == 'nfs' or hcitype == 'keepalived':
            filename = alltempfile.stoptemp2
        else:
            filename = alltempfile.stoptemp
    elif operation == 'zapdisk':
        filename = alltempfile.zap_disktemp
    else:
        result = "Can't find operation ({}) for hcitype ({})".format(operation, hcitype)
        raisefail(msg=result, func='gettempfile')

    if not filename:
        result = "Can't find a template file for hcitype({}) and operation({})".format(hcitype, operation)
        raisefail(msg=result, func='gettempfile')
    return filename

class hciayncdata:
    def __init__(self, hcidb=None):
        if hcidb == None:
            if not os.path.exists(hcicom.dbname) :
                msg = "can't run program without database file"
                raisefail(msg=msg)
            self.hcidb = hcisql.hcisql()
            self.hcidb.opendb()
            self.closedb = True
        else:
            self.hcidb = hcidb
            self.closedb = False
        self.currentID = None

    def close(self):
        if self.closedb:
            self.hcidb.closedb()
        self.currentID = None

    def set_asyncdata(self, result):
        asyncdata = Asyncdata()
        result['stime'] = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        result['pid'] = 'unknown'
        result['status'] = 'unknown'
        result['operation'] = hcicom.currentcmd
        asyncdata.setdict(result)
        self.hcidb.insertasync(asyncdata)
        ids = self.hcidb.getasyncID(asyncdata)
        #not very good
        self.currentID = ids[0][0]
        return self.currentID

    def update_asyncglobal(self):
        if not self.currentID:
            result = "Not set_asyncdata before to update_asyncglobal"
            raisefail(msg=result, func='update_asyncglobal')

        sdbrow = Asyncdata()
        sdbrow.setvalue('ID', 1)
        asyncdata = Asyncdata()
        #set curentID for first ID=1 , pid=currentID
        asyncdata.setvalue('pid', self.currentID)
        self.hcidb.updateasync(asyncdata, sdbrow)

    def update_asyncdata(self, result):
        if not self.currentID:
            result = "Not set_asyncdata before to update_asyncdata"
            raisefail(msg=result, func='update_asyncdata')
        sdbrow = Asyncdata()
        sdbrow.setvalue('ID', self.currentID)
        asyncdata = Asyncdata()
        asyncdata.setdict(result)
        self.hcidb.updateasync(asyncdata, sdbrow)

