#!/bin/bash

Cluster=ceph
Master=cent75
Port=8080
MasterUrl=http://${Master}:${Port}
radosgw-admin --cluster ${Cluster} realm create --rgw-realm=joyostorage --default

radosgw-admin --cluster ${Cluster} zonegroup create --rgw-zonegroup=cn --endpoints=${MasterUrl} --rgw-realm=joyostorage --master --default

radosgw-admin --cluster ${Cluster} zone create --rgw-zonegroup=cn --rgw-zone=cn-bj --master --default --endpoints=${MasterUrl}

radosgw-admin --cluster ${Cluster} zonegroup remove --rgw-zonegroup=default --rgw-zone=default
radosgw-admin --cluster ${Cluster} period update --commit
radosgw-admin --cluster ${Cluster} zone delete --rgw-zone=default
radosgw-admin --cluster ${Cluster} period update --commit
radosgw-admin --cluster ${Cluster} zonegroup delete --rgw-zonegroup=default
radosgw-admin --cluster ${Cluster} period update --commit

hc config setany mon.* mon_allow_pool_delete true

pools=`rados --cluster ${Cluster} lspools | grep default`
for pool in ${pools[@]}; do 
    rados --cluster ${Cluster} rmpool $pool $pool --yes-i-really-really-mean-it
done

echo [client.rgw.${Master}] >> /etc/ceph/${Cluster}.conf
echo host = ${Master} >> /etc/ceph/${Cluster}.conf
echo rgw frontends = "civetweb port=8080" >> /etc/ceph/${Cluster}.conf
echo rgw_zone=cn-bj >> /etc/ceph/${Cluster}.conf

touch /tmp/.noUpdateCephConf

radosgw-admin user create --uid="synchronization-user" --display-name="Synchronization User" --system

