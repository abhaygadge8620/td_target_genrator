from PyQt6.QtWidgets import QApplication
from td_simulator.configuration import Config
from td_simulator.gui.main_window import MainWindow

def test_gui_startup(tmp_path):
    app=QApplication.instance() or QApplication([])
    window=MainWindow(Config().validate(),tmp_path/'config.ini')
    assert window.imu_status.text().endswith('DISCONNECTED')
    assert window.target_status.text().endswith('OFF')
    assert '239.255.2.10:50110' in window.target_endpoint.text()
    window.close()

def test_simulation_start_requests_target_send(tmp_path):
    app=QApplication.instance() or QApplication([])
    window=MainWindow(Config().validate(),tmp_path/'config.ini')
    requested=[]
    window.start_target=lambda: requested.append(True)
    window.start_sim()
    assert window.controller.sim.state=='RUNNING'
    assert requested==[True]
    window.close()

def test_linear_controls_start_simulation(tmp_path):
    app=QApplication.instance() or QApplication([])
    window=MainWindow(Config().validate(),tmp_path/'config.ini')
    window.start_target=lambda: None
    window.mode.setCurrentText('linear'); window.pan_speed.setValue(12); window.tilt_speed.setValue(4)
    window.pan_direction.setCurrentText('left'); window.tilt_direction.setCurrentText('down')
    window.start_sim()
    assert window.controller.sim.mode=='linear'
    assert window.controller.sim.linear_pan_speed==12
    assert window.controller.sim.linear_tilt_speed==4
    assert window.controller.sim.linear_pan_direction==-1
    assert window.controller.sim.linear_tilt_direction==-1
    window.close()
