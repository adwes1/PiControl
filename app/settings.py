"""Read deployment settings outside the source tree. No default credentials."""
from ipaddress import IPv4Address, IPv4Network
import os
from pathlib import Path
import re
import tomllib

with Path(os.getenv('PICONTROL_CONFIG', '/etc/picontrol/site.toml')).open('rb') as stream:
    CONFIG = tomllib.load(stream)

HOST = CONFIG['host']
LAN = IPv4Network(CONFIG['network'])
FIRST = CONFIG['setup_ip']
PI = CONFIG['server_ip']
USER = CONFIG['username']
TARGETS = frozenset(CONFIG['proxy_targets'])
if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.home\.arpa', HOST):
    raise ValueError('Expected a single host name under home.arpa')
if not USER or not LAN.is_private or LAN.is_loopback or LAN.is_link_local:
    raise ValueError('Set a user and a private LAN')
for address in (FIRST, PI, *TARGETS):
    if IPv4Address(address) not in LAN:
        raise ValueError('Setup client, server and proxy targets must belong to the LAN')
if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', CONFIG['backup']['unit']):
    raise ValueError('Invalid backup service name')
