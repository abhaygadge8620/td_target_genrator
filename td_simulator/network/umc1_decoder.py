"""Exact UMC1 framing used by the reference IMU simulator."""
import json
import math
import struct
from dataclasses import dataclass
from ..constants import UMC_MAGIC, UMC_VERSION, UMC_HEADER_SIZE, MAX_DATAGRAM

@dataclass(frozen=True)
class Envelope:
    topic: str
    payload: dict
    sequence: int
    timestamp_ms: int

class TopicIgnored(ValueError):
    """Well-framed packet outside the configured angle telemetry topics."""

def decode(data: bytes, root_topic='IMU') -> Envelope:
    if len(data) < UMC_HEADER_SIZE: raise ValueError('Truncated UMC1 header')
    if len(data) > MAX_DATAGRAM: raise ValueError('Oversize UDP datagram')
    magic, version, flags, header_len, topic_len, payload_len, timestamp, sequence = struct.unpack('!IBBHHIQI',data[:26])
    if magic != UMC_MAGIC: raise ValueError('Invalid UMC1 magic')
    if version != UMC_VERSION or flags != 0: raise ValueError('Unsupported UMC1 version or flags')
    if not topic_len or header_len != 26 + topic_len: raise ValueError('Invalid UMC1 header length')
    if not payload_len or len(data) != header_len + payload_len: raise ValueError('Invalid UMC1 payload length')
    try:
        topic = data[26:header_len].decode('utf-8')
    except (UnicodeDecodeError,json.JSONDecodeError) as exc: raise ValueError(f'Invalid UTF-8 or JSON: {exc}') from exc
    if topic not in (f'{root_topic}/NAV_PARA1',f'{root_topic}/PURE_INS'): raise TopicIgnored('Topic is not angle telemetry')
    try:
        payload = json.loads(data[header_len:].decode('utf-8'),parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Non-finite JSON number')))
    except (UnicodeDecodeError,json.JSONDecodeError) as exc: raise ValueError(f'Invalid UTF-8 or JSON: {exc}') from exc
    if not isinstance(payload,dict): raise ValueError('IMU payload must be an object')
    key = 'euler_deg' if topic.endswith('NAV_PARA1') else 'angles_deg'
    values = payload.get(key)
    if not isinstance(values,list) or len(values)!=3 or any(isinstance(x,bool) or not isinstance(x,(float,int)) or not math.isfinite(x) for x in values): raise ValueError(f'Missing or invalid {key}: expected [roll,pitch,heading]')
    return Envelope(topic,payload,sequence,timestamp)
