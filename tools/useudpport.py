import socket, os

checkport = os.environ.get("CHECK_PORT")
if checkport:
    port = int(checkport)
else:
    #exit()
    port = 50000

from time import ctime  
 
s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.bind(('', port))
 
BUFSIZ = 128  
while True:  
    data, addr = s.recvfrom(BUFSIZ)  
    s.sendto('OK', addr)  
      
s.close()  

