#!/usr/bin/env python3
import os, sys, time, yaml, json
import logging, subprocess, hashlib
from library.hcicom import logger, logger2
from library import hcicom
import traceback

GateConfName = 'gateway/cifs.conf'
GateConfFile = '/etc/ceph/gateway_cifs.conf'
GateConfOrig = '/etc/ceph/gateway_cifs.conf.orig'
KeyList = ['config', 'user_list', 'del_user_list', 'share_dir', 'group_list', 'del_group_list']

def strdiff(text1, text2):
    m1 = hashlib.md5()
    if isinstance(text1, bytes):
        m1.update(text1)
    else:
        m1.update(text1.encode(encoding='utf-8'))
    m2 = hashlib.md5()
    if isinstance(text2, bytes):
        m2.update(text2)
    else:
        m2.update(text2.encode(encoding='utf-8'))
    if m1.hexdigest() == m2.hexdigest():
        return True
    else:
        return False
    #print(m1.hexdigest() + ' ' + m2.hexdigest())

def filediff(file1, file2):
    if not os.path.exists(file1):
        print("Need file to copy : {}".format(file1))
        exit(1)

    if not os.path.exists(file2):
        return False

    try:
        with open(file1, "rb") as f:
            text1 = f.read()
    except IOError as err:
        msg = "Read Config File Error:" + str(err)
        print(msg)
        exit(1)
    try:
        with open(file2, "rb") as f:
            text2 = f.read()
    except IOError as err:
        msg = "Read Config File Error:" + str(err)
        print(msg)
        exit(1)

    return strdiff(text1, text2)

def readconf(inputFile):
    if os.path.exists(inputFile):
        try:
            with open(inputFile, "rt") as f:
                text = f.read()
        except IOError as err:
            msg = "Read Config File Error:" + str(err)
            print(msg)
            return None

        data = yaml.load(text, Loader=yaml.FullLoader)
        return data
    else:
        return None

def config(verbose):
    file1 = GateConfFile + '.remote'
    file2 = GateConfFile

    cmd = 'hc obj cephfs_metadata get ' + GateConfName + ' ' + file1 + ' > /dev/null 2>&1'
    status = os.system(cmd)
    if status:
        if os.path.exists(file1):
            os.remove(file1)
        if os.path.exists(file2):
            os.remove(file2)
        cmd = 'cp ' + GateConfOrig + ' ' + GateConfFile
        os.system(cmd)
    else:
        status = filediff(file1, file2)
        if not status:
            cmd = "cp {} {}".format(file1, file2)
            if verbose:
                print(cmd)
            os.system(cmd)

    data = readconf(GateConfFile)
    return data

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

def getcmd(cmd, verbose):
    if verbose:
        print('\t' + cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)

    return output

def getcmd_json(cmd, verbose):
    cmd += ' -f json'
    if verbose:
        print('\t' + cmd)

    (status, output) = getstatusoutput(cmd)
    if status:
        print("ERROR : *****************************Not Finish the command, stop it****************************")
        print("ERROR : Find error for run command")
        sys.exit(1)

    return json.loads(output)

def run(cmdlist, verbose):
    for cmd in cmdlist:
        if verbose:
            print('cmd = ' + cmd)
        status = os.system(cmd)
        #if status != 0:
        #    print("\n***************************************************************")
        #    print("Error to run command: {}".format(cmd))
        #    sys.exit(1)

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

def checkEnv():
    cmd = 'timeout 15 hc health'
    print("Check cluster health :", end=' ')
    (status, output) = getstatusoutput(cmd)
    if status:
        msg = "JoyoStorage cluster is not healthy"
        raise Exception(msg)
        #print("cluster is not ok for config : ", output)
        #sys.exit(status)
    else:
        print(output)
    return status

def changeBytes(totalsize):
    if totalsize == '0':
        return totalsize

    pos = 0
    for one in totalsize:
        if one not in '0123456789.':
            break
        pos += 1
    if pos == len(totalsize):
        return totalsize

    sizeunit = totalsize[pos:].upper()
    totalsize = int(float(totalsize[0:pos]))

    if sizeunit == "KB" or sizeunit == "K" or sizeunit == "KIB":
        totalsize = totalsize * 1024
    elif sizeunit == "MB" or sizeunit == "M" or sizeunit == "MIB":
        totalsize = totalsize * 1024 * 1024
    elif sizeunit == "GB" or sizeunit == "G" or sizeunit == "GIB":
        totalsize = totalsize * 1024 * 1024 * 1024
    elif sizeunit == "TB" or sizeunit == "T" or sizeunit == "TIB":
        totalsize = totalsize * 1024 * 1024 * 1024 * 1024
    elif sizeunit == "PB" or sizeunit == "P" or sizeunit == "PIB":
        totalsize = totalsize * 1024 * 1024 * 1024 * 1024 * 1024
    elif sizeunit == "B" :
        pass
    else:
        msg = "total size is not right, you should use : xxxx(KB|K|KIB|MB|M|MIB|GB|G|GIB|TB|T|TIB|PB|P|PIB)"
        raise Exception(msg)

    return totalsize

def readParameter(parameters, key_list):
    pdict = {}
    if not parameters:
        return pdict

    for parameter in parameters.split(','):
        values = parameter.split('=')
        if values[0] not in key_list:
            msg = 'Not a value key({}), you should use the value key in : {}'.format(values[0], key_list)
            raise Exception(msg)
        if values[0] == 'max_sizes':
            values[1] = changeBytes(values[1])
            values[0] = 'max_bytes'
        elif values[0] == 'max_files':
            values[1] = int(values[1])
        elif values[0] == 'password':
            psize = len(values[1])
            if psize >= 64:
                msg = 'you give a too long password string, max password len is 64'
                raise Exception(msg)
        elif values[0] == 'browseable' or values[0] == 'public' or values[0] == 'writable':
            if values[1].lower() != 'yes' and values[1].lower() != 'no':
                msg = 'key={} only can choose yes or no, but you use the {}'.format(values[0], values[1])
                raise Exception(msg)
        elif values[0] == 'filemask' or values[0] == 'dirmask':
            for oneChar in values[1]:
                if oneChar not in ['0', '1', '2', '3', '4', '5', '6', '7']:
                    msg = 'not a value filemask or dirmask, you should use linux file or dir mask format'
                    raise Exception(msg)
        pdict[values[0]] = values[1]
    return pdict

def getMetaPool(fsname):
    cmd = 'hc fs ls'
    content = getcmd_json(cmd, None)
    if not content:
        msg = "Can not find the filesystem info for : {}".format(fsname)
        print(msg)
        raise Exception(msg)
    for onefs in content:
        if onefs['name'] == fsname:
            return onefs['metadata_pool']

    return None

def updateFSConf(metaPool, configData):
    try:
        with open(GateConfFile, "w") as f:
            for key in KeyList:
                outdict = {}
                if key in configData:
                    outdict[key] = configData[key]
                else:
                    if key == 'config':
                        outdict[key] = {}
                    else:
                        outdict[key] = []
                yaml.dump(outdict, f, indent=4, default_flow_style=False)
    except IOError as err:
        msg = "Write Gateway Config File to Error:" + str(err)
        print(msg)
        raise Exception(msg)

    cmd = 'hc obj {} stat {}'.format(metaPool, GateConfName)
    (status, output) = getstatusoutput(cmd)
    if not status:
        nowdate = time.strftime('%Y%m%d-%H-%M-%S',time.localtime(time.time()))
        cmd = 'hc obj {} cp {} {}.{}'.format(metaPool, GateConfName, GateConfName, nowdate)
        (status, output) = getstatusoutput(cmd)
        if status:
            msg = "backup file {} to {}.{} : error".format(GateConfName, GateConfName, nowdate)
            print(msg)
            raise Exception(msg)

    cmd = 'hc obj {} put {} {}'.format(metaPool, GateConfName, GateConfFile)
    (status, output) = getstatusoutput(cmd)
    if status:
        msg = "save file {} : error".format( GateConfName)
        print(msg)
        raise Exception(msg)

def removeUser(oneUser, configData):
    name = oneUser['name']
    configData['user_list'].remove(oneUser)
    if 'del_user_list' not in configData or not configData['del_user_list']:
        configData['del_user_list'] = []
    tmpDict = {'name':name, 'mode':'keep'}
    configData['del_user_list'].append(tmpDict)

    if 'group_list' in configData and configData['group_list']:
        for oneGroup in configData['group_list']:
            if name in oneGroup['users']:
                oneGroup['users'].remove(name)

    if 'share_dir' in configData and configData['share_dir']:
        for oneDir in configData['share_dir']:
            if 'write' in oneDir and name in oneDir['write']:
                oneDir['write'].remove(name)
            if 'read' in oneDir and name in oneDir['read']:
                oneDir['read'].remove(name)

def removeGroup(oneGroup, configData):
    name = oneGroup['name']
    configData['group_list'].remove(oneGroup)
    if 'del_group_list' in configData and configData['del_group_list']:
        configData['del_group_list'].append(name)
    else:
        configData['del_group_list'] = []
        configData['del_group_list'].append(name)

    if 'share_dir' in configData and configData['share_dir']:
        for oneDir in configData['share_dir']:
            gname = '@' + name
            if 'write' in oneDir and gname in oneDir['write']:
                oneDir['write'].remove(gname)
            if 'read' in oneDir and gname in oneDir['read']:
                oneDir['read'].remove(gname)

def userProcess(args):
    func = 'userProcess'
    try:
        checkEnv()
        if args.kind != 'cephfs':
            msg = "Current only support the cephfs user operation"
            raise Exception(msg)

        name = args.username
        if not name:
            if args.subcmd != 'list':
                msg = 'you must specific the user name for this operation'
                raise Exception(msg)
        if name and len(name) > 32:
            msg = "username is too long, only support max username less 32"
            raise Exception(msg)

        configData = config(args.verbose)

        userList = []
        if 'user_list' in configData and configData['user_list']:
            for oneUser in configData['user_list']:
                userList.append(oneUser['name'])

        delUserList = []
        if 'del_user_list' in configData and configData['del_user_list']:
            for oneUser in configData['del_user_list']:
                delUserList.append(oneUser['name'])

        key_list = ['password', 'max_sizes', 'max_files']
        pdict = readParameter(args.addon, key_list)
        metaPool = getMetaPool(args.fs)
        if not metaPool:
            msg = "Can not find the filesystem info for : {}".format(fsname)
            print(msg)

        pdict['fsname'] = args.fs
        pdict['name'] = name
        if args.subcmd == 'create':
            if name in userList:
                msg = 'user has alreay existed : {}'.format(name)
                raise Exception(msg)                
            if 'password' not in pdict:
                msg = 'you must specific the password for create user'
                raise Exception(msg)

            if name in delUserList:
                for tmpUser in configData['del_user_list']:
                    if tmpUser['name'] == name:
                        configData['del_user_list'].remove(tmpUser)
                        break

                
            if 'user_list' in configData and configData['user_list']:
                configData['user_list'].append(pdict)
            else:
                configData['user_list'] = []
                configData['user_list'].append(pdict)

            updateFSConf(metaPool, configData)
            result = 'create user ok : {}'.format(name)

        elif args.subcmd == 'set':
            if name not in userList:
                msg = 'user has not existed : {}'.format(name)
                raise Exception(msg)                

            isUpdate = False
            for oneUser in configData['user_list']:
                if oneUser['name'] != name:
                    continue
                for key, value in pdict.items():
                    if key == 'name':
                        continue
                    if key in oneUser and oneUser[key] == value:
                        continue
                    oneUser[key] = value
                    isUpdate = True

            if isUpdate:
                updateFSConf(metaPool, configData)
                result = 'set user config ok : {}'.format(pdict)
            else:
                result = 'set user config is same, nothing to do : {}'.format(pdict)

        elif args.subcmd == 'remove':
            if name not in userList:
                msg = 'user has not existed : {}, you do not need to remove'.format(name)
                raise Exception(msg)                

            for oneUser in configData['user_list']:
                if oneUser['name'] == name:
                    removeUser(oneUser, configData)

            updateFSConf(metaPool, configData)
            result = 'remove user ok : {}'.format(name)

        elif args.subcmd == 'list':
            result = []
            if 'user_list' in configData:
                if name:
                    for oneUser in configData['user_list']:
                        if oneUser['name'] == name:
                            result = oneUser
                            break
                    if not result:
                        msg = 'can find valid group for : {}'.format(name)
                        raise Exception(msg)
                else:
                    result = configData['user_list']
            if not result:
                result = []

        else:
            msg = 'Not a value subcmd : {}'.format(args.subcmd)
            raise Exception(msg)

        return goodresult(result)
    except Exception as E:
        return exceptresult(E)
    except:
        msg = 'has some error, or cluster is not health, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return exceptresult(result)

def shareDirProcess(args):
    func = 'shareDirProcess'
    try:
        checkEnv()
        if args.kind != 'cephfs':
            msg = "Current only support the cephfs user operation"
            raise Exception(msg)

        metaPool = getMetaPool(args.fs)
        if not metaPool:
            msg = "Can not find the filesystem info for : {}".format(fsname)
            print(msg)
            raise Exception(msg)

        configData = config(args.verbose)

        dirList = []
        if 'share_dir' in configData and configData['share_dir']:
            for oneDir in configData['share_dir']:
                dirList.append(oneDir['name'])

        name = args.dirname
        if not name and args.subcmd != 'list':
            msg = 'you must specific the dir name for this operation'
            raise Exception(msg)
        if name and len(name) > 32:
            msg = "ShareDir name is too long, only support max name less 32"
            raise Exception(msg)

        if args.subcmd == 'create':
            if name in dirList:
                msg = 'Share Dir has alreay existed : {}'.format(name)
                raise Exception(msg)                
        else:
            if name and name not in dirList:
                msg = 'share dir has not existed : {}'.format(name)
                raise Exception(msg)                

        key_list = ['filemask', 'dirmask', 'browseable', 'max_sizes', 'max_files', 'public', 'writable']
        pdict = readParameter(args.addon, key_list)
        pdict['fsname'] = args.fs
        pdict['name'] = name

        userList = []
        if 'user_list' in configData and configData['user_list']:
            for oneUser in configData['user_list']:
                userList.append(oneUser['name'])

        groupList = []
        if 'group_list' in configData and configData['group_list']:
            for oneGroup in configData['group_list']:
                groupList.append(oneGroup['name'])

        if args.writeuser:
            pdict['write'] = []
            tmpUserList = args.writeuser.split(',')
          
            if 'ALL' in tmpUserList:
                pdict['write'].extend(userList)
                tmpUserList.remove('ALL')
            if '@ALL' in tmpUserList:
                for onename in groupList:
                    pdict['write'].append('@' + onename)
                tmpUserList.remove('@ALL')

            for onename in tmpUserList:
                if onename[0] != '@':
                    if onename not in userList:
                        msg = "not valid user for {} : {}".format(args.subcmd, onename)
                        print(msg)
                        raise Exception(msg)
                else:
                    onename = onename[1:]
                    if onename not in groupList:
                        msg = "not valid group for {} : {}".format(args.subcmd, onename)
                        print(msg)
                        raise Exception(msg)

            if pdict['write']:
                tmpUserList.extend(pdict['write'])
                pdict['write'] = list(set(tmpUserList))
            else:
                pdict['write'] = tmpUserList

        if args.readuser:
            pdict['read'] = []
            tmpUserList = args.readuser.split(',')
            if 'ALL' in tmpUserList:
                pdict['read'].extend(userList)
                tmpUserList.remove('ALL')
            if '@ALL' in tmpUserList:
                for onename in groupList:
                    pdict['read'].append('@' + onename)
                tmpUserList.remove('@ALL')

            for onename in tmpUserList:
                if onename[0] != '@':
                    if onename not in userList:
                        msg = "not valid user for {} : {}".format(args.subcmd, onename)
                        print(msg)
                        raise Exception(msg)
                else:
                    onename = onename[1:]
                    if onename not in groupList:
                        msg = "not valid group for {} : {}".format(args.subcmd, onename)
                        print(msg)
                        raise Exception(msg)

            if pdict['read']:
                tmpUserList.extend(pdict['read'])
                pdict['read'] = list(set(tmpUserList))
            else:
                pdict['read'] = tmpUserList

        if 'write' in pdict and pdict['write']:
            if 'read' not in pdict or not pdict['read']:
                pdict['read'] = []
            pdict['read'].extend(pdict['write'])
            pdict['read'] = list(set(pdict['read']))

        if args.subcmd == 'create':
            if 'share_dir' not in configData or not configData['share_dir']:
                configData['share_dir'] = []
            configData['share_dir'].append(pdict)

            updateFSConf(metaPool, configData)
            result = 'create share dir ok : {}'.format(name)

        elif args.subcmd == 'set':
            isUpdate = False
            for oneDir in configData['share_dir']:
                if oneDir['name'] != name:
                    continue
                for key, value in pdict.items():
                    if key == 'name':
                        continue
                    if key in oneDir and oneDir[key] == value:
                        continue
                    oneDir[key] = value
                    isUpdate = True

            if isUpdate:
                updateFSConf(metaPool, configData)
                result = 'set share dir config ok : {}'.format(pdict)
            else:
                result = 'set share dir config is same, nothing to do : {}'.format(pdict)

        elif args.subcmd == 'adduser' or args.subcmd == 'rmuser':
            isUpdate = False
            for oneDir in configData['share_dir']:
                if oneDir['name'] != name:
                    continue

                for key, value in pdict.items():
                    if key == 'name':
                        continue
                    if key != 'write' and key != 'read':
                        continue

                    if key not in oneDir:
                        oneDir[key] = []
                    tmpUsers = oneDir[key]

                    for oneName in value:
                        if args.subcmd == 'adduser':
                            if oneName not in tmpUsers:
                                tmpUsers.append(oneName)
                                isUpdate = True
                        else:
                            if oneName in tmpUsers:
                                tmpUsers.remove(oneName)
                                isUpdate = True
                break

            if isUpdate:
                updateFSConf(metaPool, configData)
                result = '{} for share dir config ok'.format(args.subcmd)
            else:
                result = '{} for share dir config is same, nothing to do'.format(args.subcmd)

        elif args.subcmd == 'remove':
            for onedir in configData['share_dir']:
                if oneDir['name'] == name:
                    configData['share_dir'].remove(oneDir)
                    break

            updateFSConf(metaPool, configData)
            result = 'remove share dir ok : {}'.format(name)

        elif args.subcmd == 'list':
            result = []
            if 'share_dir' in configData:
                if name:
                    for oneDir in configData['share_dir']:
                        if oneDir['name'] == name:
                            result = oneDir
                            break
                    if not result:
                        msg = 'can find valid share dir for : {}'.format(name)
                        raise Exception(msg)
                else:
                    result = configData['share_dir']
            if not result:
                result = []

        else:
            msg = 'Not a value subcmd : {}'.format(args.subcmd)
            raise Exception(msg)

        return goodresult(result)
    except Exception as E:
        return exceptresult(E)
    except:
        msg = 'has some error, or cluster is not health, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return exceptresult(result)

def groupProcess(args):
    func = 'groupProcess'
    try:
        checkEnv()
        if args.kind != 'cephfs':
            msg = "Current only support the cephfs group operation"
            raise Exception(msg)

        metaPool = getMetaPool(args.fs)
        if not metaPool:
            msg = "Can not find the filesystem info for : {}".format(fsname)
            print(msg)

        configData = config(args.verbose)

        groupList = []
        if 'group_list' in configData and configData['group_list']:
            for oneGroup in configData['group_list']:
                groupList.append(oneGroup['name'])

        name = args.groupname
        if not name and args.subcmd != 'list':
            msg = 'you must specific the group name for this operation'
            raise Exception(msg)                
        if name and len(name) > 32:
            msg = "groupname is too long, only support max groupname less 32"
            raise Exception(msg)

        if args.subcmd == 'create':
            if name in groupList:
                msg = 'group has alreay existed : {}'.format(name)
                raise Exception(msg)                
        else:
            if name and name not in groupList:
                msg = 'group has not existed : {}'.format(name)
                raise Exception(msg)                

        userList = []
        if 'user_list' in configData and configData['user_list']:
            for oneUser in configData['user_list']:
                userList.append(oneUser['name'])

        if args.users == 'ALL':
            oneGroupUsers = userList
        elif args.users:
            tmpUserList = args.users.split(',')
            for onename in tmpUserList:
                if onename not in userList:
                    msg = "not valid user for {} : {}".format(args.subcmd, onename)
                    print(msg)
                    raise Exception(msg)
            oneGroupUsers = tmpUserList
        else:
            oneGroupUsers = []

        if args.subcmd in ['adduser', 'rmuser', 'set']:
            if not oneGroupUsers:
                msg = 'you must specific the username for this operation'
                raise Exception(msg)                

        if args.subcmd == 'create':
            if 'del_group_list' in configData and configData['del_group_list']:
                if name in configData['del_group_list']:
                    configData['del_group_list'].remove(name)

            if 'group_list' not in configData or not configData['group_list']:
                configData['group_list'] = []
            pdict = {'name': name, 'users': oneGroupUsers}
            configData['group_list'].append(pdict)

            updateFSConf(metaPool, configData)
            result = 'create group ok : {}'.format(name)

        elif args.subcmd == 'adduser' or args.subcmd == 'rmuser':
            result = []
            for username in oneGroupUsers:
                for oneGroup in configData['group_list']:
                    if oneGroup['name'] != name:
                        continue
                    if args.subcmd == 'adduser':
                        if username not in oneGroup['users']:
                            oneGroup['users'].append(username)
                            result.append(username)
                    else:
                        if username in oneGroup['users']:
                            oneGroup['users'].remove(username)
                            result.append(username)
                    break

            if result:
                updateFSConf(metaPool, configData)
                result = '{}:{} to group:{}'.format(args.subcmd, args.users, name)
            else:
                result = 'No need to add user:{} to group:{}'.format(args.users, name)

        elif args.subcmd == 'set':
            isUpdate = False
            for oneGroup in configData['group_list']:
                if oneGroup['name'] != name:
                    continue
                if oneGroup['users'] != oneGroupUsers:                
                    oneGroup['users'] = oneGroupUsers
                    isUpdate = True
                break

            if isUpdate:
                updateFSConf(metaPool, configData)
                result = 'set group config ok : {}'.format(name)
            else:
                result = 'set group config is same, nothing to do : {}'.format(name)

        elif args.subcmd == 'remove':
            for oneGroup in configData['group_list']:
                if oneGroup['name'] == name:
                    removeGroup(oneGroup, configData)

            updateFSConf(metaPool, configData)
            result = 'remove group ok : {}'.format(name)

        elif args.subcmd == 'list':
            result = []
            if 'group_list' in configData:
                if name:
                    for oneGroup in configData['group_list']:
                        if oneGroup['name'] == name:
                            result = oneGroup
                            break
                else:
                    result = configData['group_list']
            if not result:
                result = []

        else:
            msg = 'Not a value subcmd : {}'.format(args.subcmd)
            raise Exception(msg)

        return goodresult(result)
    except Exception as E:
        return exceptresult(E)
    except:
        msg = 'has some error, or cluster is not health, we stop to run'
        result = hcicom.resultform(form=1, msg=msg, func=func)
        return exceptresult(result)

