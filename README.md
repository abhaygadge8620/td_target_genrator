# TD Target Generator Simulator

PyQt6 laboratory application with a read-only UMC1 IMU monitor, independent offline pan and tilt simulation, and an opt-in Target Generator multicast sender. The sender uses **offline samples only**. Live IMU telemetry is displayed but never used to create target packets.

## Reference projects and packet formats

The two source archives in the parent workspace were inspected and left unchanged. `IMU Simulator/imu_simulator.py` is a single-file PyQt6 UMC1 publisher. It frames each datagram with a 26-byte `!IBBHHIQI` network-order header (magic `0x554D4331`, version, flags, header length, topic length, payload length, Unix milliseconds, sequence). `IMU/NAV_PARA1` carries `euler_deg = [roll, pitch, heading]`; `IMU/PURE_INS` carries `angles_deg` in the same order. Other topics are ignored by the angle monitor.

The IMU runtime `config.ini` specifies `239.255.0.20:50020` and root topic `IMU`. Its README instead lists `239.255.0.2:50000`; this project uses the runtime values. The reference staleness is 200 ms; this project's requested default is 500 ms.

The archived Target Generator separates its model, controller, GUI, widgets, and network code. Its `model.py` defines application-specific JSON v1 packets and its `network.py` sends each packet as one UTF-8 UDP datagram. **The archived default is `239.255.2.15:50115`**; this project's configured target default is **`239.255.2.10:50110`**, as requested. Both group and port are editable in Settings.

The sender uses the reference `range_bearing_elevation` mode with these mappings from *offline* samples:

| Offline value | Target Generator coordinate |
|---|---|
| Local pan | `bearing = pan mod 360`, degrees |
| Local tilt | `elevation`, degrees |
| Configurable fixed range | `range`, metres; default 1,000 |

Each sample is checked against the configured inclusive pan and tilt limits when generated **and again before transmission**. With the initial limits, pan must be -110° through +110° and tilt must be 0° through 70°. The Target Generator schema represents negative pan as a 0–360° bearing: for example, pan -110° becomes bearing 250°, which is the same direction. Out-of-range or non-finite angles are rejected and are never sent.

Its packet fields are `protocol_version`, `target_id`, `sequence`, `timestamp`, `mode`, `dimension`, `elapsed_s`, `coordinates`, and `units`. Target ID, range, multicast group, port, interface, TTL, loopback, and send interval are editable. Sending is off at application startup. By default, pressing **Start** in Offline angular simulation also starts target transmission; the Target Network tab can disable this automatic send. There is no separate diagnostic multicast destination.

## Install and run

Python 3.10 or newer is required. Normal operation requires no administrator privileges.

Windows PowerShell:

```powershell
cd 'TD_Target_Generator_Simulator'
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Windows Command Prompt can use `.venv\Scripts\activate.bat`, then `python main.py`. `launch.bat` is also provided.

Debian:

```bash
sudo apt update
sudo apt install python3 python3-venv libxcb-cursor0
cd TD_Target_Generator_Simulator
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

The `./launch.sh` script uses the local virtual environment when present.

## Using the application

1. In **Settings**, choose the IMU receive interface and Target Network send interface separately. Refresh Interfaces shows description, IPv4 address, subnet mask, status, and loopback flag. `auto` uses the OS route; a missing or disconnected selected adapter produces an error.
2. Press **Start IMU reception** to monitor UMC1 telemetry. The compass uses heading, and the panel shows pitch, roll, packet age, rate, sequence, counts, and source timestamp.
3. Select Manual, Static, Random, Linear, or Playback. Manual and Static use local pan and tilt inputs; Random uses the configured seed and visualization limits. Linear starts at the local pan and tilt inputs, changes **both angles at the same time** at the selected degrees-per-second speeds, and reverses each angle at its configured limit. Choose right or left for pan and up or down for tilt. Playback accepts a JSON list (or `{"samples": [...]}`) or CSV with `pan,tilt` columns. Use Start, Stop, Pause, Resume, and Reset for the offline sequence. The mode and linear controls are saved when Start is pressed.
4. Press **Start** in Offline angular simulation. With the default Target Network setting, this also starts sending Target Generator v1 JSON packets to `239.255.2.10:50110`. The destination is shown on the main screen. The target packet viewer switches to each sent JSON packet. **Stop Target Transmission** closes the sender; **Start Target Transmission** can restart it while simulation runs. Pausing the simulation pauses transmission; resuming continues it. Stopping the simulation stops target transmission.
5. For a one-computer test, select the loopback adapter (`127.0.0.1`) for the sender, keep multicast loopback enabled, and use an isolated receiver joined to the same group and port. The send interval is independent of the simulation interval; the most recent offline sample is used at each send tick.

## Configuration

`config.ini` is loaded at startup. Missing keys and sections use defaults. Invalid or corrupt settings are reported without overwriting the file. Save and Apply validates the complete candidate and writes atomically. Restore Defaults fills the dialog; Cancel leaves active settings intact.

| Section | Parameters | Initial values |
|---|---|---|
| `application` | name, theme, log_level, auto_start | TD Laboratory Simulator; dark; INFO; false |
| `imu_receiver` | enabled, multicast_group, port, iface, root_topic | true; 239.255.0.20; 50020; auto; IMU |
| `imu_receiver` | staleness_ms, recv_buffer_bytes | 500; 0 |
| `visualization` | pan_min_deg, pan_max_deg, tilt_min_deg, tilt_max_deg, angle_precision | -110; 110; 0; 70; 2 |
| `simulation` | mode, interval_ms, random_seed, history_size | manual; 1000; 42; 240 |
| `simulation` | linear_pan_speed_dps, linear_tilt_speed_dps, linear_pan_direction, linear_tilt_direction | 10 °/s; 5 °/s; right; up |
| `target_network` | enabled, multicast_group, port, iface | true (send on simulation Start); 239.255.2.10; 50110; auto |
| `target_network` | ttl, loopback, interval_ms, target_id, range_m | 1; true; 1000; TGT-001; 1000 |
| `logging` | directory, max_file_size_mb, backup_count | logs; 10; 5 |

Ports must be 1–65535 and groups must be IPv4 multicast. Pan and tilt bounds are inclusive. `target_network.enabled` controls automatic transmission when offline simulation starts; it never starts transmission at application launch. `auto_start` applies only to IMU reception. Socket timeout is 200 ms internally.

## Tests

```bash
python -m pytest -q
```

The suite covers configuration, UMC1 framing, validation, simulation states and bounds, packet construction, mocked socket cleanup, offscreen GUI startup, and a local multicast integration test. The integration test uses loopback, TTL 0, and a temporary UDP port.

## CSV tracking demos

`demo_tracks/` contains three playback-ready CSV files. Each has 61 rows at one-second sample spacing, with `time_s,pan,tilt` columns. Set the simulation interval to 1000 ms for the recorded timing, select **Load playback**, and choose one file. All values stay inside the initial pan and tilt limits.

| File | Initial movement | Speeds |
|---|---|---|
| `left_to_right_rising.csv` | Pan right, tilt up | 8 °/s pan; 3 °/s tilt |
| `right_to_left_falling.csv` | Pan left, tilt down | 12 °/s pan; 4 °/s tilt |
| `fast_cross_sweep.csv` | Pan right, tilt down | 20 °/s pan; 6 °/s tilt |

The samples reverse at the limits. Regenerate the files with `python -m demo_tracks.generate_tracks` from the project directory. CSV playback advances one row per simulation tick; `time_s` is included for inspection and is not used as a scheduling field.

## Architecture and remaining verification

`configuration.py` owns persistence; `network/` owns interface enumeration, sockets, UMC1 decoding, and QThread workers; `simulation/` owns offline samples; `controller.py` manages lifecycle; `gui/` renders state. Worker signals carry data to the GUI thread. Histories and logs are bounded, and high-rate GUI telemetry updates are capped.

Actual multicast delivery depends on OS routing, firewall rules, and adapter support. Source timestamps cannot establish remote clock synchronization. Ethernet disconnects are detected through staleness or socket errors. Verify the selected Windows and Debian adapters and the intended isolated receiver in the laboratory before use.
