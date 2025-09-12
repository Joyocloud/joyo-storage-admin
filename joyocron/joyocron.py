#!/usr/bin/env python3
import argparse, time, datetime
import sys, os, yaml
import multiprocessing 

def readyaml():
    inputFile  = '/etc/hcideploy/joyocron.yaml'
    config = None
    try:
        with open(inputFile, "rt") as f:
            text = f.read()
        config = yaml.load(text)
    except IOError as err:
        msg = "Read Config File Error:" + str(err)
        print(msg)
        exit(1)

    if not config:
        msg = "Can't read the config file"
        print(msg)
        exit(1)

    return config

global TimeKeyList, TimeKeyPrint, DateKeyList, DateKeyPrint
global IDList

def getSchedule():
    config = readyaml()
    timeSched = []
    dateSched = []

    global TimeKeyList, TimeKeyPrint, DateKeyList, DateKeyPrint
    TimeKeyList =  ['ID', 'name', 'interval', 'command']
    TimeKeyPrint = {'ID': 'ID      ', 'name': 'name    ' , 'interval': 'interval', 'command': 'command '}
    DateKeyList = ['ID', 'name', 'year', 'month', 'day', 'weekday', 'hour', 'minute', 'second', 'command']
    DateKeyPrint = {'ID': 'ID     ', 'name': 'name   ', 'year': 'year   ', 'month': 'month  ', 'day': 'day    ', \
                    'weekday': 'weekday', 'hour': 'hour   ', 'minute': 'minute ', 'second': 'second ', \
                    'command': 'command'}

    if 'Timer' in config:
        for line in config['Timer']:
            oneSched = {}
            for key in TimeKeyList:
                oneSched[key] = None
            isValid = True
            for key, value in line.items():
                if key not in TimeKeyList:
                    isValid = False
                    print('Format Error key({}) is not right for : {}'.format(key, line))
                    break
                if key == 'interval' and (value == None or isinstance(value, int)):
                    isValid = False
                    print('Format Error interval({}) parameter is not integer for : {}'.format(value, line))
                oneSched[key] = value
            if isValid:
                timeSched.append(oneSched)

    if 'Date' in config:
        for line in config['Date']:
            oneSched = {}
            for key in DateKeyList:
                oneSched[key] = None
            isValid = True
            for key, value in line.items():
                if key not in DateKeyList:
                    isValid = False
                    print('Format Error key({}) is not right for : {}'.format(key, line))
                    break

                if key == 'name' or key == 'command':
                    oneSched[key] = value
                    continue

                if key == 'ID':
                    if not isinstance(value, int)
                        isValid = False
                        print('Format Error {}={} parameter is not integer for : {}'.format(key, value, line))
                        break
                    else:
                        oneSched[key] = value
                        continue

                if value == None:
                    if key == 'hour' or key == 'minute':
                        isValid = False
                        print("hour and minute key should has value for : {}".format(line))
                        break
                    continue

                if not isinstance(value, list)
                    isValid = False
                    print('Format Error {}={} parameter is not integer list for : {}'.format(key, value, line))
                    break

                for oneitem in value:
                    if not isinstance(oneitem, int)
                       isValid = False
                       print('Format Error {}={} parameter does not include integer for : {}'.format(key, value, line))
                       break

                oneSched[key] = value

            if isValid:
                dateSched.append(oneSched)

    global IDList
    IDList = []
    for one in timeSched:
        oneid = one['ID']
        if oneid not in IDList:
            IDList.append(oneid)
        else:
            print("ID = {} has multiple for task".format(oneid))
            exit(1)

    for one in dateSched:
        oneid = one['ID']
        if oneid not in IDList:
            IDList.append(oneid)
        else:
            print("ID = {} has multiple for task".format(oneid))
            exit(1)

    return timeSched, dateSched

def display(timeSched, dateSched):
    for oneTime in timeSched: 
        print('Schedule Timer task ID : ', oneTime['ID'])
        for key in TimeKeyList:
            #if key == 'ID':
            #    continue
            if oneTime[key]:
                print('\t', TimeKeyPrint[key], ' : ', oneTime[key])

    for oneDate in dateSched: 
        print('Schedule Date  task ID : ', oneDate['ID'])
        for key in DateKeyList:
            #if key == 'ID':
            #    continue
            if oneDate[key]:
                print('\t', DateKeyPrint[key], '  : ', oneDate[key])

def update(timeSched, dateSched):
    filedir = '/etc/hcideploy/'
    filename = filedir + 'joyocron.yaml'
    if os.path.exists(filename):
        nowdate = time.strftime('%Y%m%d%H%M%S',time.localtime(time.time()))
        filenamebak = filename  + '.{}'.format(nowdate)
        os.rename(filename, filenamebak)

    try:
        with open(filename, "w") as f:
            if timeSched:
                yaml.dump(timeSched, f, indent=4, default_flow_style=False)
            if dateSched:
                yaml.dump(dateSched, f, indent=4)
    except IOError as err:
        msg = "Write File Error:" + str(err)
        print(msg)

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

def timerProcess(**args):
    if not args['interval']:
        return

    interval = args['interval']
    cmd = args['command']

    time.sleep(args['ID'])

    while True:
        (status, output) = getstatusoutput(cmd)
        if status:        
            print("Error run command : cmd")
            print(output)
            return
        print('command : ', cmd)
        print('result  : ', output)
        time.sleep(interval)

def checkplan(now, task, key):
    minInterval  = 20
    minute  = 60
    hour    = 60*60
    day     = 60*60*24

    planList = task[key]
    if not planList:
        return False

    minWaitTime  = day

    if key == 'weekday':
        weekday = now.weekday() + 1
    else:
        weekday = 0

    for plan in planList:
        if key == 'year' and now.year == plan:
            return False
        elif key == 'month' and now.month == plan:
            return False
        elif key == 'day' and now.day == plan:
            return False
        elif key == 'hour' and now.hour == plan:
            return False
        elif key == 'minute' and now.minute == plan:
            return False

        if key == 'year':
            plantime = datetime.datetime(plan, 1, 1, 0, 0, 0, 0)
        elif key == 'month':
            plantime = datetime.datetime(now.year, plan, 1, 0, 0, 0, 0)
        elif key == 'day':
            plantime = datetime.datetime(now.year, now.month, plan, 0, 0, 0, 0)
        elif key == 'weekday':
            if weekday == plan:
                return False
            else:
                diffDays = plan - weekday
                plantime = datetime.datetime(now.year, now.month, now.day+diffDays, 0, 0, 0, 0)
        elif key == 'hour':
            plantime = datetime.datetime(now.year, now.month, now.day, plan, 0, 0, 0)
        elif key == 'minute':
            plantime = datetime.datetime(now.year, now.month, now.day, now.hour, plan, 0, 0)
        else:
            plantime = datetime.datetime(now.year, now.month, now.day, now.hour, now.minute, plan, 0)

        if now == plantime:
            return False

        if now > plantime:
            diffTime = (now - plantime).total_seconds()
        else:
            diffTime = (plantime - now).total_seconds()
        if diffTime < minInterval:
            return False

        if now > plantime:
            if key == 'year':
                plantime = datetime.datetime(plan+1, 1, 1, 0, 0, 0, 0)
            elif key == 'month':
                plantime = datetime.datetime(now.year+1, 1, 1, 0, 0, 0, 0)
            elif key == 'day':
                plantime = datetime.datetime(now.year, now.month+1, 1, 0, 0, 0, 0)
            elif key == 'weekday':
                diffDays = plan - weekday
                plantime = datetime.datetime(now.year, now.month, now.day+diffDays+1, 0, 0, 0, 0)
            elif key == 'hour':
                plantime = datetime.datetime(now.year, now.month, now.day+1, 0, 0, 0, 0)
            elif key == 'minute':
                plantime = datetime.datetime(now.year, now.month, now.day, now.hour+1, plan, 0, 0)
            else:
                plantime = datetime.datetime(now.year, now.month, now.day, now.hour, now.minute+1, plan, 0)

        diffTime = (plantime - now).total_seconds()
        if diffTime < 0:
            diffTime = -diffTime
        if diffTime < minInterval:
            return False

        if diffTime < minute:
            waitTime = minInterval
        elif diffTime < hour:
            waitTime = minute
        elif diffTime < day:
            waitTime = hour
        else:
            waitTime = day

        if minWaitTime > waitTime:
            minWaitTime = waitTime

    if minWaitTime:
        time.sleep(minWaitTime)

    return True

def dateProcess(**args):
    cmd = args['command']
    time.sleep(args['ID'])

    while True:
        now = datetime.datetime.now()

        isNext = checkplan(now, args, 'year')
        if isNext:
            continue
        isNext = checkplan(now, args, 'month')
        if isNext:
            continue

        isNext = checkplan(now, args, 'day')
        if isNext:
            continue

        isNext = checkplan(now, args, 'weekday')
        if isNext:
            continue

        isNext = checkplan(now, args, 'hour')
        if isNext:
            continue

        isNext = checkplan(now, args, 'minute')
        if isNext:
            continue

        (status, output) = getstatusoutput(cmd)
        if status:        
            print("Error run command : cmd")
            print(output)
            return
        print('command : ', cmd)
        print('result  : ', output)
        time.sleep(120)

def runSchedule(timeSched, dateSched):
    #for oneSched in timeSched:
    #    mp = multiprocessing.Process(target=timerProcess, kwargs=oneSched)
    #    mp.start()
        #mp.join()

    for oneSched in dateSched:
        mp = multiprocessing.Process(target=dateProcess, kwargs=oneSched)
        mp.start()
        #mp.join()

    while True:
        print("run in main loop")
        time.sleep(60)

def mainprocess(args):
    timeSched, dateSched = getSchedule()

    command = args.command
    if command == 'get':
        display(timeSched, dateSched)
    elif command == 'rm':
        #display(timeSched, dateSched)
        #nID = raw_input("Input your ID for remove : ")
        nID = args.number
        if not nID:
            print("You should input a number for remove schedule task")
            exit(1)
        try:
            nID = int(nID)
        except:
            print("remove for ID is not a nunmber : {}".format(nID))
            exit(1)

        for one in timeSched:
            if one['ID'] == nID:
                timeSched.remove(one)
                break
        for one in dateSched:
            if one['ID'] == nID:
                dateSched.remove(one)
                break
        update(timeSched, dateSched)
        print("Success: Delete ID = {} from schedule task".format(nID))

    elif command == 'run':
        runSchedule(timeSched, dateSched)

def main(argv):
    parser = argparse.ArgumentParser()

    #parser.add_argument('-n', '--number', help='number ID for rm')
    parser.add_argument('command', action='store', help='command for build', choices=['get', 'run'])
    parser.set_defaults(func=mainprocess)

    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
   main(sys.argv[1:])

