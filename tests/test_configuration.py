import pytest
from td_simulator.configuration import Config,load,save
from td_simulator.utils.validators import multicast_group,udp_port

def test_load_save_and_recover_sections(tmp_path):
    path=tmp_path/'config.ini'; path.write_text('[application]\ntheme = light\n',encoding='utf-8')
    cfg=load(path); assert cfg.get('application','theme')=='light'; assert cfg.get('imu_receiver','port')==50020
    save(cfg,path); assert load(path).get('target_network','enabled') is True
    assert load(path).get('target_network','multicast_group')=='239.255.2.10'
    assert load(path).get('target_network','port')==50110

def test_invalid_cannot_replace_file(tmp_path):
    path=tmp_path/'config.ini'; save(Config(),path); before=path.read_bytes()
    cfg=load(path); cfg.set('imu_receiver','port',0)
    with pytest.raises(ValueError): save(cfg,path)
    assert path.read_bytes()==before

def test_corrupt_file(tmp_path):
    path=tmp_path/'config.ini'; path.write_text('broken',encoding='utf-8')
    with pytest.raises(ValueError): load(path)

@pytest.mark.parametrize('value',['192.168.1.1','not an address','255.255.255.255'])
def test_invalid_multicast(value):
    with pytest.raises(ValueError): multicast_group(value)

@pytest.mark.parametrize('value',[0,65536,-1])
def test_invalid_port(value):
    with pytest.raises(ValueError): udp_port(value)
