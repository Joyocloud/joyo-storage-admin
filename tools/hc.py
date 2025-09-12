#!/usr/bin/env python3
import argparse, sys, os
import json, time, subprocess

PROG = 'hc'
CEPHUSER = 'admin'
HCIOPT = ''

CLUSTER = os.environ.get("CLUSTER")
if not CLUSTER:
    filename = '/etc/ceph/hciceph.cluster'
    if os.path.exists(filename):
        with open(filename, "r") as f:
            CLUSTER = f.read()

if not CLUSTER:
    CLUSTER = 'ceph'

ETCD_ENDPOINTS = os.environ.get("ETCD_ENDPOINTS")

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

def simple_runcmd(cmd):
    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        print(output)
        sys.exit(status)
    for line in output.split('\n'):
        print('\t', line)

def infoall():
    ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS

    print("ETCD Health is:")
    cmd = 'etcdctl ' + ETCDCTL_OPTS + ' cluster-health'
    simple_runcmd(cmd)

    print("Ceph Cluster Health is:")
    #cmd = 'ceph ' + HCIOPT + ' health'
    cmd = 'ceph ' + HCIOPT + ' -s '
    simple_runcmd(cmd)

def usagestatus():
    print(PROG + " -a")
    print(PROG + " health <detail>")
    print(PROG + " -s | status")
    print(PROG + " -w")
    print(PROG + " mon_status <-f json|json-pretty|xml|xml-pretty")
    print(PROG + " quorum_status  <-f json|json-pretty|xml|xml-pretty")
    print(PROG + " mon stat")
    print(PROG + " osd stat")
    print(PROG + " pg stat")
    print(PROG + " mds stat")
    print(PROG + " mon dump <epoch>")
    print(PROG + " osd dump <epoch>")
    print(PROG + " mds dump <epoch>")
    print(PROG + " fs dump <epoch>")
    print(PROG + " pg dump {all|summary|sum|delta|pools|osds|pgs|pgs_brief}")
    print(PROG + " pg dump_pools_json")
    print(PROG + " pg dump_json {all|summary|sum|pools|osds|pgs}")
    print(PROG + " pg dump_stuck {inactive|unclean|stale|undersized|degraded}")
    print(PROG + " osd tree")
    print(PROG + " osd crush tree")

def usageall():
    print("Command Format is : ", end=' ')
    usagepool()
    print()
    usageec()
    print()
    usagetier()
    print()
    usageconfig()
    print()
    usagetools()
    print()
    usagecrush()
    print()
    usagerule()
    print()
    usageobj()
    print()
    usagemon()
    print()
    usageui()
    print()
    usagepg()
    print()
    usageosd()
    print()
    usagestatus()
    print()
    print(PROG + " pool | obj | crush | rule | ec | tier | config | tools | mon | pg | osd | info | etcd | dashboard")
    sys.exit(1)

def wrongformat(operate, command):
    print("ERROR             : command({}) format is error".format(command))
    print("Command Format is : \n", end=' ')
    if operate == 'pool':
        usagepool(command)
    elif operate == 'ec':
        usageec(command)
    elif operate == 'tier':
        usagetier(command)
    elif operate == 'config':
        usageconfig(command)
    elif operate == 'tools':
        usagetools(command)
    elif operate == 'crush':
        usagecrush(command)
    elif operate == 'rule':
        usagerule(command)
    elif operate == 'obj':
        usageobj(command)
    elif operate == 'mon':
        usagemon(command)
    elif operate == 'dashboard':
        usageui(command)
    elif operate == 'pg':
        usagepg(command)
    elif operate == 'osd':
        usageosd(command)
    sys.exit(1)

def runcmd(cmds, verbose, dryrun):
    if not cmds:
        return

    if dryrun:
        print("next command will run:")
        for cmd in cmds:
            print('\t', cmd)
        sys.exit(1)

    if verbose:
        print("next command will run:")
    for cmd in cmds:
        if verbose:
            print('\t', cmd)
        (status, output) = getstatusoutput(cmd)
        if status:
            print("ERROR : *****************************Not Finish the command, stop it****************************")
            print("ERROR : Find error for run command")
            print(output)
            sys.exit(1)
        if output:
            print(output)

def usagepool(command=None):
    if not command or command == 'help':
        print(PROG + " pool help")
    if not command or command == 'ls':
        print(PROG + " pool ls")
    if not command or command == 'lsall':
        print(PROG + " pool lsall")
    if not command or command == 'df':
        print(PROG + " pool df <poolname>")
    if not command or command == 'create':
        print(PROG + " pool create poolname pgnum <pgpnum>  : not for ec pool")
    if not command or command == 'rm':
        print(PROG + " pool rm poolname -f                  : dangerous")
    if not command or command == 'purge':
        print(PROG + " pool purge poolname -f               : dangerous")
    if not command or command == 'rename':
        print(PROG + " pool rename poolname newpoolname")
    if not command or command == 'cp':
        print(PROG + " pool cp srcpool destpool")
    if not command or command == 'mksnap':
        print(PROG + " pool mksnap poolname snapname")
    if not command or command == 'lssnap':
        print(PROG + " pool lssnap poolname")
    if not command or command == 'rmsnap':
        print(PROG + " pool rmsnap poolname snapname -f")
    if not command or command == 'get-quota':
        print(PROG + " pool get-quota poolname")
    if not command or command == 'set-quota':
        print(PROG + " pool set-quota poolname <-m maxbytes | maxobjects>")
    if not command or command == 'export':
        print(PROG + " pool export poolname tofile")
    if not command or command == 'import':
        print(PROG + " pool import poolname fromfile")
    if not command or command == 'stats':
        print(PROG + " pool stats <poolname>")
    if not command or command == 'get':
        print(PROG + " pool get poolname")
    if not command or command == 'set':
        print(PROG + " pool set poolname attribute value -f")
    if not command or command == 'enable':
        print(PROG + " pool enable poolname application")
    if not command or command == 'disable':
        print(PROG + " pool disable poolname application -f")

def poolprocess(args):
    poolname  = args.poolname
    parameter = args.parameter
    paralen   = len(parameter)
    command   = args.command
    force     = args.force
    mode      = args.mode
    verbose   = args.verbose
    cmds = []

    if command == 'help':
        usagepool()
        sys.exit(0)
    if command == 'ls':
        if poolname or parameter or force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool ls'
        cmds.append(cmd)
    elif command == 'lsall':
        if poolname or parameter or force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool ls detail'
        cmds.append(cmd)
    elif command == 'df':
        if paralen != 0 or force:
            wrongformat('pool', command)
        cmd = 'rados ' + HCIOPT + ' df'
        if poolname:
            cmd = cmd + ' -p ' + poolname
        cmds.append(cmd)
    elif command == 'create':
        if not poolname or (paralen != 1 and paralen != 2) or force:
            wrongformat('pool', command)
        if paralen == 1:
            pgnum   = parameter[0]
            pgpnum  = parameter[0]
        else:
            pgnum   = parameter[0]
            pgpnum  = parameter[1]
        cmd = 'ceph ' + HCIOPT + ' osd pool create ' + poolname + ' ' + pgnum + ' ' + pgpnum
        cmds.append(cmd)
    elif command == 'rm':
        if not force or not poolname or paralen != 0:
            wrongformat('pool', command)
        cmd = "ceph " + HCIOPT + " osd pool rm " + poolname + ' ' + poolname + " --yes-i-really-really-mean-it"
        cmds.append(cmd)
    elif command == 'purge':
        if not force or not poolname or paralen != 0:
            wrongformat('pool', command)
        cmd = "rados " + HCIOPT + " purge " + poolname + ' ' + " --yes-i-really-really-mean-it"
        cmds.append(cmd)
    elif command == 'rename':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool rename ' + poolname + ' ' + parameter[0]
        cmds.append(cmd)
    elif command == 'cp':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        cmd = 'rados ' + HCIOPT + ' cppool ' + poolname + ' ' + parameter[0]
        cmds.append(cmd)
    elif command == 'mksnap':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool mksnap ' + poolname + ' ' + parameter[0]
        cmds.append(cmd)
    elif command == 'lssnap':
        if not poolname or paralen != 0 or force:
            wrongformat('pool', command)
        cmd = 'rados ' + HCIOPT + ' lssnap -p ' + poolname
        cmds.append(cmd)
    elif command == 'rmsnap':
        if not poolname or paralen != 1 or not force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool rmsnap ' + poolname + ' ' + parameter[0]
        cmds.append(cmd)
    elif command == 'set-quota':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        if mode == 'maxobjs':
            cmd = 'ceph ' + HCIOPT + ' osd pool set-quota ' + poolname + ' max_objects ' + parameter[0]
        else:
            cmd = 'ceph ' + HCIOPT + ' osd pool set-quota ' + poolname + ' max_bytes ' + parameter[0]
        cmds.append(cmd)
    elif command == 'get-quota':
        if not poolname or paralen != 0 or force:
            wrongformat('pool', command)
        if poolname == 'all':
            cmd = 'ceph ' + HCIOPT + ' osd pool ls'
            result = getcmd_json(cmd, None)
            if not result:
                print("Can't find any pool")
                exit()
            for onepool in result:
                cmd = 'ceph ' + HCIOPT + ' osd pool get-quota ' + onepool
                cmds.append(cmd)
        else:
            cmd = 'ceph ' + HCIOPT + ' osd pool get-quota ' + poolname
            cmds.append(cmd)

    elif command == 'export':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        cmd = 'rados ' + HCIOPT + ' export -p ' + poolname + ' ' + parameter[0]
        cmds.append(cmd)
    elif command == 'import':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        cmd = 'rados ' + HCIOPT + ' import -p ' + poolname + ' ' + parameter[0]
        cmds.append(cmd)
    elif command == 'stats':
        if paralen != 0 or force:
            wrongformat('pool', command)
        if poolname:
            cmd = 'ceph ' + HCIOPT + ' osd pool stats ' + poolname
        else:
            cmd = 'ceph ' + HCIOPT + ' osd pool stats '
        cmds.append(cmd)
    elif command == 'get':
        if not poolname or paralen != 0 or force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool get ' + poolname + ' all'
        cmds.append(cmd)
    elif command == 'set':
        if not poolname or paralen != 2 or not force:
            wrongformat('pool', command)
        cmd = 'ceph ' + HCIOPT + ' osd pool set ' + poolname + ' ' + parameter[0] + ' ' + parameter[1]
        cmds.append(cmd)
    elif command == 'enable':
        if not poolname or paralen != 1 or force:
            wrongformat('pool', command)
        application = parameter[0]
        cmd = 'ceph ' + HCIOPT + ' osd pool application ' + command + ' ' + poolname + ' ' + application + ' --yes-i-really-mean-it'
        cmds.append(cmd)
    elif command == 'disable':
        if not poolname or paralen != 1 or not force:
            wrongformat('pool', command)
        application = parameter[0]
        cmd = 'ceph ' + HCIOPT + ' osd pool application ' + command + ' ' + poolname + ' ' + application + ' --yes-i-really-mean-it'
        cmds.append(cmd)

    runcmd(cmds, verbose, args.dryrun)
    
def usageec(command=None):
    if command == 'profile' or command == 'rule' :
        print()
    if not command or command == 'create':
        print(PROG + " ec create poolname pgnum <pgpnum> <profile> <ecrule>")
    if not command or command == 'profile' or command == 'profile_ls':
        print(PROG + " ec profile ls")
    if not command or command == 'profile' or command == 'profile_get':
        print(PROG + " ec profile get <profilename>")
    if not command or command == 'profile' or command == 'profile_create':
        print(PROG + " ec profile create profilename parameterlist     : ")
        print("      example: hc ec profile create set k=2 m=1 crush-root=newtree crush-device-class=hdd crush-failure-domain=rack")
    if not command or command == 'profile' or command == 'profile_rm':
        print(PROG + " ec profile rm profilename")
    if not command or command == 'rule' or command == 'rule_ls':
        print(PROG + " ec rule ls                                   : just for ec rule")
    if not command or command == 'rule' or command == 'rule_dump':
        print(PROG + " ec rule dump <rulename>                      : just for ec rule")
    if not command or command == 'rule' or command == 'rule_rm':
        print(PROG + " ec rule rm rulename                          : just for ec rule")
    if not command or command == 'rule' or command == 'rule_create':
        print(PROG + " ec rule create rulename profile   : example hc rule create ecrule1 ecprofile1")

def get_ecrules():
    cmd = "ceph " + HCIOPT + " osd crush rule dump"
    result = getcmd_json(cmd, None)
    ecrulenames = []
    for onerule in result:
        for onestep in onerule['steps']:
            if onestep['op'] == 'chooseleaf_indep' or onestep['op'] == 'choose_indep':
                ecrulenames.append(onerule['rule_name'])
                break
    return ecrulenames

def get_ecruledump(rulename):
    if rulename:
        cmd = "ceph " + HCIOPT + " osd crush rule dump " + rulename
        result = getcmd_json(cmd, None)
        isecrule = False
        for onestep in result['steps']:
            if onestep['op'] == 'chooseleaf_indep' or onestep['op'] == 'choose_indep':
                isecrule = True
                break
        if isecrule:
            return result
        else:
            print("Not a EC Rule for : {}".format(rulename))
            sys.exit(1)
    else:
        cmd = "ceph " + HCIOPT + " osd crush rule dump"
        result = getcmd_json(cmd, None)
        ecrules = []
        for onerule in result:
            for onestep in onerule['steps']:
                if onestep['op'] == 'chooseleaf_indep' or onestep['op'] == 'choose_indep':
                    ecrules.append(onerule)
                    break
        return ecrules

def ecprocess(args):
    command = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose

    cmds = []
    if command == 'help':
        usageec()
        sys.exit(0)
    elif command == 'create':
        if paralen != 2 and paralen != 3 and paralen != 4 and paralen != 5:
            wrongformat('ec', command)

        poolname = parameter[0]
        pgnum    = parameter[1]
        if paralen >= 3:
            pgpnum   = parameter[2]
        else:
            pgpnum = pgnum

        if paralen == 5:
            profile  = parameter[3]
            ecrule   = parameter[4]
            cmd = 'ceph ' + HCIOPT + ' osd pool create ' + poolname + ' ' + pgnum + ' ' + pgpnum + ' erasure ' + profile + ' ' + ecrule
        elif paralen == 4:
            profile  = parameter[3]
            cmd = 'ceph ' + HCIOPT + ' osd pool create ' + poolname + ' ' + pgnum + ' ' + pgpnum + ' erasure ' + profile
        else:
            cmd = 'ceph ' + HCIOPT + ' osd pool create ' + poolname + ' ' + pgnum + ' ' + pgpnum + ' erasure '
        cmds.append(cmd)
    elif command == 'profile':
        if paralen == 0:
            wrongformat('ec', command)

        subcmd = parameter[0]
        if subcmd == 'ls' :
            if paralen != 1:
                wrongformat('ec', command+'_'+subcmd)
            cmd = "ceph " + HCIOPT + " osd erasure-code-profile ls"
            cmds.append(cmd)
        elif subcmd == 'get':
            if paralen != 1 and paralen != 2:
                wrongformat('ec', command+'_'+subcmd)
            cmd = "ceph " + HCIOPT + " osd erasure-code-profile get"
            if paralen == 2:
                profilename = parameter[1]
                cmd += ' ' + profilename
            else:
                cmd += ' default'
            cmds.append(cmd)
        elif subcmd == 'create':
            if paralen <= 2 :
                wrongformat('ec', command+'_'+subcmd)
            cmd = "ceph " + HCIOPT + " osd erasure-code-profile set"
            profilename = parameter[1]
            cmd += ' ' + profilename
            for item in parameter[2:]:
                key = item.split('=')[0]
                value = item.split('=')[1]
                cmd += ' ' + key + '=' + value
            cmds.append(cmd)
        elif subcmd == 'rm':
            if paralen != 2:
                wrongformat('ec', command+'_'+subcmd)
            cmd = "ceph " + HCIOPT + " osd erasure-code-profile rm"
            profilename = parameter[1]
            cmd += ' ' + profilename
            cmds.append(cmd)
        else:
            wrongformat('ec', command)
    elif command == 'rule':
        if paralen == 0:
            wrongformat('ec', command)

        subcmd = parameter[0]
        if subcmd == 'ls' :
            if paralen != 1:
                wrongformat('ec', command+'_'+subcmd)
            ecrulenames = get_ecrules()
            for onerule in ecrulenames:
                print(onerule)
        elif subcmd == 'dump':
            if paralen != 1 and paralen != 2:
                wrongformat('ec', command+'_'+subcmd)
            if paralen == 2:
                rulename = parameter[1]
            else:
                rulename = None
            ecrules = get_ecruledump(rulename)
            print(json.dumps(ecrules, indent=4))
        elif subcmd == 'rm':
            if paralen != 2:
                wrongformat('ec', command+'_'+subcmd)
            ecrulenames = get_ecrules()
            rulename = parameter[1]
            if rulename in ecrulenames:
                cmd = "ceph " + HCIOPT + " osd crush rule rm " + rulename
                cmds.append(cmd)
            else:
                print("{} rule is not a ec rule".format(rulename))
                sys.exit(1)
        elif subcmd == 'create':
            if paralen != 3:
                wrongformat('ec', command+'_'+subcmd)
            rulename = parameter[1]
            profile  = parameter[2]

            cmd = "ceph " + HCIOPT + " osd crush rule create-erasure " + rulename + ' ' + profile
            cmds.append(cmd)
        else:
            wrongformat('ec', command)

    runcmd(cmds, verbose, args.dryrun)

def getcmd(cmd, verbose):
    if verbose:
        print('\t', cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)

    return output

def getcmd_json(cmd, verbose):
    cmd += ' -f json'
    if verbose:
        print('\t', cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)

    return json.loads(output)

def getcmd_special_json(cmd, verbose):
    cmd += ' -f json'
    if verbose:
        print('\t', cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)
    result = []
    for one in output.split('}'):
        one = one.strip()
        if not one:
            continue
        one += '}'
        result.append(one)
    return json.loads('[' + ','.join(result) + ']')

def usagetier(command=None):
    if not command or command == 'info':
        print(PROG + " tier info <poolname>")
    if not command or command == 'add':
        print(PROG + " tier add storagepool cachepool -m cachemode  : cachemode = writeback|readproxy|none")
    if not command or command == 'rm':
        print(PROG + " tier rm storagepool cachepool -f")
    if not command or command == 'iscanrm':
        print(PROG + " tier iscanrm storagepool cachepool")
    if not command or command == 'cachemode':
        print(PROG + " tier mode cachepool -m cachemode -f          : cachemode = writeback|readproxy|none")
    if not command or command == 'flush':
        print(PROG + " tier flush cachepool")
    if not command or command == 'get':
        print(PROG + " tier get cachepool")
    if not command or command == 'set':
        print(PROG + " tier set cachepool key value -f")
        print("    key : target_max_bytes | target_max_objects")
        print("    key : cache_target_dirty_ratio | cache_target_dirty_high_ratio |cache_target_full_ratio ")
        print("    key : cache_min_flush_age | cache_min_evict_age ")
        print("    key : min_read_recency_for_promote | min_write_recency_for_promote")
        print("    key : hit_set_type | hit_set_count | hit_set_period")

def tierprocess(args):
    cache_attr = ['target_max_bytes', 'target_max_objects', \
                  'cache_target_full_ratio', 'cache_target_dirty_high_ratio', 'cache_target_dirty_ratio', \
                  'cache_min_flush_age', 'cache_min_evict_age', \
                  'min_read_recency_for_promote', 'min_write_recency_for_promote', \
                  'hit_set_type', 'hit_set_count', 'hit_set_period']

    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    cachemode = args.cachemode
    force     = args.force
    verbose   = args.verbose
    dryrun    = args.dryrun
    cmds = []
    if command == 'help':
        usagetier()
        sys.exit(0)

    elif command == 'info':
        try:
            if paralen > 1 or force or cachemode:
                result = {'status':'error', 'result': "parameter is error"}
                if args.format == 'json' or args.format == 'json-pretty':
                    print(json.dumps(result))
                    return
                else:
                    wrongformat('tier', command)

            if paralen == 1:
                cachepool = parameter[0]
            else:
                cachepool = None
            cmd = "ceph " + HCIOPT + " osd pool stats"
            result = getcmd_json(cmd, verbose)
            poolinfo = {}
            for onepool in result:
                poolinfo[str(onepool['pool_id'])] = str(onepool['pool_name']).strip()

            cmd = "ceph " + HCIOPT + " osd crush rule dump"
            result = getcmd_json(cmd, verbose)
            ruleinfo = {}
            for onerule in result:
                ruleinfo[str(onerule['ruleset'])] = str(onerule['rule_name']).strip()

            cmd = "ceph " + HCIOPT + " osd pool ls detail"
            result = getcmd_json(cmd, verbose)
            reJson = []
            for onepool in result:
                if cachepool and onepool['pool_name'] != cachepool:
                    continue
                onepoolRe = {}
                if onepool['tiers']:
                    tiernames = []
                    for tierid in onepool['tiers']:
                        tiernames.append(poolinfo[str(tierid)])
                    onepoolRe['has_tier'] = tiernames

                    wtier = onepool['write_tier']
                    if wtier != -1:
                        onepoolRe['write_tier'] = poolinfo[str(wtier)]
                    else:
                        onepoolRe['write_tier'] = None

                    rtier = onepool['read_tier']
                    if rtier != -1:
                        onepoolRe['read_tier'] = poolinfo[str(rtier)]
                    else:
                        onepoolRe['read_tier'] = None
                else:
                    onepoolRe['has_tier'] = None

                tierof = onepool['tier_of']
                if tierof != -1:
                    onepoolRe['tier_for'] = poolinfo[str(tierof)]
                else:
                    onepoolRe['tier_for'] = None

                onecachemode = onepool['cache_mode']
                if str(onecachemode) != 'none':
                    onepoolRe['cache_mode'] = onecachemode
                else:
                    onepoolRe['cache_mode'] = None
                ruleset = onepool['crush_rule']
                onepoolRe['crush_rulename'] = ruleinfo[str(ruleset)]
                onepoolRe['crush_ruleid'] = str(ruleset)
                onepoolRe['name'] = onepool['pool_name']
                reJson.append(onepoolRe)
            result = {'status':'success', 'result': reJson}
        except Exception as E:
            result = {'status':'error', 'result': str(E)}

        if args.format == 'json':
            print(json.dumps(result))
        elif args.format == 'json-pretty':
            print(json.dumps(result, indent=4))
        else:
            if result['status'] == 'error':
                print(result['result'])
                return
            keys = ['write_tier', 'read_tier', 'tier_for', 'cache_mode', 'crush_rulename', 'crush_ruleid']
            for onepool in result['result']:
                print(onepool['name'] + ' : ')
                if onepool['has_tier']:
                    print('\thas_tier\t: ' + ','.join(onepool['has_tier']))
                else:
                    print('\thas_tier\t: None' )
                for key in keys:
                    if key not in onepool:
                        continue
                    if onepool[key]:
                        print('\t{}\t: {}'.format(key, onepool[key]))
                    else:
                        print('\t{}\t: None'.format(key))
        return

    elif command == 'get':
        if paralen != 1 or force:
            result = {'status':'error', 'result': "parameter is error"}
            if args.format == 'json' or args.format == 'json-pretty':
                print(json.dumps(result))
                return
            else:
                wrongformat('tier', command)

        cachepool = parameter[0]
        cmd = "ceph " + HCIOPT + " osd pool get " + cachepool + ' all'
        if verbose:
            print("next command will run:")
            print('\t', cmd)
        attrlist = getcmd_special_json(cmd, verbose)
        result = {}
        for oneattr in attrlist:
            for key in cache_attr:
                if key in oneattr:
                    result[key] = oneattr[key]

        if args.format == 'json':
            result = {'status':'success', 'result': result}
            print(json.dumps(result))
        elif args.format == 'json-pretty':
            result = {'status':'success', 'result': result}
            print(json.dumps(result, indent=4))
        else:
            if result:
                for key, value in result.items():
                    print('\t' + str(key) + ' : ' + str(value))
            else:
                print("{} pool is not a tier pool".format(cachepool))

    elif command == 'set':
        if paralen != 3 or cachemode or not force:
            wrongformat('tier', command)
        cachepool = parameter[0]
        key = parameter[1]
        value = parameter[2]
        if key not in cache_attr:
            wrongformat('tier', command)
        cmd = "ceph " + HCIOPT + " osd pool set " + cachepool + ' ' + key + ' ' + value
        cmds.append(cmd)

    elif command == 'mode':
        if paralen != 1 or not cachemode or not force:
            wrongformat('tier', command)
        cachepool = parameter[0]
        cmd = "ceph " + HCIOPT + " osd tier cache-mode " + cachepool + ' ' + cachemode
        cmds.append(cmd)

    elif command == 'add':
        if paralen != 2 or not cachemode or force:
            wrongformat('tier', command)
        storagepool = parameter[0]
        cachepool   = parameter[1]
        cmd = "ceph " + HCIOPT + " osd tier add " + storagepool + ' ' + cachepool
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " osd tier cache-mode " + cachepool + ' ' + cachemode
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " osd tier set-overlay " + storagepool + ' ' + cachepool
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " osd pool set " + cachepool + ' hit_set_type bloom'
        cmds.append(cmd)

    elif command == 'flush':
        if paralen != 1 or cachemode or force:
            wrongformat('tier', command)
        cachepool   = parameter[0]
        cmd = "rados " + HCIOPT + " -p " + cachepool + ' cache-flush-evict-all'
        #cmds.append(cmd)
        status = os.system(cmd)
        if status:
            sys.exit(1)
        return

    elif command == 'rm':
        if paralen != 2 or cachemode or not force:
            wrongformat('tier', command)
        storagepool = parameter[0]
        cachepool   = parameter[1]

        cmd = "ceph " + HCIOPT + " osd pool ls detail"
        result = getcmd_json(cmd, verbose)
        for onepool in result:
            if cachepool and onepool['pool_name'] != cachepool:
                continue
            cachemode = onepool['cache_mode']
            break
        if cachemode == 'readonly' or cachemode == 'none':
            cmd = "ceph " + HCIOPT + " osd tier cache-mode " + cachepool + ' none'
            cmds.append(cmd)
            cmd = "ceph " + HCIOPT + " osd tier remove " + storagepool + ' ' + cachepool
            cmds.append(cmd)
        else:
            #cmd = "ceph " + HCIOPT + " osd tier cache-mode " + cachepool + ' readproxy --yes-i-really-mean-it'
            cmd = "ceph " + HCIOPT + " osd tier cache-mode " + cachepool + ' readproxy'
            if dryrun:
                print('\t', cmd)
            else:
                result = getcmd(cmd, verbose)
            cmd = "rados " + HCIOPT + " -p " + cachepool + ' ls'
            result = getcmd_json(cmd, verbose)
            if result:
                print("{} pool has some dirty object, we can't remove tier".format(cachepool))
                cmd = "rados " + HCIOPT + " -p " + cachepool + ' cache-flush-evict-all'
                #result = getcmd(cmd, verbose)
                status = os.system(cmd)
                cmd = "rados " + HCIOPT + " -p " + cachepool + ' ls'
                result = getcmd_json(cmd, verbose)
                if result:
                    print("we try to flush the {} pool, maybe you can remove it later, or rbd unmap the block device".format(cachepool))
                    sys.exit(1)
            else:
                print("{} pool has empty, you can remove tier".format(cachepool))
            cmd = "ceph " + HCIOPT + " osd tier remove-overlay " + storagepool
            cmds.append(cmd)
            cmd = "ceph " + HCIOPT + " osd tier remove " + storagepool + ' ' + cachepool
            cmds.append(cmd)

    elif command == 'iscanrm':
        if paralen != 2 or cachemode or force:
            wrongformat('tier', command)
        storagepool = parameter[0]
        cachepool   = parameter[1]

        cmd = "ceph " + HCIOPT + " osd pool ls detail"
        result = getcmd_json(cmd, verbose)
        for onepool in result:
            if cachepool and onepool['pool_name'] != cachepool:
                continue
            cachemode = onepool['cache_mode']
            break

        print('{} pool cache-mode is : {}'.format(cachepool, cachemode))
        cmd = "rados " + HCIOPT + " -p " + cachepool + ' ls'
        result = getcmd_json(cmd, verbose)
        if result:
            print("{} pool has some dirty object, you can't remove tier".format(cachepool))
            sys.exit(1)
        else:
            print("{} pool is empty, you can remove tier".format(cachepool))
            sys.exit(0)

    runcmd(cmds, verbose, args.dryrun)

def usageconfig(command=None):
    if not command or command == 'getall':
        print(PROG + " config getall                    : get all attr from etcd config for cluster")
    if not command or command == 'get':
        print(PROG + " config get key                   : get attr from etcd config for cluster, short key: keep_osd_tree|cephx")
    if not command or command == 'set':
        print(PROG + " config set key value             : set attr in next start time for cluster, short key: keep_osd_tree|cephx")
    if not command or command == 'rm':
        print(PROG + " config rm key                    : rm attr from etcd config for cluster")
    if not command or command == 'setany':
        print(PROG + " config setany typeid key value   : example setany osd.* osd_crush_update_on_start true")
        print("\t\t typeid is : mon.* osd.* mgr.*, not support mds")
    if not command or command == 'import':
        print(PROG + " config import configfile")
    if not command or command == 'getceph':
        print(PROG + " config getceph subcmd:           : subcmd = conf|newconf|adminkey")
    if not command or command == 'setceph':
        print(PROG + " config setceph newconf")
    if not command or command == 'updatemonmap':
        print(PROG + " config updatemonmap")
    if not command or command == 'show_default_all':
        print(PROG + " config show_default_all          : get default all config for ceph cluster, use showme in real value")
    if not command or command == 'showme':
        print(PROG + " config showme                    : can run in ceph service(mon,mgr,osd,mds,rgw)")
    if not command or command == 'diffme':
        print(PROG + " config diffme                    : can run in ceph service(mon,mgr,osd,mds,rgw)")
    if not command or command == 'getme':
        print(PROG + " config getme key                 : can run in ceph service(mon,mgr,osd,mds,rgw)")
    if not command or command == 'setme':
        print(PROG + " config setme key value           : can run in ceph service(mon,mgr,osd,mds,rgw)")
    if not command or command == 'helpme':
        print(PROG + " config helpme <key>              : can run in ceph service(mon,mgr,osd,mds,rgw)")

def check_configfile(configfile):
    if not os.path.exists(configfile):
        print("Can't for config file for update ceph conf")
        sys.exit(1)
    try:
        with open(configfile, "r") as f:
            while True:
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if not line or line[0] == '#':
                    continue
                key, value = line.split(' ', 1)
                typesvc = key.split('/')[1]
                key = key.split('/')[2]
                if not value or not typesvc or not key:
                    msg = "File format Error : " + line
                    print(msg)
                    sys.exit(1)
    except IOError as err:
        msg = "Read File Error:" + str(err)
        print(msg)
        sys.exit(1)

def import_runconfig(configfile):
    check_configfile(configfile)

    try:
        with open(configfile, "r") as f:
            while True:
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if not line or line[0] == '#':
                    continue
                key, value = line.split(' ', 1)
                typesvc = key.split('/')[1]
                if typesvc == 'auth':
                    continue
                key = key.split('/')[2]
                if typesvc == 'global':
                    svclist = ['mon', 'osd']
                else:
                    svclist = [typesvc]

                for svc in svclist:
                    cmd = "ceph " + HCIOPT + " tell " + svc + ".* config set " + key + " " + value
                    print("set to all {} service : {} = {}".format(svc, key, value))
                    status, output = getstatusoutput(cmd)
                    if status > 0:
                        msg = "import running ceph config  Error: {} {}".format(key, value)
                        print(msg)
                        sys.exit(1)
    except IOError as err:
        msg = "Write File Error:" + str(err)
        print(msg)
        sys.exit(1)
    except Exception as E:
        msg = 'some error occur in input file to import ceph conf'
        print(msg)
        sys.exit(1)

def configprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []

    typeid = None
    if command == 'showme' or command == 'diffme' or command == 'getme' or command == 'setme' or command =='helpme':
        socketdir = '/var/run/ceph'
        prefix = CLUSTER
        for socketfile in os.listdir(socketdir):
            if socketfile.find(prefix) == 0:
                typeid = socketfile[5:-5]
                break
        if not typeid:
            print("Can't find ceph socket to config")
            sys.exit(1)

    if command == 'getceph' or command == 'setceph' or command == 'set_etcd_data' or command == 'reform_etcd_data':
        checkPort = os.environ.get("CHECK_PORT")
        portList = ['50001', '50002', '50003', '50010', '50013', '50016', '50017']
        if not checkPort or checkPort in  portList:
            print("This command can't run in this container : {}".format(command))
            sys.exit(1)

        CLUSTER_PATH = '/ceph-config/' + CLUSTER
        ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS 

    if command == 'help':
        usageconfig()
        sys.exit(0)
    elif command == 'show_default_all':
        if paralen != 0 :
            wrongformat('config', command)
        cmd = "ceph --show-config"
        cmds.append(cmd)
    elif command == 'showme':
        if paralen != 0 :
            wrongformat('config', command)
        cmd = "ceph " + HCIOPT + " daemon " + typeid + " config show"
        cmds.append(cmd)
    elif command == 'diffme':
        if paralen != 0 :
            wrongformat('config', command)
        cmd = "ceph " + HCIOPT + " daemon " + typeid + " config diff"
        cmds.append(cmd)
    elif command == 'getme':
        if paralen != 1 :
            wrongformat('config', command)
        key = parameter[0]
        cmd = "ceph " + HCIOPT + " daemon " + typeid + " config get " + key
        cmds.append(cmd)
    elif command == 'setme':
        if paralen != 2 :
            wrongformat('config', command)
        key = parameter[0]
        value = parameter[1]
        cmd = "ceph " + HCIOPT + " daemon " + typeid + " config set " + key + " " + value
        cmds.append(cmd)
    elif command == 'helpme':
        if paralen != 0 and paralen != 1:
            wrongformat('config', command)
        if paralen == 1:
            key = parameter[0]
            cmd = "ceph " + HCIOPT + " daemon " + typeid + " config help " + key
            cmds.append(cmd)
        else:
            cmd = "ceph " + HCIOPT + " daemon " + typeid + " config help "
            cmds.append(cmd)
    elif command == 'setany':
        if paralen != 3 :
            wrongformat('config', command)
        typeid = parameter[0]
        key = parameter[1]
        value = parameter[2]
        #cmd = "ceph " + HCIOPT + " tell " + typeid + " config set " + key + " " + value
        cmd = "ceph " + HCIOPT + " tell " + typeid + " injectargs --" + key + "=" + value
        cmds.append(cmd)
    elif command == 'import':
        if paralen != 1 :
            wrongformat('config', command)
        configfile = parameter[0]
        import_runconfig(configfile)

        print("update ceph running config from the file : {}".format(configfile))
        print("if you want to change it permenant, you should use tools import_cephconf configfile")
        sys.exit(0)

    elif command == 'get' or command == 'set' or command == 'getall' or command == 'rm':
        if command == 'getall' and paralen != 0 :
            wrongformat('config', command)
        if command == 'get' and paralen != 1 :
            wrongformat('config', command)
        if command == 'set' and paralen != 2 :
            wrongformat('config', command)
        if command == 'rm' and paralen != 1 :
            wrongformat('config', command)

        CLUSTER_PATH = '/ceph-config/' + CLUSTER
        ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS

        if command == 'get':
            key = parameter[0]
            if key == 'keep_osd_tree':
                key = 'osd/osd_crush_update_on_start'            
                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/' + key
                result = getcmd(cmd, verbose)
                if result == 'false':
                    print('keep_osd_tree is : true')
                else:
                    print('keep_osd_tree is : false')
                return
            elif key == 'cephx':
                for key in  ['auth_client_required', 'auth_cluster_required', 'auth_service_required']:
                    cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/global/' + key
                    (status, output) = getstatusoutput(cmd)
                    if not status:
                        print(key, '\t is : ', output)
                    else:
                        print("Can't find {} to store in etcd".format(key))
                        sys.exit(1)
                return
            else:
                if len(key.split('/')) == 1:
                    keylist = key.split('_')
                    prefix = None
                    if len(keylist) > 1:
                        prefix = keylist[0]
                    section = 'global'
                    if prefix:
                        sectList = ['mon', 'mgr', 'osd', 'mds']
                        clientList = ['client', 'rbd', 'rgw']
                        if prefix in sectList:
                            section = prefix
                        elif prefix in clientList:
                            section = 'client'
                        else:
                            section = 'global'
                else:
                    section = key.split('/')[0]
                    key = key.split('/')[1]

                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/' + section + '/' + key
                cmds.append(cmd)
            #runcmd(cmds, True, args.dryrun)
            #return

        elif command == 'set':
            key = parameter[0]
            value = parameter[1]
            if key == 'keep_osd_tree':
                key = 'osd/osd_crush_update_on_start'
                if value == 'true':
                    value = 'false'
                elif value == 'false':
                    value = 'true'
                else:
                    print("value is only true|false for keep_osd_tree")
                    sys.exit(1)
                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/' + key + ' ' + value
                cmds.append(cmd)

                runcmd(cmds, verbose, args.dryrun)
                if parameter[1] == 'true':
                    print("set keep_osd_tree=true, same with osd/osd_crush_update_on_start=false")
                else:
                    print("set keep_osd_tree=false, same with osd/osd_crush_update_on_start=true")
                return

            elif key == 'cephx':
                if value == 'true':
                    value = 'cephx'
                elif value == 'false':
                    value = 'none'
                else:
                    print("value is only true|false for cephx")
                    sys.exit(1)
                for key in  ['auth_client_required', 'auth_cluster_required', 'auth_service_required']:
                    cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/global/' + key + ' ' + value
                    cmds.append(cmd)
                print("You should restart the cluster to make cephx protocl valid")
            else:
                if len(key.split('/')) == 1:
                    keylist = key.split('_')
                    prefix = None
                    if len(keylist) > 1:
                        prefix = keylist[0]
                    section = 'global'
                    if prefix:
                        sectList = ['mon', 'mgr', 'osd', 'mds']
                        clientList = ['client', 'rbd', 'rgw']
                        if prefix in sectList:
                            section = prefix
                        elif prefix in clientList:
                            section = 'client'
                        else:
                            section = 'global'
                else:
                    section = key.split('/')[0]
                    key = key.split('/')[1]

                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/' + section + '/' + key + ' ' + value
                cmds.append(cmd)
            #runcmd(cmds, True, args.dryrun)
            #return

        elif command == 'rm':
            key = parameter[0]
            if len(key.split('/')) == 1:
                keylist = key.split('_')
                prefix = None
                if len(keylist) > 1:
                    prefix = keylist[0]
                section = 'global'
                if prefix:
                    sectList = ['mon', 'mgr', 'osd', 'mds']
                    clientList = ['client', 'rbd', 'rgw']
                    if prefix in sectList:
                        section = prefix
                    elif prefix in clientList:
                        section = 'client'
                    else:
                        section = 'global'
            else:
                section = key.split('/')[0]
                key = key.split('/')[1]

            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' rm ' + CLUSTER_PATH + '/' + section + '/' + key
            cmds.append(cmd)
        #runcmd(cmds, True, args.dryrun)
        #return

        else:
            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' ls -r ' + CLUSTER_PATH
            status, output = getstatusoutput(cmd)
            lines = output.split('\n')
            if not lines:
                exit(0)

            keys = {}
            lastkeys = []
            for key in lines:
                skipkey = ['monmap', 'bootstrapOsdKeyring', 'bootstrapRbdKeyring', 'bootstrapMdsKeyring', \
                           'bootstrapRgwKeyring', 'adminKeyring', 'monKeyring', 'monSetupComplete', \
                           'hcicephdb', 'hcicephrundb', 'clientKey', 'clientKeyring']
                if not key:
                    continue
                lastkey = key.split('/')[-1]
                if lastkey in skipkey:
                    continue
                if key.find('/mon_host/') > 0:
                    continue
                section = key.split('/')[-2]
                lastkey = section + '/' + lastkey
                lastkeys.append(lastkey)
                keys[lastkey] = key

            if not lastkeys:
                exit(0)
            lastkeys = sorted(lastkeys)
            for lastkey in lastkeys:
                key = keys[lastkey]
                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + key
                status, value = getstatusoutput(cmd)
                if status > 0:
                    continue
                print(lastkey + ' ' + value.strip())
            return
    elif command == 'getceph':
        if paralen != 1 :
            wrongformat('config', command)

        etcdlist = ETCD_ENDPOINTS.split(',')
        nodelist=''
        for onenode in etcdlist:
            nodelist += "-node " + onenode + ' '

        subcmd = parameter[0]
        if subcmd == 'conf':
            KV_TYPE = os.environ.get("KV_TYPE")
            if not KV_TYPE:
                KV_TYPE = 'etcd'
            cmd = 'sed -r "s/@CLUSTER@/' + CLUSTER + '/g" /etc/confd/conf.d/ceph.conf.toml.in > /etc/confd/conf.d/ceph.conf.toml'
            cmds.append(cmd)
            cmd = 'confd -onetime -backend ' + KV_TYPE + ' ' + nodelist + ' -prefix=' + CLUSTER_PATH + '/'
            cmds.append(cmd)
        elif subcmd == 'adminkey':
            keyfile = '/etc/ceph/' + CLUSTER + '.client.admin.keyring'
            if os.path.exists(keyfile):
                print("adminkey is already exist")
            else:
                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/adminKeyring > ' + keyfile
                cmds.append(cmd)
        elif subcmd == 'newconf':
            conffile = '/etc/ceph/' + CLUSTER + '.conf'
            if os.path.exists(conffile):
                print("conf file is already exist")
            else:
                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/newcephconf | uudecode -o ' + conffile
                cmds.append(cmd)
        else:
            wrongformat('config', command)
    elif command == 'setceph':
        if paralen != 1 :
            wrongformat('config', command)
        subcmd = parameter[0]
        if subcmd == 'newconf':
            conffile = '/etc/ceph/' + CLUSTER + '.conf'
            cmd = 'uuencode ' + conffile + ' - | etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/newcephconf '
            cmds.append(cmd)
        else:
            wrongformat('config', command)
    elif command == 'updatemonmap':
        if paralen != 0 :
            wrongformat('config', command)
        cmd = 'timeout 15 ceph ' + HCIOPT + ' mon getmap -o /tmp/.monmap'
        getcmd(cmd, verbose)
        CLUSTER_PATH = '/ceph-config/' + CLUSTER
        ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS 

        print("Monmap successfully retrieved. Updating KV store.")
        cmd = 'uuencode /tmp/.monmap - | etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/monmap'
        cmds.append(cmd)
        cmd = 'rm -f /tmp/.monmap'
        cmds.append(cmd)
    elif command == 'set_etcd_data':
        if paralen != 0 :
            wrongformat('config', command)

        for etcddir in ['auth', 'global', 'mon', 'mds', 'osd', 'client']:
            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' mkdir ' + CLUSTER_PATH + '/' + etcddir + \
                  ' > /dev/null 2>&1  || echo ' + etcddir + ' key already exists'
            cmds.append(cmd)
        cmd = 'ceph ' + HCIOPT + ' fsid'
        fsid = getcmd(cmd, verbose)
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/auth/fsid ' + fsid
        cmds.append(cmd)

        ADMIN_KEYRING = '/etc/ceph/' + CLUSTER + '.client.admin.keyring'
        MON_KEYRING   = '/etc/ceph/' + CLUSTER + '.mon.keyring'
        if not os.path.exists(MON_KEYRING):
            HOSTNAME    = getcmd('hostname', verbose)
            MON_KEYRING = '/var/lib/ceph/mon/' + CLUSTER + '-' + HOSTNAME + '/keyring'

        MDS_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-mds/' + CLUSTER + '.keyring'
        RGW_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-rgw/' + CLUSTER + '.keyring'
        OSD_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-osd/' + CLUSTER + '.keyring'
        RBD_MIRROR_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-rbd/' + CLUSTER + '.keyring'
        MONMAP = '/etc/ceph/monmap-' + CLUSTER

        keydict = {}
        keydict['bootstrapMdsKeyring'] = MDS_BOOTSTRAP_KEYRING
        keydict['bootstrapRgwKeyring'] = RGW_BOOTSTRAP_KEYRING
        keydict['bootstrapOsdKeyring'] = OSD_BOOTSTRAP_KEYRING
        keydict['bootstrapRbdKeyring'] = RBD_MIRROR_BOOTSTRAP_KEYRING
        for key, value in keydict.items():
            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/' + key + ' < ' + value
            cmds.append(cmd)

        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/monKeyring < ' + MON_KEYRING
        cmds.append(cmd)
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/adminKeyring < ' + ADMIN_KEYRING
        cmds.append(cmd)

        command = 'hc auth list | grep client.hciclient'
        (status, output) = getstatusoutput(command)
        if not status:
            cmd = 'hc auth get client.hciclient | etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/clientKeyring'
            cmds.append(cmd)
            cmd = 'hc auth get-key client.hciclient | etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/clientKey'
            cmds.append(cmd)

        cmd = 'echo "Trying to get the most recent monmap..."'
        cmds.append(cmd)
        cmd = 'timeout 15 ceph ' + HCIOPT + ' mon getmap -o ' + MONMAP
        cmds.append(cmd)
        cmd = 'echo "Monmap successfully retrieved. Updating KV store."'
        cmds.append(cmd)
        cmd = 'uuencode ' + MONMAP + ' - | etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/monmap'
        cmds.append(cmd)
        cmd = 'rm -f ' + MONMAP
        cmds.append(cmd)

    elif command == 'reform_etcd_data':
        print("hc config reform_etcd_data fsid mon_host")
        print("this command only can run in mon container, but doesn't need OK mon")
        print("fsid: this is cluster fsid, you can get it from ceph.conf file")
        print("mon_host: this is all mon IP, you can get it from ceph.conf file, but for change IP,you should point it by yourself")
        while True:
            confirm = raw_input("This will reform etcd data, Do you want to do it, please confirm it(Y/N):")
            if confirm == 'Y' or confirm =='N':
                break

        if paralen != 2 :
            wrongformat('config', command)

        fsid     = parameter[0]
        mon_host = parameter[1]
        for etcddir in ['auth', 'global', 'mon', 'mds', 'osd', 'client']:
            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' mkdir ' + CLUSTER_PATH + '/' + etcddir + \
                  ' > /dev/null 2>&1  || echo ' + etcddir + ' key already exists'
            cmds.append(cmd)
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/auth/fsid ' + fsid
        cmds.append(cmd)

        ADMIN_KEYRING = '/etc/ceph/' + CLUSTER + '.client.admin.keyring'
        MON_KEYRING   = '/etc/ceph/' + CLUSTER + '.mon.keyring'
        if not os.path.exists(MON_KEYRING):
            HOSTNAME    = getcmd('hostname', verbose)
            MON_KEYRING = '/var/lib/ceph/mon/' + CLUSTER + '-' + HOSTNAME + '/keyring'

        MDS_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-mds/' + CLUSTER + '.keyring'
        RGW_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-rgw/' + CLUSTER + '.keyring'
        OSD_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-osd/' + CLUSTER + '.keyring'
        RBD_MIRROR_BOOTSTRAP_KEYRING = '/var/lib/ceph/bootstrap-rbd/' + CLUSTER + '.keyring'
        MONMAP = '/etc/ceph/monmap-' + CLUSTER

        keydict = {}
        keydict['bootstrapMdsKeyring'] = MDS_BOOTSTRAP_KEYRING
        keydict['bootstrapRgwKeyring'] = RGW_BOOTSTRAP_KEYRING
        keydict['bootstrapOsdKeyring'] = OSD_BOOTSTRAP_KEYRING
        keydict['bootstrapRbdKeyring'] = RBD_MIRROR_BOOTSTRAP_KEYRING
        for key, value in keydict.items():
            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/' + key + ' < ' + value
            cmds.append(cmd)

        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/monKeyring < ' + MON_KEYRING
        cmds.append(cmd)
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/adminKeyring < ' + ADMIN_KEYRING
        cmds.append(cmd)
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/monSetupComplete true'
        cmds.append(cmd)
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/mon_host ' + mon_host
        cmds.append(cmd)

    runcmd(cmds, verbose, args.dryrun)

def usagetools(command=None):
    if not command or command == 'activemgr':
        print(PROG + " tools activemgr")
    if not command or command == 'rmosd':
        print(PROG + " tools rmosd osd_num            : osd_num should be down state")
    if not command or command == 'mountnas':
        print(PROG + " tools mountnas -u usename")
    if not command or command == 'startcephfs':
        print(PROG + " tools startcephfs")
    if not command or command == 'stopcephfs':
        print(PROG + " tools stopcephfs")
    if not command or command == 'update_cephconf':
        print(PROG + " tools update_cephconf configfile")
    if not command or command == 'recover':
        print(PROG + " tools recover {start|stop|viewme|default|small|middle|fast}")

def get_monip():
    cmd = 'ceph ' + HCIOPT + ' quorum_status'
    content = getcmd_json(cmd, None)
    monname = content['quorum_leader_name']
    monips = []
    for mons in content['monmap']['mons'] :
        if 'public_addr' in mons:
            monip =  mons['public_addr']
        else:
            monip =  mons['addr']
        monips.append(monip.split('/')[0])
    if not monips:
        print("can't find mount ip. mount cephfs failed")
        return 1

    MON_IP = ','.join(monips)
    return MON_IP

def mountnas(verbose, dryrun):
    MON_IP = get_monip()
    if CEPHUSER == 'admin':
        cmd = 'ceph ' + HCIOPT + ' auth get-key client.admin'
    else:
        ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS
        CLUSTER_PATH = '/ceph-config/' + CLUSTER
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/clientKey'
    secretkey = getcmd(cmd, None)
    NAS_PATH = os.environ.get("NAS_PATH")

    mount = getcmd('mount', None)
    if mount.find(MON_IP+':/') >= 0 :
        print("mount is ok")
        return 0

    #cmd = 'mount -t ceph ' + MON_IP + ':/ ' + NAS_PATH + ' -o name=admin,secret=' + secretkey
    cmd = 'mount -t ceph ' + MON_IP + ':/ ' + NAS_PATH + ' -o name=' + str(CEPHUSER) + ',secret=' + str(secretkey)

    if verbose:
        print("next command will run:")
    if dryrun:
        print('\t', cmd)
        sys.exit(1)

    getcmd(cmd, verbose)
    print("mount cephfs " + MON_IP + ":/ to " + NAS_PATH)
    return 0

def import_cephconfig(configfile):
    check_configfile(configfile)

    ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS
    try:
        rootkey = '/ceph-config/' + CLUSTER + '/'
        with open(configfile, "r") as f:
            while True:
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if not line or line[0] == '#':
                    continue
                key, value = line.split(' ', 1)
                key = rootkey + key
                cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + key + '  ' + "'" + value + "'"
                print("set or update {} : {}".format(key, value))
                status, output = getstatusoutput(cmd)
                if status > 0:
                    msg = "etcdctl set data  Error: {} {}".format(key, value)
                    print(msg)
                    sys.exit(1)
    except IOError as err:
        msg = "Write File Error:" + str(err)
        print(msg)
        sys.exit(1)
    except Exception as E:
        msg = 'some error occur in input file to import ceph conf'
        print(msg)
        sys.exit(1)

def runGanesah(verbose, dryrun):
    rpcname = "/usr/sbin/rpcbind"
    ganeshaname = "/usr/bin/ganesha.nfsd"
    isrpcbind = False
    isganesha = False

    cmds = []
    for line in os.popen("ps xa"):
        if line.find(rpcname) >= 0:
            isrpcbind = True
        if line.find(ganeshaname) >= 0:
            isganesha = True
    if not isrpcbind:
        cmd = rpcname
        cmds.append(cmd)
    if not isganesha:
        if CLUSTER != "hciceph" :
            cmd = 'sed -i "s/hciceph.conf/' + CLUSTER + '.conf/" /etc/ganesha/admin-ganesha.conf'
            cmds.append(cmd)
            cmd = 'sed -i "s/hciceph.conf/' + CLUSTER + '.conf/" /etc/ganesha/hciclient-ganesha.conf'
            cmds.append(cmd)
        if CEPHUSER == 'admin':
            cmd = '/usr/bin/ganesha.nfsd -f /etc/ganesha/admin-ganesha.conf -L /var/log/ganesha.log'
        else:
            ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS
            CLUSTER_PATH = '/ceph-config/' + CLUSTER
            cmd = 'etcdctl ' + ETCDCTL_OPTS + ' get ' + CLUSTER_PATH + '/clientKey'
            secretkey = getcmd(cmd, None)
            secretkey = secretkey.replace('/', '\\/').strip()
            cmd = 'sed -i "s/client.hciclient.Secret_Access_Key/' + secretkey + '/" /etc/ganesha/hciclient-ganesha.conf'
            cmds.append(cmd)
            cmd = '/usr/bin/ganesha.nfsd -f /etc/ganesha/hciclient-ganesha.conf -L /var/log/ganesha.log'
        cmds.append(cmd)
        runcmd(cmds, verbose, dryrun)
        print("start nfs service for localhost")
        sys.exit(0)
    else:
        print("already runing.....")

def toolsprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun
    username  = args.user

    cmds = []
    if command == 'help':
        usagetools()
        sys.exit(0)
    elif command == 'activemgr' and not username:
        if paralen != 0 :
            wrongformat('tools', command)
        if dryrun:
            print("This command isn't support dryrun")
            sys.exit(1)
        cmd = 'ceph ' + HCIOPT + ' mgr dump 2>/dev/null'
        result = getcmd_json(cmd, verbose)
        print(result['active_name'])
    elif command == 'rmosd' and not username:
        if paralen != 1 :
            wrongformat('tools', command)
        try: 
            osdnum = int(parameter[0])
        except:
            print("Not valid num : {}".format(parameter[0]))
            sys.exit(1)

        cmd = 'ceph ' + HCIOPT + ' osd tree'
        result = getcmd_json(cmd, verbose)
        hasosd = False
        osdname = 'osd.' + str(osdnum)
        if 'nodes' in result:
            for onerow in result['nodes']:
                if onerow['name'] != osdname:
                    continue
                hasosd = True
                if onerow['status'] == 'up':
                    print("this {} is in up status, can't delete it".format(osdname))
                    sys.exit(1)

        if not hasosd:
            if 'stray' in result:
                for onerow in result['stray']:
                    if onerow['name'] != osdname:
                        continue
                    hasosd = True
                    if onerow['status'] == 'up':
                        print("this {} is in up status, can't delete it".format(osdname))
                        sys.exit(1)

        if not hasosd:
            print("this {} doesn't exist, we will do nothing".format(osdname))
            sys.exit(1)

        cmd = 'ceph ' + HCIOPT + ' osd out ' + osdname
        cmds.append(cmd)
        cmd = 'ceph ' + HCIOPT + ' osd crush remove ' + osdname
        cmds.append(cmd)
        cmd = 'ceph ' + HCIOPT + ' auth del ' + osdname
        cmds.append(cmd)
        cmd = 'ceph ' + HCIOPT + ' osd rm ' + str(osdnum)
        cmds.append(cmd)

    elif command == 'mountnas':
        if paralen != 0 :
            wrongformat('tools', command)
        result = mountnas(verbose, dryrun)
        if result:
            sys.exit(1)
        else:
            NAS_PATH = os.environ.get("NAS_PATH")
            if username:
                cmd = 'chown ' + username + '.' + username + ' ' + NAS_PATH
                getcmd(cmd, None)
            sys.exit(0)
    elif command == 'startcephfs' and not username:
        if paralen != 0 :
            wrongformat('tools', command)
        if not dryrun:
            cmd = 'sed -i "s/hc tools stopganesha/hc tools runganesha/" /start_client.sh'
            os.system(cmd)
        runGanesah(verbose, dryrun)
    elif command == 'runganesha' and not username:
        if paralen != 0 :
            wrongformat('tools', command)
        runGanesah(verbose, dryrun)
    elif command == 'stopganesha' and not username:
        if paralen != 0 :
            wrongformat('tools', command)
        time.sleep(1)
        return
    elif command == 'stopcephfs' and not username:
        if paralen != 0 :
            wrongformat('tools', command)
        if not dryrun:
            cmd = 'sed -i "s/hc tools runganesha/hc tools stopganesha/" /start_client.sh'
            os.system(cmd)

        rpcname = "/usr/sbin/rpcbind"
        ganeshaname = "/usr/bin/ganesha.nfsd"
        isrpcbind = False
        isganesha = False
        for line in os.popen("ps xa"):
            if line.find(rpcname) >= 0:
                isrpcbind = True
            if line.find(ganeshaname) >= 0:
                isganesha = True
        if not isrpcbind and not isganesha:
            print("no runing ganesha.....")
            sys.exit(0)

        while True:
            print("ganesha process is existed. begin to flush the cache")
            if isganesha:
                cmd = 'killall -s SIGUSR1 ganesha.nfsd'
                cmds.append(cmd)
                cmd = 'killall -s SIGTERM ganesha.nfsd'
                cmds.append(cmd)
                cmd = 'sleep 5'
                cmds.append(cmd)
            if isrpcbind:
                cmd = 'killall /usr/sbin/rpcbind'
                cmds.append(cmd)
                cmd = 'sleep 1'
                cmds.append(cmd)
            runcmd(cmds, verbose, dryrun)

            isrpcbind = False
            isganesha = False
            for line in os.popen("ps xa"):
                if line.find(rpcname) >= 0:
                    isrpcbind = True
                if line.find(ganeshaname) >= 0:
                    isganesha = True
            if not isrpcbind and not isganesha:
                print("stop cephfs for localhost")
                sys.exit(0)

    elif command == 'update_cephconf' and not username:
        if paralen != 1 :
            wrongformat('tools', command)
        configfile = parameter[0]
        import_cephconfig(configfile)
        print("update ceph config from the file : {}".format(configfile))
        print("you should restart ceph service for make the new config to valid")
        sys.exit(0)

    elif command == 'recover':
        if paralen != 1 :
            wrongformat('tools', command)
        para = parameter[0]
        if para not in ['start', 'stop', 'viewme', 'default', 'small', 'mid', 'fast']:
            try:
                para = int(para)
            except:
                wrongformat('tools', command)

        keyList = ['osd_max_backfills', 'osd_recovery_max_active', 'osd_recovery_op_priority', \
                   'osd_recovery_max_single_start', 'osd_recovery_priority']
        if para == 'start':
            cmd = 'ceph ' + HCIOPT + ' osd unset nobackfill'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd unset norebalance'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd unset norecover'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd unset noscrub'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd unset nodeep-scrub'
            cmds.append(cmd)
        elif para == 'stop':
            cmd = 'ceph ' + HCIOPT + ' osd set nobackfill'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd set norebalance'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd set norecover'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd set noscrub'
            cmds.append(cmd)
            cmd = 'ceph ' + HCIOPT + ' osd set nodeep-scrub'
            cmds.append(cmd)
        elif para == 'viewme':
            typeid = None
            socketdir = '/var/run/ceph'
            prefix = CLUSTER
            for socketfile in os.listdir(socketdir):
                if socketfile.find(prefix) == 0:
                    cLen = len(CLUSTER)+1
                    typeid = socketfile[cLen:-5]
                    break
            if not typeid:
                print("Can't find ceph socket to viewme, this operation can only run in mon or osd")
                sys.exit(1)

            cmd = "ceph " + HCIOPT + " daemon " + typeid + " config show"
            (status, output) = getstatusoutput(cmd)
            if status:
                print("ERROR : Error to get viewme for recover")
                print(output)
                sys.exit(status)
            result = []
            for line in output.split('\n'):
                for key in keyList:
                    if line.find(key) >= 0:
                        result.append(line)
                        break
            print("Current recover speed : ")
            for line in result:
                print('\t' + line)

        elif para == 'default':
            cmd = 'ceph tell osd.* injectargs --osd-max-backfills 1'
            cmds.append(cmd)
            cmd = 'ceph tell osd.* injectargs --osd-recovery-max-active 3'
            cmds.append(cmd)
            cmd = 'ceph tell osd.* injectargs --osd_recovery_op_priority 3'
            cmds.append(cmd)
            #cmd = 'ceph tell osd.* injectargs --osd_recovery_threads 1'
            #cmds.append(cmd)
            cmd = 'ceph tell osd.* injectargs --osd_recovery_max_single_start 1'
            cmds.append(cmd)
            cmd = 'ceph tell osd.* injectargs --osd_recovery_priority 5'
            cmds.append(cmd)
        else:
            if para == 'small':
                value = str(1)
            elif para == 'mid':
                value = str(5)
            elif para == 'fast':
                value = str(10)
            else:
                value = str(para)
            for key in keyList:
                cmd = 'ceph tell osd.* injectargs --' + key + ' ' + value
                cmds.append(cmd)

    runcmd(cmds, verbose, dryrun)

def usagecrush(command=None):
    if not command or command == 'newroot':
        print(PROG + " crush newroot root=name osds=1,2,3,4 failure=host mode=ec|rc")
    if not command or command == 'rmroot':
        print(PROG + " crush rmroot rootname    : rootname is create by newroot, usually doesn't contain joyocloud prefix")
    if not command or command == 'addbucket':
        print(PROG + " crush addbucket bucketname buckettype parentbucket")
    if not command or command == 'rmbucket':
        print(PROG + " crush rmbucket child <parent>")
    if not command or command == 'mvbucket':
        print(PROG + " crush mvbucket child parent")
    if not command or command == 'mvosd':
        print(PROG + " crush mvosd osdname hostname weight=number")
    if not command or command == 'reweight':
        print(PROG + " crush reweight osdname weightvalue|auto    : auto is only for bluestore osd")
    if not command or command == 'class':
        print(PROG + " crush class ls")
        print(PROG + " crush class ls-osd class")
        print(PROG + " crush class rename <srcname> <dstname>")
        print(PROG + " crush class rm <ids> [<ids>...]")
        print(PROG + " crush class set <classname> <ids> [<ids>...]")
    if not command or command == 'get':
        print(PROG + " crush get rules|buckets|devices|types|tunables|all")
    if not command or command == 'getmap':
        print(PROG + " crush getmap  <-o outfile>")
    if not command or command == 'setmap':
        print(PROG + " crush setmap mapfile -f")
    if not command or command == 'dump':
        print(PROG + " crush dump <-o outfile>")
    if not command or command == 'showtune':
        print(PROG + " crush showtune")
    if not command or command == 'tunables':
        print(PROG + " crush tunables mode -f :   mode = legacy|argonaut|bobtail|firefly|hammer|jewel|optimal|default")
    if not command or command == 'straw__version':
        print(PROG + " crush straw__version 0|1 -f ")
    if not command or command == 'tree':
        print(PROG + " crush tree ")
    if not command or command == 'treeall':
        print(PROG + " crush treeall ")

def crushmap():
    cmd = "ceph " + HCIOPT + " osd crush dump"
    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : Error to get crush map")
        print(output)
        sys.exit(status)
    try:
        crushmap = json.loads(output)
        crushdata = {'rules':[], 'buckets':[], 'devices':[], 'types':[]}
        for key, value in crushmap.items():
            if isinstance(value, dict):
                crushdata[key] = value
            elif isinstance(value, list):
                if key not in crushdata:
                    crushdata[key] == []
                for line in value:
                    crushdata[key].append(line)
            else:
                return None
    except Exception as E:
        msg = 'some error occur: ' + str(E)
        print(msg)
        return None

    return crushdata

def hc_crush_data():
    crushdata = crushmap()
    if not crushdata:
        print("Error : can't get crushmap")
        sys.exit(1)

    newcrush = {}
    newcrush['type_list'] = []
    newcrush['osd_list'] = []
    newcrush['rule_list'] = []
    for key, value in crushdata.items():
        if key != 'types' and key != 'devices' and key != 'rules':
            continue
        newcrush[key] = value
        for onevalue in value:
            if key == 'types':
                newcrush['type_list'].append(str(onevalue['name']))
            elif key == 'devices':
                newcrush['osd_list'].append(onevalue['id'])
            elif key == 'rules':
                newcrush['rule_list'].append(str(onevalue['rule_name']))

    root_types = newcrush['types'][-1]
    buckets_id    = {}
    buckets_types = {}
    newcrush['bucket_id'] = {}
    newcrush['bucket_types'] = {}
    newcrush['bucket_name'] = {}
    for key, value in crushdata.items():
        if key != 'buckets':
            continue

        for line in value:
            name = str(line['name'])
            if name.find('~') > 0:
                continue
            bucket = {}
            bid = line['id']
            tname = str(line['type_name'])
            bucket['name']      = name
            bucket['id']        = bid
            bucket['type_id']   = line['type_id']
            bucket['type_name'] = tname
            bucket['items']     = []
            for one in line['items']:
                bucket['items'].append(one['id'])
            buckets_id[bid]     = bucket
            newcrush['bucket_id'][bid] = bucket
            if tname not in newcrush['bucket_types']:
                newcrush['bucket_types'][tname] = []
            newcrush['bucket_types'][tname].append(bid)
            newcrush['bucket_name'][name] = bid

    newcrush['osdtree'] = {}
    for oneosd in newcrush['devices']:
        onevalue = {}
        onevalue['name'] = oneosd['name']
        osdid = oneosd['id']
        for key, value in newcrush['bucket_id'].items():
            if osdid in value['items']:
                onevalue['hostid'] = value['id']
                onevalue['hostname'] = value['name']
                onevalue['hosttype'] = value['type_name']
                newcrush['osdtree'][osdid] = onevalue
    return newcrush

def crush_newroot(parameter):
    command = 'newroot'
    cmds = []
    rootname = None
    osdlist  = None
    fail     = None
    datamode = None
    for onepara in parameter:
        key = onepara.split('=')[0]
        value = onepara.split('=')[-1]
        if not key or not value:
            wrongformat('crush', command)

        if key == 'root':
            rootname = value
        elif key == 'osds':
            osdlist = value.split(',')
        elif key == 'failure':
            fail = value
        elif key == 'mode':
            datamode = value
        else:
            wrongformat('crush', command)
          
    if not rootname or not osdlist:
        wrongformat('crush', command)

    if datamode != 'rc' and datamode != 'ec':
        print('Error             : mode just support rc|ec, Now is : ', datamode)
        wrongformat('crush', command)

    if not fail:
        print('Error             : fail is missing. Now is : ', fail)
        wrongformat('crush', command)

    newcrush = hc_crush_data()
    if fail not in newcrush['type_list']:
        print("Error             : failure={} must be value bucket type : {}".format(fail, str(newcrush['type_list'])))
        sys.exit(1)

    realrootname = 'joyocloud-' + rootname 
    if realrootname not in newcrush['bucket_name']:
        cmd = "ceph " + HCIOPT + " osd crush add-bucket {} root".format(realrootname)
        cmds.append(cmd)

    add_bucket     = set()
    add_bucketdict = {}
    for osdid in osdlist:
        if not osdid.isdigit():
            print("Error             : osd must be a numer for osds : ", ','.join(osdlist))
            sys.exit(1)
        osdid = int(osdid)
        if osdid not in newcrush['osd_list']:
            print("Error             : osd must be exist id. osd={} doesn't exist ".format(osdid))
            sys.exit(1)

        hostname = newcrush['osdtree'][osdid]['hostname']
        if hostname.find('-'+rootname) > 0:
            continue

        newhostname = hostname + '-' + rootname
        if newhostname in add_bucket:
            continue

        buckettype = newcrush['osdtree'][osdid]['hosttype']
        if hostname not in newcrush['bucket_name']:
            print("Error             : current osd={} and host={} is not valid ".format(osdid, hostname))
            sys.exit(1)

        parentid = newcrush['osdtree'][osdid]['hostid']
        roottype = newcrush['type_list'][-1]
        while True:
            curid = parentid
            parentid = None
            for key, value in newcrush['bucket_id'].items():
                if curid in value['items']:
                    parentid = value['id']
                    break
            if not parentid:
                print("Error             : Can't find bucket id in crushmap : {}".format(parentid))
                sys.exit(1)

            parentname  = newcrush['bucket_id'][parentid]['name']
            parenttype  = newcrush['bucket_id'][parentid]['type_name']
            curname     = newcrush['bucket_id'][curid]['name']
            curtype     = newcrush['bucket_id'][curid]['type_name']

            newcurname  = curname + '-' + rootname
            if parenttype == roottype:
                newparname = realrootname
            else:
                newparname  = parentname + '-' + rootname
            
            add_bucket.add(newcurname)
            if newcurname not in add_bucketdict:
                add_bucketdict[newcurname] = {}
                add_bucketdict[newcurname]['buckettype'] = curtype
                add_bucketdict[newcurname]['parenttype'] = parenttype
                add_bucketdict[newcurname]['parentname'] = newparname

            if parenttype == roottype:
                break

    for bucketname in add_bucket:
        if bucketname not in newcrush['bucket_name']:
            buckettype = add_bucketdict[bucketname]['buckettype']
            cmd = "ceph " + HCIOPT + " osd crush add-bucket {} {}".format(bucketname, buckettype)
            cmds.append(cmd)
            parenttype = add_bucketdict[bucketname]['parenttype']
            parentname = add_bucketdict[bucketname]['parentname']
            cmd = "ceph " + HCIOPT + " osd crush move {} {}={}".format(bucketname, parenttype, parentname)
            cmds.append(cmd)

    for osdid in osdlist:
        osdid = int(osdid)
        hosttype = newcrush['osdtree'][osdid]['hosttype']
        hostname = newcrush['osdtree'][osdid]['hostname']
        if hostname.find('-'+rootname) > 0:
            continue
        hostname = hostname + '-' + rootname
        osdname = newcrush['osdtree'][osdid]['name']
        cmd = "ceph " + HCIOPT + " osd crush move {} {}={}".format(osdname, hosttype, hostname)
        cmds.append(cmd)

    if cmds:
        cmd = "ceph " + HCIOPT + " tell osd.* config set osd_crush_update_on_start false"
        cmds.append(cmd)

        key = 'osd/osd_crush_update_on_start'
        ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS
        CLUSTER_PATH = '/ceph-config/' + CLUSTER
        cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/' + key + ' false'
        cmds.append(cmd)

    newrule = 'rule-' + rootname
    cmd = "ceph " + HCIOPT + " osd crush rule ls -f json"
    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : Error to get crush map")
        print(output)
        sys.exit(status)
    rules = json.loads(output)

    if newrule in rules:
        return cmds

    if datamode == 'ec':
        cmd = "ceph " + HCIOPT + " osd crush rule create-simple " + newrule + ' ' + realrootname + ' ' + fail + ' indep'
        cmds.append(cmd)
    else:
        cmd = "ceph " + HCIOPT + " osd crush rule create-replicated " + newrule + ' ' + realrootname + ' ' + fail
        cmds.append(cmd)

    return cmds

def crush_moveosd(newcrush, osdid, cmds):
    cmd = "ceph " + HCIOPT + " osd metadata {} -f json".format(osdid)
    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : Error to get osd metadata : osdid={}".format(osdid))
        print(output)
        sys.exit(status)

    metadata = json.loads(output)
    hostname = metadata['hostname']
    hosttype = newcrush['osdtree'][osdid]['hosttype']
    osdname = 'osd.' + str(osdid)
    cmd = "ceph " + HCIOPT + " osd crush move {} {}={}".format(osdname, hosttype, hostname)
    cmds.append(cmd)

def stack_bucket(newcrush, curid, parentid, cmds):
    if curid >= 0:
        crush_moveosd(newcrush, curid, cmds)
        return

    for childid in newcrush['bucket_id'][curid]['items']:
        stack_bucket(newcrush, childid, curid, cmds)

    parentname  = newcrush['bucket_id'][parentid]['name']
    curname     = newcrush['bucket_id'][curid]['name']
    cmd = "ceph " + HCIOPT + " osd crush remove {} {}".format(curname, parentname)
    cmds.append(cmd)

def crush_removeroot(parameter):
    rootname = parameter[0]
    newcrush = hc_crush_data()

    cmds = []
    realrootname = 'joyocloud-' + rootname 
    if realrootname not in newcrush['bucket_name']:
        print("Can't find root name : {} . We will do nothing".format(rootname))
        sys.exit(1)

    rootid = newcrush['bucket_name'][realrootname]

    ruleinfo = getRuleInfo()
    cmd = "ceph " + HCIOPT + " osd crush rule dump "
    ruledump = getcmd_json(cmd, None)

    usedRule = []
    for onerule in ruledump:
        if 'steps' not in onerule or not onerule['steps']:
            continue
        for onestep in onerule['steps']:
            if 'item_name' in onestep and onestep['item_name']:
                if onestep['item_name'] == realrootname:
                    usedRule.append(str(onerule['rule_name']))
                    break

    usedPool = set()
    for onerule in usedRule:
        pools = ruleinfo[onerule]['used_by']
        if pools:
            for onepool in pools.split(','):
                usedPool.add(str(onepool))

    if usedPool:
        pools = ','.join(list(usedPool))
        rules = ','.join(usedRule)
        print("Some pool({}) is used in rule({}), for this crush root: {}".format(pools, rules, realrootname))
        print("We will stop the rmroot operation")
        sys.exit(1)
  
    for oneid in newcrush['bucket_id'][rootid]['items']:
        stack_bucket(newcrush, oneid, rootid, cmds)

    rulename = 'rule-' + rootname
    cmd = "ceph " + HCIOPT + " osd crush rule rm " + rulename
    cmds.append(cmd)

    cmd = "ceph " + HCIOPT + " osd crush remove {}".format(realrootname)
    cmds.append(cmd)

    #roottype = newcrush['type_list'][-1]
    #rootnum = len(newcrush['bucket_types'][roottype])
    #if rootnum == 2:
    #    cmd = "ceph " + HCIOPT + " tell osd.* config set osd_crush_update_on_start true"
    #    cmds.append(cmd)

    #    key = 'osd/osd_crush_update_on_start'
    #    ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS
    #    CLUSTER_PATH = '/ceph-config/' + CLUSTER
    #    cmd = 'etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/' + key + ' true'
    #    cmds.append(cmd)

    return cmds

def crushprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    outfile   = args.outfile
    verbose   = args.verbose
    dryrun    = args.dryrun
    force     = args.force

    cmds = []
    if command == 'help':
        usagecrush()
        sys.exit(0)
    elif command == 'dump':
        if paralen != 0 or force:
            wrongformat('crush', command)
        if outfile:
            cmd = "ceph " + HCIOPT + " osd crush dump > " + outfile
        else:
            cmd = "ceph " + HCIOPT + " osd crush dump"
        cmds.append(cmd)

    elif command == 'view':
        if paralen != 0 or force:
            wrongformat('crush', command)
        newcrush = hc_crush_data()
        for key, value in newcrush.items():
            if key == 'bucket_id':
                print(key, " : ")
                for subkey, subvalue in value.items():
                    print('\t', subkey, subvalue)
            elif key == 'osdtree':
                print(key, " : ")
                for subkey, subvalue in value.items():
                    print('\t', subkey, subvalue)
            elif key == 'types' or key == 'devices' or key == 'rules':
                print(key, " : ")
                for one in value:
                    print('\t', one)
            else:
                print(key, " : ")
                print('\t', value)

    elif command == 'newroot':
        if paralen != 4:
            wrongformat('crush', command)
        cmds = crush_newroot(parameter)

        if not cmds:
            print("you have alread create newroot for crush. we will do nothing")
            sys.exit(0)

        if not args.dryrun:
            if not force:
                while True:
                    confirm = input("This will change crushmap, Do you want to do it, please confirm it(Y/N):")
                    if confirm == 'Y' or confirm =='N':
                        break

            nowdate = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
            backdir = '/tmp/ceph/backup/'
            cmd = 'mkdir -p ' + backdir
            getcmd(cmd, None)
            cmd = "ceph " + HCIOPT + " osd getcrushmap -o /tmp/" + CLUSTER + ".crushmap1"
            getcmd(cmd, None)
            backfile = backdir + 'hciceph-crushmap.{}'.format(nowdate)
            cmd = "crushtool -d /tmp/" + CLUSTER + ".crushmap1 -o " + backfile
            getcmd(cmd, None)
            cmd = "rm -f /tmp/" + CLUSTER + ".crushmap1"
            getcmd(cmd, None)
            cmd = "echo update the crushmap, and backup old crushmap to /var/lib/ceph/backup/"
            cmds.append(cmd)

    elif command == 'rmroot':
        if paralen != 1:
            wrongformat('crush', command)
        cmds = crush_removeroot(parameter)
        if not cmds:
            print("you have alread remove root for crush. we will do nothing")
            sys.exit(0)

        if not args.dryrun:
            if not force:
                while True:
                    confirm = input("This will change crushmap, Do you want to do it, please confirm it(Y/N):")
                    if confirm == 'Y' or confirm =='N':
                        break

    elif command == 'mvosd':
        if (paralen != 3 and paralen != 2) or force:
            wrongformat('crush', command)
        osdname = parameter[0]
        hostname = parameter[1]

        if paralen == 2:
            cmd = "ceph " + HCIOPT + " osd crush move {} host={}".format(osdname, hostname)
            cmds.append(cmd)
        else:
            weight = parameter[2].split('=')
            if weight[0] != 'weight':
                print("ERROR\t\t  : {} is not the weight parameter".format(weight[0]))
                wrongformat('crush', command)
            try:
                weightValue = float(weight[1])
            except:
                print("ERROR\t\t  : weight value {} is not the float number".format(weight[1]))
                wrongformat('crush', command)
            #cmd = "ceph " + HCIOPT + " osd crush add {} {} host={}".format(osdname, weightValue, hostname)
            cmd = "ceph " + HCIOPT + " osd crush move {} host={}".format(osdname, hostname)
            cmds.append(cmd)
            cmd = "ceph " + HCIOPT + " osd crush reweight {} {}".format(osdname, weightValue)
            cmds.append(cmd)

    elif command == 'reweight':
        if paralen != 2 or force:
            wrongformat('crush', command)
        osdname = parameter[0]
        weight  = parameter[1]
        if weight == 'auto':
            cmd = "ceph " + HCIOPT + " osd metadata {}".format(osdname)
            (status, output) = getstatusoutput(cmd)
            if status:
                print("ERROR : Find error for run command : ", output)
                sys.exit(1)

            result = json.loads(output)
            weightValue = 0
            if result and result['osd_objectstore']:
                if result['osd_objectstore'] ==  "bluestore" and 'bluestore_bdev_size' in result:
                    blksize = result['bluestore_bdev_size']
                    try:
                        weightValue = float(blksize)
                    except:
                        print("ERROR\t\t  : can't find the right size for {} : ".format(osdname, blksize))
                        wrongformat('crush', command)

                    weightValue = weightValue / 1024 / 1024 / 1024 / 1024
                else:
                    print("ERROR\t\t  : auto is only for bluestore, now is  {} ".format(result['osd_objectstore']))
                    wrongformat('crush', command)

            if weightValue > 0:
                cmd = "ceph " + HCIOPT + " osd crush reweight {} {}".format(osdname, weightValue)
                cmds.append(cmd)
            else:
                print("ERROR\t\t  : can't find the right size for {}".format(osdname))
                wrongformat('crush', command)
        else:
            try:
                weightValue = float(weight)
            except:
                print("ERROR\t\t  : weight value {} is not the float number".format(weight))
                wrongformat('crush', command)

            cmd = "ceph " + HCIOPT + " osd crush reweight {} {}".format(osdname, weightValue)
            cmds.append(cmd)

    elif command == 'mvbucket':
        if paralen != 2 or force:
            wrongformat('crush', command)
        childname = parameter[0]
        parentname = parameter[1]
        newcrush = hc_crush_data()
        parentid = newcrush['bucket_name'][parentname]
        parenttype = newcrush['bucket_id'][parentid]['type_name']
        cmd = "ceph " + HCIOPT + " osd crush move {} {}={}".format(childname, parenttype, parentname)
        cmds.append(cmd)

    elif command == 'addbucket':
        if paralen != 3 or force:
            wrongformat('crush', command)
        bucketname = parameter[0]
        buckettype = parameter[1]
        cmd = "ceph " + HCIOPT + " osd crush add-bucket {} {}".format(bucketname, buckettype)
        cmds.append(cmd)

        parentname = parameter[2]
        newcrush = hc_crush_data()
        parentid = newcrush['bucket_name'][parentname]
        parenttype = newcrush['bucket_id'][parentid]['type_name']
        cmd = "ceph " + HCIOPT + " osd crush move {} {}={}".format(bucketname, parenttype, parentname)
        cmds.append(cmd)

    elif command == 'rmbucket':
        if (paralen != 1 and paralen != 2) or force:
            wrongformat('crush', command)
        childname = parameter[0]
        if paralen == 2:
            parentname = parameter[1]
        else:
            parentname = None
        if parentname:
            cmd = "ceph " + HCIOPT + " osd crush remove {} {}".format(childname, parentname)
        else:
            cmd = "ceph " + HCIOPT + " osd crush remove {}".format(childname)
        cmds.append(cmd)

    elif command == 'class':
        if force or paralen < 1:
            wrongformat('crush', command)
        subcmd = parameter[0]
        if subcmd == 'ls':
            if paralen != 1:
                wrongformat('crush', command)
            cmd = "ceph " + HCIOPT + " osd crush class ls"
            cmds.append(cmd)
        elif subcmd == 'ls-osd':
            if paralen != 1 and paralen != 2:
                wrongformat('crush', command)
            if paralen == 2:
                classname = parameter[1]
                cmd = "ceph " + HCIOPT + " osd crush class ls-osd {}".format(classname)
                cmds.append(cmd)
            else:
                cmd = "ceph " + HCIOPT + " osd crush class ls"
                result = getcmd_json(cmd, None)
                for classname in result:
                    print("Class name is : {}".format(classname))
                    cmd = "ceph " + HCIOPT + " osd crush class ls-osd {}".format(classname)
                    osds = getcmd_json(cmd, verbose)
                    print('\t', osds)
        elif subcmd == 'rename':
            if paralen != 3:
                wrongformat('crush', command)
            srcname = parameter[1]
            destname = parameter[2]
            cmd = "ceph " + HCIOPT + " osd crush class rename {} {}".format(srcname, destname)
            cmds.append(cmd)
        elif subcmd == 'rm':
            if paralen == 1:
                wrongformat('crush', command)
            ids = ' '.join(parameter[1:])
            cmd = "ceph " + HCIOPT + " osd crush rm-device-class {}".format(ids)
            cmds.append(cmd)
        elif subcmd == 'set':
            if paralen == 1 or paralen == 2:
                wrongformat('crush', command)
            classname = parameter[1]
            ids = ' '.join(parameter[2:])
            cmd = "ceph " + HCIOPT + " osd crush set-device-class {} {}".format(classname, ids)
            cmds.append(cmd)
        else:
            wrongformat('crush', command)

    elif command == 'get':
        if paralen != 1 or force:
            wrongformat('crush', command)
        key = parameter[0]
        keylist = ['rules', 'buckets', 'devices', 'types', 'tunables', 'all', 'json'] 
        if key not in keylist:
            wrongformat('crush', command)

        crushdata = crushmap()
        if not crushdata:
            print("Error : can't get crushmap")
            sys.exit(1)

        if key == 'json':
            print(json.dumps(crushdata))
            sys.exit(0)
        elif key == 'all':
            for key, value in crushdata.items():
                if not value:
                    continue
                print('Key : ', key)
                if isinstance(value, list):
                    for line in value:
                        print('\t', end=' ')
                        print(line)
                elif isinstance(value, dict):
                    print('\t', end=' ')
                    print(value)
        else:
            print('Key : ', key)
            value = crushdata[key]
            if isinstance(value, list):
                for line in value:
                    print('\t', end=' ')
                    print(line)
            elif isinstance(value, dict):
                print('\t', end=' ')
                print(value)

    elif command == 'getmap':
        if paralen != 0 or force:
            wrongformat('crush', command)
        cmd = "ceph " + HCIOPT + " osd getcrushmap -o /tmp/" + CLUSTER + ".crushmap"
        cmds.append(cmd)
        if outfile:
            cmd = "crushtool -d /tmp/" + CLUSTER + ".crushmap -o " + outfile
        else:
            cmd = "crushtool -d /tmp/" + CLUSTER + ".crushmap"
        cmds.append(cmd)
        cmd = "rm -f /tmp/" + CLUSTER + ".crushmap"
        cmds.append(cmd)
    elif command == 'setmap':
        if paralen != 1 or not force :
            wrongformat('crush', command)

        mapfile = parameter[0]
        if not os.path.exists(mapfile):
            print("Can't find mapfile : {}".format(mapfile))
            sys.exit(1)

        while True:
            confirm = input("This will change crushmap, Do you want to do it, please confirm it(Y/N):")
            if confirm == 'Y' or confirm =='N':
                break

        nowdate = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        backdir = '/var/lib/ceph/backup/'
        cmd = 'mkdir -p ' + backdir
        getcmd(cmd, None)
        cmd = "ceph " + HCIOPT + " osd getcrushmap -o /tmp/" + CLUSTER + ".crushmap1"
        getcmd(cmd, None)
        backfile = backdir + 'hciceph-crushmap.{}'.format(nowdate)
        cmd = "crushtool -d /tmp/" + CLUSTER + ".crushmap1 -o " + backfile
        getcmd(cmd, None)
        cmd = "rm -f /tmp/" + CLUSTER + ".crushmap1"
        getcmd(cmd, None)

        cmd = "crushtool -c " + mapfile + ' -o /tmp/' + CLUSTER + '.crushmap'
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " osd setcrushmap -i /tmp/" + CLUSTER + ".crushmap"
        cmds.append(cmd)
        cmd = "rm -f /tmp/" + CLUSTER + ".crushmap"
        cmds.append(cmd)

    elif command == 'showtune':
        if paralen != 0 or force:
            wrongformat('crush', command)
        cmd = "ceph " + HCIOPT + " osd crush show-tunables"
        cmds.append(cmd)

    elif command == 'tunables':
        if paralen != 1 or not force:
            wrongformat('crush', command)
        mode = parameter[0]
        cmd = "ceph " + HCIOPT + " osd crush tunables " + mode
        cmds.append(cmd)

    elif command == 'straw__version':
        if paralen != 1 or not force:
            wrongformat('crush', command)
        mode = parameter[0]
        cmd = "ceph " + HCIOPT + " osd crush set-tunable straw_calc_version " + mode
        cmds.append(cmd)

    elif command == 'tree':
        if paralen != 0 or force:
            wrongformat('crush', command)
        cmd = "ceph " + HCIOPT + " osd crush tree"
        cmds.append(cmd)

    elif command == 'treeall':
        if paralen != 0 or force:
            wrongformat('crush', command)
        cmd = "ceph " + HCIOPT + " osd crush tree --show-shadow"
        cmds.append(cmd)

    runcmd(cmds, verbose, dryrun)

def usagerule(command=None):
    if not command or command == 'ls':
        print(PROG + " rule ls")
    if not command or command == 'info':
        print(PROG + " rule info")
    if not command or command == 'dump':
        print(PROG + " rule dump <rulename>")
    if not command or command == 'create':
        print(PROG + " rule create rulename <bucketroot> <buckettype> <class>")
        print('\t bucketroot is rule from step first level bucket, buckettype is the failure domain bucket')
        print('\t class is for specify osd class, or for any osd class')
        print('\t this command is not for ec rule, referece ec comand for ec rule')
    if not command or command == 'rename':
        print(PROG + " rule rename srcname destname")
    if not command or command == 'rm':
        print(PROG + " rule rm rulename")
    if not command or command == 'ls-by-class':
        print(PROG + " rule ls-by-class <class>")

def getRuleInfo():
    cmd = 'ceph ' + HCIOPT + ' osd pool ls detail'
    result = getcmd_json(cmd, None)
    poolrule = {}
    for onepool in result:
        ruleset = str(onepool['crush_rule'])
        poolname = onepool['pool_name']
        if ruleset not in poolrule:
            poolrule[ruleset] = []
        poolrule[ruleset].append(poolname)

    cmd = "ceph " + HCIOPT + " osd crush rule dump"
    result = getcmd_json(cmd, None)
    ruleinfo = {}
    for onerule in result:
        isecrule = False
        for onestep in onerule['steps']:
            if onestep['op'] == 'chooseleaf_indep':
                isecrule = True
        rulename = onerule['rule_name']
        ruleinfo[rulename] = {}
        if isecrule:
            ruleinfo[rulename]['Type'] = 'EC Rule'
        else:
            ruleinfo[rulename]['Type'] = 'Replication Rule'
        ruleinfo[rulename]['min_size'] = onerule['min_size']
        ruleinfo[rulename]['max_size'] = onerule['max_size']
        ruleset = str(onerule['ruleset'])
        ruleinfo[rulename]['ruleset'] = ruleset
        if ruleset in poolrule:
            ruleinfo[rulename]['used_by'] = ','.join(poolrule[ruleset])
        else:
            ruleinfo[rulename]['used_by'] = ''

    return ruleinfo

def ruleprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []
    if command == 'help':
        usagerule()
        sys.exit(0)
    elif command == 'ls':
        if paralen != 0:
            wrongformat('rule', command)
        cmd = "ceph " + HCIOPT + " osd crush rule ls"
        cmds.append(cmd)
    elif command == 'info':
        if paralen != 0 :
            wrongformat('rule', command)
        ruleinfo = getRuleInfo()

        print(json.dumps(ruleinfo, indent=4))

    elif command == 'dump':
        if paralen != 0 and paralen != 1:
            wrongformat('rule', command)

        if paralen == 1:
            rulename = parameter[0]
        else:
            rulename = ''
        cmd = "ceph " + HCIOPT + " osd crush rule dump " + rulename
        cmds.append(cmd)
    elif command == 'rm':
        if paralen != 1:
            wrongformat('rule', command)
        rulename = parameter[0]
        cmd = "ceph " + HCIOPT + " osd crush rule rm " + rulename
        cmds.append(cmd)
    elif command == 'rename':
        if paralen != 2:
            wrongformat('rule', command)

        srcname = parameter[0]
        destname = parameter[1]
        cmd = "ceph " + HCIOPT + " osd crush rule rename " + srcname + ' ' + destname
        cmds.append(cmd)
    elif command == 'create':
        if paralen == 0 or paralen > 4:
            wrongformat('rule', command)

        rulename = parameter[0]
        if paralen == 4:
            bucketroot = parameter[1]
            buckettype = parameter[2]
            classname  = parameter[3]
        elif paralen == 3:
            bucketroot = parameter[1]
            buckettype = parameter[2]
            classname  = ''
        elif paralen == 2:
            bucketroot = parameter[1]
            buckettype = 'host'
            classname  = ''
        else:
            bucketroot = 'default'
            buckettype = 'host'
            classname  = ''

        cmd = "ceph " + HCIOPT + " osd crush rule create-replicated " + rulename + ' ' + bucketroot + ' ' + buckettype + ' ' + classname
        cmds.append(cmd)

    elif command == 'ls-by-class':
        if paralen != 0 and paralen != 1:
            wrongformat('rule', command)
        if paralen == 1:
            classname = parameter[0]
            cmd = "ceph " + HCIOPT + " osd crush rule ls-by-class {}".format(classname)
            cmds.append(cmd)
        else:
            cmd = "ceph " + HCIOPT + " osd crush class ls"
            result = getcmd_json(cmd, None)
            for classname in result:
                print("Class name is : {}".format(classname))
                cmd = "ceph " + HCIOPT + " osd crush rule ls-by-class {}".format(classname)
                result = getcmd(cmd, verbose)
                print('Rule name is : ', result)
            return
    runcmd(cmds, verbose, dryrun)

def usageobj(command=None):
    if not command or command == 'ls':
        print(PROG + " obj poolname ls")
    if not command or command == 'put':
        print(PROG + " obj poolname put object fromfile")
    if not command or command == 'append':
        print(PROG + " obj poolname append object fromfile")
    if not command or command == 'get':
        print(PROG + " obj poolname get object tofile")
    if not command or command == 'create':
        print(PROG + " obj poolname create object")
    if not command or command == 'rm':
        print(PROG + " obj poolname rm object")
    if not command or command == 'cp':
        print(PROG + " obj poolname cp srcobj destobj")
    if not command or command == 'stat':
        print(PROG + " obj poolname stat object")
    if not command or command == 'lssnap':
        print(PROG + " obj poolname lssnap object")
    if not command or command == 'rollsnap':
        print(PROG + " obj poolname rollsnap object snap")
    if not command or command == 'map':
        print(PROG + " obj poolname map object")

def objprocess(args):
    command   = args.command
    poolname  = args.poolname
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []
    if command == 'help':
        usageobj()
        sys.exit(0)
    elif command == 'ls':
        if paralen != 0:
            wrongformat('obj', command)
        cmd = "rados " + HCIOPT + " -p " + poolname + " ls"
        cmds.append(cmd)
    elif command == 'put':
        if paralen != 2 :
            wrongformat('obj', command)
        pobject = parameter[0]
        fromfile = parameter[1]
        cmd = "rados " + HCIOPT + " -p " + poolname + " put " + pobject + ' ' + fromfile
        cmds.append(cmd)
    elif command == 'append':
        if paralen != 2:
            wrongformat('obj', command)
        pobject = parameter[0]
        fromfile = parameter[1]
        cmd = "rados " + HCIOPT + " -p " + poolname + " append " + pobject + ' ' + fromfile
        cmds.append(cmd)
    elif command == 'get':
        if paralen != 2:
            wrongformat('obj', command)
        pobject = parameter[0]
        tofile = parameter[1]
        cmd = "rados " + HCIOPT + " -p " + poolname + " get " + pobject + ' ' + tofile
        cmds.append(cmd)
    elif command == 'create':
        if paralen != 1:
            wrongformat('obj', command)
        pobject = parameter[0]
        cmd = "rados " + HCIOPT + " -p " + poolname + " create " + pobject
        cmds.append(cmd)
    elif command == 'rm':
        if paralen != 1:
            wrongformat('obj', command)
        pobject = parameter[0]
        cmd = "rados " + HCIOPT + " -p " + poolname + " rm " + pobject + ' --force-full'
        cmds.append(cmd)

    elif command == 'rmprefix':
        if paralen != 1:
            wrongformat('obj', command)
        pobject = parameter[0]
        cmd = "rados " + HCIOPT + " -p " + poolname + " ls | grep " + pobject
        output = getcmd(cmd, verbose)
        for line in output.split('\n'):
            if not line:
                continue
            cmd = "rados " + HCIOPT + " -p " + poolname + " rm " + line.strip()
            cmds.append(cmd)

    elif command == 'cp':
        if paralen != 2:
            wrongformat('obj', command)
        srcobj  = parameter[0]
        destobj = parameter[1]
        cmd = "rados " + HCIOPT + " -p " + poolname + " cp " + srcobj + ' ' + destobj
        cmds.append(cmd)
    elif command == 'stat':
        if paralen != 1:
            wrongformat('obj', command)
        pobject = parameter[0]
        cmd = "rados " + HCIOPT + " -p " + poolname + " stat " + pobject
        cmds.append(cmd)
    elif command == 'lssnap':
        if paralen != 1:
            wrongformat('obj', command)
        pobject = parameter[0]
        cmd = "rados " + HCIOPT + " -p " + poolname + " listsnaps " + pobject
        cmds.append(cmd)
    elif command == 'rollsnap':
        if paralen != 2 :
            wrongformat('obj', command)
        pobject  = parameter[0]
        snap = parameter[1]
        cmd = "rados " + HCIOPT + " -p " + poolname + " rollback " + pobject + ' ' + snap
        cmds.append(cmd)
    elif command == 'map':
        if paralen != 1:
            wrongformat('obj', command)
        pobject = parameter[0]
        cmd = "ceph " + HCIOPT + " osd map " + poolname + "  " + pobject
        cmds.append(cmd)

    runcmd(cmds, verbose, dryrun)

def usagemon(command=None):
    if not command or command == 'getmap':
        print(PROG + " mon getmap <epoch>")
    if not command or command == 'status':
        print(PROG + " mon status")
    if not command or command == 'rm':
        print(PROG + " mon rm monname           : only can work in mon container is stopped")
    if not command or command == 'getip':
        print(PROG + " mon getip")
    print(PROG + " mon scrub")

def monprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []
    if command == 'help':
        usagemon()
        sys.exit(0)
    elif command == 'getmap':
        if paralen != 0 and paralen != 1:
            wrongformat('mon', command)
        if paralen == 1:
            epoch = parameter[0]
        else:
            epoch = ''
        cmd = "ceph " + HCIOPT + " mon getmap " + epoch + ' -o /tmp/' + CLUSTER + '.monmap'
        cmds.append(cmd)
        cmd = "monmaptool --print /tmp/" + CLUSTER + '.monmap'
        cmds.append(cmd)
        cmd = "rm -f /tmp/" + CLUSTER + '.monmap'
        cmds.append(cmd)
    elif command == 'status':
        if paralen != 0 :
            wrongformat('mon', command)
        cmd = "ceph " + HCIOPT + " mon_status"
        cmds.append(cmd)
    elif command == 'rm':
        if paralen != 1 :
            wrongformat('mon', command)

        CLUSTER_PATH = '/ceph-config/' + CLUSTER
        ETCDCTL_OPTS = '--endpoints ' + ETCD_ENDPOINTS
        monname = parameter[0]
        cmd = 'ceph ' + HCIOPT + ' mon rm ' + monname
        getcmd(cmd, verbose)
        time.sleep(5)
        tempfile = '/tmp/.monmap'
        cmd =  'timeout 10 ceph ' + HCIOPT + ' mon getmap -o ' + tempfile
        if verbose:
            print('\t', cmd)
        (status, output) = getstatusoutput(cmd)
        if status:
            os.remove(tempfile)
            print("monmap is not update")
            sys.exit(1)

        cmd = 'uuencode ' + tempfile + ' - | etcdctl ' + ETCDCTL_OPTS + ' set ' + CLUSTER_PATH + '/monmap'
        os.remove(tempfile)
        print("monmap is update")
    elif command == 'getip':
        if paralen != 0 :
            wrongformat('mon', command)
        MON_IP = get_monip()
        print(MON_IP)

    runcmd(cmds, verbose, dryrun)

def usagepg(command=None):
    if not command or command == 'query':
        print(PROG + " pg qeury pgid")
    print(PROG + " pg map pgid")
    print(PROG + " pg repair|scrub|deep-scrub pgid")
    print(PROG + " pg dump <all|pgs|pgs_brief>")
    print(PROG + " pg dump_stuck <inactive|unclean|stale|undersized|degraded>")

def pgprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []
    if command == 'help':
        usagepg()
        sys.exit(0)
    elif command == 'query':
        if paralen != 1:
            wrongformat('pg', command)
        pgid = parameter[0]
        cmd = 'ceph ' + HCIOPT + ' pg ' + pgid + ' query'
        cmds.append(cmd)
 
    runcmd(cmds, verbose, dryrun)

def usageosd(command=None):
    if not command or command == 'getmap':
        print(PROG + " osd getmap <epoch>")
    if not command or command == 'maxnum':
        print(PROG + " osd maxnum")
    if not command or command == 'isup':
        print(PROG + " osd isup osdnum")

    print(PROG + " osd tree")
    print(PROG + " osd set   full|pause|noup|nodown|noout|noin|nobackfill|norebalance|norecover|noscrub|nodeep-scrub")
    print(PROG + " osd unset full|pause|noup|nodown|noout|noin|nobackfill|norebalance|norecover|noscrub|nodeep-scrub")
    print(PROG + " osd add-nodown <ids> [<ids>...]      : can use <all|any|*>")
    print(PROG + " osd add-noup <ids> [<ids>...]        : can use <all|any|*>")
    print(PROG + " osd add-noout <ids> [<ids>...]       : can use <all|any|*>")
    print(PROG + " osd add-noin <ids> [<ids>...]        : can use <all|any|*>")
    print(PROG + " osd rm-nodown <ids> [<ids>...]       : can use <all|any|*>")
    print(PROG + " osd rm-noup <ids> [<ids>...]         : can use <all|any|*>")
    print(PROG + " osd rm-noout <ids> [<ids>...]        : can use <all|any|*>")
    print(PROG + " osd rm-noin <ids> [<ids>...]         : can use <all|any|*>")
    print(PROG + " osd map <poolname> <objectname>")
    print(PROG + " osd metadata {<osdname (id|osd.id)>} : (default all)")
    print(PROG + " osd repair|scrub|deep-scrub <who>")

def osdprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []
    if command == 'help':
        usageosd()
        sys.exit(0)
    elif command == 'getmap':
        if paralen != 0 and paralen != 1:
            wrongformat('osd', command)
        if paralen == 1:
            epoch = parameter[0]
        else:
            epoch = ''
        cmd = "ceph " + HCIOPT + " osd getmap " + epoch + ' -o /tmp/' + CLUSTER + '.osdmap'
        cmds.append(cmd)
        cmd = "osdmaptool --print /tmp/" + CLUSTER + '.osdmap'
        cmds.append(cmd)
        cmd = "rm -f /tmp/" + CLUSTER + '.osdmap'
        cmds.append(cmd)
    elif command == 'maxnum':
        if paralen != 0:
            wrongformat('osd', command)
        cmd = 'ceph ' + HCIOPT + ' osd getmaxosd'
        result = getcmd_json(cmd, None)
        print(result['max_osd'])
    elif command == 'isup':
        if paralen != 1:
            wrongformat('osd', command)
        cmd = 'ceph ' + HCIOPT + ' osd tree'
        result = getcmd_json(cmd, verbose)
        
        osdid = 'osd.' + str(parameter[0])
        isup = None
        if 'nodes' in result:
            for onerow in result['nodes']:
                if onerow['name'] == osdid:
                    isup = onerow['status']
                    break
        print(isup)
    runcmd(cmds, verbose, dryrun)

def usageui(command=None):
    if not command or command == 'init':
        print(PROG + " dashboard init")
    if not command or command == 'start':
        print(PROG + " dashboard start")
    if not command or command == 'stop':
        print(PROG + " dashboard stop")
    if not command or command == 'status':
        print(PROG + " dashboard status")
    if not command or command == 'initrgw':
        print(PROG + " dashboard initrgw")

def uiprocess(args):
    command   = args.command
    parameter = args.parameter
    paralen   = len(parameter)
    verbose   = args.verbose
    dryrun    = args.dryrun

    cmds = []
    if command == 'help':
        usageui()
        sys.exit(0)
    elif command == 'init':
        if paralen != 0:
            wrongformat('dashboard', command)
        cmd = "ceph " + HCIOPT + " dashboard ac-user-create admin hciceph administrator"
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " config set mgr mgr/dashboard/ssl_server_port 8004"
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " config set mgr mgr/dashboard/server_port 8004"
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " dashboard create-self-signed-cert"
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " config set mgr mgr/dashboard/ssl false"
        cmds.append(cmd)
    elif command == 'start':
        if paralen != 0:
            wrongformat('dashboard', command)
        cmd = "ceph " + HCIOPT + " mgr module enable dashboard"
        cmds.append(cmd)
    elif command == 'stop':
        if paralen != 0:
            wrongformat('dashboard', command)
        cmd = "ceph " + HCIOPT + " mgr module disable dashboard"
        cmds.append(cmd)
    elif command == 'status':
        if paralen != 0:
            wrongformat('dashboard', command)
        cmd = "ceph " + HCIOPT + " mgr module ls"
        result = getcmd_json(cmd, None)
        isEnable = False
        for key, values in result.items():
            if key == 'enabled_modules':
                for onevalue in values:
                    if onevalue == 'dashboard':
                        isEnable = True
                        break

        if not isEnable:
            print("DashBoard is not started, you can run 'hc dashboard start'")
            return

        cmd = "ceph " + HCIOPT + " dashboard ac-user-show hciceph"
        status, output = getstatusoutput(cmd)
        if status != 0 :
            print("DashBoard is not init, you can run 'hc dashboard init'")
            return

        cmd = "ceph " + HCIOPT + " status"
        result = getcmd_json(cmd, None)
        activeAddr = None
        activeName = None
        for key, values in result.items():
            if key == 'mgrmap':
                for subkey, subvalues in values.items():
                    if subkey == 'active_addr':
                        activeAddr = subvalues.split(':')[0]
                    if subkey == 'active_name':
                        activeName = subvalues
                   
        print('\t ActiveHost \t', activeName, '\n\t HostIP \t', activeAddr)
        cmd = "ceph " + HCIOPT + " mgr services"
        result = getcmd_json(cmd, None)
        for key, values in result.items():
            substr = '0.0.0.0'
            print('\t', key, 'url\t', values.replace(substr, activeAddr))
        return
    elif command == 'initrgw':
        if paralen != 0:
            wrongformat('dashboard', command)

        adminUser = 'admin'
        cmd = "radosgw-admin " + HCIOPT + " user list"
        result = getcmd_json(cmd, None)
        for oneuser in result:
            if oneuser == adminUser:
                print("You have already inited the rgw service, we will stop")
                exit(0)

        cmd = "radosgw-admin " + HCIOPT + " user create --uid=" + adminUser + " --display-name=administrator --system"
        result = getcmd_json(cmd, None)
        accessKey = None
        secretKey = None
        for key, values in result.items():
            if key == 'keys':
                for onevalues in values:
                    for subkey, subvalue in onevalues.items():
                        if subkey == 'access_key':
                            accessKey = subvalue
                        if subkey == 'secret_key':
                            secretKey = subvalue
            if accessKey and secretKey:
                break
        if not accessKey or not secretKey:
            print("RGW admin user can't find the accessKey or secretKey, we will stop")
            exit(0)
   
               
        cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-access-key " + accessKey
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-secret-key " + secretKey
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-scheme http "
        cmds.append(cmd)
        cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-ssl-verify False"
        cmds.append(cmd)
        #cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-user-id " + adminUser
        #cmds.append(cmd)
        #cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-host "
        #cmds.append(cmd)
        #cmd = "ceph " + HCIOPT + " dashboard set-rgw-api-port 8080"
        #cmds.append(cmd)

    runcmd(cmds, verbose, dryrun)

def main(argv):
    global ETCD_ENDPOINTS, CLUSTER, HCIOPT, CEPHUSER

    CLUSTEROPT = "--cluster " + CLUSTER
    CEPHUSER = 'admin'
    EnvUser = os.environ.get("ENV_CEPH_USER")
    if EnvUser:
        CEPHUSER = EnvUser

    arglen = len(argv)
    for i in range(arglen):
        if (i+1) == arglen:
            break
        if argv[i] == '--user' or argv[i] == '--id':
            CEPHUSER = argv[i+1]
            break
        if argv[i] == '--name':
            namelist = argv[i+1].split('.')
            if len(namelist) > 1:
                CEPHUSER = namelist[1]
            else:
                print("Erro format for user name:", argv[i+1])
            break
    USER = "--name client." + CEPHUSER
    HCIOPT = CLUSTEROPT + ' ' + USER

    if not ETCD_ENDPOINTS or not os.path.exists('/useport.py'):
        myhost = os.environ.get("MY_HOST_NAME")
        if not myhost or not os.path.exists('/etc/hciceph/hcideploy.conf'):
            print("This is not joyocloud software system, we will stop to run")
            sys.exit(1)

        if not ETCD_ENDPOINTS:
            etcdfile = '/etc/hciceph/etcd_endpoints.conf'
            if not os.path.exists(etcdfile):
                print("You don't finish to install the joyocloud cluster, we will stop to run")
                sys.exit(1)
            try:
                with open(etcdfile, "r") as f:
                    ETCD_ENDPOINTS = f.readline()
                    CLUSTER        = f.readline()
            except Exception as err:
                print("You don't finish to install the joyocloud cluster, we will stop to run")
                sys.exit(1)

            ETCD_ENDPOINTS = ETCD_ENDPOINTS.strip()
            CLUSTER = CLUSTER.strip()

            if not ETCD_ENDPOINTS:
                print("You don't finish to install the joyocloud cluster, we will stop to run")
                sys.exit(1)
            if not CLUSTER:
                CLUSTER = 'ceph'

            conffile = '/etc/ceph/' + CLUSTER + '.conf'
            keyfile  = '/etc/ceph/' + CLUSTER + '.client.' + CEPHUSER + '.keyring'
            if not os.path.exists(conffile) or not os.path.exists(keyfile):
                print("You don't finish to install the joyocloud cluster, we will stop to run")
                sys.exit(1)

    argc = len(argv)
    if argc == 0:
        usageall()

    command = argv[0]
    cmdsdict = {}
    moncmd = ['help', 'getmap', 'status', 'rm', 'getip']
    cmdsdict['mon'] =  moncmd
    pgcmd = ['help', 'query']
    cmdsdict['pg'] =  pgcmd
    osdcmd = ['help', 'getmap', 'maxnum', 'isup']
    cmdsdict['osd'] =  osdcmd
    uicmd = ['help', 'init', 'start', 'stop', 'status', 'initrgw']
    cmdsdict['dashboard'] =  uicmd
    if command in cmdsdict:
        cmds = cmdsdict[command]
        if argc > 1:
            subcmd = argv[1]
        else:
            subcmd = None
        if subcmd and subcmd not in cmds:
            cmd = "ceph " + HCIOPT + ' ' + ' '.join(argv)
            status = os.system(cmd)
            sys.exit(status)

    if command == 'info':
        usagestatus()
        sys.exit(0)

    if command == '-a':
        infoall()
        sys.exit(0)

    if command == 'etcd':
        cmd = 'etcdctl --endpoints ' + ETCD_ENDPOINTS + ' ' + ' '.join(argv[1:])
        simple_runcmd(cmd)
        sys.exit(0)

    argcmds = ['pool', 'ec', 'tier', 'config', 'crush', 'rule', 'obj', 'tools', 'mon', 'pg', 'osd', 'info', 'dashboard']
    if command not in argcmds:
        #cmd = "ceph " + HCIOPT + ' ' + ' '.join(argv)
        cmd = "ceph " + HCIOPT
        #support space in argv
        for onearg in argv:
            if len(onearg.split()) > 1:
                cmd += " '" + onearg + "'"
            else:
                cmd += ' ' + onearg
        status = os.system(cmd)
        sys.exit(status)

    parser = argparse.ArgumentParser()

    subparsers = parser.add_subparsers(help='commands')
    pool_parser = subparsers.add_parser('pool', help='command for pool operate')
    poolcmd = ['help', 'ls', 'lsall', 'df', 'create', 'rm', 'purge', 'rename', 'cp', 'mksnap', 'lssnap', 'rmsnap', \
               'set-quota', 'get-quota', 'export', 'import', 'stats', 'get', 'set', 'enable', 'disable']
    pool_parser.add_argument('command', action='store', help='command for pool',  choices=poolcmd, nargs='?', default='help')
    pool_parser.add_argument('poolname', action='store', help='name for pool', nargs='?')
    pool_parser.add_argument('parameter', action='store', help='parameter for pool operation', nargs='*')
    pool_parser.add_argument('-f', '--force', help="delete the data force", action='store_true')
    pool_parser.add_argument("-m", "--mode", choices=['maxbytes', 'maxobjects'], default='maxbytes', help="max bytes or objects for pool")
    pool_parser.set_defaults(func=poolprocess)

    ec_parser = subparsers.add_parser('ec', help='command for ec pool operate')
    ec_parser.add_argument('command', action='store', help='command for ec pool',  \
                           choices=['help', 'create', 'profile', 'rule'], nargs='?', default='help')
    ec_parser.add_argument('parameter', action='store', help='parameter for ec pool operation', nargs='*')
    ec_parser.set_defaults(func=ecprocess)

    tier_parser = subparsers.add_parser('tier', help='command for tier pool operate')
    tiercmd = ['help', 'add', 'rm', 'iscanrm', 'info', 'get', 'set', 'mode', 'flush']
    tier_parser.add_argument('command', action='store', help='command for tier',  \
                             choices=tiercmd, nargs='?', default='help')
    tier_parser.add_argument('parameter', action='store', help='parameter for tier operation', nargs='*')
    tier_parser.add_argument("-m", "--cachemode", choices=['writeback', 'readproxy', 'none'], \
                             help="cache mode for pool")
    tier_parser.add_argument('-f', '--force', help="delete the cache tier force", action='store_true')
    tier_parser.add_argument('--format', help='output format', default='text', choices=['text', 'json', 'json-pretty'])
    tier_parser.set_defaults(func=tierprocess)

    config_parser = subparsers.add_parser('config', help='command for config operate')
    configcmd = ['help', 'show_default_all', 'showme', 'diffme', 'getme', 'setme', 'setany', 'import', 'get', 'getall', \
                 'set', 'rm', 'session', 'getceph', 'setceph', 'updatemonmap', 'set_etcd_data', 'reform_etcd_data', 'helpme']
    config_parser.add_argument('command', action='store', help='command for config',  \
                             choices=configcmd, nargs='?', default='help')
    config_parser.add_argument('parameter', action='store', help='parameter for config operation', nargs='*')
    config_parser.set_defaults(func=configprocess)

    tools_parser = subparsers.add_parser('tools', help='command for tools operate')
    toolscmd = ['help', 'activemgr', 'rmosd', 'mountnas', 'startcephfs', 'runganesha', \
                'stopganesha', 'stopcephfs', 'update_cephconf', 'recover']
    tools_parser.add_argument('command', action='store', help='command for tools',  \
                             choices=toolscmd, nargs='?', default='help')
    tools_parser.add_argument('parameter', action='store', help='parameter for tools operation', nargs='*')
    tools_parser.add_argument('-u', '--user', help="mount as user in linux system", action='store')
    tools_parser.set_defaults(func=toolsprocess)

    crush_parser = subparsers.add_parser('crush', help='command for crush operate')
    crushcmd = ['help', 'dump', 'getmap', 'setmap', 'showtune', 'tunables', 'straw__version', 'tree', 'treeall', \
                'view', 'newroot', 'rmroot', 'get', 'mvosd', 'mvbucket', 'addbucket', 'rmbucket', 'class', 'reweight']
    crush_parser.add_argument('command', action='store', help='command for crush',  \
                             choices=crushcmd, nargs='?', default='help')
    crush_parser.add_argument('parameter', action='store', help='parameter for crush operation', nargs='*')
    crush_parser.add_argument("-o", "--outfile", help="cache mode for pool")
    crush_parser.add_argument('-f', '--force', help="setcrush map to force", action='store_true')
    crush_parser.set_defaults(func=crushprocess)

    rule_parser = subparsers.add_parser('rule', help='command for rule operate')
    rulecmd = ['help', 'ls', 'info', 'dump', 'rename', 'rm', 'create', 'ls-by-class']
    rule_parser.add_argument('command', action='store', help='command for crush rule',  \
                             choices=rulecmd, nargs='?', default='help')
    rule_parser.add_argument('parameter', action='store', help='parameter for crush rule operation', nargs='*')
    rule_parser.set_defaults(func=ruleprocess)

    objcmd = ['help', 'ls', 'put', 'append', 'get', 'create', 'rm', 'cp', \
              'clonedata', 'stat', 'lssnap', 'rollsnap', 'map', 'rmprefix']
    obj_parser = subparsers.add_parser('obj', help='command for obj operate')
    obj_parser.add_argument('poolname', action='store', help='poolname for obj operation', nargs='?')
    obj_parser.add_argument('command', action='store', help='command for obj',  \
                             choices=objcmd, nargs='?', default='help')
    obj_parser.add_argument('parameter', action='store', help='parameter for obj operation', nargs='*')
    obj_parser.set_defaults(func=objprocess)

    mon_parser = subparsers.add_parser('mon', help='command for mon operate')
    mon_parser.add_argument('command', action='store', help='command for mon',  \
                             choices=moncmd, nargs='?', default='help')
    mon_parser.add_argument('parameter', action='store', help='parameter for mon operation', nargs='*')
    mon_parser.set_defaults(func=monprocess)

    pg_parser = subparsers.add_parser('pg', help='command for pg operate')
    pg_parser.add_argument('command', action='store', help='command for pg',  \
                             choices=pgcmd, nargs='?', default='help')
    pg_parser.add_argument('parameter', action='store', help='parameter for pg operation', nargs='*')
    pg_parser.set_defaults(func=pgprocess)

    osd_parser = subparsers.add_parser('osd', help='command for osd operate')
    osd_parser.add_argument('command', action='store', help='command for osd',  \
                             choices=osdcmd, nargs='?', default='help')
    osd_parser.add_argument('parameter', action='store', help='parameter for osd operation', nargs='*')
    osd_parser.set_defaults(func=osdprocess)

    ui_parser = subparsers.add_parser('dashboard', help='command for dashboard operate')
    ui_parser.add_argument('command', action='store', help='command for dashboard',  \
                             choices=uicmd, nargs='?', default='help')
    ui_parser.add_argument('parameter', action='store', help='parameter for dashboard operation', nargs='*')
    ui_parser.set_defaults(func=uiprocess)

    args = parser.parse_args()
    args.verbose = False
    args.dryrun  = False

    verbose = os.environ.get("HCVERBOSE")
    if verbose == 'true':
        args.verbose = True
    dryrun = os.environ.get("HCDRYRUN")
    if dryrun == 'true':
        args.dryrun = True

    args.func(args)

if __name__ == "__main__":
    main(sys.argv[1:])

