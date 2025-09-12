#!/usr/bin/env python3
import os, sys, time, subprocess, logging, yaml, json
from library import hcicom, hcisql
from library.hcicom import logger
from library.sqlfunc import OSDRow

alloutfile = hcicom.logpath + 'testinfo.txt'
resultfile = hcicom.logpath + 'testresult.txt'

def readconf():
    inputfile = '/etc/hciceph/hcitest.conf'
    try:
        with open(inputfile, "rt") as f:
            text = f.read()
    except IOError as err:
        msg = "Read Config File Error:" + str(err)
        logger.error(msg)
        return None

    data = yaml.load(text, Loader=yaml.FullLoader)
    return data

def checkdatabase():
    if not os.path.exists(hcicom.dbname) :
        return False
    else:
        size = os.path.getsize(hcicom.dbname)
        if size == 0:
            return False
    return True

def netprocess(args):
    if not checkdatabase():
        msg = "No database, we will do nothing"
        result = hcicom.resultform(form=1, msg=msg, func='netprocess')
        return errorresult(result)

    hcidb = hcisql.hcisql()
    hcidb.opendb()
    servers = args.servers
    if not servers:
        servers = hcidb.readallhosts()

    regurl = hcidb.readglobalkey('registryurl')
    if not regurl:
        regurl = hcicom.registryurl
    #if os.path.exists('/Joyo-HciWork.Container'):
    #    self.regurl = 'joyodev.hciceph.com:7500'
    image =  regurl + '/' + hcidb.imagedict['IMAGE-HCIBASE']

    myhost = os.environ.get("MY_HOST_NAME")
    if not myhost:
        logger.error("You should run it in hcideploy container")
        sys.exit(1)

    config = readconf()
    if args.runtime:
        runtime = args.runtime
    else:
        runtime = config['net']['runtime']

    srv = subprocess.Popen(["iperf3", "-s"])
    time.sleep(1)

    f1 = open(alloutfile, "a+")
    f2 = open(resultfile, "a+")
    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "********** At {} Start Run Net test: hcitest net -t {} **********\n".format(nowdate, runtime)
    f1.write(msg)
    f2.write(msg)

    port = 5201
    srcroot = os.environ.get("SRCROOT")
    distroot = os.environ.get("DISTROOT")
    if srcroot and distroot:
        port = 5202

    while True:
        try:
            for host in servers.split(','):
                #cmd = 'ssh ' + host + ' docker run --rm --net host --entrypoint iperf3 '
                #cmd += image + ' -c ' + myhost
                cmd = 'ssh {} docker run --rm --net host {} iperf3 -c {} -p {} -t {} 2>&1'.format(host, image, myhost, port, runtime)

                logger.info("Test network bandwidth for {} and {}".format(host, myhost))
                (status, output) = hcicom.getstatusoutput(cmd)
                if status:
                    logger.info('waiting')
                    time.sleep(1)

                f1.write(output + '\n')

                bandwidth = 0
                for line in output.strip().split('\n'):
                    cols = line.split()
                    if not cols or cols[-1] != 'receiver':
                        continue
                    if len(cols) > 3:
                        bandwidth = cols[-3] + ' ' + cols[-2]
                msg = "Test network bandwidth for {} and {} : {}".format(host, myhost, bandwidth)
                logger.info(msg)
                f1.write(msg + '\n')
                f2.write(msg + '\n')
            break
        except Exception as E:
            logger.error(E)
            break

    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "*********** At {} End Run Net test: hcitest net -t {} ***********\n\n\n".format(nowdate, runtime)
    f1.write(msg)
    f2.write(msg)
    f1.close()
    f2.close()

    srv.terminate()
    return 'netprocess', 0

def prepare(osdids):
    if not checkdatabase():
        msg = "No database, we will do nothing"
        logger.error(msg)
        sys.exit(1)

    hcidb = hcisql.hcisql()
    hcidb.opendb()

    if osdids:
        dbrows = hcidb.selectID('osd', osdids)
    else:
        dbrows = hcidb.selecttable('osd')

    regurl = hcidb.readglobalkey('registryurl')
    if not regurl:
        regurl = hcicom.registryurl
    image =  regurl + '/' + hcidb.imagedict['IMAGE-HCIBASE']

    diskdict = {}
    for osd in dbrows:
        host = osd.HNAME
        if host not in diskdict:
            diskdict[host] = {}
        if osd.disk:
            diskdict[host][osd.disk] = ''
        if osd.journal:
            diskdict[host][osd.journal] = ''
        if osd.bluewal:
            diskdict[host][osd.bluewal] = ''
        if osd.bluedb:
            diskdict[host][osd.bluedb] = ''

    for host, hostdisks in diskdict.items():
        disks = list(hostdisks.keys())
        cmd  = 'ssh {} readlink -f {} 2>/dev/null'.format(host, ' '.join(disks))
        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            msg = "Can't get real disk for : {}".format(disks)
            logger.error(msg)
            sys.exit(1)
        i = 0
        for newdisk in output.strip().split('\n'):
            olddisk = disks[i]
            diskdict[host][olddisk] = newdisk
            i += 1

    for osd in dbrows:
        host = osd.HNAME
        if osd.disk:
            osd.disk = diskdict[host][osd.disk]
        if osd.journal:
            osd.journal = diskdict[host][osd.journal]
        if osd.bluewal:
            osd.bluewal = diskdict[host][osd.bluewal]
        if osd.bluedb:
            osd.bluedb = diskdict[host][osd.bluedb]

    logger.info("Current osd state:")
    for osd in dbrows:
        print('\t', osd.ID, osd.HNAME, osd.STATE, osd.OSDSTATE, osd.disk, osd.journal, osd.bluewal, osd.bluedb)

    return image, dbrows

def ddprocess(args):
    subcmd  = args.subcmd
    osdids  = args.osdids

    image, dbrows = prepare(osdids)
    config  = readconf()
    if args.blocksize:
        bs = args.blocksize
    else:
        if subcmd == 'sread' or subcmd == 'swrite':
            bs    = config['dd']['small']['blocksize']
        else:
            bs    = config['dd']['large']['blocksize']
    if args.count:
        count = args.count
    else:
        if subcmd == 'sread' or subcmd == 'swrite':
            count = config['dd']['small']['count']
        else:
            count = config['dd']['large']['count']

    f1 = open(alloutfile, "a+")
    f2 = open(resultfile, "a+")
    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "********** At {} Start Run dd test: hcitest dd {} bs={} count={} **********\n".format(nowdate, subcmd, bs, count)
    f1.write(msg)
    f2.write(msg)

    for dbrow in dbrows:
        host = dbrow.HNAME
        disk_list = []
        if dbrow.disk:
            disk_list.append(dbrow.disk)
        if dbrow.journal:
            disk_list.append(dbrow.journal)
        if dbrow.bluewal:
            disk_list.append(dbrow.bluewal)
        if dbrow.bluedb:
            disk_list.append(dbrow.bluedb)
        for disk in disk_list:
            lastdisk = disk.split('/')[-1]
            dockercmd  = 'ssh {} docker run --name disk-{} --rm --privileged -v /dev:/dev {} '.format(host, lastdisk, image)
            precmd     = 'ssh {} echo 3 > /proc/sys/vm/drop_caches '.format(host)
            if subcmd == 'sread' or subcmd == 'lread':
                cmd        = 'dd if={} of=/dev/null bs={} count={} iflag=direct '.format(disk, bs, count)
            elif subcmd == 'swrite' or subcmd == 'lwrite':
                if not dbrow:
                    logger.error("Can't run write test for ddone")
                    sys.exit(1)
                if dbrow.STATE and dbrow.STATE != 'deleted':
                    logger.error("Can't run for exist osd to write test : {} is {}".format(dbrow.ID, dbrow.STATE))
                    break
                cmd        = 'dd if=/dev/zero of={} bs={} count={} oflag=direct '.format(disk, bs, count)
            else:
                logger.error("Not a right subcmd: {}".format(subcmd))
                sys.exit(1)

            (status, output) = hcicom.getstatusoutput(precmd)
            if status:
                print("Can't prepare for dd test: {}".format(precmd))
                sys.exit(1)

            try:
                msg =  'in {} Run : {}'.format(host, cmd)
                print(msg)
                f1.write(msg + '\n')

                allcmd = dockercmd + cmd + ' 2>&1'
                (status, output) = hcicom.getstatusoutput(allcmd)
                if status:
                    print("Can't run success for dd test: {}".format(cmd))
                    sys.exit(1)
                output = output.strip().split('\n')[-1]
                if not output:
                    continue

                result = '\tdd {} osdid={:5s} host={} disk={:24s}: {}'.format(subcmd, dbrow.ID, host, disk, output)
                print(result)
                f1.write(result + '\n')
                result = output.strip().split(',')[-1]
                result = '\t{:5s} {} {:24s} : {}'.format(dbrow.ID, host, disk, result)
                f2.write(result + '\n')

            except Exception as E:
                logger.error(E)
                logger.error("rundd test error: {}".format(cmd))
                stopcmd  = 'ssh {} docker stop disk-{}'.format(host, lastdisk)
                (status, output) = hcicom.getstatusoutput(stopcmd)
                if status:
                    print("Can't stop container for dd test: {}".format(stopcmd))
                sys.exit(1)

    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "*********** At {} End Run dd test: hcitest dd {} bs={} count={} ***********\n\n\n".format(nowdate, subcmd, bs, count)
    f1.write(msg)
    f2.write(msg)
    f1.close()
    f2.close()

    return 'ddprocess', 0

def fioprocess(args):
    subcmd  = args.subcmd
    osdids  = args.osdids

    image, dbrows = prepare(osdids)
    config  = readconf()

    if args.blocksize:
        bs = args.blocksize
    else:
        if subcmd == 'sread' or subcmd == 'swrite':
            bs      = config['fio']['small']['blocksize']
        else:
            bs      = config['fio']['large']['blocksize']

    if args.runtime:
        runtime = args.runtime
    else:
        if subcmd == 'sread' or subcmd == 'swrite':
            runtime = config['fio']['small']['runtime']
        else:
            runtime = config['fio']['large']['runtime']

    if args.iodepth:
        iodepth = args.iodepth
    else:
        if subcmd == 'sread' or subcmd == 'swrite':
            iodepth = config['fio']['small']['iodepth']
            jobs    = config['fio']['small']['jobs']
        else:
            iodepth = config['fio']['large']['iodepth']

    if args.jobs:
        jobs = args.jobs
    else:
        if subcmd == 'sread' or subcmd == 'swrite':
            jobs    = config['fio']['small']['jobs']
        else:
            jobs    = config['fio']['large']['jobs']

    f1 = open(alloutfile, "a+")
    f2 = open(resultfile, "a+")
    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "********** At {} Start Run fio test: hcitest fio {} bs={} runtime={} iodepth={} jobs={} **********\n".format(nowdate, subcmd, bs, runtime, iodepth, jobs)
    f1.write(msg)
    f2.write(msg)

    title = 'OSDID host'
    title = '\tfio {:6s} {:5s} {:8s} {:24s} : {:16s} {:8s} {:16s} {:16s} {}\
            '.format('op', 'OSDID', 'host', 'disk', 'bw', 'iops', 'clat', 'clat99.5', 'util')
    f2.write(title + '\n')
    for dbrow in dbrows:
        host = dbrow.HNAME
        disk_list = []
        if dbrow.disk:
            disk_list.append(dbrow.disk)
        if dbrow.journal:
            disk_list.append(dbrow.journal)
        if dbrow.bluewal:
            disk_list.append(dbrow.bluewal)
        if dbrow.bluedb:
            disk_list.append(dbrow.bluedb)
        for disk in disk_list:
            lastdisk = disk.split('/')[-1]
            dockercmd  = 'ssh {} docker run --name disk-{} --rm --privileged -v /dev:/dev {} '.format(host, lastdisk, image)
            precmd     = 'ssh {} echo 3 > /proc/sys/vm/drop_caches '.format(host)
            if subcmd == 'sread' or subcmd == 'lread':
                if subcmd == 'sread':
                    cmd = 'fio -filename={} -ioengine=libaio -bs={} -iodepth={} -runtime={} -direct=1 -rw=randread -name=randread -numjobs={} -group_reporting -randrepeat=0 -refill_buffers 2>/dev/null'.format(disk, bs, iodepth, runtime, jobs)
                else:
                    cmd = 'fio -filename={} -ioengine=libaio -bs={} -iodepth={} -runtime={} -direct=1 -rw=read -name=seqread -numjobs={} -group_reporting -randrepeat=0 -refill_buffers 2>/dev/null'.format(disk, bs, iodepth, runtime, jobs)
            elif subcmd == 'swrite' or subcmd == 'lwrite':
                if not dbrow:
                    logger.error("Can't run write test for fioone")
                    sys.exit(1)
                if dbrow.STATE and dbrow.STATE != 'deleted':
                    logger.error("Can't run for exist osd to write test : {} is {}".format(dbrow.ID, dbrow.STATE))
                    break
                if subcmd == 'swrite':
                    cmd = 'fio -filename={} -ioengine=libaio -bs={} -iodepth={} -runtime={} -direct=1 -rw=randwrite -name=randwrite -numjobs={} -group_reporting -randrepeat=0 -refill_buffers 2>/dev/null'.format(disk, bs, iodepth, runtime, jobs)
                else:
                    cmd = 'fio -filename={} -ioengine=libaio -bs={} -iodepth={} -runtime={} -direct=1 -rw=write -name=seqwrite -numjobs={} -group_reporting -randrepeat=0 -refill_buffers 2>/dev/null'.format(disk, bs, iodepth, runtime, jobs)
            else:
                logger.error("Not a right subcmd: {}".format(subcmd))
                sys.exit(1)

            (status, output) = hcicom.getstatusoutput(precmd)
            if status:
                print("Can't prepare for fio test: {}".format(precmd))
                sys.exit(1)

            try:
                msg =  '\n in {} Run : {}'.format(host, cmd)
                print(msg)
                f1.write(msg + '\n')

                allcmd = dockercmd + cmd + ' 2>&1'
                (status, output) = hcicom.getstatusoutput(allcmd)
                if status:
                    print("Can't run success for fio test: {}".format(cmd))
                    sys.exit(1)
                if not output:
                    continue

                result = '\tosdid={} host={} disk={} fio {}: \n{}'.format(dbrow.ID, host, disk, subcmd, output)
                print(result)
                f1.write(result + '\n')
                f1.write('\n')
                testresult = {}
                cunit = None
                cmost = None
                for line in output.strip().split('\n'):
                    if line.find('IOPS=') >= 0:
                        sindex = line.find('IOPS=') + 5
                        eindex = line.find(',', sindex)
                        testresult['iops'] = line[sindex:eindex].strip()
                        sindex = line.find('BW=') + 3
                        eindex = line.find('(', sindex)
                        testresult['bw'] = line[sindex:eindex].strip()
                    elif line.find('util=') >= 0:
                        sindex = line.find('util=') + 5
                        testresult['util'] = line[sindex:].strip()
                        pass
                    elif line.find('clat (') >= 0 and line.find('avg=') >= 0:
                        sindex = line.find('clat (') + 6
                        eindex = line.find(')', sindex)
                        unit   = line[sindex-1:eindex+1].strip()
                        sindex = line.find('avg=') + 4
                        eindex = line.find(',', sindex)
                        testresult['clat'] = line[sindex:eindex].strip() + unit
                    elif line.find('clat percentiles (') >= 0:
                        sindex = line.find('clat percentiles (') + len('clat percentiles (')
                        eindex = line.find(')', sindex)
                        cunit   = line[sindex-1:eindex+1].strip()
                    elif line.find('95.00th=[') >= 0:
                        sindex = line.find('95.00th=[') + len('95.00th=[')
                        eindex = line.find(']', sindex)
                        cmost  = line[sindex:eindex].strip()
                    else:
                        continue
                if cunit and cmost:
                    testresult['95.00th'] = cmost + cunit

                oneline = [testresult['bw'], testresult['iops'], testresult['clat'], testresult['95.00th'], testresult['util']]
                result = '\tfio {:6s} {:5s} {:8s} {:24s} : {:16s} {:8s} {:16s} {:16s} {}\
                         '.format(subcmd, dbrow.ID, host, disk, \
                                  oneline[0], oneline[1], oneline[2], oneline[3], oneline[4], end=' ')
                f2.write(result + '\n')
                print(result)

            except Exception as E:
                logger.error(E)
                logger.error("run fio test error: {}".format(cmd))
                stopcmd  = 'ssh {} docker stop disk-{}'.format(host, lastdisk)
                (status, output) = hcicom.getstatusoutput(stopcmd)
                if status:
                    print("Can't stop container for fio test: {}".format(stopcmd))
                sys.exit(1)

    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "*********** At {} End Run fio test: hcitest fio {} bs={} runtime={} iodepth={} jobs={} ***********\n\n\n".format(nowdate, subcmd, bs, runtime, iodepth, jobs)
    f1.write(msg)
    f2.write(msg)
    f1.close()
    f2.close()

    return 'fioprocess', 0

def radosprocess(args):
    subcmd = args.subcmd
    if args.poolname:
        poolname = args.poolname
    else:
        poolname = 'rbd'

    config  = readconf()
    if args.blocksize:
        bs = args.blocksize
    else:
        if subcmd == 'small':
            bs = config['rados']['small']['blocksize']
        else:
            bs = config['rados']['large']['blocksize']

    if args.runtime:
        runtime = args.runtime
    else:
        if subcmd == 'small':
            runtime = config['rados']['small']['runtime']
        else:
            runtime = config['rados']['large']['runtime']

    if args.jobs:
        jobs = args.jobs
    else:
        if subcmd == 'small':
            jobs = config['fio']['small']['jobs']
        else:
            jobs = config['fio']['large']['jobs']

    f1 = open(alloutfile, "a+")
    f2 = open(resultfile, "a+")
    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "********** At {} Start Run rados test: hcitest rados {} pool={} bs={} runtime={} jobs={} **********\n".format(nowdate, subcmd, poolname, bs, runtime, jobs)
    f1.write(msg)
    f2.write(msg)

    cmd_dict = {}
    cmd = 'rados bench -p {} -O {} -t {} {} write --no-cleanup'.format(poolname, bs, jobs, runtime)
    cmd_dict['write'] = cmd
    cmd = 'rados bench -p {} -t {} {} seq'.format(poolname, jobs, runtime)
    cmd_dict['seq'] = cmd
    cmd = 'rados bench -p {} -t {} {} rand'.format(poolname, jobs, runtime)
    cmd_dict['rand'] = cmd
    cmd = 'rados -p {} cleanup'.format(poolname, runtime)
    cmd_dict['clean'] = cmd
    
    result = {}
    for key in ['write', 'seq', 'rand', 'clean']:
        cmd = cmd_dict[key]
        msg =  'Run : {}'.format(cmd)
        print(msg)
        f1.write(msg + '\n')

        (status, output) = hcicom.getstatusoutput(cmd)
        if status:
            print("Can't run success for rados test: {}".format(cmd))
            sys.exit(1)

        if not output:
            continue

        if key != 'clean':
            result[key] = {}

        for line in output.strip().split('\n'):
            print('\t' + line)
            f1.write('\t' + line  + '\n')
            if line.find('Bandwidth (') >= 0:
                sidx = line.find('Bandwidth (') + len('Bandwidth (') - 1
                eidx = line.find(')', sidx) + 1
                result[key]['bw'] = line.split(':')[-1].strip() + line[sidx:eidx]
            if line.find('Average IOPS:') >= 0:
                result[key]['iops'] = line.split(':')[-1].strip()
            if line.find('Average Latency(') >= 0:
                sidx = line.find('Average Latency(') + len('Average Latency(') - 1
                eidx = line.find(')', sidx) + 1
                result[key]['lat'] = line.split(':')[-1].strip() + line[sidx:eidx]
        time.sleep(5)

    for key in ['write', 'seq', 'rand']:
        line = '\t {:8s} {:16s} {:8s} {:16s} '.format(key, result[key]['bw'], result[key]['iops'], result[key]['lat'])
        f2.write(line + '\n')

    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "*********** At {} End Run rados test: hcitest rados {} pool={} bs={} runtime={} jobs={} ***********\n\n\n".format(nowdate, subcmd, poolname, bs, runtime, jobs)
    f1.write(msg)
    f2.write(msg)
    f1.close()
    f2.close()

    return 'radosprocess', 0

def rbdprocess(args):
    subcmd = args.subcmd
    image  = args.image
    if args.poolname:
        poolname = args.poolname
    else:
        poolname = 'rbd'

    config  = readconf()
    if args.blocksize:
        bs = args.blocksize
    else:
        if subcmd == 'swrite' or subcmd == 'sread':
            bs = config['rbd']['small']['blocksize']
        else:
            bs = config['rbd']['large']['blocksize']

    if args.allsize:
        allsize = args.allsize
    else:
        if subcmd == 'swrite' or subcmd == 'sread':
            allsize = config['rbd']['small']['allsize']
        else:
            allsize = config['rbd']['large']['allsize']

    if args.jobs:
        jobs = args.jobs
    else:
        if subcmd == 'swrite' or subcmd == 'sread':
            jobs = config['rbd']['small']['jobs']
        else:
            jobs = config['rbd']['large']['jobs']

    f1 = open(alloutfile, "a+")
    f2 = open(resultfile, "a+")
    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "********** At {} Start Run rbd test: hcitest rbd {} pool={} bs={} total={} jobs={} **********\n".format(nowdate, subcmd, poolname, bs, allsize, jobs)
    f1.write(msg)
    f2.write(msg)

    if subcmd == 'sread' or subcmd == 'lread':
        if subcmd == 'sread':
            cmd = 'rbd bench -p {} --io-type read --io-pattern rand --io-size {} --io-total {} --io-threads {} {}'.format(poolname, bs, allsize, jobs, image)
        else:
            cmd = 'rbd bench -p {} --io-type read --io-pattern seq --io-size {} --io-total {} --io-threads {} {}'.format(poolname, bs, allsize, jobs, image)
    elif subcmd == 'swrite' or subcmd == 'lwrite':
        if subcmd == 'swrite':
            cmd = 'rbd bench -p {} --io-type write --io-pattern rand --io-size {} --io-total {} --io-threads {} {}'.format(poolname, bs, allsize, jobs, image)
        else:
            cmd = 'rbd bench -p {} --io-type write --io-pattern seq --io-size {} --io-total {} --io-threads {} {}'.format(poolname, bs, allsize, jobs, image)
    else:
        logger.error("Not a right subcmd: {}".format(subcmd))
        sys.exit(1)

    msg =  'Run : {}'.format(cmd)
    print(msg)
    f1.write(msg + '\n')

    (status, output) = hcicom.getstatusoutput(cmd)
    if status:
        print("Can't run success for rbd test: {}".format(cmd))
        sys.exit(1)

    if output:
        lastline = ''
        for line in output.strip().split('\n'):
            print('\t' + line)
            lastline = '\t' + line  + '\n'
            f1.write(lastline)
        f2.write(lastline)

    nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
    msg = "*********** At {} End Run rbd test: hcitest rbd {} pool={} bs={} total={} jobs={} ***********\n\n\n".format(nowdate, subcmd, poolname, bs, allsize, jobs)
    f1.write(msg)
    f2.write(msg)
    f1.close()
    f2.close()

    return 'rbdprocess', 0

def cleanprocess(args):
    if args.poolname:
        poolname = args.poolname
    else:
        poolname = 'rbd'

    cmd = 'rados -p {} cleanup --prefix benchmark_data'.format(poolname)
    (status, output) = hcicom.getstatusoutput(cmd)
    if status:
        print("Can't run success for clean all data: {}".format(cmd))
        sys.exit(1)
    return output, 0


