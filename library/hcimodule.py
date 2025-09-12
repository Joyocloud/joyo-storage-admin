#!/usr/bin/env python3
import os, sys, time
import logging
from library import hcicom, hcilock, hciinit, hcicheck, hcicluster, hcisql, hcidash
from library.hcicom import logger, logger2
import traceback
import threading
import signal

def goodresult(result):
    realresult = {'Success': result}
    if hcicom.runincmdmode:
        return realresult, 0
    else:
        return realresult, 200

def errorresult(result):
    logger.error(result)
    realresult = {'Fail': result}
    if hcicom.runincmdmode:
        return realresult, 1
    else:
        return realresult, 400

def exceptresult(result):
    hcilock.checkunlock()
    hcilock.unlockglobal()

    funcname = sys._getframe().f_code.co_name

    if hcicom.runincmdmode and hcicom.debugmode:
            traceback.print_exc()

    if not result:
        realresult = hcicom.resultform(form=1, msg='No info', func=funcname)
        return errorresult(realresult)

    if isinstance(result, BaseException) :
        if result.args:
            realresult = result.args
        else:
            realresult = str(result)
        #realresult = hcicom.resultform(form=1, msg=realresult, func=funcname)
    elif isinstance(result, dict):
        realresult = result
    else:
        realresult = hcicom.resultform(form=1, msg=str(result), func=funcname)
    return errorresult(realresult)

def getkwargs(mode, func, args):
    kwargs = {}
    kwargs['opmode'] = mode
    kwargs['func'] = func
    kwargs['ID'] = None
    if mode == 'init':
        kwargs['subcmd'] = args.subcmd
        kwargs['infile'] = args.infile
        kwargs['mode'] = args.mode
        kwargs['authfile'] = args.authfile
        kwargs['outfile'] = args.outfile
        kwargs['dumpmode'] = args.dumpmode
        kwargs['servers'] = args.servers
        kwargs['password'] = args.password
        kwargs['cluster'] = args.cluster
    elif mode == 'prepare':
        kwargs['subcmd'] = args.subcmd
        kwargs['servers'] = args.servers
        kwargs['password'] = args.password
        kwargs['asyncp'] = args.asyncp
    elif mode == 'db':
        kwargs['subcmd'] = args.subcmd
        kwargs['subcmd2'] = args.subcmd2
        kwargs['servers'] = args.servers
        kwargs['number'] = args.number
        kwargs['addon'] = args.addon
        kwargs['infile'] = args.infile
    elif mode == 'probe':
        kwargs['subcmd'] = args.subcmd
        kwargs['servers'] = args.servers
        kwargs['number'] = args.number
        kwargs['addon'] = args.addon
        kwargs['concise'] = args.concise
        if args.updatedb == 'True' or args.updatedb == True:
            kwargs['update'] = True
        else:
            kwargs['update'] = False
    elif mode == 'logs':
        kwargs['subcmd'] = args.subcmd
        kwargs['servers'] = args.servers
        kwargs['number'] = args.number
        kwargs['addon'] = args.addon
        kwargs['follow'] = args.follow
        #if args.linenum:
        #    kwargs['linenum'] = args.linenum
        #else:
        #    kwargs['linenum'] = 100
        kwargs['linenum'] = 10000
    elif mode == 'listact' or mode == 'start' or mode == 'stop' or \
         mode == 'delete' or mode == 'restart' or mode == 'rebuild':
        kwargs['subcmd'] = args.subcmd
        kwargs['servers'] = args.servers
        kwargs['number'] = args.number
        kwargs['addon'] = args.addon
        kwargs['asyncp'] = args.asyncp
    elif mode == 'clear':
        kwargs['subcmd'] = args.subcmd
        kwargs['servers'] = args.servers
        kwargs['addon'] = args.addon
        kwargs['asyncp'] = args.asyncp
        kwargs['number'] = args.number
        kwargs['mode'] = args.mode
        kwargs['level'] = args.level
    elif mode == 'run':
        kwargs['skip'] = args.skip
        kwargs['asyncp'] = args.asyncp
    elif mode == 'stopcluster':
        kwargs['quick'] = args.quick
        kwargs['asyncp'] = args.asyncp
    elif mode == 'delcluster':
        kwargs['quick'] = args.quick
        kwargs['forcedel'] = args.force
        kwargs['zaposd'] = args.zaposd
        kwargs['cleardb'] = args.cleardb
        kwargs['asyncp'] = args.asyncp
        kwargs['rmosdnum'] = None
        kwargs['alldata'] = args.alldata
    elif mode == 'tools':
        kwargs['subcmd'] = args.subcmd
        kwargs['servers'] = args.servers
        kwargs['number'] = args.number
        kwargs['infile'] = args.infile
    elif mode == 'dash':
        kwargs['subcmd'] = args.subcmd
        kwargs['user'] = args.user
        kwargs['passwd'] = args.passwd
        kwargs['view'] = args.view
        kwargs['force'] = args.force
        kwargs['server'] = args.server

    if mode == 'listact':
        kwargs['image'] = args.image

    if mode == 'stop' or mode == 'delete' or mode == 'restart' or mode == 'rebuild':
        kwargs['quick'] = args.quick
    if mode == 'delete' or mode == 'rebuild':
        kwargs['forcedel'] = args.force
        kwargs['zaposd'] = args.zaposd
    if mode == 'delete':
        kwargs['rmosdnum'] = args.rmosdnum

    if mode != 'run' and mode != 'stopcluster' and mode != 'delcluster':
        hcicom.currentcmd = mode + '/' + args.subcmd

    return kwargs

def __initprocess(**args):
    try:
        hcicom.needisolate = False
        hinit = hciinit.initsystem()
        form = 1

        if args['subcmd'] == 'checkssh':
            if args['servers']:
                result = hinit.checkssh(args['servers'])
            else:
                msg = "checkssh in init, should have a servers parameter"
                hcilock.raisefail(msg=msg, func='initprocess')
        elif args['subcmd'] == 'setssh':
            if args['servers'] and args['password']:
                result = hinit.setupssh(args['servers'], args['password'])
            else:
                result = {'msg': "Error Parameter for setssh", 'function': 'checkprocess', 'host': args['servers']}
                return errorresult(result)
        elif args['subcmd'] == 'initdb':
            if args['mode'] == 'osd' and (not args['infile'] or args['infile'] == '/hciceph/data/config.yml'):
                msg = "initdb for mode=osd, you should specify infile args"
                hcilock.raisefail(msg=msg, func='initprocess')
            hinit.initdb(args['infile'], args['mode'])
            if args['mode'] == 'all' and args['authfile'] and os.path.exists(args['authfile']):
                hinit.authdb(args['authfile'])

            cluster = hcicluster.hcicluster()
            cluster.backupdb_to_etcd()

            hostfile = '/etc/ansible/hosts'
            hinit.outhosts(hostfile)
            msg = 'Finish to initdb'
        elif args['subcmd'] == 'oldinitdb':
            if args['mode'] == 'osd' and (not args['infile'] or args['infile'] == '/hciceph/data/config.yml'):
                msg = "initdb for mode=osd, you should specify infile args"
                hcilock.raisefail(msg=msg, func='initprocess')
            hinit.oldinitdb(args['infile'], args['mode'])
            if args['mode'] == 'all' and args['authfile'] and os.path.exists(args['authfile']):
                hinit.authdb(args['authfile'])

            cluster = hcicluster.hcicluster()
            cluster.backupdb_to_etcd()

            hostfile = '/etc/ansible/hosts'
            hinit.outhosts(hostfile)
            msg = 'Finish to initdb'

        elif args['subcmd'] == 'first':
            status = hinit.first(args['cluster'])
            if status:
                msg = 'Finish to first init'
            else:
                msg = 'It has already first init, we wll do nothing'

        elif args['subcmd'] == 'checkyml':
            hinit.checkyml(args['infile'])
            msg = 'Finish to check fileformat'
        elif args['subcmd'] == 'cephdefaults':
            hinit.cephdefaults(args['infile'])
            msg = 'Finish to check fileformat'
        elif args['subcmd'] == 'outhost':
            if args['outfile']:
                hostfile = args['outfile']
            else:
                hostfile = '/etc/ansible/hosts'
            hinit.outhosts(hostfile)
            msg = 'Output to ansible hosts: {}'.format(hostfile)
        elif args['subcmd'] == 'collectauth':
            if args['outfile']:
                colfile = args['outfile']
            else:
                colfile = '/hciceph/data/hcicephauth.in'
            hinit.collectauth(colfile)
            msg = 'Output to auth info file: {}'.format(colfile)
        elif args['subcmd'] == 'writeauth':
            if args['outfile']:
                msg = "writeauth operation is only accept --authfile parameter"
                result = {'msg': msg, 'function': 'initprocess'}
                return errorresult(result)
            if args['infile'] and args['infile'] != '/hciceph/data/config.yml':
                msg = "writeauth operation is only accept --authfile parameter"
                result = {'msg': msg, 'function': 'initprocess'}
                return errorresult(result)
            hinit.authdb(args['authfile'])
            msg = 'import authdata to database'
        elif args['subcmd'] == 'dumpdb':
            if not checkdatabase():
                msg = "No database, we will do nothing"
                result = hcicom.resultform(form=1, msg=msg, func="initprocess")
                return errorresult(result)
            if args['outfile']:
                dumpfile = args['outfile']
            else:
                (filepath,tempfilename) = os.path.split(args['infile']);
                (shortname,extension) = os.path.splitext(tempfilename);
                dumpfile = filepath + '/' + shortname + '.dump'
            if args['dumpmode'] == 'list':
                hinit.dumpdblist(dumpfile)
            elif args['dumpmode'] == 'yaml' or args['dumpmode'] == 'dict':
                hinit.dumpdbyaml(dumpfile, args['dumpmode'])
            msg = 'dumpdb to file {}'.format(dumpfile)
        elif args['subcmd'] == 'update-config':
            result = hinit.update_config()
            if result == None:
                msg = "Not Database, you should initdb first"
            elif result == []:
                msg = "All config in database is same with local config"
            else:
                form = 6
                msg = result
        else:
            hinit.close()
            msg = "No subcmd({}) for init".format(args['subcmd'])
            result = hcicom.resultform(form=1, msg=msg, func=args['func'])
            return errorresult(result)
        hinit.close()
        if args['subcmd'] != 'checkssh' and args['subcmd'] != 'setssh':
            result = hcicom.resultform(form=form, msg=msg, func=args['func'])
        return goodresult(result)
    except Exception as E:
        if args['subcmd'] == 'checkyml' or args['subcmd'] == 'cephdefaults':
            msg = 'invalid fileformat for this import file'
            return exceptresult(msg)
        else:
            return exceptresult(E)
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        return exceptresult(result)

def initprocess(args):
    opmode = 'init'
    func = opmode + 'process'
    kwargs = getkwargs(opmode, func, args)
    result = __initprocess(**kwargs)
    return result

def chkcontinue(result, oneresult):
    if oneresult:
        result.append(oneresult)
        for cmd, cmdvalues in oneresult.items():
            if not isinstance(cmdvalues, dict):
                continue
            for hostvalue in cmdvalues:
                if not isinstance(hostvalue, dict):
                    hcicom.raisefail(result)
                if hostvalue['host'] == 'netinfo':
                    continue
                if hostvalue['state'] == 'Fail':
                    hcicom.raisefail(result)

def __checkprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()
    try:
        hcicom.currentcmd = args['opmode'] + '/' + args['subcmd']
        hcheck = hcicheck.check(hcidb)
        result = []
        if args['subcmd'] == 'all':
            oneresult = hcheck.checkssh()
            chkcontinue(result, oneresult)
            hcheck.checkhostinfo()
            oneresult = hcheck.checknetwork()
            chkcontinue(result, oneresult)
            oneresult = hcheck.checkdocker()
            chkcontinue(result, oneresult)
            oneresult = hcheck.checkpython()
            chkcontinue(result, oneresult)
            oneresult = hcheck.checkimage()
            chkcontinue(result, oneresult)
            host_list = hcidb.readallhosts(mode = 'list')
            hosts = ','.join(host_list)
            hcidb.updatehost_onecol(hosts, 'status', 'OK', commit=False)
            curtime = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
            hcidb.updatehost_onecol(hosts, 'stime', curtime, commit=False)
            hcidb.commit()
        elif args['subcmd'] == 'hosts':
            if args['servers']:
                oneresult = hcheck.checkonessh(args['servers'])
                chkcontinue(result, oneresult)
                oneresult = hcheck.checkonenetwork(args['servers'])
                chkcontinue(result, oneresult)
                oneresult = hcheck.checkonehostinfo(args['servers'])
                chkcontinue(result, oneresult)
                oneresult = hcheck.checkonedocker(args['servers'])
                chkcontinue(result, oneresult)
                oneresult = hcheck.checkonepython(args['servers'])
                chkcontinue(result, oneresult)
                oneresult = hcheck.checkoneimage(args['servers'])
                chkcontinue(result, oneresult)
                hcidb.updatehost_onecol(args['servers'], 'status', 'OK', commit=False)
                curtime = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
                hcidb.updatehost_onecol(args['servers'], 'stime', curtime, commit=False)
                hcidb.commit()
            else:
                result = {'msg': 'need hostname, we stop to run', 'function': 'checkprocess'}
                return errorresult(result)
        elif args['subcmd'] == 'checkssh':
            if args['servers']:
                result = hcheck.checkonessh(args['servers'])
            else:
                result = hcheck.checkssh()
        elif args['subcmd'] == 'setssh':
            if args['servers'] and args['password']:
                result = hcheck.setuponessh(args['servers'], args['password'])
            else:
                result = {'msg': "Error Parameter for setssh", 'function': 'checkprocess', 'host': args['servers']}
                return errorresult(result)
        elif args['subcmd'] == 'checknet':
            if args['servers']:
                hcheck.checkonehostinfo(args['servers'])
                result = hcheck.checkonenetwork(args['servers'])
            else:
                hcheck.checkhostinfo()
                result = hcheck.checknetwork()
        elif args['subcmd'] == 'hostinfo':
            if args['servers']:
                result = hcheck.checkonehostinfo(args['servers'])
            else:
                result = hcheck.checkhostinfo()
        elif args['subcmd'] == 'checkdocker':
            if args['servers']:
                result = hcheck.checkonedocker(args['servers'])
            else:
                result = hcheck.checkdocker()
        elif args['subcmd'] == 'checkpython':
            if args['servers']:
                result = hcheck.checkonepython(args['servers'])
            else:
                result = hcheck.checkpython()
        elif args['subcmd'] == 'checkimage':
            if args['servers']:
                result = hcheck.checkoneimage(args['servers'])
            else:
                result = hcheck.checkimage()
        elif args['subcmd'] == 'hostsysinfo':
            if args['servers']:
                result = hcheck.checkonehostsysinfo(args['servers'], False)
            else:
                result = hcheck.checkhostsysinfo()
        elif args['subcmd'] == 'hostdiskinfo':
            if args['servers']:
                result = hcheck.checkonehostdiskinfo(args['servers'], False)
            else:
                result = hcheck.checkhostdiskinfo()

        hcheck.close()
        if args['subcmd'] == 'all' or args['subcmd'] == 'hosts':
            result = hcicom.resultform(form=3, msg=result, func=args['func'])
        else:
            result = hcicom.resultform(form=2, msg=result, func=args['func'])
        result = goodresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        if args['subcmd'] == 'hosts' and args['servers']:
            hcidb.updatehost_onecol(args['servers'], 'status', 'ERROR', commit=False)
            curtime = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
            hcidb.updatehost_onecol(args['servers'], 'stime', curtime, commit=False)
            hcidb.commit()

        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        if args['subcmd'] == 'hosts' and args['servers']:
            hcidb.updatehost_onecol(args['servers'], 'status', 'ERROR', commit=False)
            curtime = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
            hcidb.updatehost_onecol(args['servers'], 'stime', curtime, commit=False)
            hcidb.commit()

        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

PID2 = 0
def __process_thread(**kwargs):
    global PID2
    rpipe, wpipe = os.pipe()
    pid = os.fork()
    if pid == 0:
        pid2 = os.fork()
        if pid2 == 0:
            if kwargs['opmode'] == 'prepare':
                result = __checkprocess(**kwargs)
            elif kwargs['opmode'] == 'listact':
                result = __listprocess(**kwargs)
            elif kwargs['opmode'] == 'start':
                result = __startprocess(**kwargs)
            elif kwargs['opmode'] == 'stop':
                result = __stopprocess(**kwargs)
            elif kwargs['opmode'] == 'restart':
                result = __restartprocess(**kwargs)
            elif kwargs['opmode'] == 'delete':
                result = __deleteprocess(**kwargs)
            elif kwargs['opmode'] == 'rebuild':
                result = __rebuildprocess(**kwargs)
            elif kwargs['opmode'] == 'clear':
                result = __clearprocess(**kwargs)
            elif kwargs['opmode'] == 'run':
                result = __runprocess(**kwargs)
            elif kwargs['opmode'] == 'stopcluster':
                result = __stopcluster(**kwargs)
            elif kwargs['opmode'] == 'delcluster':
                result = __delcluster(**kwargs)
            else:
                result = None
            return result
        os.write(wpipe, bytes(str(pid2), 'UTF-8'))
        os.close(wpipe)
    else:
        os.close(wpipe)
        pid2 = os.read(rpipe, 32)
        os.close(rpipe)
        PID2 = int(pid2)
        os.wait()

def checkprocess(args):
    global PID2
    opmode = 'prepare'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcheck', 1)
        return goodresult(result)
    else:
        result = __checkprocess(**kwargs)
        return result

def clusterargs(**args):
    opmode = args['opmode']
    subcmd = None
    if 'subcmd' in args:
        subcmd = args['subcmd']

    kwargs = {}
    if opmode == 'db':
        if subcmd == 'list':
            opmode = 'listdb'
        # subcmd == 'getID'
        subcmd = args['subcmd2']

    if subcmd == 'hosts' or subcmd == 'osdnum' or subcmd == 'svcid' or subcmd == 'osdid' or subcmd == 'id' or \
       subcmd == 'svc' or subcmd == 'all' or subcmd == 'atuh' or subcmd == 'lock' or subcmd == 'isglobal' or \
       subcmd == 'asyncdata' or subcmd == 'asyncglobal' or subcmd == 'unasyncdata' or subcmd == 'asyncstatus' or \
       subcmd == 'refreshinfo':
        operate = opmode + '_' + subcmd
        kwargs['cmdtypes'] = None
    elif subcmd == 'rdisk':
        operate = 'listdisk'
    elif subcmd == 'rdiskid':
        operate = 'listdisk_id'
    elif subcmd == 'rdisknum':
        operate = 'listdisk_num'
    elif subcmd == 'rdiskhosts':
        operate = 'listdisk_hosts'
    elif subcmd:
        operate = opmode
        kwargs['cmdtypes'] = subcmd
    else:
        operate = opmode

    for key, value in args.items():
        realkey = None
        if key == 'subcmd' or key == 'opmode' or key == 'ID' or key == 'func' or key == 'subcmd2' :
            continue
        elif key == 'servers':
            realkey = 'hosts'
        elif key == 'addon':
            realkey = 'parameters'
        elif key == 'number':
            if subcmd == 'osdnum' or  subcmd == 'rdisknum':
                realkey = 'osdnums'
            elif subcmd == 'svcid' or subcmd == 'osdid' or subcmd == 'id' or  subcmd == 'rdiskid':
                realkey = 'IDs'
            else:
                continue
        else:
            realkey = key
        kwargs[realkey] = value
    
    if subcmd:
        if 'oldopmode' in kwargs:
            hcicom.currentcmd = kwargs['oldopmode'] + '/' + subcmd
        else:
            hcicom.currentcmd = opmode + '/' + subcmd

    return operate, kwargs

def getform(opmode, subcmd):
    if opmode == 'db' :
        if subcmd == 'list':
            form = 4
        elif subcmd == 'get':
            form = 6
        elif subcmd == 'set' or subcmd == 'setmin':
            form = 7
        elif subcmd == 'getID':
            form = 1
        elif subcmd == 'add' or subcmd == 'del':
            form = 3
        elif subcmd == 'addimport' or subcmd == 'delimport':
            form = 1
        elif subcmd == 'isolate':
            form = 7
        elif subcmd == 'delisolate':
            form = 1
        elif subcmd == 'node':
            form = 5
    elif opmode == 'listact':
        if subcmd == 'auth' or subcmd == 'lock':
            form = 7
        elif subcmd == 'asyncdata' or subcmd == 'asyncglobal' or subcmd == 'unasyncdata':
            form = 5
        elif subcmd == 'isglobal':
            form = 7
        else:
            form = 4
    elif opmode == 'start' or opmode == 'stop'  or opmode == 'delete':
        if subcmd == 'initetcd':
            form = 1
        else:
            form = 4
    else:
        form = 1

    return form

def checkdatabase():
    if not os.path.exists(hcicom.dbname) :
        return False
    else:
        size = os.path.getsize(hcicom.dbname)
        if size == 0:
            return False
    return True

def __dbprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()
    try:
        hcicom.needisolate = False

        operate, kwargs = clusterargs(**args)
        form = getform(args['opmode'], args['subcmd'])

        cluster = hcicluster.hcicluster(hcidb)
        if args['subcmd'] == 'list':
            if args['subcmd2'] == 'id':
                svcids, osdids = hcicom.changeIDs(IDs=args['number'])
                result = []
                if svcids:
                    oneresult = cluster.dboperation('listdb_svcid', **kwargs)
                    if oneresult:
                        result.extend(oneresult)
                if osdids:
                    oneresult = cluster.dboperation('listdb_osdid', **kwargs)
                    if oneresult:
                        result.extend(oneresult)
            else:
                # args['subcmd2'] == hosts, osdnum, svcid, osdid, svc, all
                result = cluster.dboperation(operate, **kwargs)
            result = hcicluster.hcicluster.DBtoResultForm(result)
        elif args['subcmd'] == 'set':
            result = cluster.setconfdb(args['addon'])
        elif args['subcmd'] == 'get':
            result = cluster.getconfdb(args['addon'])
        elif args['subcmd'] == 'setmin':
            result = cluster.setconfmin(args['addon'])
        elif args['subcmd'] == 'getID':
            operate = 'getID'
            result = cluster.dboperation(operate, **kwargs)
        elif args['subcmd'] == 'isolate':
            result, form = cluster.isolatehosts(args['subcmd2'], args['servers'])
        elif args['subcmd'] == 'delisolate':
            result= cluster.delisolatedata(args['subcmd2'], args['servers'])
        elif args['subcmd'] == 'add':
            result, form = cluster.adddb(args['subcmd2'], args['servers'], args['addon'])
        elif args['subcmd'] == 'del':
            if args['subcmd2'] == 'svcid' or args['subcmd2'] == 'osdid':
                result, form = cluster.deldbid(args['subcmd2'], args['number'])
                args['func'] = 'deldb'
            else:
                result, form = cluster.deldb(args['subcmd2'], args['servers'], args['addon'])
        elif args['subcmd'] == 'addimport':
            result = cluster.addfile(args['infile'])
        elif args['subcmd'] == 'delimport':
            result = cluster.delfile(args['infile'])
        elif args['subcmd'] == 'node':
            result = cluster.nodedbop(args['subcmd2'], args['servers'])
        cluster.close()
        hcidb.closedb()

        #this is special key
        if args['addon'] == 'autorun':
            return result, 0

        result = hcicom.resultform(form=form, msg=result, func=args['func'])
        return goodresult(result)
    except Exception as E:
        hcidb.closedb()
        return exceptresult(E)
    except:
        hcidb.closedb()
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        return exceptresult(result)

def firstpage():
    #typeslist = ['ntpserver', 'ntpclient', 'etcd', 'mon', 'mds', 'rgw', 'zbxserver', 'zbxclient', 'nfs', 'client', 'osd', 'all']
    #typeslist = hcicom.allsvcviewtypes[:]

    typeslist = getsvclist(mode='view')
    typeslist.append('osd')
    typeslist.append('all')

    svckeylist = ['running', 'exited', 'other', 'all']
    osdkeylist = ['running', 'Health OK', 'exited', 'Health Error', 'other', 'Node Num', 'all']
    allstatus = {}
    for onetype in typeslist:
        allstatus[onetype] = {}
        if onetype != 'osd':
            keylist = svckeylist
        else:
            keylist = osdkeylist
        for key in keylist:
            allstatus[onetype][key] = 0

    osdnodes = {}

    if checkdatabase():
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        results = hcidb.selectall()
        hcidb.closedb()
        for dbrow in results:
            if dbrow.TYPE in typeslist:
                if dbrow.STATE == 'running' or dbrow.STATE == 'exited':
                    allstatus[dbrow.TYPE][dbrow.STATE] += 1
                    allstatus['all'][dbrow.STATE] += 1
                else:
                    allstatus[dbrow.TYPE]['other'] += 1
                    allstatus['all']['other'] += 1
                allstatus[dbrow.TYPE]['all'] += 1
                allstatus['all']['all'] += 1
            if dbrow.TYPE == 'osd':
                if dbrow.HNAME in osdnodes:
                    osdnodes[dbrow.HNAME] += 1
                else:
                    osdnodes[dbrow.HNAME] = 1
                if dbrow.OSDSTATE == 'good':
                    allstatus[dbrow.TYPE]['Health OK'] += 1
                else:
                    allstatus[dbrow.TYPE]['Health Error'] += 1
        osdnodes_num = len(list(osdnodes.keys()))
        allstatus['osd']['Node Num'] = osdnodes_num
        allstatus['osd']['nodesinfo'] = osdnodes

    orderstatus = []
    for onetype in typeslist:
        valuestatus = []
        if onetype == 'osd':
            keylist = osdkeylist
        else:
            keylist = svckeylist
        for key in keylist:
            valuestatus.append({key: allstatus[onetype][key]})
        if allstatus['all']['all'] == 0 or allstatus[onetype]['all'] > 0:
            orderstatus.append({onetype: valuestatus})
    return orderstatus

def dbprocess(args):
    opmode = 'db'
    func = opmode + 'process'
    if args.subcmd == 'list' and args.subcmd2 == 'status':
        result = firstpage()
        result = hcicom.resultform(form=6, msg=result, func=func)
        return goodresult(result)

    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)

    result = __dbprocess(**kwargs)
    return result

def __listprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    try:
        operate, kwargs = clusterargs(**args)
        form = getform(args['opmode'], args['subcmd'])

        cluster = hcicluster.hcicluster(hcidb)
        if args['subcmd'] == 'id':
            svcids, osdids = hcicom.changeIDs(IDs=args['number'])
            result = []
            if svcids:
                oneresult = cluster.operation('listact_svcid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
            if osdids:
                oneresult = cluster.operation('listact_osdid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
        elif args['subcmd'] == 'auth':
            cluster.readauth()
            result = cluster.displayauth()
        elif args['subcmd'] == 'lock':
            result = hcilock.getlockall()
        elif args['subcmd'] == 'isglobal':
            result = hcilock.getlockall()
            result = result['global']
            if result:
                result = {'isglobal':True, 'pid':result}
            else:
                result = {'isglobal':False}
        elif args['subcmd'] == 'asyncdata':
            result = hcidb.get_asyncdata(args['number'])
        elif args['subcmd'] == 'asyncstatus':
            result = hcidb.asyncstatus()
            form = 4
        elif args['subcmd'] == 'refreshinfo':
            result = hcilock.refreshinfo(args['addon'], hcidb)
            form = 1
        elif args['subcmd'] == 'unasyncdata':
            result = hcidb.getperiod_asyncID(args['number'])
            if result:
                form = 5
            else:
                form = 1
                result = 'no asyncdata is unfinished'
        elif args['subcmd'] == 'asyncglobal':
            result = hcidb.get_asyncglobal()
            if not result:
                form = 1
                result = 'No global ayncdata'
        else:
            result = cluster.operation(operate, **kwargs)
        cluster.close()
        if args['subcmd'] != 'auth' and args['subcmd'] != 'lock' and args['subcmd'] != 'isglobal' and \
           args['subcmd'] != 'asyncdata' and args['subcmd'] != 'asyncglobal' and args['subcmd'] != 'unasyncdata' and \
           args['subcmd'] != 'asyncstatus' and args['subcmd'] != 'refreshinfo' and args['subcmd'] != 'rdisk' and \
           args['subcmd'] != 'rdiskid' and args['subcmd'] != 'rdisknum' and args['subcmd'] != 'rdiskhosts':
            result = hcicluster.hcicluster.DBtoResultForm(result)
        if form != 10:
            result = hcicom.resultform(form=form, msg=result, func=args['func'])
        result = goodresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def listprocess(args):
    global PID2
    opmode = 'listact'
    func = 'listprocess'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)

    if kwargs['subcmd'] == 'refreshinfo':
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        form = 4
        result = hcilock.refreshinfo(kwargs['addon'], hcidb)
        result = hcicom.resultform(form=form, msg=result, func=kwargs['func'])
        result = goodresult(result)
        hcidb.closedb()
        return result

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)
    else:
        result = __listprocess(**kwargs)
        return result

def __probeprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    try:
        operate, kwargs = clusterargs(**args)
        form = 6
        cluster = hcicluster.hcicluster(hcidb)
        if args['subcmd'] == 'cluster-health' or args['subcmd'] == 'osdtree' or args['subcmd'] == 'etcd-health' or \
           args['subcmd'] == 'diskinfo':
            result = cluster.getclusterstatus(args['subcmd'])
            cluster.close()
            hcidb.closedb()
            return result, 200
        elif args['subcmd'] == 'svcurl':
            result = cluster.getmiscinfo(args['subcmd'], args['concise'])
        else:
            result = cluster.operation(operate, **kwargs)
            cluster.close()
            hcidb.closedb()

        if result:
            if kwargs['concise'] and args['subcmd'] != 'svcurl':
                return result, 200
            else:
                result = hcicom.resultform(form=form, msg=result, func=args['func'])
                result = goodresult(result)
        else:
            msg = "Empty data for process"
            result = hcicom.resultform(form=1, msg=msg)
            result = errorresult(result)
        return result
    except Exception as E:
        hcidb.closedb()
        result = exceptresult(E)
        return result
    except:
        hcidb.closedb()
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        return result

def probeprocess(args):
    opmode = 'probe'
    func = 'probeprocess'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)
    kwargs = getkwargs(opmode, func, args)
    result = __probeprocess(**kwargs)
    return result

import subprocess
def viewlogs(**kwargs):
    if kwargs['follow']:
        command='busybox tail -f -n ' + str(kwargs['linenum']) + ' ' + hcicom.logfile
        #command='tail -f -n ' + str(kwargs['linenum']) + ' ' + hcicom.logfile
        popen=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=True)
        while True:
            line=popen.stdout.readline().strip()
            popen.poll()
            if not line:
                time.sleep(0.01)
            else:
                print(line)
    else:
        file = open(hcicom.logfile)
        result = file.read()
        return result

def viewlogsapi(**kwargs):
    if kwargs['follow']:
        command='busybox tail -f -n ' + str(kwargs['linenum']) + ' ' + hcicom.logfile
        #command='tail -f -n ' + str(kwargs['linenum']) + ' ' + hcicom.logfile
        popen=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=True)
        while True:
            line=popen.stdout.readline().strip()
            popen.poll()
            if not line:
                time.sleep(0.01)
                continue
            yield line + '\n'
    else:
        file = open(hcicom.logfile)
        result = file.read()
        yield result

def testapi():
    command = 'docker logs -f hciceph-mon'
    popen=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,shell=True)
    while True:
        line=popen.stdout.readline().strip()
        yield line+'\n'

def __logsprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    try:
        operate, kwargs = clusterargs(**args)
        form = 10

        cluster = hcicluster.hcicluster(hcidb)
        if args['subcmd'] == 'id':
            svcids, osdids = hcicom.changeIDs(IDs=args['number'])
            if svcids and osdids:
                msg = "list logs only support one ID for operate {}".format(operate)
                hcilock.raisefail(msg=msg, func='operation')
            if svcids:
                result = cluster.operation('logs_svcid', **kwargs)
            if osdids:
                result = cluster.operation('logs_osdid', **kwargs)
        elif args['subcmd'] == 'hcilog':
            if hcicom.runincmdmode or not args['follow']:
                result = viewlogs(**kwargs)
            else:
                result = viewlogsapi(**kwargs)
        else:
            # args['subcmd'] == hosts,osdnum,svcid,osdid,logs,svc,all
            result = cluster.operation(operate, **kwargs)
        cluster.close()
        hcidb.closedb()
        #result = hcicom.resultform(form=form, msg=result, func=args['func'])
        #result = goodresult(result)
        return result
    except Exception as E:
        hcidb.closedb()
        result = exceptresult(E)
        return result[0]
    except:
        hcidb.closedb()
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        return result[0]

def logsprocess(args):
    opmode = 'logs'
    func = 'logsprocess'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)
    kwargs = getkwargs(opmode, func, args)
    result = __logsprocess(**kwargs)
    return result

def __startprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    try:
        operate, kwargs = clusterargs(**args)
        form = getform(args['opmode'], args['subcmd'])

        cluster = hcicluster.hcicluster(hcidb)

        if args['subcmd'] == 'id':
            svcids, osdids = hcicom.changeIDs(IDs=args['number'])
            result = []
            if svcids:
                oneresult = cluster.operation('start_svcid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
            if osdids:
                oneresult = cluster.operation('start_osdid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
        elif args['subcmd'] == 'initetcd':
            result = cluster.operation('start_config')
        else:
            #args['subcmd'] == hosts, osdnum, svcid, osdid
            result = cluster.operation(operate, **kwargs)
        cluster.close()

        if args['subcmd'] != 'initetcd':
            result = hcicluster.hcicluster.DBtoResultForm(result)

        result = hcicom.resultform(form=form, msg=result, func=args['func'])
        result = goodresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def startprocess(args):
    global PID2
    opmode = 'start'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)
    else:
        result = __startprocess(**kwargs)
        return result

def __stopprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()
    try:
        operate, kwargs = clusterargs(**args)
        form = getform(args['opmode'], args['subcmd'])

        cluster = hcicluster.hcicluster(hcidb)
        if args['subcmd'] == 'id':
            svcids, osdids = hcicom.changeIDs(IDs=args['number'])
            result = []
            if svcids:
                oneresult = cluster.operation('stop_svcid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
            if osdids:
                oneresult = cluster.operation('stop_osdid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
        else:
            #args['subcmd'] == hosts, osdnum, svcid, osdid
            result = cluster.operation(operate, **kwargs)
        cluster.close()
        result = hcicluster.hcicluster.DBtoResultForm(result)
        result = hcicom.resultform(form=form, msg=result, func=args['func'])
        result = goodresult(result)
        if not args['middle']:
            hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def stopprocess(args):
    global PID2
    opmode = 'stop'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)
    kwargs['middle'] = False

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)

        '''
        kwargs['ID'] = asyncid
        mp = multiprocessing.Process(target=__stopprocess, kwargs=kwargs)
        mp.start()
        #mp.join()
        result['pid'] = mp.pid
        result['status'] = mp.exitcode
        result['ID'] = asyncid

        asyncdata.update_asyncdata(result)
        asyncdata.close()
        return goodresult(result)
        '''
    else:
        result = __stopprocess(**kwargs)
        return result

def __restartprocess(**args):
    args['middle'] = True
    oldopmode = args['opmode']
    args['opmode'] = 'stop'
    args['oldopmode'] = oldopmode
    result = __stopprocess(**args)
    if isinstance(result, tuple):
        dataresult = result[0]
        if isinstance(dataresult, dict) and 'Success' in dataresult:
            args['opmode'] = 'start'
            result = __startprocess(**args)
    return result

def restartprocess(args):
    if args.subcmd == 'web':
        status = os.system('supervisorctl restart gunicorn')
        if status:
            return errorresult('restart web service error')
        else:
            return goodresult('restart web service OK')

    global PID2
    opmode = 'restart'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)
    else:
        result = __restartprocess(**kwargs)
        return result

def __deleteprocess(**args):
    if args['zaposd']:
        args['rmosdnum'] = True

    hcidb = hcisql.hcisql()
    hcidb.opendb()

    try:
        operate, kwargs = clusterargs(**args)
        form = getform(args['opmode'], args['subcmd'])

        cluster = hcicluster.hcicluster(hcidb)
        if args['subcmd'] == 'id':
            svcids, osdids = hcicom.changeIDs(IDs=args['number'])
            result = []
            if svcids:
                result = cluster.operation('delete_svcid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
            if osdids:
                result = cluster.operation('delete_osdid', **kwargs)
                if oneresult:
                    result.extend(oneresult)
        else:
            #args['subcmd'] == hosts, osdnum, svcid, osdid
            result = cluster.operation(operate, **kwargs)
        cluster.close()
        result = hcicluster.hcicluster.DBtoResultForm(result)
        result = hcicom.resultform(form=form, msg=result, func=args['func'])
        result = goodresult(result)
        if not args['middle']:
            hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def deleteprocess(args):
    global PID2
    opmode = 'delete'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)
    kwargs['middle'] = False

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)
    else:
        result = __deleteprocess(**kwargs)
        return result

def __rebuildprocess(**args):
    args['middle'] = True
    oldopmode = args['opmode']
    args['opmode'] = 'delete'
    args['oldopmode'] = oldopmode
    result = __deleteprocess(**args)
    if isinstance(result, tuple):
        dataresult = result[0]
        if isinstance(dataresult, dict) and 'Success' in dataresult:
            args['opmode'] = 'start'
            result = __startprocess(**args)
    return result

def rebuildprocess(args):
    global PID2
    opmode = 'rebuild'
    func = opmode + 'process'
    if args.subcmd == 'osdnum':
        msg = "rebuild operate doesn't support the osdnum command"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)
    kwargs['rmosdnum'] = False

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)
    else:
        result = __rebuildprocess(**kwargs)
        return result

def __clearprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()
    try:
        hcicom.currentcmd = 'clear/' + args['subcmd']
        cluster = hcicluster.hcicluster(hcidb)
        form = 1
        if args['subcmd'] == 'alletcd':
            cluster.operation('delete_etcd')
            msg = 'clear the all etcd container and data'
        elif args['subcmd'] == 'allmon':
            cluster.operation('delete_mon')
            msg = 'clear the all mon container and data'
        elif args['subcmd'] == 'etcddata':
            cluster.operation('clear_config')
            msg = 'clear the etcd data'
        elif args['subcmd'] == 'alldata':
            cluster.operation('clear_alldata')
            msg = 'clear the all data include the host directory data'
        elif args['subcmd'] == 'mdspool':
            cluster.operation('clear_mdspool')
            msg = 'clear the mdspool'
        elif args['subcmd'] == 'rgwpool':
            cluster.operation('clear_rgwpool')
            msg = 'clear the rgwpool'
        elif args['subcmd'] == 'zaposd':
            result = cluster.operation('zaposd', hosts=args['servers'], parameters=args['addon'], IDs=args['number'], zapmode=args['mode'])
            msg = hcicluster.hcicluster.DBtoResultForm(result)
            form = 4
            #msg = 'zap osd disk and journal for: {} {}'.format(args['servers'], args['addon'])
        elif args['subcmd'] == 'zaposdid':
            result = cluster.operation('zaposdid', hosts=args['servers'], parameters=args['addon'], IDs=args['number'], zapmode=args['mode'])
            msg = hcicluster.hcicluster.DBtoResultForm(result)
            form = 4
            #msg = 'zap osd disk and journal for: {} {}'.format(args['servers'], args['addon'])

        elif args['subcmd'] == 'auth':
            cluster.deleteauth()
            msg = 'clear the auth data'
        elif args['subcmd'] == 'lock':
            result, msg = hcidb.unlockmode(mode=args['mode'], number=args['number'], level=args['level'])
            if result == False:
                cluster.close()
                result = hcicom.resultform(form=1, msg=msg, func='clearprocess')
                result = errorresult(result)
                hcidb.closedb()
                return result
            elif result == None:
                msg = 'not found to clear the lock data'
            else:
                msg = 'success to clear the lock data'
        elif args['subcmd'] == 'asyncdata':
            result, msg = hcidb.clear_asyncdata(mode=args['mode'], number=args['number'], level=args['level'])
            if result == False:
                cluster.close()
                result = hcicom.resultform(form=1, msg=msg, func='clearprocess')
                result = errorresult(result)
                hcidb.closedb()
                return result
            elif result == None:
                msg = 'not found to clear the asyncp data'
            else:
                msg = 'success to clear the asyncp data'
        else:
            cluster.close()
            msg = "Not a right operate {}".format(args['subcmd'])
            result = hcicom.resultform(form=1, msg=msg, func=args['func'])
            return errorresult(result)
        cluster.close()
        result = hcicom.resultform(form=form, msg=msg, func='clearprocess')
        result = goodresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def clearprocess(args):
    if args.subcmd == 'pid':
        pid = args.number
        if not pid:
            msg = 'need pid number to kill'
            result = {'msg': msg, 'function': 'clearprocess'}
            return errorresult(result)
        hcicom.killproc(pid, signal=signal.SIGINT)
        if hcicom.isexistproc(pid):
            hcicom.killproc(pid, signal=signal.SIGKILL)
        if not hcicom.isexistproc(pid):
            msg = 'kill the pid:{} process'.format(pid)
            result = {'msg': msg, 'function': 'clearprocess'}
            return goodresult(result)
        else:
            msg = 'Can not kill the pid:{} process'.format(pid)
            result = {'msg': msg, 'function': 'clearprocess'}
            return errorresult(result)

    global PID2
    opmode = 'clear'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)

    if kwargs['asyncp'] and kwargs['subcmd'] != 'clear_etcd_data' and kwargs['subcmd'] != 'auth' and \
       kwargs['subcmd'] != 'lock' and kwargs['subcmd'] != 'pid':
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        asyncdata = hcilock.hciayncdata()
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.close()
        hcilock.refreshfile('setcontainer', 1)
        return goodresult(result)
    else:
        result = __clearprocess(**kwargs)
        return result

def __runprocess(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    result = hcidb.checklockglobal(cmd='runprocess')
    if result:
        return errorresult(result)

    try:
        if not args['skip']:
            hcheck = hcicheck.check(hcidb)
            hcheck.checkssh()
            hcheck.checknetwork()
            hcheck.checkdocker()
            hcheck.checkpython()
            hcheck.checkimage()
            hcheck.close()

        operate, kwargs = clusterargs(**args)
        kwargs['display'] = False
        cluster = hcicluster.hcicluster(hcidb)
        cluster.readauth()
        cluster.operation('start', cmdtypes='ntps', **kwargs)
        cluster.operation('start', cmdtypes='ntpc', **kwargs)
        cluster.operation('start', cmdtypes='etcd', **kwargs)
        cluster.operation('start_config')
        cluster.operation('start', cmdtypes='mon', **kwargs)
        cluster.operation('start', cmdtypes='mgr', **kwargs)
        cluster.operation('start', cmdtypes='osd', **kwargs)
        cluster.operation('start', cmdtypes='mds', **kwargs)
        cluster.operation('start', cmdtypes='zbxs', **kwargs)
        cluster.operation('start', cmdtypes='rgw', **kwargs)
        cluster.operation('start', cmdtypes='nfs', **kwargs)
        cluster.operation('start', cmdtypes='vip', **kwargs)
        cluster.operation('start', cmdtypes='igw', **kwargs)
        cluster.operation('start', cmdtypes='tgt', **kwargs)
        cluster.operation('start', cmdtypes='cclient', **kwargs)
        cluster.operation('start', cmdtypes='client', **kwargs)
        cluster.operation('start', cmdtypes='prom', **kwargs)
        cluster.operation('start', cmdtypes='grafana', **kwargs)
        cluster.operation('start', cmdtypes='zbxc', **kwargs)
        cluster.backupdb_to_etcd(endpoints=None, backup_key='hcicephrundb')
        cluster.backupdb_to_etcd()
        cluster.close()
        hcilock.unlockglobal()
        msg = 'Finish to run cluster'
        hcicom.currentcmd = 'runprocess'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = goodresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def runprocess(args):
    global PID2
    opmode = 'run'
    func = opmode + 'process'
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)
    hcicom.currentcmd = func

    result = hcilock.islockglobal(cmd='runprocess')
    if result:
        return errorresult(result)

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        asyncdata = hcilock.hciayncdata(hcidb)
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.update_asyncglobal()
        asyncdata.close()
        hcidb.closedb()
        return goodresult(result)
    else:
        result = __runprocess(**kwargs)
        return result
 
def __stopcluster(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    result = hcidb.checklockglobal(cmd='stopcluster')
    if result:
        return errorresult(result)

    try:
        operate, kwargs = clusterargs(**args)
        kwargs['display'] = False
        cluster = hcicluster.hcicluster(hcidb)
        cluster.operation('stop', cmdtypes='zbxc', **kwargs)
        cluster.operation('stop', cmdtypes='grafana', **kwargs)
        cluster.operation('stop', cmdtypes='prom', **kwargs)
        cluster.operation('stop', cmdtypes='cclient', **kwargs)
        cluster.operation('stop', cmdtypes='client', **kwargs)
        cluster.operation('stop', cmdtypes='igw', **kwargs)
        cluster.operation('stop', cmdtypes='tgt', **kwargs)
        cluster.operation('stop', cmdtypes='vip', **kwargs)
        cluster.operation('stop', cmdtypes='nfs', **kwargs)
        cluster.operation('stop', cmdtypes='rgw', **kwargs)
        cluster.operation('stop', cmdtypes='zbxs', **kwargs)
        cluster.operation('stop', cmdtypes='mds', **kwargs)
        cluster.operation('stop', cmdtypes='osd', **kwargs)
        cluster.operation('stop', cmdtypes='mgr', **kwargs)
        cluster.operation('stop', cmdtypes='mon', **kwargs)
        cluster.operation('stop', cmdtypes='etcd', **kwargs)
        cluster.operation('stop', cmdtypes='ntpc', **kwargs)
        cluster.operation('stop', cmdtypes='ntps', **kwargs)
        cluster.close()
        hcilock.unlockglobal()
        msg = 'Finish to stop cluster'
        hcicom.currentcmd = 'stopcluster'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = goodresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
        hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def stopcluster(args):
    global PID2
    opmode = 'stopcluster'
    func = opmode

    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)
    hcicom.currentcmd = opmode

    result = hcilock.islockglobal(cmd='stopcluster')
    if result:
        return errorresult(result)

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        asyncdata = hcilock.hciayncdata(hcidb)
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.update_asyncglobal()
        asyncdata.close()
        hcidb.closedb()
        return goodresult(result)
    else:
        result = __stopcluster(**kwargs)
        return result

def __delcluster(**args):
    hcidb = hcisql.hcisql()
    hcidb.opendb()

    result = hcidb.checklockglobal(cmd='delcluster')
    if result:
        return errorresult(result)

    try:
        operate, kwargs = clusterargs(**args)
        kwargs['display'] = False
        # kwargs['forcedel'] = True
        cluster = hcicluster.hcicluster(hcidb)
        cluster.operation('delete', cmdtypes='grafana', **kwargs)
        cluster.operation('delete', cmdtypes='prom', **kwargs)
        cluster.operation('delete', cmdtypes='zbxs', **kwargs)
        cluster.operation('delete', cmdtypes='zbxc', **kwargs)
        cluster.operation('delete', cmdtypes='client', **kwargs)
        cluster.operation('delete', cmdtypes='cclient', **kwargs)
        cluster.operation('delete', cmdtypes='igw', **kwargs)
        cluster.operation('delete', cmdtypes='tgt', **kwargs)
        cluster.operation('delete', cmdtypes='vip', **kwargs)
        cluster.operation('delete', cmdtypes='nfs', **kwargs)
        cluster.operation('delete', cmdtypes='rgw', **kwargs)
        cluster.operation('delete', cmdtypes='mds', **kwargs)
        cluster.operation('delete', cmdtypes='mgr', **kwargs)

        #if args['forcedel'] :
        #    cluster.operation('delete_mon')
        #else:
        #    cluster.operation('delete', cmdtypes='mon', **kwargs)
        cluster.operation('delete_mon')
        cluster.operation('delete', cmdtypes='osd', **kwargs)

        #if args['forcedel'] :
        #    cluster.operation('delete_etcd')
        #else:
        #    cluster.operation('delete', cmdtypes='etcd', **kwargs)
        cluster.operation('delete_etcd')

        cluster.operation('delete', cmdtypes='ntpc', **kwargs)
        cluster.operation('delete', cmdtypes='ntps', **kwargs)
        #not clear other cluster using the same name
        if kwargs['alldata']:
            cluster.operation('clear_alldata')
        cluster.close()
        hcilock.unlockglobal()

        msg = 'Finish to del cluster'
        hcicom.currentcmd = 'delcluster'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = goodresult(result)

        if args['cleardb']:
            #clsop = hcicluster.hciclsop()
            #clsop.clear_current_cluster()
            #clsop.close()
            if os.path.exists(hcicom.dbname) :
                os.remove(hcicom.dbname)
            #if os.path.exists(hcicom.logfile) :
            #    os.remove(hcicom.logfile)
            if args['asyncp']:
                if hcicom.runincmdmode:
                    hcicom.resultview(result)
                else:
                    #see goodresult format
                    hcicom.resultview(result[0])
        else:
            hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='end')
            hcidb.closedb()
        return result
    except Exception as E:
        result = exceptresult(E)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        hcidb.end_asyncdata(args['asyncp'], args['ID'], result[0], status='error')
        hcidb.closedb()
        return result

def delcluster(args):
    global PID2
    opmode = 'delcluster'
    func = opmode
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    kwargs = getkwargs(opmode, func, args)
    hcicom.currentcmd = opmode

    result = hcilock.islockglobal(cmd='delcluster')
    if result:
        return errorresult(result)

    if kwargs['asyncp']:
        msg = 'begin the {} process'.format(hcicom.currentcmd)
        result = hcicom.resultform(form=1, msg=msg, func=func)
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        asyncdata = hcilock.hciayncdata(hcidb)
        asyncid = asyncdata.set_asyncdata(result)

        kwargs['ID'] = asyncid
        PID2 = 0
        tp = threading.Thread(target=__process_thread, kwargs=kwargs)
        tp.start()
        tp.join()
        if PID2 <= 0:
            msg = "Can't find a asyncp process PID:{}".format(PID2)
            hcilock.raisefail(msg=msg, func='operation')
        logger.info("Run in the asyncp mode, the process PID:{} is running".format(PID2))

        result['pid'] = PID2
        result['status'] = 'start'
        result['ID'] = asyncid
        asyncdata.update_asyncdata(result)
        asyncdata.update_asyncglobal()
        asyncdata.close()
        hcidb.closedb()
        return goodresult(result)
    else:
        result = __delcluster(**kwargs)
        return result

def isinitfile():
    form = 7
    configfile = "/hciceph/data/config.yml"
    osdfile = "/hciceph/data/configosd.yml"
    cephdefaults = '/hciceph/data/ceph.defaults'
    if os.path.exists(configfile) :
        cfile = True
    else:
        cfile = False
    if os.path.exists(osdfile) :
        ofile = True
    else:
        ofile = False    
    if os.path.exists(cephdefaults) :
        dfile = True
    else:
        dfile = False
    result = {'config':cfile, 'configosd':ofile, 'cephdefaults':dfile}
    return result

def getsvclist(mode='display'):
    if not checkdatabase():
        result = []
        for onetype in hcicom.allsvcviewtypes:
            if mode == 'display':
                result.append([hcicom.allsvcdisplay[onetype], hcicom.allcmddisplay[onetype]])
            else:
                result.append(onetype)
    else:
        hcidb = hcisql.hcisql()
        hcidb.opendb()
        result = hcidb.readsvclist(mode)
        hcidb.closedb()
    return result

def toolsprocess(args):
    opmode = 'tools'
    func = opmode + 'process'
    kwargs = getkwargs(opmode, func, args)
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    if kwargs['subcmd'] == 'igwconfig':
        form = 1
        cluster = hcicluster.hcicluster()
        status, result = cluster.igw_system()
        cluster.close()
        if not status:
            result = hcicom.resultform(form=1, msg=result, func=func)
            return errorresult(result)

    elif kwargs['subcmd'] == 'igwview':
        form = 1
        cluster = hcicluster.hcicluster()
        status, result = cluster.igw_system("ls")
        cluster.close()
        if not status:
            result = hcicom.resultform(form=1, msg=result, func=func)
            return errorresult(result)

    elif kwargs['subcmd'] == 'igwinit':
        form = 1
        cluster = hcicluster.hcicluster()
        status, result = cluster.igw_init()
        cluster.close()
        if not status:
            result = hcicom.resultform(form=1, msg=result, func=func)
            return errorresult(result)

    elif kwargs['subcmd'] == 'igwbatch':
        form = 1
        cluster = hcicluster.hcicluster()
        status, result = cluster.igw_batch(kwargs['infile'])
        cluster.close()
        if not status:
            result = hcicom.resultform(form=1, msg=result, func=func)
            return errorresult(result)

    elif kwargs['subcmd'] == 'synctime':
        form = 1
        cluster = hcicluster.hcicluster()
        status, result = cluster.sync_time(kwargs['servers'])
        cluster.close()
        if not status:
            return errorresult(result)

    elif kwargs['subcmd'] == 'saveimages':
        form = 1
        cluster = hcicluster.hcicluster()
        status, result = cluster.save_images(kwargs['servers'])
        cluster.close()
        if not status:
            return errorresult(result)

    elif kwargs['subcmd'] == 'initinfo':
        form = 7
        result = isinitfile()    
    elif kwargs['subcmd'] == 'svclist':
        form = 4
        result = getsvclist()
    elif kwargs['subcmd'] == 'setetcdmember' or kwargs['subcmd'] == 'setmonmember':
        form = 1
        cluster = hcicluster.hcicluster()
        result = cluster.etcd_mon_member(kwargs['subcmd'], kwargs['servers'])
        cluster.close()
    elif kwargs['subcmd'] == 'mvosd':
        form = 4
        cluster = hcicluster.hcicluster()
        result = cluster.moveosd(kwargs['number'], kwargs['servers'])
        cluster.close()
        form = 1
    elif kwargs['subcmd'] == 'reform-dbdata':
        cluster = hcicluster.hcicluster()
        result = cluster.reform_dbdata()
        cluster.close()
        form = 1
    elif kwargs['subcmd'] == 'reform-etcddata':
        cluster = hcicluster.hcicluster()
        result = cluster.reform_etcddata()
        cluster.close()
        form = 1
        result = 'Finish to reform etcddata'
    elif kwargs['subcmd'] == 'display-etcd':
        cluster = hcicluster.hcicluster()
        result = cluster.display_etcd()
        cluster.close()
        form = 6
    elif kwargs['subcmd'] == 'backup-etcd':
        cluster = hcicluster.hcicluster()
        result = cluster.backup_etcd()
        cluster.close()
        form = 1
        result = 'Finish to backup etcddata in file /hciceph/data/etcddata.dump'
    elif kwargs['subcmd'] == 'restore-etcd':
        cluster = hcicluster.hcicluster()
        result = cluster.restore_etcd()
        cluster.close()
        form = 1
        result = 'Finish to restore etcddata from file /hciceph/data/etcddata.dump'
    elif kwargs['subcmd'] == 'backupdb':
        cluster = hcicluster.hcicluster()
        cluster.backupdb_to_etcd()
        cluster.close()
        form = 1
        result = 'Finish to backup hciceph.db to etcd'
    elif kwargs['subcmd'] == 'backup':
        hinit = hciinit.initsystem()
        dumpfile='/hciceph/data/config.dump'
        dumpmode='yaml'
        hinit.dumpdbyaml(dumpfile, dumpmode)
        hinit.close()
        cluster = hcicluster.hcicluster()
        result = cluster.backup_etcd()
        cluster.hcisvc.out_etcd_endpoints()
        cluster.hcisvc.out_cephconf()
        cluster.close()
        form = 1
        cmd = 'tar cvzfP /hciceph/data/hciceph_data.tar.gz /hciceph/data/config.dump /hciceph/data/etcddata.dump ' + hcicom.dbname
        status = os.system(cmd)
        if not status:
            result = 'Finish to backup all data in file /hciceph/data/hciceph_data.tar.gz'
            result = hcicom.resultform(form=form, msg=result)
            return goodresult(result)
        else:
            result = "Error to backup all data"
            result = hcicom.resultform(form=form, msg=result)
            return errorresult(result)

    result = hcicom.resultform(form=form, msg=result)
    return goodresult(result)

def dashprocess(args):
    opmode = 'dash'
    func = opmode + 'process'
    kwargs = getkwargs(opmode, func, args)
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return errorresult(result)

    try:
        if kwargs['subcmd'] == 'initall':
            resultAll = []
            dash = hcidash.hcidash()

            kwargs['subcmd'] = 'init'
            status, result = dash.operation(kwargs)
            resultAll.append(result)
            kwargs['subcmd'] = 'initrgw'
            status, result = dash.operation(kwargs)
            resultAll.append(result)
            kwargs['subcmd'] = 'initigw'
            status, result = dash.operation(kwargs)
            resultAll.append(result)
            kwargs['subcmd'] = 'initnfs'
            status, result = dash.operation(kwargs)
            resultAll.append(result)
            #kwargs['subcmd'] = 'initmirror'
            #status, result = dash.operation(kwargs)
            #resultAll.append(result)
            #kwargs['subcmd'] = 'initgrafana'
            #status, result = dash.operation(kwargs)
            #resultAll.append(result)

            dash.close()

            result = resultAll
            form = 4
        else:
            dash = hcidash.hcidash()
            status, result = dash.operation(kwargs)
            dash.close()
            form = 1

        result = hcicom.resultform(form=form, msg=result)
        if status:
            return goodresult(result)
        else:
            return errorresult(result)

    except Exception as E:
        result = exceptresult(E)
        return result
    except:
        msg = 'has some error, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=args['func'])
        result = exceptresult(result)
        return result


def clusterprocess(args):
    cluster = hcicluster.hciclsop()
    if args['subcmd'] == 'list_cluster':
        cluster.list_cluster()
    elif args['subcmd'] == 'switch_cluster':
        if args['cluster']:
            cluster.switch_cluster(args['cluster'])
        else:
            msg = "you should have cluster name for  {}".format(args['subcmd'])
            result = {'msg': msg, 'function': 'checkprocess'}
            return errorresult(result)
    elif args['subcmd'] == 'clear_current_cluster':
        if not args['really_delete'] or not args['really_really_delete']:
            logger.error("This operation is very dangerous, you should input --really-delete and --really-really-delete it")
            return
        cluster.clear_current_cluster()
    else:
        msg = "Not a right operate {}".format(args['subcmd'])
        result = {'msg': msg, 'function': 'checkprocess'}
        return errorresult(result)
    cluster.close()


