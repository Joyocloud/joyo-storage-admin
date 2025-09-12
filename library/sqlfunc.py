#!/usr/bin/env python3
import sys, time, json, io, logging
import sqlite3, base64
from library import hcicom
from library.hcicom import logger, logger2
import zipfile, uuid, socket

def raisefail(msg, func=None):
    dbcheckunlock()
    dbunlockglobal()
    realresult = hcicom.resultform(form=1, msg=msg, func=func)
    result = {'Fail': realresult}
    hcicom.raisefail(result)

def raisefail2(msg, func=None):
    dbcheckunlock()
    dbunlockglobal()
    result = hcicom.resultform(form=1, msg=msg, func=func)
    hcicom.raisefail(result)

def checkhcitypes(hcitypes):
    if hcitypes:
        for hcitype in hcitypes.split(','):
            if hcitype == 'osd':
                result = "can't support osd type for this function"
                raisefail(msg=result, func='checkhcitypes')
            if hcitype not in hcicom.allhcitypes:
                result = "not a right hcitype for args.subcmd: {}".format(hcitype)
                raisefail(msg=result, func='checkhcitypes')

class basedata(object):
    def __init__(self, data=None):
        self._keys = []
        self._dbcols = []
        self.kind = None

    def setdict(self, result):
        for key, value in result.items():
            if key in self._keys:
                self.setvalue(key, value)

    def _getpos(self, key):
        pass

    def setvalue(self, key, value):
        pos = self._getpos(key)
        if pos < 0:
            result = "not a right key for basedata-setvalue: {}".format(key)
            raisefail(msg=result, func='setvalue')
        self._dbcols[pos] = value

    def getvalue(self, key):
        pos = self._getpos(key)
        if pos < 0:
            result = "not a right key for basedata-getvalue: {}".format(key)
            raisefail(msg=result, func='getvalue')
        return self._dbcols[pos]

    def setposvalue(self, pos, value):
        self._dbcols[pos] = value

    def getposvalue(self, pos):
        return self._dbcols[pos]

    def setallvalue(self, cols):
        self._dbcols = cols

    def getallvalue(self):
        return self._dbcols

    def cond(self):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            values = self._dbcols[i]
            if values != None:
                onecols = []
                if key == 'OtherIP':
                    continue
                else:
                    for value in str(values).split(','):
                        if key == 'ID':
                            onecols.append(key + "=" + str(value))
                        else:
                            onecols.append(key + "='" + str(value) + "'")
                tmpcols.append('(' + ' or '.join(onecols) + ')')
        if not tmpcols :
            return ''
        return ' and '.join(tmpcols)

    def keystr(self):
        return ','.join(self._keys)
     
    #not for multi mode
    def valuestr(self):
        vstr = ''
        tmpcols = []
        for i in range(len(self._keys)):
            key = self._keys[i]
            value = self._dbcols[i]
            if value == None:
                tmpcols.append('NULL')
            else:
                if key == 'ID':
                    tmpcols.append(str(value))
                else:
                    tmpcols.append("'" + str(value) + "'")
        return ','.join(tmpcols)

    def update(self):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            if key == 'ID':
                continue
            value = self._dbcols[i]
            if value != None:
                tmpcols.append(key + "='" + str(value) + "'")
        return ','.join(tmpcols)

    def updateall(self):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            if key == 'ID':
                continue
            value = self._dbcols[i]
            if value == None:
                tmpcols.append(key + "=NULL")
            else:
                tmpcols.append(key + "='" + str(value) + "'")
        return ','.join(tmpcols)


class Asyncdata(basedata):
    def __init__(self, data=None):
        self._keys = ['ID', 'pid', 'operation', 'function', 'status', 'stime', 'etime', 'resultdata']
        self._dbcols = [None, None, None, None, None, None, None, None]
        self.kind = 'asyncp'
        if data:
            for i in range(len(self._keys)):
                self._dbcols[i] = data._dbcols[i]

    def _getpos(self, key):
        pos = None
        if key == 'ID':
            pos = 0
        if key == 'pid':
            pos = 1
        elif key == 'operation':
            pos = 2
        elif key == 'function':
            pos = 3
        elif key == 'status':
            pos = 4
        elif key == 'stime':
            pos = 5
        elif key == 'etime':
            pos = 6
        elif key == 'resultdata':
            pos = 7
        return pos

class Nodedata(basedata):
    def __init__(self, data=None):
        self._keys = ['ID', 'HNAME', 'svclist', 'osdnum', 'status', 'stime', 'isolation', 'PubIP', 'OtherIP']
        self._dbcols = [None, None, None, None, None, None, None, None, None]
        self.kind = 'node'
        if data:
            for i in range(len(self._keys)):
                self._dbcols[i] = data._dbcols[i]

    def _getpos(self, key):
        pos = None
        if key == 'ID':
            pos = 0
        if key == 'HNAME':
            pos = 1
        elif key == 'svclist':
            pos = 2
        elif key == 'osdnum':
            pos = 3
        elif key == 'status':
            pos = 4
        elif key == 'stime':
            pos = 5
        elif key == 'isolation':
            pos = 6
        if key == 'PubIP':
            pos = 7
        if key == 'OtherIP':
            pos = 8
        return pos

    '''
    def cond(self):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            value = self._dbcols[i]
            if value != None:
                tmpcols.append('(' + key + "='" + str(value) + "'"  + ')')
        if not tmpcols :
            return ''
        return ' and '.join(tmpcols)
    '''

class DBRow(object):
    def __init__(self):
        self._mode = None
        self._dbcols = [None, None, None, None, None, None, None]
        self._keys = ['ID', 'TYPE', 'HNAME', 'CNAME', 'STATE', 'Process', 'PID']

    def copy(self, other):
        for i in range(len(self._keys)):
            self._dbcols[i] = other._dbcols[i]
        
    def __ne__(self, other):
        if self._mode != other._mode:
            return True
        for i in range(len(self._keys)):
            if self._dbcols[i] != other._dbcols[i]:
                return True
        return False

    def checkmultivalue():
        for col in self._dbcols:
            if ',' in col:
                return True
        return False

    #not for multi mode
    def getconfline(self):
        hcitype = self._dbcols[1]
        if len(hcitype) > 7:
            line = hcitype + '\t' + self._dbcols[2]
        else:
            line = hcitype + '\t\t' + self._dbcols[2]
        for i in range(3, len(self._keys)):
            if self._dbcols[i] != None:
                key = self._keys[i]
                value = key + '=' + self._dbcols[i]
                line = line + ' ' + value
        return line

    def setkeyvalue(self, key, value):
        index = self._keys.index(key)
        if index >=0 :
            self._dbcols[index] = str(value)
        else:
            msg = 'There some error in setkeyvalue for parameter {}:{}'.format(key, value)
            raisefail(msg=msg, func='setkeyvalue')

    def setdict(self, dictcols):
        if dictcols == None:
            return

        for key, value in dictcols.items():
            index = self._keys.index(key)
            if index >= 0 :
                if value:
                    self._dbcols[index] = str(value)
            else:
                msg = 'There some error in setdict for parameter {}:{}'.format(key, value)
                raisefail(msg=msg, func='setdict')

    def getdict(self):
        newdict = {}
        for i in range(len(self._keys)):
            key = self._keys[i]
            newdict[key] = self._dbcols[i]
        return newdict

    @property
    def mode(self):
        return self._mode

    @property
    def value(self):
        return self._dbcols
    @value.setter
    def value(self, listcols):
        self._dbcols = []
        for col in listcols:
            if col == None:
                self._dbcols.append(col)
            else:
                self._dbcols.append(str(col))
        #for i in range(len(listcols)):
        #    self._dbcols[i] = str(listcols[i])

    def _setonecol(self, index, value):
        if index >=0 :
            i = index
            if value == None:
                self._dbcols[i] = value
            else:
                self._dbcols[i] = str(value)
        else:
            msg = "index can't be negative for this function {}:{}".format(index, value)
            raisefail(msg=msg, func='_setonecol')

    def getkeyindex(self, key):
        return self._keys.index(key)

    def setindex(self, index, value):
        self._setonecol(index, value)

    @property
    def ID(self):
        return self._dbcols[0]
    @ID.setter
    def ID(self, value):
        self._setonecol(0, value)

    @property
    def TYPE(self):
        return self._dbcols[1]
    @TYPE.setter
    def TYPE(self, value):
        if value != None:
            if (self._mode == 'osd' and value != 'osd') or (self._mode != 'osd' and value == 'osd'):
                msg = "can't set TYPE for {} in this dbrow mode {}".format(value, self._mode)
                raisefail(msg=msg, func='TYPE')
        if len(value.split(',')) > 1 :
            if 'osd' in value:
                msg = "find osd type in multi mode, can't set TYPE for {} in this dbrow".format(value)
                raisefail(msg=msg, func='TYPE')
        self._setonecol(1, value)

    @property
    def HNAME(self):
        return self._dbcols[2]
    @HNAME.setter
    def HNAME(self, value):
        self._setonecol(2, value)

    @property
    def CNAME(self):
        return self._dbcols[3]
    @CNAME.setter
    def CNAME(self, value):
        self._setonecol(3, value)

    @property
    def STATE(self):
        return self._dbcols[4]
    @STATE.setter
    def STATE(self, value):
        self._setonecol(4, value)

    @property
    def Process(self):
        return self._dbcols[5]
    @Process.setter
    def Process(self, value):
        self._setonecol(5, value)

    @property
    def PID(self):
        return self._dbcols[6]
    @PID.setter
    def PID(self, value):
        self._setonecol(6, value)

    #support for multi mode
    def cond(self, order=''):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            values = self._dbcols[i]
            if values != None:
                onecols = []
                for value in values.split(','):
                    if key == 'ID' or key == 'OSDNUM':
                        onecols.append(key + "=" + str(value))
                    else:
                        onecols.append(key + "='" + value + "'")
                tmpcols.append('(' + ' or '.join(onecols) + ')')
        if not tmpcols :
            return ''
        if order:
            return ' and '.join(tmpcols) + ' order by ' + order
        else:
            return ' and '.join(tmpcols)

    def keystr(self):
        return ','.join(self._keys)
     
    #not for multi mode
    def valuestr(self):
        vstr = ''
        tmpcols = []
        for i in range(len(self._keys)):
            key = self._keys[i]
            value = self._dbcols[i]
            if value == None:
                tmpcols.append('NULL')
            else:
                if len(str(value).split(',')) > 1 :
                    msg = "Can't run valuestr for multi values {} in this dbrow".format(value)
                    raisefail(msg=msg, func='valuestr')
                if key == 'ID' or key == 'OSDNUM':
                    tmpcols.append(str(value))
                else:
                    tmpcols.append("'" + value + "'")
        return ','.join(tmpcols)

    #not for multi mode
    def update(self):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            if key == 'ID' or key == 'TYPE' or key == 'HNAME':
                continue
            value = self._dbcols[i]
            if value != None:
                if len(value.split(',')) > 1 :
                    msg = "Can't update for multi mode {} in this dbrow".format(value)
                    raisefail(msg=msg, func='update')
                if key == 'ID' or key == 'OSDNUM':
                    tmpcols.append(key + "=" + str(value))
                else:
                    tmpcols.append(key + "='" + value + "'")
        return ','.join(tmpcols)

    #not for multi mode
    def updateall(self):
        tmpcols = []
        for i in range(len(self._dbcols)):
            key = self._keys[i]
            if key == 'ID' or key == 'TYPE' or key == 'HNAME':
                continue
            value = self._dbcols[i]
            if value == None:
                tmpcols.append(key + "=NULL")
            else:
                if len(value.split(',')) > 1 :
                    msg = "Can't update for multi mode {} in this dbrow".format(value)
                    raisefail(msg=msg, func='updateall')
                if key == 'ID' or key == 'OSDNUM':
                    tmpcols.append(key + "=" + str(value))
                else:
                    tmpcols.append(key + "='" + value + "'")
        return ','.join(tmpcols)

class SVCRow(DBRow):
    def __init__(self):
        super(SVCRow, self).__init__()
        self._mode = 'svc'
        tmpcols = [None, None, None, None]
        tmpkeys = ['pos1', 'pos2', 'pos3', 'pos4']
        self._dbcols.extend(tmpcols)
        self._keys.extend(tmpkeys)

    @property
    def viewvalue(self):
        return self._dbcols[0:7]

    def getdiff(self, newrow):
        diffrow = SVCRow()
        isnew = False
        for i in range(len(self._dbcols)):
            if i == 0:
                continue
            if self._dbcols[i] != newrow._dbcols[i] :
                diffrow._dbcols[i] = newrow._dbcols[i]
                isnew = True
        return isnew, diffrow

    @property
    def TYPE(self):
        return self._dbcols[1]
    @TYPE.setter
    def TYPE(self, value):
        checkhcitypes(value)
        if value != None:
            if (self._mode == 'osd' and value != 'osd') or (self._mode != 'osd' and value == 'osd'):
                msg = "can't set TYPE for {} in this dbrow mode {}".format(value, self._mode)
                raisefail(msg=msg, func='TYPE')
        self._setonecol(1, value)

    @property
    def pos1(self):
        return self._dbcols[7]
    @pos1.setter
    def pos1(self, value):
        self._setonecol(7, value)

    @property
    def pos2(self):
        return self._dbcols[8]
    @pos2.setter
    def pos2(self, value):
        self._setonecol(8, value)

    @property
    def pos3(self):
        return self._dbcols[9]
    @pos3.setter
    def pos3(self, value):
        self._setonecol(9, value)

    @property
    def pos4(self):
        return self._dbcols[10]
    @pos4.setter
    def pos4(self, value):
        self._setonecol(10, value)

class OSDRow(DBRow):
    def __init__(self):
        super(OSDRow, self).__init__()
        self._mode = 'osd'
        tmpcols = [None, None, None, None, None, None, None]
        tmpkeys = ['OSDNUM', 'OSDSTATE', 'disk', 'journal', 'bluedb', 'bluewal', 'storetype']
        self._dbcols.extend(tmpcols)
        self._keys.extend(tmpkeys)
        tmpcols = [None, None, None, None]
        tmpkeys = ['pos1', 'pos2', 'pos3', 'pos4']
        self._dbcols.extend(tmpcols)
        self._keys.extend(tmpkeys)
        self.TYPE = 'osd'

    @property
    def viewvalue(self):
        newcols = self._dbcols[0:9]
        if len(self._dbcols) <= 9:
            return newcols

        if self.disk.find('/dev/disk/by-id') == 0:
            newcols.append(self.disk.split('/')[-1])
        else:
            newcols.append(self.disk)
        newcols.append(self.storetype)
        otherdisk = None
        if self.journal:
            otherdisk = 'journal'
        if self.bluedb:
            otherdisk = 'bluedb'
        if self.bluewal:
            if otherdisk:
                otherdisk += ':bluewal'
            else:
                otherdisk = 'bluewal'

        if otherdisk:
            newcols.append(otherdisk)
        return newcols

    def getdiff(self, newrow):
        diffrow = OSDRow()
        isnew = False
        for i in range(len(self._dbcols)):
            if i == 0:
                continue
            if self._dbcols[i] != newrow._dbcols[i] :
                diffrow._dbcols[i] = newrow._dbcols[i]
                isnew = True
        return isnew, diffrow

    def filtervalue(self, isjournal, isbluedb, isbluewal):
        newcols = []
        dictdata = self.getdict()
        for key in self._keys:
            if key == 'journal' and not isjournal:
                continue
            if key == 'bluedb' and not isbluedb:
                continue
            if key == 'bluewal' and not isbluewal:
                continue
            value = dictdata[key]
            newcols.append(value)
        return newcols

    @property
    def TYPE(self):
        return self._dbcols[1]
    @TYPE.setter
    def TYPE(self, value):
        if value != 'osd':
            msg = "can't set TYPE for {} in this dbrow mode {}".format(value, self._mode)
            raisefail(msg=msg, func='TYPE')
        self._setonecol(1, value)

    @property
    def OSDNUM(self):
        if self._mode == 'osd':
            return self._dbcols[7]
        else:
            msg = "can only getOSDNUM for osd type"
            raisefail(msg=msg, func='OSDNUM')
    @OSDNUM.setter
    def OSDNUM(self, value):
        if self._mode == 'osd':
            self._setonecol(7, value)
        else:
            msg = "can only setOSDNUM for osd type"
            raisefail(msg=msg, func='OSDNUM')

    @property
    def OSDSTATE(self):
        if self._mode == 'osd':
            return self._dbcols[8]
        else:
            msg = "can only getOSDSTATE for osd type"
            raisefail(msg=msg, func='OSDSTATE')
    @OSDSTATE.setter
    def OSDSTATE(self, value):
        if self._mode == 'osd':
            self._setonecol(8, value)
        else:
            msg = "can only setOSDSTATE for osd type"
            raisefail(msg=msg, func='OSDSTATE')

    @property
    def disk(self):
        if self._mode == 'osd':
            return self._dbcols[9]
        else:
            msg = "can only getdisk for osd type"
            raisefail(msg=msg, func='disk')
    @disk.setter
    def disk(self, value):
        if self._mode == 'osd':
            self._setonecol(9, value)
        else:
            msg = "can only setdisk for osd type"
            raisefail(msg=msg, func='disk')

    @property
    def journal(self):
        if self._mode == 'osd':
            return self._dbcols[10]
        else:
            msg = "can only get journal for osd type"
            raisefail(msg=msg, func='journal')
    @journal.setter
    def journal(self, value):
        if self._mode == 'osd':
            self._setonecol(10, value)
        else:
            msg = "can only set journal for osd type"
            raisefail(msg=msg, func='journal')

    @property
    def bluedb(self):
        if self._mode == 'osd':
            return self._dbcols[11]
        else:
            msg = "can only get bluedb for osd type"
            raisefail(msg=msg, func='bluedb')
    @bluedb.setter
    def bluedb(self, value):
        if self._mode == 'osd':
            self._setonecol(11, value)
        else:
            msg = "can only set bluedb for osd type"
            raisefail(msg=msg, func='bluedb')

    @property
    def bluewal(self):
        if self._mode == 'osd':
            return self._dbcols[12]
        else:
            msg = "can only get bluewal for osd type"
            raisefail(msg=msg, func='bluewal')
    @bluewal.setter
    def bluewal(self, value):
        if self._mode == 'osd':
            self._setonecol(12, value)
        else:
            msg = "can only set bluewal for osd type"
            raisefail(msg=msg, func='bluewal')

    @property
    def storetype(self):
        if self._mode == 'osd':
            return self._dbcols[13]
        else:
            msg = "can only get storetype for osd type"
            raisefail(msg=msg, func='storetype')
    @storetype.setter
    def storetype(self, value):
        if self._mode == 'osd':
            self._setonecol(13, value)
        else:
            msg = "can only set storetype for osd type"
            raisefail(msg=msg, func='storetype')

    @property
    def pos1(self):
        return self._dbcols[14]
    @pos1.setter
    def pos1(self, value):
        self._setonecol(14, value)

    @property
    def pos2(self):
        return self._dbcols[15]
    @pos2.setter
    def pos2(self, value):
        self._setonecol(15, value)

    @property
    def pos3(self):
        return self._dbcols[16]
    @pos3.setter
    def pos3(self, value):
        self._setonecol(16, value)

    @property
    def pos4(self):
        return self._dbcols[17]
    @pos4.setter
    def pos4(self, value):
        self._setonecol(17, value)

class sqldb:
    __defaultvalues = {
     'dockerpackage': 'rpm',
     'dockerversion': 'docker-ce',
     'templateversion': 'v2'
    }
    __createauthdata = '''CREATE TABLE authdata
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        cluster     CHAR(20)        NOT NULL UNIQUE,
        authdata    BLOB    NOT NULL   );'''

    __createcluster = '''CREATE TABLE cluster
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        NAME        CHAR(20)        NOT NULL UNIQUE,
        STATE       CHAR(20)        );'''

    __createglobaldata = '''
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        PARANAME    CHAR(20)        NOT NULL UNIQUE,
        PARAVALUE   CHAR(20)        NOT NULL)'''

    __createsvcs = '''
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        TYPE        CHAR(20)        NOT NULL,
        HNAME       CHAR(20)        NOT NULL,
        CNAME       CHAR(20),
        STATE       CHAR(10),
        Process     CHAR(20),
        PID         CHAR(20),
        pos1        CHAR(20),
        pos2        CHAR(20),
        pos3        CHAR(20),
        pos4        CHAR(20),
        unique(TYPE, HNAME),
        unique(HNAME,CNAME)
        );'''

    __createosds = '''
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        TYPE        CHAR(20)        NOT NULL,
        HNAME       CHAR(20)        NOT NULL,
        CNAME       CHAR(20)   ,
        STATE       CHAR(10)        ,
        Process     CHAR(20),
        PID         CHAR(20),
        OSDNUM      INTEGER          UNIQUE,
        OSDSTATE    CHAR(10)        ,
        disk        CHAR(100)        NOT NULL,
        journal     CHAR(100),
        bluedb      CHAR(100),
        bluewal     CHAR(100),
        storetype   CHAR(100),
        pos1        CHAR(20),
        pos2        CHAR(20),
        pos3        CHAR(20),
        pos4        CHAR(20),
        unique(HNAME, disk),
        unique(HNAME, journal),
        unique(HNAME, bluedb),
        unique(HNAME, bluewal),
        unique(HNAME, CNAME)
        );'''

    __createdisks = '''
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        HNAME       CHAR(20)        NOT NULL,
        disk        CHAR(20)        NOT NULL,
        unique(HNAME, disk));'''

    __createntp = '''
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        HNAME       CHAR(20)        NOT NULL    UNIQUE
        );'''

    __createasyncdata = '''
        (ID         INTEGER         PRIMARY KEY     AUTOINCREMENT,
        pid           CHAR(10)        NOT NULL,
        operation     CHAR(20)        NOT NULL,
        function      CHAR(20)        NOT NULL,
        status        CHAR(10)        ,
        stime         CHAR(20)        NOT NULL,
        etime         CHAR(20)        ,
        resultdata    BLOB       );'''

    __createnodedata = '''
        (ID         INTEGER         PRIMARY KEY,
        HNAME       CHAR(20)        NOT NULL UNIQUE,
        svclist     CHAR(20)        ,
        osdnum      CHAR(20)        ,
        status      CHAR(10)        ,
        stime       CHAR(20)        ,
        isolation   CHAR(20)        ,
        PubIP       CHAR(20)        UNIQUE,
        OtherIP     CHAR(500)        );'''

    def __init__(self):
        self.conn = None

    def __createtable(self, tablename):
        sqlcmd = "select count(*) from sqlite_master where type = 'table' and name = '" + tablename + "';"
        if self.__IsExists(sqlcmd) :
            return

        if tablename == self.tglobal:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createglobaldata
            self.conn.execute(sqlcmd)
        elif tablename == self.tsvcs:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createsvcs
            logger2.debug('sqlcmd:{}'.format(sqlcmd))
            self.conn.execute(sqlcmd)
        elif tablename == self.tosds:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createosds
            self.conn.execute(sqlcmd)
            sdbrow = OSDRow()
            sdbrow.ID = hcicom.StartOSDID
            sdbrow.TYPE = 'osd'
            sdbrow.HNAME = 'initosd'
            sdbrow.disk = 'initosd'
            self.insert(sdbrow)
            self.delete(sdbrow, commit=True)
        elif tablename == self.tdisks:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createdisks
            self.conn.execute(sqlcmd)
        elif tablename == self.tntp:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createntp
            self.conn.execute(sqlcmd)
        elif tablename == self.tasync:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createasyncdata
            self.conn.execute(sqlcmd)
            sdbrow = Asyncdata()
            sdbrow.setvalue('pid', 'unknown')
            sdbrow.setvalue('operation', 'unknow')
            sdbrow.setvalue('function', 'unknow')
            sdbrow.setvalue('stime', 'unknow')
            self.insertasync(sdbrow, commit=True)
        elif tablename == self.tnode:
            sqlcmd = 'CREATE TABLE ' + tablename + ' ' + self.__createnodedata
            self.conn.execute(sqlcmd)

    def __IsExists(self, sqlcmd):
        cursor = self.conn.execute(sqlcmd)
        for row in cursor:
            if row[0]:
                return True
            else:
                return False

    def initdb(self, clustername, dbname):
        self.cluster = clustername
        self.tglobal = self.cluster + '_' + 'globaldata'
        self.tsvcs = self.cluster + '_' + 'svcs'
        self.tosds = self.cluster + '_' + 'osds'
        self.tdisks = self.cluster + '_' + 'disks'
        self.tntp = self.cluster + '_' + 'ntp'
        self.tasync = self.cluster + '_' + 'asyncdata'
        self.tnode = self.cluster + '_' + 'nodedata'
        self.conn = sqlite3.connect(dbname)
        self.conn.execute('PRAGMA encoding = "UTF-8";')
        self.__createtable(self.tglobal)
        self.__createtable(self.tsvcs)
        self.__createtable(self.tdisks)
        self.__createtable(self.tntp)
        self.__createtable(self.tosds)
        self.__createtable(self.tasync)
        self.__createtable(self.tnode)

        self.isolate_hostlist = []
        self._authdict = None

        sqlcmd = "select count(*) from sqlite_master where type = 'table' and name = 'cluster';"
        if not self.__IsExists(sqlcmd) :
            self.conn.execute(self.__createcluster)   

        sqlcmd = "select count(*) from sqlite_master where type = 'table' and name = 'authdata';"
        if not self.__IsExists(sqlcmd) :
            self.conn.execute(self.__createauthdata)   

        sqlcmd = "select count(*) from cluster where NAME = '{}';".format(self.cluster)
        if not self.__IsExists(sqlcmd) :
            sqlcmd = "INSERT INTO cluster (NAME, STATE) values ('{}', '{}');".format(self.cluster, 'None')
            cursor = self.conn.execute(sqlcmd)

        sqlcmd = "select count(*) from cluster where NAME = 'Current';"
        if self.__IsExists(sqlcmd) :
            sqlcmd = "UPDATE cluster set STATE = '{}' where NAME = '{}';".format(self.cluster, 'Current')
        else:
            sqlcmd = "INSERT INTO cluster (NAME, STATE) values ('{}', '{}');".format('Current', self.cluster)
        logger2.debug('initdb sqlcmd:{}'.format(sqlcmd))
        cursor = self.conn.execute(sqlcmd)

    def isinit(self, dbname):
        tmpconn = sqlite3.connect(dbname)
        tmpconn.execute('PRAGMA encoding = "UTF-8";')
        sqlcmd = "select count(*) from sqlite_master where type = 'table' and name = 'cluster';"
        cursor = tmpconn.execute(sqlcmd)
        for row in cursor:
            if row[0]:
                return True
            else:
                return False

    def writeauth(self, authvalue):
        sqlcmd = "select * from '{}' where cluster='{}';".format('authdata', self.cluster)
        cursor = self.conn.execute(sqlcmd)
        bvalue = base64.b64encode(authvalue)
        #bvalue = authvalue
        for row in cursor:
            backdata = ''
            if bvalue != row[2] :
                backdata = self.cluster+'_backauth'
                sqlcmd = "DELETE FROM '{}' where cluster='{}';".format('authdata', backdata)
                self.conn.execute(sqlcmd)
                self.conn.execute("INSERT INTO authdata(cluster, authdata) values (?, ?);", (backdata, row[2]))
                self.conn.execute("UPDATE authdata set cluster = ?, authdata = ? where ID = ?;", \
                                  (self.cluster, bvalue, row[0]))
                self.commit()
            self.readauth()
            if not backdata:
                sqlcmd = "delete from '{}' where cluster= '{}';".format('authdata', backdata)
                self.conn.execute(sqlcmd)
                self.commit()
            return
        #sqlcmd = "INSERT INTO '{}' (cluster, authdata) values ('{}', '{}');".format('authdata', self.cluster, bvalue)
        #self.conn.execute(sqlcmd)
        self.conn.execute("INSERT INTO authdata(cluster, authdata) VALUES (?, ?)", (self.cluster, bvalue))
        self.commit()
        self.readauth()

    def restoreauth(self):
        backdata = self.cluster+'_backauth'
        sqlcmd = "select * from '{}' where cluster='{}';".format('authdata', backdata)
        cursor = self.conn.execute(sqlcmd)
        isempty = True
        for row in cursor:
            isempty = False
            oldvalue = row[2] 
            sqlcmd = "UPDATE '{}' set authdata = '{}' where cluster = '{}';".format('authdata', oldvalue, self.cluster)
            self.conn.execute(sqlcmd)
            sqlcmd = "delete from '{}' where cluster='{}';".format('authdata', backdata)
            self.conn.execute(sqlcmd)
            self.commit()
        if isempty:
            sqlcmd = "delete from '{}' where cluster='{}';".format('authdata', self.cluster)
            cursor = self.conn.execute(sqlcmd)
            self.commit()

    def deleteauth(self):
        sqlcmd = "delete from '{}' where cluster='{}';".format('authdata', self.cluster)
        cursor = self.conn.execute(sqlcmd)
        sqlcmd = "delete from '{}' where cluster='{}';".format('authdata', self.cluster+'_backauth')
        self.conn.execute(sqlcmd)
        self.commit()
        self.readauth()

    def readauth(self):
        sqlcmd = "select * from '{}' where cluster='{}';".format('authdata', self.cluster)
        cursor = self.conn.execute(sqlcmd)
        bvalue = None
        for row in cursor:
            bvalue = row[2]
            break
        if bvalue:
            self._authdict = self.__getauthinfo(bvalue)
        else:
            self._authdict = {'VALIDTIME': '20241231000000', 'MAXSPACESIZE': '0', 'MAXNODES': '3', 'USER': 'cephuser', 'MAXOSDS': '6', 'CHECKMD5':'1', 'VERSIONLVL':'standard'}
      
    def __getauthinfo(self, bvalue):
        authvalue = base64.b64decode(bvalue)
        authcmd = "dmidecode -t 4 | grep ID | sort -u | awk -F: '{ print $2 }'"
        (status, output) = hcicom.getstatusoutput(authcmd)
        outlist = output.split('\n')
        outlist2 = []
        for cpuid in outlist:
            outlist2.append(cpuid.strip())
        result = ' '.join(outlist2)

        authcmd = "echo " + result + " | base64 -i"
        (status, passwd) = hcicom.getstatusoutput(authcmd)
        passwd = passwd.strip().encode('utf-8')
        fio = io.BytesIO(authvalue)
        zipf = zipfile.ZipFile(file=fio)
        realauthfile = zipf.namelist()[0]
        try:
            #authinfo = zipf.read(realauthfile, pwd=passwd.encode('utf-8'))
            authinfo = zipf.read(realauthfile, pwd=passwd)
            authlist = authinfo.decode('utf-8').strip().split(';')
            authdict = {}
            for oneauth in authlist:
                key = oneauth.split('=')[0]
                value = oneauth.split('=')[1]
                authdict[key] = value.strip()
            return authdict
        except Exception as e:
            print(e)
        except:
            msg = "Can't find right auth file, please contact hciceph"
            raisefail(msg=msg, func='__getauthinfo')

    def getauthdict(self):
        if not self._authdict:
            self.readauth()
        return self._authdict
 
    def opendb(self, dbname, checkcls=True):
        self.conn = sqlite3.connect(dbname)
        self.conn.execute('PRAGMA encoding = "UTF-8";')

        sqlcmd = "select STATE from cluster where NAME = 'Current';"
        cursor = self.conn.execute(sqlcmd)
        cluster = ''
        for row in cursor:
            cluster = row[0]

        if checkcls:
            if cluster == '' or cluster == 'None' or not cluster:
                msg = "Not find Current Cluster for run. Eror Database for hciceph"
                raisefail(msg=msg, func='opendb')

        self.cluster = cluster
        self.tglobal = self.cluster +'_' + 'globaldata'
        self.tsvcs = self.cluster +'_' + 'svcs'
        self.tosds = self.cluster +'_' + 'osds'
        self.tdisks = self.cluster + '_' + 'disks'
        self.tntp = self.cluster + '_' + 'ntp'
        self.tasync = self.cluster + '_' + 'asyncdata'
        self.tnode = self.cluster + '_' + 'nodedata'

        value = self.readglobalkey('isolate-hosts')
        if value:
            self.isolate_hostlist = value.split(',')
        else:
            self.isolate_hostlist = []

        self._authdict = None

    def commit(self):
        self.conn.commit()

    def closedb(self):
        if self.conn:
            self.conn.commit()
            self.conn.close()

    def clear_current_cluster(self):
        if self.cluster != 'None':
            sqlcmd = 'DROP TABLE ' + self.tglobal + ';'
            cursor = self.conn.execute(sqlcmd)
            sqlcmd = 'DROP TABLE ' + self.tsvcs + ';'
            cursor = self.conn.execute(sqlcmd)
            sqlcmd = 'DROP TABLE ' + self.tosds + ';'
            cursor = self.conn.execute(sqlcmd)
            sqlcmd = 'DROP TABLE ' + self.tdisks + ';'
            cursor = self.conn.execute(sqlcmd)
            sqlcmd = 'DROP TABLE ' + self.tntp + ';'
            cursor = self.conn.execute(sqlcmd)
            sqlcmd = "delete from cluster where NAME='{}' ;".format(self.cluster)
            cursor = self.conn.execute(sqlcmd)
            sqlcmd = "update cluster set STATE='{}' where NAME='Current' ;".format('None')
            cursor = self.conn.execute(sqlcmd)
            self.conn.commit()
            self.cluster = None

    def read_Current_cluster(self):
        sqlcmd = "select STATE from cluster where NAME='Current';"
        cursor = self.conn.execute(sqlcmd)
        for row in cursor:
            result = row[0]
            return result

    def list_cluster(self):
        sqlcmd = "select * from cluster;"
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        return result

    def switch_cluster(self, clustername):
        sqlcmd = "update cluster set STATE='{}' where NAME='Current' ;".format(clustername)
        cursor = self.conn.execute(sqlcmd)
        self.conn.commit()
        self.cluster = clustername

    def __select(self, mode, selcols='*', cond='', order=''):
        if mode == 'svc':
            table = self.tsvcs
        elif mode == 'osd':
            table = self.tosds
        else:
            msg = "You don't initial the dbrow for select function:{}".format(mode)
            raisefail(msg=msg, func='__select')
        sqlcmd = "select {} from {} ".format(selcols, table)
        if cond:
            sqlcmd = sqlcmd + "where {} ".format(cond)
        if order:
            sqlcmd = sqlcmd + "order by {} ".format(order)
        sqlcmd = sqlcmd + ";"

        logger2.debug('sqlcmd:' + sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        if hcicom.needisolate and self.isolate_hostlist:
            hostpos = -1
            if selcols == '*':
                hostpos = hcicom.dbhostpos
            else:
                if 'HNAME' in selcols:
                    selcol_list = selcols.split(',')
                    hostpos = selcol_list.index('HNAME')
            if hostpos >= 0:
                result = []
                for row in cursor:
                    if row[hostpos] not in self.isolate_hostlist:
                        result.append(row)
            else:
                result = list(cursor)
        else:
            result = list(cursor)

        return result

    def selectonepid(self, mode, ID):
        if mode == 'svc':
            table = self.tsvcs
        elif mode == 'osd':
            table = self.tosds
        else:
            msg = "You don't initial the dbrow for select function:{}".format(mode)
            raisefail(msg=msg, func='selectonepid')
        sqlcmd = "select PID from {} ".format(table)
        sqlcmd = sqlcmd + "where ID={} ".format(ID)
        sqlcmd = sqlcmd + ";"

        logger2.debug('sqlcmd:' + sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        for row in result:
            return row[0]
        return None

    def selectallpid(self):
        sqlcmd = "select PID from {} ;".format(self.tsvcs)
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        resultset = set()
        for row in result:
            for col in row:
                if col:
                    resultset.add(col)
        sqlcmd = "select PID from {} ;".format(self.tosds)
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        for row in result:
            for col in row:
                if col:
                    resultset.add(col)
        return resultset

    def select_svchost_pid(self, svctypes, hosts=None):
        checkhcitypes(svctypes)
        oldisolate = hcicom.needisolate
        hcicom.needisolate = False
        dbrows = self.select_svcosd_host(svctypes, hosts=hosts)
        hcicom.needisolate = oldisolate
        pidset = set()
        for dbrow in dbrows:
            if dbrow.PID:
                pidset.add(dbrow.PID)
        return pidset, dbrows

    def selectID_pid(self, mode, IDs):
        if mode == 'osd':
            dbrow = OSDRow()
        else :
            dbrow = SVCRow()
        dbrow.ID = IDs
        oldisolate = hcicom.needisolate
        hcicom.needisolate = False
        dbrows = self.select(dbrow)
        hcicom.needisolate = oldisolate

        pidset = set()
        for dbrow in dbrows:
            if dbrow.PID:
                pidset.add(dbrow.PID)
        return pidset, dbrows

    def select(self, sdbrow, selcols='*', order=''):
        cond = sdbrow.cond(order)
        oldresult = self.__select(sdbrow.mode, selcols=selcols, cond=cond)
        result = []
        for row in oldresult:
            if sdbrow.mode == 'svc':
                dbrow = SVCRow()
            else:
                dbrow = OSDRow()
            dbrow.value = row
            result.append(dbrow)
        return result

    def select2(self, mode, selcols='*', cond='', order=''):
        return self.__select(mode, selcols, cond, order)

    def selectonerow(self, dbrow, selcols='*'):
        result = self.select(dbrow, selcols=selcols)
        if len(result) > 1:
            msg = 'Find a duplication row for DBRow:{}'.format(dbrow.value)
            raisefail(msg=msg, func='selectonerow')
        return result

    def selecttable(self, mode, selcols='*', order='ID asc'):
        if mode == 'osd':
            dbrow = OSDRow()
        else:
            dbrow = SVCRow()
        dbrows = self.select(dbrow, selcols=selcols, order=order)
        return dbrows

    def selectall(self, selcols='*', order='ID asc'):
        dbrows = self.selecttable(mode='svc', selcols=selcols, order=order)
        dbrows2 = self.selecttable(mode='osd', selcols=selcols, order=order)
        dbrows.extend(dbrows2)
        return dbrows

    '''
    def selectID(self, mode, IDs, selcols='*', order=''):
        if mode == 'osd':
            dbrow = OSDRow()
        else :
            dbrow = SVCRow()
        dbrow.ID = IDs
        result = self.select(dbrow, selcols=selcols, order=order)
        return result
    '''
    def selectID(self, mode, IDs, selcols='*', order='', composite=True):
        if mode == 'osd':
            dbrow = OSDRow()
            dbrow.ID = IDs
            result = self.select(dbrow, selcols=selcols, order=order)
            return result

        dbrow = SVCRow()
        dbrow.ID = IDs
        cond = dbrow.cond(order)
        result = self.__select(dbrow.mode, selcols=selcols, cond=cond)
        if selcols != '*':
            return result

        if not composite:
            dbrows = []
            for row in result:
                onerow = SVCRow()
                onerow.value = row
                dbrows.append(onerow)
            return dbrows

        addrows = []
        for row in result:
            onerow = SVCRow()
            onerow.value = row
            if onerow.TYPE != 'ntpserver' and onerow.TYPE != 'zbxserver':
                continue
            newrow = SVCRow()
            if onerow.TYPE == 'ntpserver':
                newrow.TYPE = 'ntpoutclient'
            else:
                newrow.TYPE = 'zbxdb'
            newrow.HNAME = onerow.HNAME
            cond = newrow.cond(order)
            tmprows = self.__select(newrow.mode, selcols=selcols, cond=cond)
            addrows.extend(tmprows)

        sameids = []
        for row1 in addrows:
            for row2 in result:
                if row1[0] == row2[0]:
                    sameids.append(row1[0])
                    break

        for row in addrows:
            if row[0] in sameids:
                continue
            else:
                result.append(row)

        newresult = []
        for row in result:
            dbrow = SVCRow()
            dbrow.value = row
            newresult.append(dbrow)
        return newresult

    #for osd
    def select_osdnum(self, osdnums, selcols='*', order=''):
        dbrow = OSDRow()
        dbrow.TYPE = 'osd'
        dbrow.OSDNUM = osdnums
        result = self.select(dbrow, selcols=selcols, order=order)
        return result

    #for svc and osd
    def select_svcosd_host(self, hcitypes, hosts=None, selcols='*', order=''):
        if hcitypes == 'osd' :
            dbrow = OSDRow()
        else:
            checkhcitypes(hcitypes)
            dbrow = SVCRow()
        dbrow.TYPE = hcitypes
        dbrow.HNAME = hosts
        result = self.select(dbrow, selcols=selcols, order=order)
        return result

    #for svctype
    def select_svchost(self, svctypes, hosts=None, selcols='*', order=''):
        checkhcitypes(svctypes)
        return self.select_svcosd_host(svctypes, hosts=hosts, selcols=selcols, order=order)

    def select_osdhost(self, hosts=None, disks=None, selcols='*', order=''):
        dbrow = OSDRow()
        dbrow.HNAME = hosts
        dbrow.disk = disks
        return self.select(dbrow, selcols=selcols, order=order)

    #for svctype
    def select_host_svc(self, hosts, selcols='*', order='hname asc'):
        dbrow = SVCRow()
        dbrow.HNAME = hosts
        result = self.select(dbrow, selcols=selcols, order=order)
        return result

    #for osd
    def select_host_osd(self, hosts, disks = None, selcols='*', order='hname asc'):
        return self.select_osdhost(hosts, disks, selcols, order)

    def select_host_svcosd(self, hosts, selcols='*', order='hname asc'):
        result = []
        oneresult = self.select_host_svc(hosts, selcols=selcols, order=order)
        if oneresult:
            result = oneresult
        oneresult = self.select_host_osd(hosts, selcols=selcols, order=order)
        if oneresult:
            result.extend(oneresult)
        return result

    #Can't insert for multi values in DBRow in this function"
    def __insert(self, table, dbrow):
        keystr = dbrow.keystr()
        valuestr = dbrow.valuestr()
        sqlcmd = "INSERT INTO {} ({}) values ({});".format(table, keystr, valuestr)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)

    def insert(self, dbrow, commit=True):
        if dbrow.mode == 'svc':
            table = self.tsvcs
        elif dbrow.mode == 'osd':
            table = self.tosds
        else:
            msg = "You don't initial the dbrow for select function:{}".format(dbrow.mode)
            raisefail(msg=msg, func='insert')

        if dbrow.mode == 'osd':
            if dbrow.disk == dbrow.journal:
                msg = "You can't user the same disk({}) and journal({}) for osd".format(dbrow.disk, dbrow.journal)
                raisefail2(msg=msg, func='insert')

            try:
                self.__insertdisk(dbrow.HNAME, dbrow.disk)
            except:
                msg = "disk({}) has already used for other osd".format(dbrow.disk)
                raisefail2(msg=msg, func='insert')

            if dbrow.journal:
                try:
                    self.__insertdisk(dbrow.HNAME, dbrow.journal)
                except:
                    self.__deletedisk(dbrow.HNAME, dbrow.disk)
                    msg = "journal({}) has already used for other osd".format(dbrow.journal)
                    raisefail2(msg=msg, func='insert')

            if dbrow.bluedb:
                try:
                    self.__insertdisk(dbrow.HNAME, dbrow.bluedb)
                except:
                    self.__deletedisk(dbrow.HNAME, dbrow.disk)
                    msg = "bluedb({}) has already used for other osd".format(dbrow.bluedb)
                    raisefail2(msg=msg, func='insert')

            if dbrow.bluewal:
                try:
                    self.__insertdisk(dbrow.HNAME, dbrow.bluewal)
                except:
                    self.__deletedisk(dbrow.HNAME, dbrow.bluedb)
                    self.__deletedisk(dbrow.HNAME, dbrow.disk)
                    msg = "bluewal({}) has already used for other osd".format(dbrow.bluewal)
                    raisefail2(msg=msg, func='insert')

        if dbrow.TYPE == 'ntpserver' or dbrow.TYPE == 'ntpclient':
            try:
                self.__insertntp(dbrow.HNAME)
            except:
                msg = "{}({}) has already used. ntps/ntpc can't be in same host ".format(dbrow.TYPE, dbrow.HNAME)
                raisefail2(msg=msg, func='insert')

        self.__insert(table, dbrow)

        if dbrow.TYPE == 'ntpserver' :
            ntpoutclient = self.readglobalkey('ntpoutclient')
            if ntpoutclient == 'True':
                dbrow.TYPE = 'ntpoutclient'
                self.__insert(table, dbrow)

        if dbrow.TYPE == 'zbxserver' :
            zbxdb = self.readglobalkey('zbxdb')
            if not zbxdb or zbxdb == 'True':
                dbrow.TYPE = 'zbxdb'
                self.__insert(table, dbrow)

        if commit:
            self.conn.commit()

    #for svctype
    #Can't insert for multi values in svctype, host"
    def insert_svchost(self, svctype, host, commit=True):
        checkhcitypes(svctype)
        dbrow = SVCRow() 
        dbrow.TYPE =svctype
        dbrow.HNAME =host
        self.insert(dbrow, commit=commit)

    #Can't update for multi values in DBRow in this function"
    #Can't update for keys [ID, TYPE, HNAME, disk, journal, bluedb, bluewal]
    #if allmode=False, None value in newrow will not update, newrow, allmode=allmode, commit=commit 
    def update(self, newrow, condrow, allmode=False, commit=True):
        if condrow.mode == 'svc':
            table = self.tsvcs
            dbrow = SVCRow()
        elif condrow.mode == 'osd':
            table = self.tosds
            dbrow = OSDRow()
        else:
            msg = "You don't initial the dbrow for select function:{}".format(condrow.mode)
            raisefail(msg=msg, func='update')

        if isinstance(newrow, dict):
            for key, value in newrow.items():
                index = dbrow.getkeyindex(key)
                if index >=0 :
                    dbrow.setindex(index, value)
        else:
            dbrow = newrow

        if  (dbrow.ID != None and dbrow.ID != condrow.ID) or \
            (dbrow.TYPE != None and dbrow.TYPE != condrow.TYPE) or \
            (dbrow.HNAME != None and dbrow.HNAME != condrow.HNAME):
            msg = "Can't update cols for ID, TYPE, HNAME for dbrow({}) and condrow({})".format(dbrow.value, condrow.value)
            raisefail(msg=msg, func='update')

        if condrow.mode == 'osd':
            if  (dbrow.disk != None and dbrow.disk != condrow.disk) or \
                (dbrow.journal != None and dbrow.journal != condrow.journal) or \
                (dbrow.bluedb != None and dbrow.bluedb != condrow.bluedb) or \
                (dbrow.bluewal != None and dbrow.bluewal != condrow.bluewal):
                msg = "Can't update cols for ID, TYPE, HNAME, disk, journal, bluedb, bluewal for dbrow({}) and condrow({})".format(dbrow.value, condrow.value)
                raisefail(msg=msg, func='update')

        if allmode == True:
            updatestr = dbrow.updateall()
        else:
            updatestr = dbrow.update()
        
        if not updatestr:
            logger.warning('Nothing to update for dbrow:{}'.format(dbrow.value))
            return

        sqlcmd = "UPDATE {} set {} ".format(table, updatestr)
        cond = condrow.cond()
        sqlcmd = sqlcmd + "where {} ".format(cond)
        sqlcmd = sqlcmd + ";"
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()

    #for svctype
    #Can't update for multi values in svctype, host"
    def update_svchost(self, newrow, svctype, host, allmode=False, commit=True):
        checkhcitypes(svctype)
        condrow = SVCRow()
        condrow.TYPE =svctype
        condrow.HNAME =host
        self.update(newrow, condrow, allmode=allmode, commit=commit)

    #support multi mode
    def __delete(self, table, dbrow):
        cond = dbrow.cond()
        sqlcmd = "DELETE from {} where {};".format(table, cond)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)

    def delete(self, dbrow, commit=True):
        if dbrow.mode == 'osd':
            table = self.tosds
        elif dbrow.mode == 'svc':
            table = self.tsvcs
        else:
            msg = "You don't initial the dbrow for delete function:{}".format(dbrow.mode)
            raisefail(msg=msg, func='delete')

        if dbrow.mode == 'osd':
            oldrows = self.select(dbrow)
            for oldrow in oldrows:
                if oldrow.disk:
                    self.__deletedisk(oldrow.HNAME, oldrow.disk)
                if oldrow.journal:
                    self.__deletedisk(oldrow.HNAME, oldrow.journal)
                if oldrow.bluedb:
                    self.__deletedisk(oldrow.HNAME, oldrow.bluedb)
                if oldrow.bluewal:
                    self.__deletedisk(oldrow.HNAME, oldrow.bluewal)

        if dbrow.TYPE == 'ntpserver' or dbrow.TYPE == 'ntpclient':
            oldrows = self.select(dbrow)
            for oldrow in oldrows:
                self.__deletentp(oldrow.HNAME)

        self.__delete(table, dbrow)

        if dbrow.TYPE == 'ntpserver' :
            ntpoutclient = self.readglobalkey('ntpoutclient')
            if ntpoutclient == 'True':
                dbrow.TYPE = 'ntpoutclient'
                self.__delete(table, dbrow)

        if dbrow.TYPE == 'zbxserver' :
            zbxdb = self.readglobalkey('zbxdb')
            if not zbxdb or zbxdb == 'True':
                dbrow.TYPE = 'zbxdb'
                self.__delete(table, dbrow)

        if commit:
            self.conn.commit()

    #mode is osd or svc, for find a right table
    def deleteID(self, mode, IDs, commit=True):
        if mode == 'osd':
            dbrow = OSDRow()
        else  :
            dbrow = SVCRow()
        dbrow.ID = IDs
        result = self.delete(dbrow, commit=commit)
        return result

    #for svctype
    def delete_svchost(self, svctypes, host=None, commit=True):
        checkhcitypes(svctypes)
        dbrow = SVCRow()
        dbrow.TYPE = svctypes
        dbrow.HNAME = host
        self.delete(dbrow, commit=commit)

    #for osd
    def delete_osdnum(self, osdnums, commit=True):
        dbrow = OSDRow()
        dbrow.TYPE = 'osd'
        dbrow.OSDNUM = osdnums
        result = self.delete(dbrow, commit=commit)
        return result

    #for svctype
    def delete_host_svc(self, hosts, commit=True):
        dbrow = SVCRow()
        dbrow.HNAME = hosts
        self.delete(dbrow, commit=False)

    #for osd
    def delete_host_osd(self, hosts, disks = None, commit=True):
        dbrow = OSDRow()
        dbrow.HNAME = hosts
        dbrow.disk = disks
        self.delete(dbrow, commit=commit)

    def delete_host_svcosd(self, hosts, commit=True):
        self.delete_host_svc(hosts, commit=commit)
        self.delete_host_osd(hosts, commit=commit)

    def __insertdisk(self, hname, disk):
        if hname == None :
            msg = "Can't do __insertdisk for hname==None"
            raisefail(msg=msg, func='__insertdisk')
        if disk == None:
            return

        sqlcmd = "INSERT INTO '{}' (HNAME, disk ) values ('{}', '{}');".format(self.tdisks, hname, disk)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)

    def __deletedisk(self, hname, disk):
        if hname == None :
            msg = "Can't do __deletedisk for hname==None"
            raisefail(msg=msg, func='__deletedisk')
        elif disk == None:
            sqlcmd = "DELETE FROM '{}' where HNAME='{}';".format(self.tdisks, hname)
        else:
            sqlcmd = "DELETE FROM '{}' where HNAME='{}' and disk='{}';".format(self.tdisks, hname, disk)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)

    def __insertntp(self, hname):
        if hname == None :
            msg = "Can't do __insertntp for hname==None"
            raisefail(msg=msg, func='__insertntp')

        sqlcmd = "INSERT INTO '{}' (HNAME) values ('{}');".format(self.tntp, hname)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)

    def __deletentp(self, hname):
        if hname == None :
            msg = "Can't do __deletentp for hname==None"
            raisefail(msg=msg, func='__deletentp')

        sqlcmd = "DELETE FROM '{}' where HNAME='{}';".format(self.tntp, hname)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)

    def insertglobaldata(self, key, value):
        sqlcmd = "select * from '{}' where PARANAME='{}';".format(self.tglobal, key)
        cursor = self.conn.execute(sqlcmd)
        for row in cursor:
            if value != row[2] :
                sqlcmd = "UPDATE '{}' set PARANAME = '{}', PARAVALUE = '{}' where ID = {};".format(self.tglobal, key, value, row[0])
                self.conn.execute(sqlcmd)
            return

        sqlcmd = "INSERT INTO '{}' (PARANAME, PARAVALUE) values ('{}', '{}');".format(self.tglobal, key, value)
        self.conn.execute(sqlcmd)

    def deleteglobaldata(self, key):
        sqlcmd = "delete from '{}' where PARANAME='{}';".format(self.tglobal, key)
        self.conn.execute(sqlcmd)

    def writeglobal(self, globaldata):
        for key, value in self.__defaultvalues.items():
            if key not in globaldata:
                globaldata[key] = value
        for key, value in globaldata.items():
            self.insertglobaldata(key, value)

    def readglobalkey(self, key):
        sqlcmd = "select PARAVALUE from '{}' where PARANAME = '{}';".format(self.tglobal, key)
        logger2.debug('readglobalkey %s' %sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        for row in cursor:
            return str(row[0])
        return ''

    def readglobalkeys(self, key):
        sqlcmd = "select PARANAME, PARAVALUE from '{}' where PARANAME glob '{}';".format(self.tglobal, key)
        logger2.debug('readglobalkeys %s' %sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        result = {}
        for row in cursor:
            result[str(row[0])] = str(row[1])
        return result

    def readglobal(self):
        sqlcmd = "select * from '{}';".format(self.tglobal)
        cursor = self.conn.execute(sqlcmd)
        globaldata = {}
        for row in cursor:
            key = str(row[1])
            value = str(row[2])
            globaldata[key] = value
        logger2.debug('readglobal self.gdata: {}'.format(globaldata))
        return globaldata

    def readglobalsim(self):
        sqlcmd = "select * from '{}';".format(self.tglobal)
        cursor = self.conn.execute(sqlcmd)
        globaldata = {}
        skipkeys = ['real-mon-list', 'etcd-member-list', 'cephfs-create', 'init-rgwpool', 'init-config', 'OSDYmlFile']
        for row in cursor:
            key = str(row[1])
            if key in skipkeys:
                continue
            value = str(row[2])
            globaldata[key] = value
        logger2.debug('readglobal self.gdata: {}'.format(globaldata))
        return globaldata

    def selectbasedata(self, sdbrow, selcols='*'):
        cond = sdbrow.cond()
        if sdbrow.kind == 'asyncp':
           table = self.tasync
        elif sdbrow.kind == 'node':
           table = self.tnode
        else:
            result = "not a right kind:{} for selectbasedata".format(kind)
            raisefail(msg=result, func='selectbasedata')

        sqlcmd = "select {} from {} ".format(selcols, table)
        if cond:
            sqlcmd = sqlcmd + "where {} ".format(cond)
        sqlcmd = sqlcmd + ";"

        logger2.debug('sqlcmd:' + sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        return result

    def selectasync(self, sdbrow, selcols='*'):
        oneresult = self.selectbasedata(sdbrow, selcols)
        result = []
        for row in oneresult:
            dbrow = Asyncdata()
            dbrow.setallvalue(list(row))
            resultdata = dbrow.getvalue('resultdata')
            if resultdata:
                #b64encode
                dbrow.setvalue('resultdata', str(resultdata))
            result.append(dbrow.getallvalue())
        return result

    def selectnode(self, host, selcols='*', form=1):
        sdbrow = Nodedata()
        sdbrow.setvalue('HNAME', host)
        result = self.selectbasedata(sdbrow, selcols)
        if form != 1:
            return result
        for row in result:
            dbrow = Nodedata()
            dbrow.setallvalue(row)
            return dbrow
        return None

    def selectallnode(self, form=1):
        table = self.tnode
        sqlcmd = "select * from {}; ".format(table)
        cursor = self.conn.execute(sqlcmd)
        if form != 1:
            return list(cursor)
        result = []
        for row in cursor:
            dbrow = Nodedata()
            dbrow.setallvalue(row)
            result.append(dbrow)
        return result

    def getbasedataID(self, sdbrow):
        cond = sdbrow.cond()
        if sdbrow.kind == 'asyncp':
           table = self.tasync
        elif sdbrow.kind == 'node':
           table = self.tnode
        else:
            result = "not a right kind:{} for getbasedataID".format(kind)
            raisefail(msg=result, func='getbasedataID')

        sqlcmd = "select {} from {} ".format('ID', table)
        if cond:
            sqlcmd = sqlcmd + "where {} ".format(cond)
        sqlcmd = sqlcmd + ";"

        logger2.debug('sqlcmd:' + sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        return result

    def getasyncID(self, sdbrow):
        return self.getbasedataID(sdbrow)

    def insertbasedata(self, dbrow, commit=True):
        if dbrow.kind == 'asyncp':
           table = self.tasync
        elif dbrow.kind == 'node':
           table = self.tnode
        else:
            result = "not a right kind:{} for insertbasedata".format(kind)
            raisefail(msg=result, func='insertbasedata')
        keystr = dbrow.keystr()
        valuestr = dbrow.valuestr()
        sqlcmd = "INSERT INTO {} ({}) values ({});".format(table, keystr, valuestr)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()

    def insertasync(self, dbrow, commit=True):
        self.insertbasedata(dbrow, commit)
    
    def insertonenode(self, host, svclist, osdnum, commit=True):
        dbrow = Nodedata()
        dbrow.setvalue('HNAME', host)
        dbrow.setvalue('svclist', svclist)
        dbrow.setvalue('osdnum', osdnum)
        self.insertbasedata(dbrow, commit)

    def updatebasedata(self, newrow, condrow, allmode=False, commit=True):
        if newrow.kind == 'asyncp':
           table = self.tasync
           dbrow = Asyncdata(newrow)
        elif newrow.kind == 'node':
           table = self.tnode
           dbrow = Nodedata(newrow)
        else:
            result = "not a right kind:{} for updatebasedata".format(kind)
            raisefail(msg=result, func='updatebasedata')

        if allmode == True:
            updatestr = dbrow.updateall()
        else:
            updatestr = dbrow.update()
        
        if not updatestr:
            logger.warning('Nothing to update for dbrow:{}'.format(dbrow.getallvalue))
            return

        sqlcmd = "UPDATE {} set {} ".format(table, updatestr)
        cond = condrow.cond()
        sqlcmd = sqlcmd + "where {} ".format(cond)
        sqlcmd = sqlcmd + ";"
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()

    def updateasync(self, newrow, condrow, allmode=False, commit=True):
        self.updatebasedata(newrow, condrow, allmode, commit)

    def updatenode(self, newrow, condrow, allmode=False, commit=True):
        self.updatebasedata(newrow, condrow, allmode, commit)

    def deletebasedata(self, dbrow, commit=True):
        if dbrow.kind == 'asyncp':
           table = self.tasync
        elif dbrow.kind == 'node':
           table = self.tnode
        else:
            result = "not a right kind:{} for deletebasedata".format(kind)
            raisefail(msg=result, func='deletebasedata')
        cond = dbrow.cond()
        sqlcmd = "DELETE from {} where {};".format(table, cond)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()

    def deleteasync(self, dbrow, commit=True):
        self.deletebasedata(dbrow, commit)

    def deletenode(self, dbrow, commit=True):
        self.deletebasedata(dbrow, commit)

    def deletenodeID(self, ID, commit=True):
        table = self.tnode
        cond = 'ID=' + str(ID)
        sqlcmd = "DELETE from {} where {};".format(table, cond)
        logger2.debug('sqlcmd:' + sqlcmd)
        self.conn.execute(sqlcmd)
        if commit:
            self.conn.commit()

    def get_asyncdata(self, ID):
        sdbrow = Asyncdata()
        sdbrow.setvalue('ID', ID)
        result = self.selectasync(sdbrow)
        if result:
            return result
        else :
            return None

    def get_asyncglobal(self):
        sdbrow = Asyncdata()
        sdbrow.setvalue('ID', 1)
        result = self.selectasync(sdbrow)
        ID = result[0][1]
        if ID and ID != 'unknown':
            return self.get_asyncdata(ID)
        return None

    def end_asyncdata(self, asyncp, ID, result, status):
        if asyncp:
            msg = 'End the {} process'.format(hcicom.currentcmd)
            logger.info(msg)
            asyncresult = {}
            asyncresult['etime'] = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))

            if status == 'error' and result:
                if isinstance(result, BaseException) :
                    if result.args:
                        msg = result.args
                    else:
                        msg = str(result)
                elif isinstance(result, dict):
                    msg = result
                else:
                    #msg = hcicom.resultform(form=1, msg=str(result), func='exceptresult')
                    msg = result
            else:
                msg = result
            asyncresult['status'] = status
            asyncresult['resultdata'] = json.dumps(msg)
            #asyncresult['resultdata'] = base64.b64encode(json.dumps(msg))

            sdbrow = Asyncdata()
            sdbrow.setvalue('ID', ID)
            asyncdata = Asyncdata()
            asyncdata.setdict(asyncresult)
            self.updateasync(asyncdata, sdbrow)
            hcicom.resultview(result)

    def clear_asyncdataID(self, ID):
        sdbrow = Asyncdata()
        sdbrow.setvalue('ID', ID)
        result = {}
        result['etime'] = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        result['status'] = 'error'
        msg = 'Unfinished asyncp process'
        #result['resultdata'] = base64.b64encode(json.dumps(msg))
        result['resultdata'] = json.dumps(msg)
        asyncdata = Asyncdata()
        asyncdata.setdict(result)
        self.updateasync(asyncdata, sdbrow)

    def asyncstatus(self):
        unasyncdata = self.getperiod_asyncID()

        asyncrun = {'global':'norunning', 'globaldata':(), 'asyncdata':[]}
        listnum = 0
        checknum = 0
        opnum = 0
        clearnum = 0
        for onerow in unasyncdata:
            pid = onerow[1]         #todo
            #if hcicom.isexistproc(pid):
            if hcicom.isexist_hcicephproc(pid):
                if onerow[2] != 'runprocess' and onerow[2] != 'stopcluster' and onerow[2] != 'delcluster':
                    #asyncrun['asyncid'].append((onerow[0], onerow[1], onerow[3]))
                    asyncrun['asyncdata'].append(onerow)
                    if onerow[3] == 'listprocess':
                        listnum += 1
                    elif onerow[3] == 'prepareprocess':
                        checknum += 1
                    elif onerow[3] == 'clearprocess':
                        clearnum += 1
                    else:
                        opnum += 1
                else:
                    asyncrun['global'] = 'running'
                    #asyncrun['globaldata'] = ((onerow[0], onerow[1]), onerow[3])
                    asyncrun['globaldata'] = onerow
            else:
                self.clear_asyncdataID(onerow[0])
        asyncrun['listnum'] = listnum
        asyncrun['checknum'] = checknum
        asyncrun['opnum'] = opnum
        asyncrun['clearnum'] = clearnum
        asyncrun['asyncnum'] = listnum + checknum + opnum + clearnum
        return asyncrun

    def quick_asyncstatus(self, kind):
        unasyncdata = self.getperiod_asyncID()
        for onerow in unasyncdata:
            pid = onerow[1]         #todo
            #if hcicom.isexistproc(pid):
            if hcicom.isexist_hcicephproc(pid):
                if kind == 'asyncp':
                    return 1
                if kind == 'check' and onerow[3] == 'prepareprocess':
                    return 1
                if kind != 'check' and onerow[3] != 'prepareprocess':
                    return 1
            else:
                self.clear_asyncdataID(onerow[0])
        return 0

    def quick_asyncstatusall(self):
        unasyncdata = self.getperiod_asyncID()
        isasync = [0, 0, 0, 0]
        # 0 is check
        # 1 is svc
        # 2 is osd
        # 3 is asyncp
        for onerow in unasyncdata:
            pid = onerow[1]         #todo
            #if hcicom.isexistproc(pid):
            if hcicom.isexist_hcicephproc(pid):
                isasync[3] = 1
                if onerow[3] == 'prepareprocess':
                    isasync[0] = 1
                else:
                    isasync[1] = 1
                    isasync[2] = 1
                if isasync[3] and isasync[0] and isasync[1] and isasync[2]:
                    break
            else:
                self.clear_asyncdataID(onerow[0])
        return isasync

    def getperiod_asyncID(self, ptime=None):
        cond = 'etime is NULL and ID != 1'
        if ptime:
            if ptime.isdigit():
                interval = int(ptime) * 3600
            else:
                timestd = ptime[-1:]
                interval = int(ptime[:-1])
                if timestd == 'd':
                    interval = interval * 60 * 60 * 24
                elif timestd == 'h':    
                    interval = interval * 60 * 60
                elif timestd == 'm':    
                    interval = interval * 60
                elif timestd == 's':    
                    interval = interval
                else:
                    result = "not a right number format for time format"
                    raisefail(msg=result, func='getperiod_asyncID')
            stime = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()-interval))
            cond = cond + ' and stime > ' + stime
        table = self.tasync
        sqlcmd = "select * from {} ".format(table)
        sqlcmd = sqlcmd + "where {} ".format(cond)
        sqlcmd = sqlcmd + ";"

        logger2.debug('sqlcmd:' + sqlcmd)
        cursor = self.conn.execute(sqlcmd)
        result = list(cursor)
        return result

    def checkunlock(self):
        if not hcicom.curlocktype:
            return

        logger.debug("Clear the locktype for {}".format(hcicom.curlocktype))
        dbrows = self.selectID(hcicom.curlocktype[0], hcicom.curlocktype[1])
        for dbrow in dbrows:
            if hcicom.curlocktype[0] == 'osd':
                newrow = OSDRow()
            else:
                newrow = SVCRow()
            newrow.copy(dbrow)
            newrow.Process = None
            newrow.PID = None
            if newrow != dbrow :
                self.update(newrow, dbrow, allmode=True, commit=False)
        self.commit()
        hcicom.curlocktype = ()

    def unlockglobal(self):
        if not hcicom.global_lock:
            return
        logger.debug("Clear the global locktype")
        key = 'lock-global'
        value = ''
        self.insertglobaldata(key, value)
        hcicom.global_lock = False
        self.commit()

    @staticmethod
    def display(result, title=''):
        if result == None:
            logger.warning("Result is empty, we don't to display it")
            return
        logger.info('Result is:')
        if title:
            logger.info('\t' + title)
        for dbrow in result:
            logger.info('\t{}'.format(dbrow.value))

def dbcheckunlock():
    if not hcicom.curlocktype:
        return
    hcidb = sqldb()
    hcidb.opendb(dbname=hcicom.dbname)
    hcidb.checkunlock()
    hcidb.closedb()

def dbunlockglobal():
    if not hcicom.global_lock:
        return
    hcidb = sqldb()
    hcidb.opendb(dbname=hcicom.dbname)
    hcidb.unlockglobal()
    hcidb.closedb()

if  __name__ == "__main__":
    hcidb = sqldb()
    hcidb.opendb("../db/hciceph.db")

    onerow = SVCRow()
    onerow.TYPE = 'ntpclient'
    onerow.HNAME = 'cent72,cent73,cent75'
    result = hcidb.select(onerow)
    result = hcidb.select(onerow, selcols='ID,TYPE,HNAME', order='hname desc')
    hcidb.display(result)

    #result = hcidb.select(mode='svc', selcols='TYPE,HNAME', cond="TYPE='ntpserver'", order='hname desc')
    #for row in result:
    #    print row
    hcidb.closedb()
