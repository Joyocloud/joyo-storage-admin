#!/bin/bash

Cluster=ceph
Master=cent75
#!/bin/bash

aKey=""
sKey=""

radosgw-admin zone modify --rgw-zone=cn-bj --access-key=$aKey --secret=$sKey

radosgw-admin period update --commit

