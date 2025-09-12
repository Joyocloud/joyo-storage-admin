#include <sys/types.h>
#include <sys/socket.h>
#include <stdio.h>
#include <stdlib.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
#include <fcntl.h>
#include <sys/shm.h>

#define QUEUE   20
#define BUFFER_SIZE 1024

int main()
{
    int server_sockfd = socket(AF_INET,SOCK_DGRAM, 0);

    struct sockaddr_in server_sockaddr;
    server_sockaddr.sin_family = AF_INET;

    char *myport;
    myport = getenv("CHECK_PORT");
    if (! myport)
    {
        exit(1);
    }

    server_sockaddr.sin_port = htons(atoi(myport));
    server_sockaddr.sin_addr.s_addr = htonl(INADDR_ANY);

    if(bind(server_sockfd,(struct sockaddr *)&server_sockaddr,sizeof(server_sockaddr))==-1)
    {
        perror("bind");
        exit(1);
    }

    char buffer[BUFFER_SIZE];
    struct sockaddr_in client_addr;
    socklen_t length = sizeof(client_addr);
    int n;

    while(1)
    {
        n = recvfrom(server_sockfd, buffer, 511, 0, (struct sockaddr*)&client_addr, &length);
        if(n<=0)
        {
            perror("recv");
            break;
        }
        buffer[n] = 0;
        n = sendto(server_sockfd, buffer, n, 0, (struct sockaddr *)&client_addr, sizeof(client_addr));
        if (n < 0)
        {
            perror("sendto");
            break;
        }
    }
    close(server_sockfd);
    return 0;
}

