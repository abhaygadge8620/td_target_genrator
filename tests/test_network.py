import json
import socket
import struct
from unittest.mock import Mock,patch
import pytest
from td_simulator.network.interfaces import Interface,resolve_interface
from td_simulator.network.socket_manager import ReceiverSocket,SenderSocket
from td_simulator.network.imu_receiver import ImuReceiver
from td_simulator.network.target_publisher import TargetPublisher,build_packet,encode_packet
from td_simulator.models import Sample
from td_simulator.configuration import Config
from td_simulator.controller import Controller
from PyQt6.QtWidgets import QApplication

LIMITS={'pan_min_deg':-110.,'pan_max_deg':110.,'tilt_min_deg':0.,'tilt_max_deg':70.}

def test_interface_selection():
    entries=[Interface('eth0','Ethernet','192.0.2.1','255.255.255.0',True,False),Interface('eth1','Down','192.0.2.2','255.255.255.0',False,False)]
    assert resolve_interface('auto',entries)=='0.0.0.0'; assert resolve_interface('eth0',entries)=='192.0.2.1'
    with pytest.raises(ValueError): resolve_interface('eth1',entries)
    with pytest.raises(ValueError): resolve_interface('missing',entries)

def test_socket_cleanup():
    fake=Mock()
    with patch('td_simulator.network.socket_manager.socket.socket',return_value=fake):
        r=ReceiverSocket(); r.open('239.255.0.20',50020); r.close(); assert fake.close.called
        s=SenderSocket(); s.open('239.255.2.10',50110); s.close(); assert fake.close.call_count==2

def test_target_generator_packet():
    sample=Sample('LAB-1',1,'2026-01-01T00:00:00.000Z',-110,35)
    packet=build_packet(sample,1,'TGT-001',1000.,0.,LIMITS)
    assert set(packet)=={'protocol_version','target_id','sequence','timestamp','mode','dimension','elapsed_s','coordinates','units'}
    assert packet['mode']=='range_bearing_elevation'
    assert packet['coordinates']=={'range':1000.,'bearing':250,'elevation':35}
    assert packet['units']=={'range':'m','bearing':'deg','elevation':'deg'}
    assert json.loads(encode_packet(packet))==packet

@pytest.mark.parametrize('pan,tilt,bearing',[
    (-110,0,250),(0,35,0),(110,70,110),
])
def test_transmitted_angle_boundaries(pan,tilt,bearing):
    sample=Sample('LAB',1,'2026-01-01T00:00:00.000Z',pan,tilt)
    coordinates=build_packet(sample,1,'TGT-001',1000,0,LIMITS)['coordinates']
    assert coordinates['bearing']==bearing
    assert coordinates['elevation']==tilt

@pytest.mark.parametrize('pan,tilt',[(111,35),(-111,35),(0,-1),(0,71),(float('nan'),35)])
def test_target_packet_rejects_out_of_range_sample(pan,tilt):
    sample=Sample('LAB',1,'2026-01-01T00:00:00.000Z',pan,tilt)
    with pytest.raises(ValueError): build_packet(sample,1,'TGT-001',1000,0,LIMITS)

def test_target_worker_sends_offline_sample_only():
    sent=[]
    class FakeSocket:
        def open(self,*args): assert args[:2]==('239.255.2.10',50110)
        def send(self,data): sent.append(json.loads(data)); worker.stop_event.set(); return len(data)
        def close(self): pass
    worker=TargetPublisher({'multicast_group':'239.255.2.10','port':50110,'iface':'auto','ttl':1,'loopback':True,'interval_ms':20,'target_id':'LAB-1','range_m':1000.},LIMITS,FakeSocket)
    worker.update_sample(Sample('LAB-1',1,'2026-01-01T00:00:00.000Z',-110,35))
    worker.run()
    assert len(sent)==1
    assert sent[0]['coordinates']=={'range':1000.,'bearing':250,'elevation':35}

def test_staleness(qtbot_dummy=None):
    settings={'root_topic':'IMU','multicast_group':'239.255.0.20','port':50020,'iface':'auto','recv_buffer_bytes':0,'staleness_ms':50}
    worker=ImuReceiver(settings); worker.last_monotonic=0.1
    assert worker.stats()['age_ms']>50

@pytest.mark.integration
def test_loopback_multicast():
    group='239.255.2.10'
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP) as receiver:
        receiver.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); receiver.bind(('',0)); port=receiver.getsockname()[1]
        membership=socket.inet_aton(group)+socket.inet_aton('127.0.0.1')
        receiver.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,membership); receiver.settimeout(2)
        sender=SenderSocket()
        try:
            sender.open(group,port,'127.0.0.1',0,True); payload=encode_packet(build_packet(Sample('LAB-1',1,'2026-01-01T00:00:00.000Z',0,35),1,'TGT-001',1000,0,LIMITS)); sender.send(payload)
            assert receiver.recvfrom(4096)[0]==payload
        finally: sender.close(); receiver.setsockopt(socket.IPPROTO_IP,socket.IP_DROP_MEMBERSHIP,membership)

@pytest.mark.integration
def test_controller_sends_target_json_on_loopback():
    app=QApplication.instance() or QApplication([])
    group='239.255.2.10'
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP) as receiver:
        receiver.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); receiver.bind(('',0)); port=receiver.getsockname()[1]
        membership=socket.inet_aton(group)+socket.inet_aton('127.0.0.1')
        receiver.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,membership); receiver.settimeout(2)
        config=Config().validate(); config.set('target_network','port',port); config.set('target_network','iface','127.0.0.1'); config.set('target_network','ttl',0)
        controller=Controller(config)
        try:
            controller.start_simulation('-110','35'); controller.start_target(); app.processEvents()
            packet=json.loads(receiver.recvfrom(4096)[0])
            assert packet['coordinates']=={'range':1000.0,'bearing':250.0,'elevation':35.0}
            assert packet['mode']=='range_bearing_elevation'
        finally:
            controller.close(); receiver.setsockopt(socket.IPPROTO_IP,socket.IP_DROP_MEMBERSHIP,membership)
