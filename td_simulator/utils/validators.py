import ipaddress
import math

def multicast_group(value):
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError as exc:
        raise ValueError('Enter a valid IPv4 multicast address.') from exc
    if not address.is_multicast:
        raise ValueError('Address must be an IPv4 multicast group.')
    return str(address)

def udp_port(value):
    if isinstance(value, bool) or not 1 <= int(value) <= 65535:
        raise ValueError('UDP port must be 1–65535.')
    return int(value)

def finite_number(value, name='Value'):
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'{name} must be a number.') from exc
    if not math.isfinite(number):
        raise ValueError(f'{name} must be finite.')
    return number
