"""Cross-platform adapter enumeration via Qt's native network API."""
import ipaddress
from dataclasses import dataclass
from PyQt6.QtNetwork import QAbstractSocket, QNetworkInterface

@dataclass(frozen=True)
class Interface:
    name: str
    description: str
    address: str
    netmask: str
    up: bool
    loopback: bool

def list_interfaces():
    found = []
    for nic in QNetworkInterface.allInterfaces():
        flags = nic.flags()
        for entry in nic.addressEntries():
            address = entry.ip()
            if address.protocol() != QAbstractSocket.NetworkLayerProtocol.IPv4Protocol: continue
            found.append(Interface(nic.name(),nic.humanReadableName(),address.toString(),entry.netmask().toString(),bool(flags & QNetworkInterface.InterfaceFlag.IsUp),bool(flags & QNetworkInterface.InterfaceFlag.IsLoopBack)))
    return sorted(found,key=lambda item:(item.loopback,item.name,item.address))

def resolve_interface(selected, interfaces=None):
    if selected in ('auto','0.0.0.0'): return '0.0.0.0'
    interfaces = list_interfaces() if interfaces is None else interfaces
    matches = [x for x in interfaces if selected in (x.name,x.address)]
    if not matches: raise ValueError(f'Network interface {selected!r} is unavailable')
    matches = [x for x in matches if x.up]
    if not matches: raise ValueError(f'Network interface {selected!r} is disconnected')
    return matches[0].address
