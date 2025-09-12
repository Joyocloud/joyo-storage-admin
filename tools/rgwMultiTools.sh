#!/bin/bash

if [[ $1 == 'master' ]]; then
    Cluster=ceph
    rgwMaster=cent75
    Zone=cn-bj

    scp rgwMultiSite ${rgwMaster}:/var/lib/hciceph/${Cluster}/radosgw/

    ssh ${rgwMaster} docker exec ${Cluster}-rgw mv /var/lib/${Cluster}/radosgw/rgwMultiSite /root

    ssh ${rgwMaster} docker exec ${Cluster}-rgw hc config getceph conf
    ssh ${rgwMaster} docker exec ${Cluster}-rgw hc config getceph adminkey

    ssh ${rgwMaster} docker exec ${Cluster}-rgw /root/rgwMultiSite --zone=${Zone} --mode master --deldefault  -i /var/lib/${Cluster}/radosgw/rgwMaster.yml -v

    scp ${rgwMaster}:/var/lib/hciceph/${Cluster}/radosgw/rgwMaster.yml /hciceph/data

    ssh ${rgwMaster} docker restart ${Cluster}-rgw
    exit
fi

if [[ $1 == 'slave' ]]; then
    Cluster=hciceph
    rgwSlave=cent71
    Zone=cn-nj
    MasterDeploy=cent75

    echo "You should get rgwMaster.yml file from ${MasterDeploy}, please input password:"
    scp ${MasterDeploy}:/hciceph/data/rgwMaster.yml /root/

    scp /root/rgwMaster.yml ${rgwSlave}:/var/lib/hciceph/${Cluster}/radosgw/
    scp rgwMultiSite ${rgwSlave}:/var/lib/hciceph/${Cluster}/radosgw/

    ssh ${rgwSlave} docker exec ${Cluster}-rgw hc config getceph conf
    ssh ${rgwSlave} docker exec ${Cluster}-rgw hc config getceph adminkey

    ssh ${rgwSlave} docker exec ${Cluster}-rgw mv /var/lib/ceph/radosgw/rgwMaster.yml /root
    ssh ${rgwSlave} docker exec ${Cluster}-rgw mv /var/lib/ceph/radosgw/rgwMultiSite /root

    ssh ${rgwSlave} docker exec ${Cluster}-rgw /root/rgwMultiSite --zone=${Zone} --mode slave -i /root/rgwMaster.yml --deldefault  -v

    ssh ${rgwSlave} docker restart ${Cluster}-rgw
    exit
fi

echo "usage : For Master, you should change some variable in file to really run : Cluster rgwMaster Zone"
echo "usage : For Slave, you should change some variable in file to really run : Cluster rgwSlave Zone MasterDeploy"
echo "usage : rgwMultiTools master"
echo "usage : rgwMultiTools slave"


