#!/bin/bash
cmd=$1
if [[ $cmd == 'ceph' ]]; then
    python /usr/lib/${JoyoVersion}/hcitest.pyc rados small
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rados large
    sleep 10

    #hc pool create rbd 16 16
    #hc pool enable rbd rbd
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd swrite -p rbd -i foo
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd lwrite -p rbd -i foo
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd sread -p rbd -i foo
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd lread -p rbd -i foo

elif [[ $cmd == 'all' ]]; then
    python /usr/lib/${JoyoVersion}/hcitest.pyc rados small
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rados large
    sleep 10

    #hc pool create rbd 16 16
    #hc pool enable rbd rbd
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd swrite -p rbd -i foo
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd lwrite -p rbd -i foo
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd sread -p rbd -i foo
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc rbd lread -p rbd -i foo
    sleep 10

    python /usr/lib/${JoyoVersion}/hcitest.pyc net
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd sread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc dd lread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio sread
    sleep 10
    python /usr/lib/${JoyoVersion}/hcitest.pyc fio lread
else
    echo "usage : testafter ceph|all"
    exit 1
fi


