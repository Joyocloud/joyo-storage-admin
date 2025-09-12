#!/usr/bin/env python3
import sys, os, uuid, socket
import yaml
import logging
import configparser
from library import hcicom, hcilock, hcisql
from library.hcicom import logger, logger2

class myconf(configparser.ConfigParser):  
    def __init__(self,defaults=None):  
        configparser.ConfigParser.__init__(self,defaults=None)  
    def optionxform(self, optionstr):  
        return optionstr  

class initsystem:
    def __init__(self, dbname=hcicom.dbname):
        self.dbname = dbname
        self.alltempfile = hcilock.alltempfile('v2')
        if not os.path.exists(dbname) :
            self.hcidb = None
        else:
            self.hcidb = hcisql.hcisql()
            if self.hcidb.isinit(dbname):
                self.hcidb.opendb(dbname)

    def close(self):
        pass

    def collectauth(self, colfile):
        try:
            authcmd = "dmidecode -t 4 | grep ID | sort -u | awk -F: '{ print $2 }'"
            (status, output) = hcicom.getstatusoutput(authcmd)
            outlist = output.split('\n')
            outlist2 = []
            for cpuid in outlist:
                outlist2.append(cpuid.strip())
            result = ' '.join(outlist2)

            '''
            mac=uuid.UUID(int = uuid.getnode()).hex[-12:]
            result += ' ' + ":".join([mac[e:e+2] for e in range(0,11,2)])
            myname = socket.getfqdn(socket.gethostname(  ))
            myaddr = socket.gethostbyname(myname)
            result += ' ' + myaddr
            result = result.replace(' ','')
            result = result.replace('.',':')
            result = result.replace(':','')
            '''

            tmpfile = '/tmp/.hcicephtmp'
            if os.path.exists(colfile) :
                os.remove(colfile)

            with open(tmpfile, "w") as f:
                f.write(result)
            authcmd = 'zip -P dPbiFNovm1xH2QT8 -j -q ' + colfile + ' /tmp/.hcicephtmp'
            (status, output) = hcicom.getstatusoutput(authcmd)
            if status:
                hcilock.raisefail(msg=output, func='collectauth')
            os.remove(tmpfile)
            logger.info("Output the auth info file to {}".format(colfile))
        except Exception as err:
            if err.message:
                msg = err.message
            else:
                msg = str(err)
            hcilock.raisefail(msg=msg, func='collectauth')

    def sqlwriteauth(self, authfile):
        try:
            self.hcidb.writeauthfile(authfile)
            self.hcidb.displayauth()
        except Exception as err:
            self.hcidb.restoreauth()
            if err.message:
                msg = err.message
            else:
                msg = str(err)            
            hcilock.raisefail(msg=msg, func='sqlwriteauth')
        except:
            self.hcidb.restoreauth()
            msg = "Bad auth file, we will do nothing"
            hcilock.raisefail(msg=msg, func='sqlwriteauth')

    def authdb(self, authfile):
        if os.path.exists(authfile) :
            self.sqlwriteauth(authfile)
        else:
            msg = "no authfile({}) for writeauth".format(authfile)
            hcilock.raisefail(msg=msg, func='authdb')

    def sqlwrite(self, alldict, use_osd_id):
        logger.info("Start to Initial sqlite DB")
        self.hcidb = hcisql.hcisql()
        self.hcidb.use_osd_id = use_osd_id 
        if 'CLUSTERNAME' not in alldict['global']:
            alldict['global']['CLUSTERNAME'] = 'ceph'
        clustername = alldict['global']['CLUSTERNAME']
        self.hcidb.initdb(clustername, self.dbname)
        self.hcidb.writedb(alldict)
        logger.info("Finish to Initial sqlite DB")

    def update_config(self):
        if not self.hcidb :
            return None

        alldict = {}
        alldict['global'] = {}
        inconf = "/etc/hciceph/hcideploy.conf"
        self.inconfprocess(inconf, alldict)

        globaldata = self.hcidb.readglobal()
        newConfig = {}
        newConfig['global'] = {}
        result = []
        for key, value in alldict['global'].items():
            oldvalue = globaldata[key]
            if value != oldvalue:
                newConfig['global'][key] = value
                result.append({str(key) :  str(oldvalue) + ' ---to--- ' + str(value)})

        if newConfig['global']:
            logger.info("Start to Update sqlite DB")
            self.hcidb.writedb(newConfig)
            logger.info("Finish to Update sqlite DB")
        return result

    def inconfprocess(self, inputfile, alldict):
        logger.info("Read Config file %s" % inputfile)
        logger2.debug("alldict result:{}".format(alldict))
        #cfg = configparser.ConfigParser()
        cfg = myconf()
        cfg.read(inputfile)
        '''
        secs = cfg.sections() 
        print 'sections:', secs 
        opts = cfg.options("global") 
        print 'options:', opts 
        kvs = cfg.items("global") 
        print 'global:', kvs 
        '''
        for key, value in cfg.items("global"):
            if key in alldict['global']:
                continue
            alldict['global'][key] = value
        logger.debug("inconf process alldict: {} \n".format(alldict))
        logger.info("Finish to Anlysis the ini Config File")

    def yamlprocess(self, inputfile):
        logger.info("Read yaml file: %s" % inputfile)
        try:
            with open(inputfile, "rt") as f:
                text = f.read()
        except IOError as err:
            msg = "Read File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='confprocess')

        data = yaml.load(text, Loader=yaml.FullLoader)

        logger.info("Finish to Anlysis the Yaml Config File")
        return data

    def outhosts(self, hostfile):
        logger.info("Start to Output ansible host file : %s" % hostfile)
        try:
            host_list = self.hcidb.readallhosts(mode='list')
            host_list.sort()
            allhost_list = host_list[:]

            with open(hostfile, "w") as f:
                f.write('[all]'+'\n')
                for host in host_list:
                    f.write(host+'\n')
                f.write('\n')

                for hcitype in hcicom.allhcitypes :
                    f.write('['+hcitype+']'+'\n')
                    host_list = self.hcidb.readhosts(hcitype, mode='list')
                    host_list.sort()
                    for host in host_list :
                        f.write(host+'\n')
                    f.write('\n')

            dbhost_rows = self.hcidb.selectallnode()
            dbhost_list = []
            for dbrow in dbhost_rows:
                dbhost_list.append(dbrow.getvalue('HNAME'))

            oldneedisolate = hcicom.needisolate
            hcicom.needisolate = False
            for host in allhost_list:
                if host not in dbhost_list:
                    svclist = self.hcidb.readhost_svc(host)
                    svclist = svclist.replace(',', ' ')
                    osdnum = len(self.hcidb.select_host_osd(host))
                    self.hcidb.insertonenode(host, svclist, osdnum, commit=False)

            for dbrow in dbhost_rows:
                host = dbrow.getvalue('HNAME')
                if host in allhost_list:
                    self.hcidb.updateonehost(host, commit=False)
                else:
                    self.hcidb.deletenode(dbrow, commit=False)
            self.hcidb.commit()
            hcicom.needisolate = oldneedisolate

        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='outhosts')
        except Exception as E:
            msg = "Error read database hosts info:" + str(E)
            hcilock.raisefail(msg=msg, func='outhosts')

        logger.info("Output to ansible hosts file success")

    def outconf(self, conffile):
        logger.info("Start to Output INI file for hcideployctl: %s" % conffile)
        try:
            with open(conffile, "w") as f:
                f.write('[global]\n')
                globaldata = self.hcidb.readglobal()
                for key, value in globaldata.items():
                    f.write(key + '=' + value + '\n')
                f.write('[services]\n')
  
                host_list = self.hcidb.readallhosts(mode='list')
                host_list.sort()
                line = 'ssh-host\t'
                for host in host_list:
                    line = line + host + ' '
                f.write(line + '\n')
           
                for hcitype in hcicom.allhcitypes :
                    if hcitype == 'ntpserver' or hcitype == 'ntpclient' or hcitype == 'ntpoutclient' or hcitype == 'zbxdb':
                        continue
                    rows = self.hcidb.select_svcosd_host(hcitype)
                    logger.debug('outtoini:{} for cols:{}'.format(hcitype, rows))
                    times = 0
                    for row in rows:
                        dbrow = row
                        line = dbrow.getconfline()
                        if hcitype == 'mds' and times == 0 :
                            line = line + ' createfs=true'
                        f.write(line + '\n')
                        times += 1

                    if hcitype == 'etcd':
                        if 'DefaultFile' in globaldata:
                            f.write('init' + '\t\t' + host_list[0] + ' default=' + globaldata['DefaultFile'] + '\n')
                        else:
                            f.write('init' + '\t\t' + host_list[0] + '\n')
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='confprocess')
        logger.info("Output to INI file for hcideployctl success")

    def dumpdblist(self, filename):
        logger.info('Start to dump db to  file : {}'.format(filename))
        try:
            with open(filename, "w") as f:
                globaldict = self.hcidb.readglobal()
                f.write('[global]\n')
                for key, value in globaldict.items():
                    f.write(key + ' = ' + value + '\n')
                f.write('[services]\n')
                for hcitype in hcicom.allhcitypes:
                    if hcitype == 'osd':
                        result = self.hcidb.readosd('all', mode='list')
                    else:
                        result = self.hcidb.readsvc(hcitype, mode='list')
                    for line in result:
                        for col in line[:]:
                            f.write(str(col) + ' ')
                        f.write('\n')
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='dumpdblist')
        logger.info('Finished to dump')

    def dumpdbyaml(self, filename, dumpmode):
        logger.info('Start to dump db to  file : {}'.format(filename))
        alldict_in = {}
        alldict_in['global'] = {}
        inconf = "/etc/hciceph/hcideploy.conf"
        self.inconfprocess(inconf, alldict_in)
        db_global = self.hcidb.readglobal()

        alldict = {}
        alldict['global'] = {}
        skip_list = ['OSDYmlFile', 'YmlFile', 'cephfs-create', 'etcd-member-list', 'init-config', \
                     'init-rgwpool', 'real-mon-list', 'templateversion', 'autorun', \
                     'lock-global']
        for key, value in db_global.items():
            if key in alldict_in['global']:
                continue
            if key in skip_list:
                continue
            alldict['global'][key] = value

        for hcitype in hcicom.allhcitypes :
            if hcitype == 'ntpoutclient' or hcitype == 'zbxdb':
                continue
            elif hcitype == 'osd' :
                result = self.hcidb.readosd('all', mode=dumpmode)
            else:
                result = self.hcidb.readsvc(hcitype, mode=dumpmode)
            alldict.update(result)
        logger2.debug("dump alldict: {} \n".format(alldict))
        try:
            with open(filename, "w") as f:
                #yaml.dump(alldict, f, indent=4, default_flow_style=False)
                keylist = hcicom.allhcitypes[:]
                keylist.insert(0, 'global')
                keylist.remove('osd')
                keylist.append('osd')
                for key in keylist:
                    if key in alldict:
                        outdict = {}
                        outdict[key] = alldict[key]
                        yaml.dump(outdict, f, indent=4, default_flow_style=False)
        except IOError as err:
            msg = "Write File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='dumpdbyaml')
        logger.info('Finished to dump')

    def getalldict(self, infile, mode):
        alldict = {}
        alldict['global'] = {}

        if mode == 'all':
            result = self.yamlprocess(infile)
            alldict.update(result)
            alldict['global']['YmlFile'] = infile
            if 'OSDYmlFile' in alldict['global']:
                data = self.yamlprocess(alldict['global']['OSDYmlFile'])
                alldict['osd'] = data
            #elif os.path.exists('/hciceph/data/configosd.yml'):
            #    data = self.yamlprocess('/hciceph/data/configosd.yml')
            #    alldict['osd'] = data
            logger.debug("alldict result:{}".format(alldict))
            inconf = "/etc/hciceph/hcideploy.conf"
            self.inconfprocess(inconf, alldict)
        elif mode == 'main':
            result = self.yamlprocess(infile)
            alldict.update(result)
            alldict['global']['YmlFile'] = infile
            inconf = "/etc/hciceph/hcideploy.conf"
            self.inconfprocess(inconf, alldict)
        elif mode == 'osd':
            data = self.yamlprocess(infile)
            alldict['osd'] = data
        else:
            msg = "Error mode({}) for initdb".format(mode)
            hcilock.raisefail(msg=msg, func='initdb')

        return alldict

    def initdb(self, infile, mode='all'):
        alldict = self.getalldict(infile, mode=mode)
        #check ssh for hosts
        hosts_set = set()
        for hcitype in hcicom.allhcitypes:
            if hcitype in alldict:
                for host, value in alldict[hcitype].items():
                    hosts_set.add(host)
        if hosts_set:
            hosts_list = list(hosts_set)
            hosts_list.sort()
            self.checkssh(','.join(hosts_list))
        logger.debug("config file is : %s" % infile)
        logger.debug("yaml result for alldict: {} \n".format(alldict))
        self.sqlwrite(alldict, use_osd_id=True)

    def oldinitdb(self, infile, mode='all'):
        alldict = self.getalldict(infile, mode=mode)
        logger.debug("config file is : %s" % infile)
        logger.debug("yaml result for alldict: {} \n".format(alldict))
        self.sqlwrite(alldict, use_osd_id=False)

    def first(self, cluster):
        if os.path.exists(hcicom.dbname):
            logger.warning("It has already first init, we will do nothing")
            return False
        alldict = {}
        alldict['global'] = {}

        if cluster:
            alldict['global']['CLUSTERNAME'] = cluster
        else:
            alldict['global']['CLUSTERNAME'] = "ceph"

        logger.debug("alldict result:{}".format(alldict))
        inconf = "/etc/hciceph/hcideploy.conf"
        self.inconfprocess(inconf, alldict)
        self.sqlwrite(alldict, use_osd_id=False)
        return True

    def checkyml(self, infile):
        try:
            with open(infile, "rt") as f:
                text = f.read()
        except IOError as err:
            msg = "Read File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='checkyml')
        result = yaml.load(text, Loader=yaml.FullLoader)

    def cephdefaults(self, infile):
        try:
            with open(infile, "r") as f:
                while True:
                    line = f.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line or line[0] == '#':
                        continue
                    key, value = line.split(' ', 1)
                    if not value:
                        msg = "File format Error:" + str(err)
                        hcilock.raisefail(msg=msg, func='cephdefaults')

        except IOError as err:
            msg = "Read File Error:" + str(err)
            hcilock.raisefail(msg=msg, func='cephdefaults')

    def checkssh(self, hosts):
        from library import sshfunc
        port = 22
        username = 'root'
        filename = self.alltempfile.sshpasstemp
        result = {}
        for host in hosts.split(','):
            logger.info('Check Host %s for SSH Login no password' % host)
            oneresult = sshfunc.sshconnect(host, port, username, filename)
            hcicom.mergeresult(result, oneresult)
            if hcicom.runincmdmode:
                logger.info('Check Host %s for SSH Login no password : OK' % host)
        return result

    def setupssh(self, host, password):
        from library import sshfunc
        port = 22
        username = 'root'
        filename = self.alltempfile.sshpasstemp
        result = sshfunc.sshconnect2(host, port, username, password, filename)
        return result

def sqlread():
    logger.debug('Start to Run sqlread')
    hcidb = hcisql.hcisql()
    hcidb.opendb("../db/hciceph.db")
    result = hcidb.readnodes()
    result = hcidb.readnodes(mode='dict')
    result = hcidb.readnodes(mode='dump')
    hcidb.closedb()
    logger.debug('Finished to Run sqlread')
    return result

def sqlread2():
    logger.debug('Start to Run sqlread')
    hcidb = hcisql.hcisql()
    hcidb.opendb("../db/hciceph.db")
    result = hcidb.readnodes(mode='dict')
    hcidb.closedb()
    logger.debug('Finished to Run sqlread')
    return result

def sqlread3():
    logger.debug('Start to Run sqlread')
    hcidb = hcisql.hcisql()
    hcidb.opendb("../db/hciceph.db")
    result = hcidb.readnodes(mode='dump')
    result['global'] = hcidb.readglobal()
    hcidb.closedb()
    logger.debug('Finished to Run sqlread')
    return result

def dumpdict(filename, rdict):
    logger.debug('Start to Run dumpxml')
    logger2.debug("dumpdict: {} \n".format(rdict))
    try:
        with open(filename, "w") as f:
            yaml.dump(rdict, f)
    except IOError as err:
        msg = "Write File Error:" + str(err)
        hcilock.raisefail(msg=msg, func='dumpdict')
    logger.debug('Finished to Run dumpxml')


def main(argv):
    filename = "dumpcon.yml"
    dumpdb(filename)
    sqlread()
    rdict = sqlread3()
    filename = "dumpcon2.yml"
    dumpdict(filename, rdict)

if __name__ == "__main__":
   main(sys.argv[1:])

