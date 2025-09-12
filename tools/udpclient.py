#!/usr/bin/env python3
import socket

sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sk.settimeout(1)
ip = '192.168.200.71'
port = 50000
data = 'check'
ADDR = (ip, port) 
BUFSIZ = 128  
try:
  sk.sendto(data, ADDR)  
  data, ADDR = sk.recvfrom(BUFSIZ)  
  print data
except Exception:
  print 'Server {} port {} not connect!'.format(ip, port)
sk.close()

