hciconfig user create test1 -a password=123123

mount -t cifs -o username=hciceph,password=hciceph -o rw //192.168.1.120/hciceph hciceph

mount -t cifs -o username=test1,password=123123 -o rw //192.168.1.120/test1 test
