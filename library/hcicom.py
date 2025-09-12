#r/usr/bin/env python3
import sys, json, time, os
import logging, subprocess
import traceback
import signal
import socket
#CRITICAL > ERROR > WARNING > INFO > DEBUG > NOTSET

registryurl = "reginst.hciceph.com:7500"

runincmdmode = True
currentcmd = None
debugmode = False
StartOSDID = 5000
logsmaxline = 1000

needisolate = True
dbhostpos = 2

customSvcCmd = ['watch']
customOsdCmd = ['watch', 'repairosd']

curlocktype = ()
global_lock = False

def isexistproc(pid):
    for line in os.popen("ps xa"):
        fields = line.split()
        tmppid = fields[0].strip()
        if str(tmppid) == str(pid):
            return True
    return False

def isexist_hcicephproc(pid):
    processname = 'hciceph'
    for line in os.popen("ps xa"):
        fields = line.split()
        tmppid = fields[0].strip()
        if str(tmppid) == str(pid):
            proglist = fields[4:]
            progstr = ' '.join(proglist)
            if progstr.find(processname) > 0:
                return True
            else:
                return False
    return False

def killproc(pid, signal=signal.SIGINT):
    #signle = signal.SIGKILL
    if not isexistproc(pid):
        return True

    try:
        a = os.kill(int(pid), signal)
        return True
    except:
        return False

def raisefail(result):
    if debugmode:
        traceback.print_exc()
    raise Exception(result)
    '''
    if runincmdmode:
        if debugmode:
            traceback.print_exc()
            view = True
        if view:
            resultview(result)
        exit()
    else:
        raise Exception(result)
    '''
class calctime:
    def __init__(self):
        self.starttime = 0
        self.endtime = 0
    def start(self):
        self.starttime = time.clock()
    def get(self):
        self.endtime = time.clock()
        print('time : ', self.endtime-self.starttime)
        self.starttime = self.endtime

runtime = calctime()

progpath = sys.path[0]
dbname = progpath + "/db/hciceph.db"
logpath = progpath + "/log/"
#logfile = logpath + 'logger.txt'
logfile = '/var/log/hciceph.log'
temppath =  progpath + "/templates/"
statustemp = temppath + "status.yml"
clusteroptemp = temppath + "clusterop.yml"
osdinfotemp = temppath + "osdinfo.yml"
osdLVMinfotemp = temppath + "osdlvminfo.yml"
osdrealdisktemp = temppath + "osdrealdisk.yml"
osdiddisktemp = temppath + "osdiddisk.yml"
checkhostinfotemp = temppath + "checkhostinfo.yml"
hostallinfotemp = temppath + "hostallinfo.yml"

allhcitypes = ['ntpserver', 'ntpoutclient', 'ntpclient', 'etcd', 'mon', 'mgr', 'osd', 'mds', 'rgw', 'zbxdb', 'zbxserver', 'zbxclient', 'iscsigw', 'tgt', 'grafana', 'nfs', 'client', 'cloudclient', 'keepalived', 'prometheus']
allhcitypes_profession = ['mon', 'mgr', 'osd', 'mds', 'rgw', 'zbxserver', 'grafana', 'iscsigw', 'tgt', 'nfs', 'keepalived', 'prometheus']
allhcitypes_standard = ['mon', 'mgr', 'osd', 'mds', 'rgw', 'zbxserver', 'grafana', 'prometheus']

allsvctypes = ['ntpserver', 'ntpoutclient', 'ntpclient', 'etcd', 'mon', 'mgr', 'mds', 'rgw', 'zbxdb', 'zbxserver', 'zbxclient', 'iscsigw', 'tgt', 'grafana', 'nfs', 'client', 'cloudclient', 'keepalived', 'prometheus']
allcmdtypes = ['ntps', 'ntpc', 'etcd', 'mon', 'mgr', 'osd', 'mds', 'rgw', 'zbxs', 'zbxc', 'igw', 'tgt', 'grafana', 'nfs', 'client', 'cclient', 'vip', 'prom']
allsvcviewtypes = ['ntpserver', 'ntpclient', 'etcd', 'mon', 'mgr', 'mds', 'rgw', 'zbxserver', 'zbxclient', 'iscsigw', 'tgt', 'grafana', 'nfs', 'client', 'cloudclient', 'keepalived', 'prometheus']
allcmddisplay = {
    'ntpserver':'ntps', 
    'ntpclient':'ntpc', 
    'etcd':'etcd', 
    'mon': 'mon', 
    'mgr': 'mgr', 
    'mds': 'mds', 
    'rgw': 'rgw', 
    'zbxserver': 'zbxs', 
    'zbxclient': 'zbxc', 
    'iscsigw': 'iscsigw',
    'tgt': 'tgt',
    'grafana': 'grafana',
    'nfs': 'nfs', 
    'client': 'client',
    'cloudclient': 'cclient',
    'keepalived': 'vip',
    'prometheus': 'prom'
}
allsvcdisplay = {
    'ntpserver':'NtpServer', 
    'ntpclient':'NtpClient', 
    'etcd':'Etcd', 
    'mon': 'Mon', 
    'mgr': 'Mgr', 
    'mds': 'MDS', 
    'rgw': 'RGW', 
    'zbxserver': 'ZBXServer', 
    'zbxclient': 'ZBXClient', 
    'iscsigw': 'Iscsigw',
    'tgt': 'Tgt',
    'grafana': 'Grafana',
    'nfs': 'NFS', 
    'client': 'Client',
    'cloudclient': 'CloudClient',
    'keepalived': 'Keepalived',
    'prometheus': 'Prometheus'
}

rgwoutport = 8080
zbxoutport = 8002
grafanaoutport = 8003
promoutport = 8005
mgroutport = 8004

allprobeport = {
    'startosd': 46001,
    'ntpserver': 50001,
    'ntpoutclient': 50002,
    'ntpclient': 50003,
    #'etcd': 2379,
    #'etcd': 50004,
    'mon': 50005,
    'mgr': 50006,
    'mds': 50007,
    'rgw': 50008,
    'zbxserver': 50009,
    #'zbxserver': 80,
    'zbxdb': 50010,
    #'zbxclient': 50011,
    'zbxclient': 10050,
    'nfs': 50012,
    'client': 50013,
    'iscsigw': 50014,
    'tgt': 50015,
    'grafana': grafanaoutport,
    'prometheus': promoutport,
    'keepalived': 50016,
    'cloudclient': 50017,
    'prometheus': 50018,
    'hcideploy': 51000
}

def resultform(form, msg=None, func=None, host=None, cmd=None, logs=None):
    result = {}
    result['format'] = form
    if form == 1:
        if msg:
            result['message'] = msg
        result['datakey'] = 'message'
    elif form == 2:
        for key, value in msg.items():
            result[key] = value
            result['datakey'] = key
    elif form == 3:
        result['composite'] = msg
        result['datakey'] = 'composite'
    elif form == 4:
        result['lineset'] = msg
        result['datakey'] = 'lineset'
    elif form == 5:
        result['lineset2'] = msg
        result['datakey'] = 'lineset2'
    elif form == 6:
        result['line-dict'] = msg
        result['datakey'] = 'line-dict'
    elif form == 7:
        result['dict-data'] = msg
        result['datakey'] = 'dict-data'
    elif form == 8:
        if cmd:
            result[cmd] = msg
            result['datakey'] = cmd
        else:
            result['fail-data'] = msg
            result['datakey'] = 'fail-data'
    elif form == 9:
        result['message'] = msg
        result['logs'] = logs
        result['datakey'] = 'logs'
    elif form == 10:
        return msg

    if func:
        result['function'] = func
    if host:
        result['host'] = host
    if cmd:
        result['operation'] = cmd
    elif currentcmd:
        result['operation'] = currentcmd
    return result

def recordview(inkey, valueList):
    colSize      = 0
    colSizeList  = []
    colSize2     = 0
    colSizeList2 = []

    osdPos = -1
    pos = -1
    isSvcData = False
    for value in valueList:
        pos += 1
        if isinstance(value, list) :
            vSize = len(value)
            if vSize <= 1:
                continue
            if value[1] == 'osd':
                if osdPos == -1:
                    osdPos = pos

                if vSize > colSize2:
                    for i in range(vSize - colSize2):
                        colSizeList2.append(0)
                    colSize2 = vSize
                for i in range(vSize):
                    if value[i]:
                        if len(value[i]) > colSizeList2[i]:
                            colSizeList2[i] = len(value[i])
                    else:
                        if 4 > colSizeList2[i]:
                            colSizeList2[i] = 4
            else:
                if value[1] in allsvctypes:
                    isSvcData = True

                if vSize > colSize:
                    for i in range(vSize - colSize):
                        colSizeList.append(0)
                    colSize = vSize
                for i in range(vSize):
                    if value[i]:
                        if isinstance(value[i], str) :
                            if len(value[i]) > colSizeList[i]:
                                colSizeList[i] = len(value[i])
                    else:
                        if 4 > colSizeList[i]:
                            colSizeList[i] = 4

    colInfo = ['ID', 'Type', 'Host', 'CName', 'State', 'OP', 'PID']
    if colSize == 7 and isSvcData:
        valueList.insert(0, colInfo)
        for i in range(colSize):
            if colInfo[i]:
                if len(colInfo[i]) > colSizeList[i]:
                    colSizeList[i] = len(colInfo[i])
            else:
                if 4 > colSizeList[i]:
                    colSizeList[i] = 4

    colOsdInfo = ['ID', 'osd', 'Host', 'CName', 'State', 'OP', 'PID', 'ONum', 'OStat', 'disk', 'StoreType', 'otherdisk']
    colOsdInfo2 = ['----', '---', '----', '-----', '-----', '----', '----', '----', '-----', '----', \
                   '---------', '---------']
    if (colSize2 == 11 or colSize2 == 12) and osdPos >= 0:
        if colSize > 0:
            valueList.insert(osdPos+1, colOsdInfo2[:colSize2])
            valueList.insert(osdPos+2, colOsdInfo[:colSize2])
        else:
            valueList.insert(osdPos, colOsdInfo[:colSize2])
        for i in range(colSize2):
            if colOsdInfo[i]:
                if len(colOsdInfo[i]) > colSizeList2[i]:
                    colSizeList2[i] = len(colOsdInfo[i])
            else:
                if 4 > colSizeList2[i]:
                    colSizeList2[i] = 4

    print('        ' + inkey + ': [')
    for value in valueList:
        if isinstance(value, list) :
            if len(value) <= 1:
                print('        ', value)
                continue
            if value[0] == '----':
                fstr = '        [ '
                for i in range(len(value)):
                    tmpstr = '{:-^' + str(colSizeList2[i]) + '} '
                    fstr += tmpstr.format(value[i])
                fstr += ']'
                print(fstr)
            elif value[1] == 'osd':
                fstr = '        [ '
                for i in range(len(value)):
                    tmpstr = '{:' + str(colSizeList2[i]) + '} '
                    fstr += tmpstr.format(str(value[i]))
                fstr += ']'
                print(fstr)
            elif value[1] in allsvctypes or (value[0] == 'ID' and value[1] == 'Type'):
                fstr = '        [ '
                for i in range(len(value)):
                    if colSizeList[i] == 0:
                        fstr += str(value[i])
                        continue
                    tmpstr = '{:' + str(colSizeList[i]) + '}  '
                    fstr += tmpstr.format(str(value[i]))
                fstr += ']'
                print(fstr)
            else:
                print('       ', value)
        elif isinstance(value, dict) :
            if 'editable' in value:
                print('        {', end=' ')
                for subkey, subvalue in value.items():
                    if subkey == 'editable':
                        continue
                    print('{:18}: {:30}, '.format(subkey, subvalue), end=' ')
                print('editable: {:5}'.format(value['editable']), end=' ')
                print(' }')
            else:
                print('        ', value)
        else:
            print('        ', value)
    print('    ]')

def resultview(result, mode='brief'):
    if not result :
        return
    if not isinstance(result, dict) :
        print(result)
        return
    print('{')
    for key, values in result.items():
        if isinstance(values, dict) :
            print('    ' + key + ': {')
            for inkey, invalues in values.items():
                if inkey == 'format':
                    continue
                if not isinstance(invalues, list) or not invalues:
                    print('        ' + inkey + ': ' , invalues)
                else:
                    recordview(inkey, invalues)
                    #print('        ' + inkey + ': [')
                    #for invalue in invalues:
                    #    print('        ', invalue)
                    #print('    ]')
            print('    }')
        elif isinstance(values, list):
            print('    ' + key + ': [')
            for value in values:
                if mode == 'detail':
                    print('        {')
                    for key, invalue in value.items():
                        print('            ' + key + ' : ', invalue)
                    print('        }')
                else:
                    print('        ', value)
            print('    ]')
        else:
            print('    ' + key + ' : ' + str(values))
    print('}')

def mergeresult(result, oneresult):
    if oneresult:
        for key, value in oneresult.items():
            if key not in result:
                result[key] = []
            if isinstance(value, list):
                result[key].extend(value)
            else:
                result[key].append(value)

def displayresult(result, mode='brief'):
    if runincmdmode:
        print('{')
        for key, values in result.items():
            if isinstance(values, dict):
                print('    ' + key + ': {')
                for inkey, invalue in values.items():
                    print('        ' + inkey + ': ' , invalue)
                print('    }')
            if isinstance(values, list):
                print('    ' + key + ': [')
                for value in values:
                    if mode == 'detail':
                        print('        {')
                        for key, invalue in value.items():
                            print('            ' + key + ' : ', invalue)
                        print('        }')
                    else:
                        print('        ', value)
                print('    ]')
        print('}')

def changeIDs(IDs):
    svcids = []
    osdids = []
    for oneid in IDs.split(','):
        if int(oneid) < int(StartOSDID):
            svcids.append(oneid)
        else:
            osdids.append(oneid)
    return ','.join(svcids), ','.join(osdids)

def probedockerport(protocol, IP, Port):
    if protocol == 'tcp':
        try:
            sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sk.settimeout(2)
            sk.connect((IP,Port))
            return 1
        except Exception:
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

ansverbose=-1
removeosdnum = False
logger = logging.getLogger('hcilog')
logger2 = logging.getLogger('hcilog2')
def SetLog(detail = False):
    logger.setLevel(logging.INFO)

    fh = logging.FileHandler(logfile, mode='a')
    fh.setLevel(logging.DEBUG)
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG)
    if detail :
        formatter = logging.Formatter("%(asctime)s %(filename)s[%(lineno)-3d] %(levelname)-7s: %(message)s", "%m-%d %H:%M:%S")
    else:
        formatter = logging.Formatter("%(filename)s[%(lineno)-3d] %(levelname)-7s: %(message)s")
    fh.setFormatter(formatter)

    #formatter = logging.Formatter("%(levelname)-7s: %(message)s")
    formatter = logging.Formatter("%(filename)-12s[%(lineno)-3d] %(levelname)-7s: %(message)s")
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)
    logger2.addHandler(fh)
    logger2.addHandler(ch)
    if detail :
        filter = logging.Filter()  
    else:
        filter = logging.Filter('hcilog')  
    fh.addFilter(filter)
    ch.addFilter(filter)

def main(argv):
    SetLog(True)
