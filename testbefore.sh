#!/bin/bash
cmd=$1
if [[ $cmd == 'net' ]]; then
    python /usr/lib/${JoyoVersion}/hcitest.pyc net
elif [[ $cmd == 'read' ]]; then
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd sread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd lread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio sread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio lread
elif [[ $cmd == 'write' ]]; then
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd swrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd lwrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio swrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio lwrite
elif [[ $cmd == 'all' ]]; then
    python /usr/lib/${JoyoVersion}/hcitest.pyc net
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd swrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd lwrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd sread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd lread
    sleep 10

    python /usr/lib/${JoyoVersion}/hcitest.pyc fio swrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio lwrite
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio sread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio lread
else
    echo "usage : testbefore read|write|all"
    exit 1
fi


