import json
import struct
import pytest
from td_simulator.network.umc1_decoder import decode

def packet(payload=None,topic='IMU/NAV_PARA1',seq=7):
    body=json.dumps(payload or {'euler_deg':[1.0,2.0,3.0]}).encode(); name=topic.encode()
    return struct.pack('!IBBHHIQI',0x554D4331,1,0,26+len(name),len(name),len(body),123456789,seq)+name+body

def test_valid():
    result=decode(packet()); assert result.sequence==7; assert result.payload['euler_deg']==[1,2,3]

@pytest.mark.parametrize('data', [b'',b'UMC1',packet()[:-1],b'XXXX'+packet()[4:],packet()[:10]+b'\0\0\0\x01'+packet()[14:]])
def test_bad_frame(data):
    with pytest.raises(ValueError): decode(data)

def test_json_validation():
    for body in [b'{bad}',b'\xff',b'{"euler_deg":[NaN,1,2]}']:
        name=b'IMU/NAV_PARA1'; data=struct.pack('!IBBHHIQI',0x554D4331,1,0,26+len(name),len(name),len(body),1,1)+name+body
        with pytest.raises(ValueError): decode(data)

def test_missing_fields_and_topic():
    with pytest.raises(ValueError): decode(packet({'x':1}))
    with pytest.raises(ValueError): decode(packet(topic='OTHER/NAV_PARA1'))

def test_pure_ins():
    result=decode(packet({'angles_deg':[10,20,30]},'IMU/PURE_INS'))
    assert result.payload['angles_deg'][2]==30
