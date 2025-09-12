import socket
ip = '192.168.200.71'
port = 8000
ADDR = (ip, port)  
protocol = 'tcp'

if protocol == 'tcp':
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sk.settimeout(2)
        sk.connect((ip,port))
        print 'Server {} port {} OK!'.format(ip, port)
        sk.send('Check')
    except Exception:
        print 'Server {} port {} not connect!'.format(ip, port)
    sk.close()
else:
    try:
        sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sk.settimeout(2)
        BUFSIZ = 128
        data = 'check'
        sk.sendto(data,ADDR)  
        data, addr = sk.recvfrom(BUFSIZ)
        print data
    except Exception:
        print 'Server {} port {} not connect!'.format(ip, port)
    sk.close()
