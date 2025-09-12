#!/bin/bash
Cluster=hciceph
Master=cent75
Slave=cent71
Port=8080
MasterUrl=http://${Master}:${Port}
SlaveUrl=http://${Slave}:${Port}

aKey=""
sKey=""

radosgw-admin --cluster ${Cluster} realm pull --url=${MasterUrl} --access-key=$aKey --secret=$sKey

radosgw-admin --cluster ${Cluster} realm default --rgw-realm=joyostorage 

radosgw-admin --cluster ${Cluster} zone create --rgw-zonegroup=cn --rgw-zone=cn-nj  --access-key=$aKey --secret=$sKey  --endpoints=${SlaveUrl}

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

echo [client.rgw.${Slave}] >> /etc/ceph/${Cluster}.conf
echo host = ${Slave} >> /etc/ceph/${Cluster}.conf
echo rgw frontends = "civetweb port=8080" >> /etc/ceph/${Cluster}.conf
echo rgw_zone=cn-nj >> /etc/ceph/${Cluster}.conf

touch /tmp/.noUpdateCephConf

radosgw-admin period update --commit

