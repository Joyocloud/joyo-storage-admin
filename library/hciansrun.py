#!/usr/bin/env python3
from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import json, yaml, sys, time, os
import os, tempfile, IPy, logging, shutil

from library import hcicom, hcilock
from library.hcicom import logger, logger2

import ansible.constants as C
from ansible.executor.task_queue_manager import TaskQueueManager
from ansible.module_utils.common.collections import ImmutableDict
from ansible.inventory.manager import InventoryManager
from ansible.parsing.dataloader import DataLoader
from ansible.playbook.play import Play
from ansible.plugins.callback import CallbackBase
from ansible.vars.manager import VariableManager
from ansible import context

from ansible.plugins.loader import init_plugin_loader

# from collections import namedtuple
# from ansible.executor.playbook_executor import PlaybookExecutor

def statustoresult(status_info, mode, publicnet):
    result = []
    if mode == 'ok':
        for host, values in status_info.items():
            for key, value in values[0].items():
                for key, value in value.items():
                    if key == 'ansible_facts' :
                        ansible_fact = value
                        #print(ansible_fact.keys())
                        #publicips = IPy.IP('10.1.111.0/24')
                        #publicips = IPy.IP('192.168.210.0/24')
                        publicips = IPy.IP(publicnet)
                        hostip = ''
                        hosteth = ''                        
                        for oneip in ansible_fact['ansible_all_ipv4_addresses']:
                            if oneip in publicips:
                                hostip = oneip
                                break
                        try:
                            for eth in ansible_fact['ansible_interfaces']:
                                ethname = 'ansible_' + eth
                                if 'ipv4' not in ansible_fact[ethname]:
                                    continue
                                if ansible_fact[ethname]['ipv4']['address'] == hostip:
                                    hosteth = ansible_fact[ethname]['device']
                                    break
                        except:
                            logger.warning("Can't find the network interface for your IP, you can't run keepalived")
                            hosteth = 'any'
                        #hostip = ansible_fact['ansible_default_ipv4']['address']
                        #hosteth = ansible_fact['ansible_default_ipv4']['alias']
                        allips = ansible_fact['ansible_all_ipv4_addresses']
                        oneresult = {'host': host, 'state': 'OK', 'defaultip': hostip, 'defaulteth': hosteth, 'allipaddress': allips}
                        result.append(oneresult)
    elif mode == 'fail':
        for host, values in status_info.items():
            value = values[0]
            if "Gathering Facts" in value:
                if 'msg' in value["Gathering Facts"]:
                    msg = value["Gathering Facts"]['msg'].strip()
                else:
                    msg = 'Fail to run ansbile template'
            else:
                msg = 'Fail to run ansbile template'
            hostvalue = {'host': host, 'state': 'Fail', 'msg': msg}
            result.append(hostvalue)
    elif mode == 'unreachable':
        for host, values in status_info.items():
            value = values[0]
            if "Gathering Facts" in value:
                if 'msg' in value["Gathering Facts"]:
                    msg = value["Gathering Facts"]['msg'].strip()
                else:
                    msg = 'unreachable to host'
            else:
                msg = 'unreachable to host'
            hostvalue = {'host': host, 'state': 'Fail', 'msg': msg}
            result.append(hostvalue)
    return result

def gethostinfo(hosts, mode='ip', publicnet=None):
    logger.debug("get host information for host({})".format(hosts))
    var_dict = {}
    var_dict['hosts_string'] = hosts
    filename = hcicom.checkhostinfotemp
    status_ok, status_fail, status_unreachable = RunAPIFile2(filename, var_dict)

    if mode == 'ip':
        errorresult = []
        for host, values in status_fail.items():
            msg = 'Fail to run ansbile template'
            hostvalue = {'host': host, 'msg': msg}
            errorresult.append(hostvalue)
        for host, values in status_unreachable.items():
            msg = 'unreachable to host'
            hostvalue = {'host': host, 'msg': msg, 'function': 'getinspect'}
            if hcicom.currentcmd:
                hostvalue['operation'] = hcicom.currentcmd
            errorresult.append(hostvalue)
        if errorresult:
            hcilock.raisefail(msg=errorresult, func='gethostinfo', form=True)
        result = status_ok
        ansible_facts = {}
        for host, values in result.items():
            for key, value in values[0].items():
                for key, value in value.items():
                    if key == 'ansible_facts' :
                        ansible_facts[host] = value
        if ansible_facts:
            return ansible_facts
        else:
            msg = "Can't get ip address for host {}".format(hosts)
            hcilock.raisefail(msg=msg, func='gethostinfo')
    else:
        result = []
        isfail = False
        oneresult = statustoresult(status_ok, mode='ok', publicnet=publicnet)
        if oneresult:
            result.extend(oneresult)
        oneresult = statustoresult(status_fail, mode='fail', publicnet=publicnet)
        if oneresult:
            isfail = True
            result.extend(oneresult)
        oneresult = statustoresult(status_unreachable, mode='unreachable', publicnet=publicnet)
        if oneresult:
            isfail = True
            result.extend(oneresult)
        if isfail:
            hcilock.raisefail(msg=result, func='gethostinfo', form=True)
        else:
            return {'hostinfo': result}

def gethostallinfo(hosts):
    logger.debug("get host information for host({})".format(hosts))
    var_dict = {}
    var_dict['hosts_string'] = hosts
    filename = hcicom.hostallinfotemp
    status_ok, status_fail, status_unreachable = RunAPIFile2(filename, var_dict)

    errorresult = []
    for host, values in status_fail.items():
        msg = 'Fail to run ansbile template'
        hostvalue = {'host': host, 'msg': msg}
        errorresult.append(hostvalue)
    for host, values in status_unreachable.items():
        msg = 'unreachable to host'
        hostvalue = {'host': host, 'msg': msg, 'function': 'getinspect'}
        if hcicom.currentcmd:
            hostvalue['operation'] = hcicom.currentcmd
        errorresult.append(hostvalue)
    if errorresult:
        hcilock.raisefail(msg=errorresult, func='gethostinfo', form=True)

    result = status_ok
    ansible_facts = {}
    for host, values in result.items():
        for key, value in values[0].items():
            for key, value in value.items():
                if key == 'ansible_facts' :
                    ansible_facts[host] = value
    if ansible_facts:
        return ansible_facts
    else:
        msg = "Can't get ip address for host {}".format(hosts)
        hcilock.raisefail(msg=msg, func='gethostinfo')

class dockerinfo:
    def __init__(self, hostsinfo={}):
        self.__hostsinfo = hostsinfo

    def getlogsinfo(self, hosts, cname):
        filename = hcicom.statustemp
        var_dict = {'CNAME': cname}
        var_dict['hosts_string'] = hosts
        var_dict['command'] = "'logsinfo'"
        result = RunAPIFile(filename, var_dict)

        self.__hostsinfo = {}
        for host, values in result.items():
            if 'stdout' in values[0]['docker_status']:
                stat = values[0]['docker_status']['stdout']
            else:
                stat = 'unknown'
            logger2.debug('getlogsinfo host {}:{}'.format(host, stat))
            self.__hostsinfo[host] = stat

    def logsinfo(self, host):
        if self.__hostsinfo[host] != None:
            return self.__hostsinfo[host]
        else:
            return None

    #hosts is string
    def getinspect(self, hosts, cname):
        filename = hcicom.statustemp
        var_dict = {'CNAME': cname}
        var_dict['hosts_string'] = hosts
        var_dict['command'] = "'status'"
        result = RunAPIFile(filename, var_dict)

        self.__hostsinfo = {}
        for host, values in result.items():
            if 'stdout' in values[0]['docker_status']:
                stat = values[0]['docker_status']['stdout']
            else:
                stat = 'unknown'
            logger2.debug('getinspect host {}:{}'.format(host, stat))
            try:
                result = json.loads(stat)
                self.__hostsinfo[host] = result[0]
            except:
                self.__hostsinfo[host] = None

    #hosts is string
    def getinspect2(self, hosts, cname):
        filename = hcicom.statustemp
        var_dict = {'CNAME': cname}
        var_dict['hosts_string'] = hosts
        var_dict['command'] = "'status'"
        result, status_fail, status_unreachable = RunAPIFile2(filename, var_dict)

        self.__hostsinfo = {}
        for host, values in result.items():
            if 'stdout' in values[0]['docker_status']:
                stat = values[0]['docker_status']['stdout']
            else:
                stat = 'unknown'
            logger2.debug('getinspect2 host {}:{}'.format(host, stat))
            try:
                result = json.loads(stat)
                self.__hostsinfo[host] = result[0]
            except:
                self.__hostsinfo[host] = None

    def GetContainerIP(self, host):
        if host in self.__hostsinfo:
            if isinstance(self.__hostsinfo[host], dict):
                if 'NetworkSettings' in self.__hostsinfo[host]:
                    netdict = self.__hostsinfo[host]['NetworkSettings']
                    if 'IPAddress' in netdict:
                        myhostip = netdict['IPAddress']
                        return myhostip
        return None

    def GetID(self, host):
        if self.__hostsinfo[host] != None:
            return self.__hostsinfo[host]['Id'][0:12]
        else:
            return None

    def allStatus(self):
        status = {}
        for host, values in self.__hostsinfo.items():
            if values == None:
                status[host] = None
            else:
                status[host] = values['State']['Status']
        return status

    def Status(self, host):
        if self.__hostsinfo[host] != None:
            return self.__hostsinfo[host]['State']['Status']
        else:
            return None

    def State(self, host):
        if self.__hostsinfo[host] != None:
            return self.__hostsinfo[host]['State']
        else:
            return None

    def Mounts(self, host):
        if self.__hostsinfo[host] != None:
            return self.__hostsinfo[host]['Mounts']
        else:
            return None

    def Image(self, host):
        if self.__hostsinfo[host] != None:
            return self.__hostsinfo[host]['Config']['Image']
        else:
            return None

class ResultCallback(CallbackBase):
    """A sample callback plugin used for performing an action as results come in

    If you want to collect all results into a single object for processing at
    the end of the execution, look into utilizing the ``json`` callback plugin
    or writing your own custom callback plugin
    """
    def __init__(self, *args):
        super(ResultCallback,self).__init__(display=None)
        #self.status_ok=json.dumps({})
        self.status_ok={}
        self.status_fail={}
        self.status_unreachable={}
        self.status_playbook=''
        self.status_no_hosts=False
        self.host_ok = []
        self.host_failed = []
        self.host_unreachable = []
        self.task_name = "" 

    def resultdisplay(self):
        logger2.debug('resultdisplay: status_ok = {}'.format(json.dumps(self.status_ok, indent=4)))
        logger2.debug('resultdisplay: status_fail = {}'.format(json.dumps(self.status_fail, indent=4)))
        logger2.debug('resultdisplay: status_unreachable = {}'.format(json.dumps(self.status_unreachable, indent=4)))
        logger2.debug('resultdisplay: status_playbook = {}'.format(self.status_playbook))
        logger2.debug('resultdisplay: status_no_hosts = {}'.format(self.status_no_hosts))
        logger2.debug('resultdisplay: host_ok = {}'.format(self.host_ok))
        logger2.debug('resultdisplay: host_failed = {}'.format(self.host_failed))
        logger2.debug('resultdisplay: host_unreachable = {}'.format(self.host_unreachable))

    def resultdisplay2(self):
        logger.error('resultdisplay: status_fail = {}'.format(json.dumps(self.status_fail, indent=4)))
        logger.error('resultdisplay: status_unreachable = {}'.format(json.dumps(self.status_unreachable, indent=4)))
        logger.error('resultdisplay: host_failed = {}'.format(self.host_failed))
        logger.error('resultdisplay: host_unreachable = {}'.format(self.host_unreachable))

    def logdebug(self, method, result):
        logger2.debug('logdebug: for method:{}'.format(method))
        logger2.debug('logdebug: result = {}'.format(dir(result))) 
        logger2.debug("logdebug: result.is_changed: {}".format(result.is_changed()))
        logger2.debug("logdebug: result.is_failed: {}".format(result.is_failed()))
        logger2.debug("logdebug: result.is_skipped: {}".format(result.is_skipped()))
        logger2.debug("logdebug: result.is_unreachable: {}".format(result.is_unreachable()))
        logger2.debug("logdebug: result._task: {}".format(result._task))

    def v2_runner_on_ok(self, result, **kwargs):
        self.logdebug('v2_runner_on_ok', result)
        host = result._host.name
        self.runner_on_ok(host, result._result)
        if host not in self.status_ok:
            self.status_ok[host] = []
        self.status_ok[host].append({self.task_name : result._result })
        self.host_ok.append({host: self.task_name})
        logger2.debug("runner ok for host:{} and task:{}".format(host, self.task_name))

    def v2_runner_on_failed(self, result, ignore_errors=False):
        self.logdebug('v2_runner_on_failed', result)
        host = result._host.name
        self.runner_on_failed(host, result._result, ignore_errors)
        if host not in self.status_fail:
            self.status_fail[host] = []
        self.status_fail[host].append({self.task_name : result._result })
        self.host_failed.append({host: self.task_name})

    def v2_runner_on_unreachable(self, result):
        self.logdebug('v2_runner_on_unreachable', result)
        host = result._host.name
        self.runner_on_unreachable(host, result._result)
        #task_name = str(result._task).split(':')[1].strip()
        #self.status_unreachable=json.dumps({host:result._result},indent=4)
        if host not in self.status_unreachable:
            self.status_unreachable[host] = []
        self.status_unreachable[host].append({self.task_name : result._result })
        self.host_unreachable.append({host: self.task_name})

    def v2_playbook_on_task_start(self, task, is_conditional):
        self.task_name = task.get_name().strip()
        self.playbook_on_task_start(task, is_conditional)

    def v2_playbook_on_play_start(self, play):
        #self.logdebug('v2_playbook_on_play_start', result)
        logger2.debug('v2_playbook_on_play_start: {}'.format(play))
        self.playbook_on_play_start(play.name)
        #self.playbook_path=play.name
        self.status_playbook=play.name

    def v2_runner_on_skipped(self, result):
        self.runner_on_skipped(self, result)

    def v2_runner_on_no_hosts(self, task):
        self.runner_on_no_hosts(task)

    def v2_playbook_on_no_hosts_matched(self):
        logger2.debug('v2_playbook_on_no_hosts_matched')
        self.playbook_on_no_hosts_matched()
        self.status_no_hosts=True

def RunAPI(play_source, var_dict={}):
    logger2.debug('start to Run play')
    logger2.debug('play_source: {}'.format(play_source))
    logger2.debug('var_dict:{}'.format(var_dict))

    #here host_list should be a list variable
    #var_dict['hosts_string'] should be a string list
    host_list = []
    if play_source['hosts'] == ['{{hosts_string}}'] :
        if 'hosts_string' in var_dict:
            for host in var_dict['hosts_string'].split(','):
                host_list.append(host.strip())
            #host_list = var_dict['host_list'].split(',')
        else:
            hcilock.raisefail(msg='No hosts for RunAPI', func='RunAPI')
    else:
        logger2.debug('play_source[hosts] = {}'.format(play_source['hosts']))
        host_list = play_source['hosts']

    logger2.debug('host_list:{}'.format(host_list))
    context.CLIARGS = ImmutableDict(extra_vars=var_dict, connection='ssh', module_path=['/usr/local/lib/python3.12/site-packages/ansible/modules/'], 
            forks=1, become=None, become_method=None, become_user='root', check=False, diff=False, verbosity=3)

    loader = DataLoader()

    # create inventory and pass to var manager
    #inventory = Inventory(loader=loader, variable_manager=variable_manager, host_list=host_list)
    sources = ','.join(host_list) + ','
    inventory = InventoryManager(loader=loader, sources=sources)

    variable_manager = VariableManager(loader=loader, inventory=inventory)
    #variable_manager.extra_vars=var_dict
    state = variable_manager.__getstate__()
    for key in var_dict:
        state['extra_vars'][key] =  var_dict[key]
    #state['extra_vars'] = var_dict
    #variable_manager.__setstate__(state)

    # Instantiate our ResultCallback for handling results as they come in
    results_callback = ResultCallback()

    play = Play().load(play_source, variable_manager=variable_manager, loader=loader)

    # actually run it
    tqm = None
    isexcept = False
    try:
        tqm = TaskQueueManager(
              inventory=inventory,
              variable_manager=variable_manager,
              loader=loader,
              passwords=None,
              stdout_callback=results_callback,  # Use our custom callback instead of the ``default`` callback plugin
          )
        result = tqm.run(play)
        #results_callback.resultdisplay()
        #logger2.debug('var_dict:{}'.format(var_dict))
    except Exception as e:
        isexcept = True
    finally:
        if tqm is not None:
            pass
            #tqm.cleanup()
            # Remove ansible tmpdir

    #bug for zombie condition
    if tqm:
        tqm.cleanup()
        shutil.rmtree(C.DEFAULT_LOCAL_TMP, True)

    if isexcept:
        msg = "Ansible has some error, we stop to run program"
        hcilock.raisefail(msg=msg, func='RunAPI')

    logger2.debug('finished to Run play')
    return results_callback.status_ok, results_callback.status_fail, results_callback.status_unreachable
    
def RunAPIFile2(playfile, var_dict={}):
    logger2.debug('start to RunFile play: {}'.format(playfile))
    try:
        with open(playfile, "rt") as f:
            text = f.read()
    except IOError as err:
        msg = 'File Error:'+str(err)
        hcilock.raisefail(msg=msg, func='RunAPIFile2')

    play_sources = yaml.load(text, Loader=yaml.FullLoader)

    #only support one play_source
    for play_source in play_sources:
        status_ok, status_fail, status_unreachable = RunAPI(play_source, var_dict)
    logger2.debug('finished to RunFile play')
    return status_ok, status_fail, status_unreachable

def RunAPIFile(playfile, var_dict={}):
    logger2.debug('start to RunFile play: {}'.format(playfile))
    try:
        with open(playfile, "rt") as f:
            text = f.read()
    except IOError as err:
        msg = 'File Error:'+str(err)
        hcilock.raisefail(msg=msg, func='RunAPIFile')

    play_sources = yaml.load(text, Loader=yaml.FullLoader)

    #only support one play_source
    for play_source in play_sources:
        status_ok, status_fail, status_unreachable = RunAPI(play_source, var_dict)  
        errorresult = []
        for host, values in status_fail.items():
            msg = 'Fail to run ansbile template'
            if values and isinstance(values, list):
                onevalue = values[0]
                if isinstance(onevalue, dict):
                    for inkey, invalue in onevalue.items():
                        if 'msg' in invalue:
                            msg = invalue['msg']
            hostvalue = hcilock.raisefail(msg=msg, host=host, ret=True, cmd='cmd')
            errorresult.append(hostvalue['cmd'])
        for host, values in status_unreachable.items():
            msg = 'unreachable to host'
            if values and isinstance(values, list):
                onevalue = values[0]
                if isinstance(onevalue, dict):
                    for inkey, invalue in onevalue.items():
                        if 'msg' in invalue:
                            msg = invalue['msg']
            hostvalue = hcilock.raisefail(msg=msg, host=host, ret=True, cmd='cmd')
            errorresult.append(hostvalue['cmd'])
        if errorresult:
            hcilock.raisefail(msg=errorresult, func='RunAPIFile', form=True)
        result = status_ok
        logger2.debug('finished to RunFile play')
        return result

    msg = "Can't find playbook for ansible in play file({})".format(playfile)
    hcilock.raisefail(msg=msg, func='RunAPIFile')

def RunFile(filename, var_dict={}, isexit=True):
    if not os.path.exists(filename):
        msg = 'File {} is not exist, Can\'t run ansible playbook'.format(filename)
        logger.error(msg)
        if isexit:
            hcilock.raisefail(msg=msg, func='RunFile', form=True)
        result = {'state': 'Fail', 'msg': msg}
        return False, result

    anscmd = 'ansible-playbook ' + filename
    logger2.debug("var_dict:{}".format(var_dict))
    for key, value in var_dict.items():
        anscmd = anscmd + ' -e ' + key + '=' + '"' + value + '"'

    if 'hosts_string' in var_dict:
        inventory = var_dict['hosts_string']
        anscmd = anscmd + ' -i ' + inventory + ','

    verbose = hcicom.ansverbose
    logger2.debug('RunFile CMD: {}'.format(anscmd))

    if hcicom.runincmdmode and verbose > 1:
        if verbose == 2 :
            anscmd = anscmd + ' -v'
        elif verbose > 2:
            anscmd = anscmd + ' -vv'

        status = os.system(anscmd)
        if status and isexit:
            msg = 'There some error in Run play-book:{}'.format(filename)
            logger.error(msg)
            hcilock.raisefail(msg=msg, func='RunFile', form=True)
        elif status:
            return False, 'Error'
        else:
            return True, 'OK'

    (status, output) = hcicom.getstatusoutput(anscmd)
    logger2.debug('result:{}'.format(output))
    lines = output.strip().split('\n')
    runresult = []
    isfind = False
    status = True

    for line in lines:
        if line.find('PLAY RECAP ****************************************') >= 0:
            logger2.debug('Ansbile playbook for file:{}'.format(filename))
            logger2.debug('PLAY RECAP ************************************************************')
            isfind = True
            continue
        if not isfind:
            continue
        logger2.debug(line)
        cols = line.split(':')
        host = cols[0].strip()
        oneresult = {'host': host}
        for col in cols[1].split():
            data = col.strip().split('=')
            oneresult[data[0]] = data[1]
        if oneresult['failed'] != '0' or oneresult['unreachable'] != '0':
            oneresult['state'] = 'Fail'
            status = False
        else:
            oneresult['state'] = 'OK'
        runresult.append(oneresult)

    if not status and isexit:
        hcilock.raisefail(msg=runresult, func='RunFile', form=True)
    else:
        return status, runresult

def main(argv):
    # create play with tasks
    global logger
    hcicom.SetLog(True)
    logger.setLevel(logging.INFO)
    logger.setLevel(logging.DEBUG)
    logger2.setLevel(logging.DEBUG)

    play_source =  dict(
        name = "Ansible Play",
        hosts = ['cent73', 'cent75'],
        gather_facts = 'no',
        tasks = [
            {"name":"test name", "shell":"w"},
            {"name":"test name2", "shell":"ls"}
            #{"action":{"module":"shell","args":"w"}}
            #dict(action=dict(module='shell', args='ls'))
            #dict(action=dict(module='shell', args='ls'), register='shell_out'),
            #dict(action=dict(module='debug', args=dict(msg='{{shell_out.stdout}}')))
         ]
    )
    RunAPI(play_source)

    play_source =  dict(
        name = "Ansible Play",
        hosts = ['{{host_list}}'],
        gather_facts = 'no',
        tasks = [
            {"name":"test name", "shell":"w"},
            {"name":"test name2", "shell":"ls"}
         ]
    )

    #var_dict={"ansible_ssh_user":"root" , "ansible_ssh_pass":"123123"}
    var_dict={}
    hosts_string = 'cent73, cent75'
    var_dict['hosts_string'] = hosts_string
    print("varlist:", var_dict)
    RunAPI(play_source, var_dict)

    #in yaml file, hosts should be a list, such as "hosts: ["cent75"]"
    RunAPIFile('../test/test2.yml')
    RunAPIFile('../test/test3.yml', var_dict)

    filename = '../templates/c.yml'
    RunFile(filename)
    filename = hcicom.checkdockertemp
    status = RunFile(filename, var_dict)
    status = RunFile(filename, var_dict, temp=True)
    logger2.debug("Finish to Run this playbook")


if __name__ == "__main__":
   main(sys.argv[1:])


