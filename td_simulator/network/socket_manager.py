import socket
from .interfaces import resolve_interface
from ..utils.validators import multicast_group, udp_port

class ReceiverSocket:
    def __init__(self): self.sock = None; self.membership = None
    def open(self, group, port, iface='auto', recv_buffer_bytes=0, timeout=0.2):
        self.close()
        group, port = multicast_group(group), udp_port(port)
        address = resolve_interface(iface)
        sock = socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        membership = socket.inet_aton(group)+socket.inet_aton(address)
        try:
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            if recv_buffer_bytes: sock.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,recv_buffer_bytes)
            sock.bind(('',port))
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,membership)
            sock.settimeout(timeout)
        except Exception:
            sock.close(); raise
        self.sock, self.membership = sock, membership
    def recv(self): return self.sock.recvfrom(65535)
    def close(self):
        sock, membership = self.sock, self.membership
        self.sock = self.membership = None
        if sock:
            try:
                if membership: sock.setsockopt(socket.IPPROTO_IP,socket.IP_DROP_MEMBERSHIP,membership)
            except OSError: pass
            sock.close()

class SenderSocket:
    def __init__(self): self.sock = None; self.destination = None
    def open(self,group,port,iface='auto',ttl=1,loopback=True):
        self.close(); group,port=multicast_group(group),udp_port(port)
        address=resolve_interface(iface)
        sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
        try:
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,int(ttl))
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_LOOP,int(loopback))
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,socket.inet_aton(address))
            sock.settimeout(0.2)
        except Exception:
            sock.close(); raise
        self.sock,self.destination=sock,(group,port)
    def send(self,data):
        if not self.sock: raise OSError('Target sender socket is closed')
        count=self.sock.sendto(data,self.destination)
        if count!=len(data): raise OSError('Incomplete UDP datagram')
        return count
    def close(self):
        sock=self.sock; self.sock=self.destination=None
        if sock: sock.close()
