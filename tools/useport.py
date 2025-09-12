import socket
import os
checkport = os.environ.get("CHECK_PORT")
if checkport:
    port = int(checkport)
else:
    exit()

protocol = os.environ.get("CHECK_PROTOCOL")
if not protocol:
    protocol = 'tcp'

if protocol == 'tcp':
    s=socket.socket()
    try:
        s.bind(('', port))
    except:
        exit()

    while True:
        s.listen(5)
        cs,address = s.accept()
        cs.send('TCP OK')
        cs.close()
    s.close()
else:
    s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind(('', port))
    except:
        exit()

    BUFSIZ = 128
    while True:
        data, addr = s.recvfrom(BUFSIZ)
        s.sendto('UDP OK', addr)
    s.close()
