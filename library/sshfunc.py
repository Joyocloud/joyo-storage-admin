#!/usr/bin/env python3
import paramiko
import getpass
import os
import sys, json
import yaml, logging
from library import hcicom, hcilock, hciansrun
from library.hcicom import logger, logger2

def sshconnect(hostname, port, username, tempfile):
    #paramiko.util.log_to_file("paramiko.log")
    sshNoCheck = os.environ.get("SSH_NO_CHECK")
    if sshNoCheck == "True":
        return

    s = paramiko.SSHClient()
    s.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    password = ""
    if not hcicom.runincmdmode:
        try:
            s.connect(hostname=hostname, port=port, username=username)
            s.close()
            result = {'checkssh': {'host': hostname, 'state':'OK'}}
            return result
        except paramiko.ssh_exception.SSHException as e:
            s.close()
            return hcilock.raisefail(msg=str(e), host=hostname, cmd='checkssh')
        except Exception as e:
            s.close()
            return hcilock.raisefail(msg=str(e), func='sshconnect', host=hostname, cmd='checkssh')

    needpass = False
    try:
        s.connect(hostname=hostname, port=port, username=username)
        s.close()
        result = {'checkssh': {'host': hostname, 'state':'OK'}}
        return result
    except paramiko.ssh_exception.SSHException as e:
        s.close()
        print("Warning: Can't establish SSH Login without password for Server(%s) - %s" % (hostname, str(e)))
        print("Warning: You should Enter root password for Server(%s), then we can establish SSH Login without password" % hostname)
        needpass = True
        password = getpass.getpass("Enter password:")
    except Exception as e:
        s.close()
        hcilock.raisefail(msg=str(e), func='sshconnect', host=hostname)

    if needpass:
        for i in range(0,4):
            if i == 2:
                msg = "Can't SSH Login for Server-%s" % hostname
                logger.error(msg)
                s.close()
                return hcilock.raisefail(msg=msg, func='sshconnect', host=hostname, cmd='checkssh')
            try:
                s.connect(hostname=hostname, port=port, username=username, password=password)
                break
            except paramiko.ssh_exception.SSHException as err:
                print("Warning: Password is not corrent, Try again")
                password = getpass.getpass("Enter password:")
            except Exception as e: 
                s.close()
                return hcilock.raisefail(msg=str(e), func='sshconnect', host=hostname, cmd='checkssh')

        (status, rsa_pub) = hcicom.getstatusoutput('cat /root/.ssh/id_rsa.pub')
        #cmd = "ansible -i hosts {} -e ansible_ssh_pass={} -m authorized_key \
        #       -a 'user=root key=\"{}\"  state=present'".format(hostname, password, rsa_pub)
        #(status, result) = hcicom.getstatusoutput(cmd)
        #if status:
        #    print("Error: Can't SSH Login for Server-%s" % hostname)
        #    exit()
        '''
        taskdict = {}
        taskdict["name"] = "ssh name"
        taskdict["authorized_key"] = 'user=root key="{}"  state=present'.format(rsa_pub)
        
        varsdict = {}
        varsdict['ansible_ssh_pass'] = password

        play_source =  dict(
            name = "Setup SSH",
            hosts = hostname,
            gather_facts = "no",
            vars = varsdict, 
            tasks = [
                taskdict
            ]
        )
        host_list = [ hostname ]
        #host_list = [  ]
        #hciansrun.Run(play_source, host_list )
        '''

        file = tempfile
        var_dict = {'password': password, 'id_rsa_pub': rsa_pub }
        var_dict['hosts_string'] = hostname
        hciansrun.RunAPIFile(file, var_dict)
        #hciansrun.RunFile(file, var_dict)
        #hciansrun.RunFile(file, var_dict, temp=True)

        try:
            s.connect(hostname=hostname, port=port, username=username)
            s.close()
        except paramiko.ssh_exception.SSHException as err:
            s.close()
            logger.error('LOG: Host_list is {}'.format(host_list))
            logger.error('LOG: playbook host is {} '.format(play_source['hosts']))
            logger.error("Can't SSH Login for Server-%s" % hostname)
            logger.error("There are some error in program")
            msg = "Can't connect ssh to host:{}".format(hostname)
            hcilock.raisefail(msg=msg, func='sshconnect')
        result = {'checkssh': {'host': hostname, 'state':'OK'}}
        return result

def sshconnect2(hostname, port, username, password, tempfile):
    s = paramiko.SSHClient()
    s.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        s.connect(hostname=hostname, port=port, username=username)
    except paramiko.ssh_exception.SSHException as err:
        pass
    except Exception as e:
        s.close()
        hcilock.raisefail(msg=str(e), func='sshconnect', host=hostname)
    except:
        msg = 'has some error, we stop to run'
        raise Exception(msg)
    else:
        result = {'setssh': [{'host': hostname, 'state':'NoChange', 'message': "Already ssh OK, no need to setssh"}]}
        return result

    if password:
        (status, rsa_pub) = hcicom.getstatusoutput('cat /root/.ssh/id_rsa.pub')

        file = tempfile
        var_dict = {'password': password, 'id_rsa_pub': rsa_pub }
        var_dict['hosts_string'] = hostname
        hciansrun.RunAPIFile(file, var_dict)

        try:
            s.connect(hostname=hostname, port=port, username=username)
        except paramiko.ssh_exception.SSHException as err:
            result = {'setssh': [{'host': hostname, 'state':'Fail', 'msg':str(e)}]}
            return result
    result = {'setssh': [{'host': hostname, 'state':'OK', 'message':"You can ssh without password for this host"}]}
    s.close()
    return result

def main(argv):
    hcicom.SetLog()
    logger.setLevel(logging.DEBUG)
    logger2.setLevel(logging.DEBUG)
    hostname = 'cent74'
    port = 22
    username = 'root'
    sshconnect(hostname, port, username)

if __name__ == "__main__":
   main(sys.argv[1:])
