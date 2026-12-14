#!/usr/bin/env python3
# encoding: utf-8
import json
from seedemu import *
from seedemu.layers import Base, Routing, Ebgp, PeerRelationship, Ibgp, Ospf
from seedemu.services import WebService
from seedemu.core import Emulator
from seedemu.compiler import Docker

NUM_NODES    = 3
REPO_URL     = 'https://github.com/Lewgol99/RaBAC.git'
#GIT_USERNAME = 'Lewgol99'

COPY_PYSYNCOBJ = (
    'D=$(python3 -c "import importlib.util as u; '
    "print(list(u.find_spec('pysyncobj').submodule_search_locations)[0])\") "
    '&& cp RaBAC/transport.py $D/transport.py '
    '&& cp RaBAC/encryptor.py $D/encryptor.py'
)
###############################################################################
emu     = Emulator()
base    = Base()
routing = Routing()
ebgp    = Ebgp()
ibgp    = Ibgp()
ospf    = Ospf()
web     = WebService()
###############################################################################
# Create Internet Exchange
ix100 = base.createInternetExchange(100)
Makers.makeTransitAs(base, 4, [100], [])
###############################################################################
as166 = base.createAutonomousSystem(166)
aac = AddressAssignmentConstraint(
    hostStart=10, hostEnd=60000, hostStep=1,
    dhcpStart=60001, dhcpEnd=60100,
    routerStart=65000, routerEnd=60200, routerStep=-1
)
as166.createNetwork('net0', prefix='10.166.0.0/16', aac=aac)
router0 = as166.createRealWorldRouter('router0', prefixes=['0.0.0.0/1', '128.0.0.0/1'])
router0.joinNetwork('ix100', '10.100.0.166')
router0.joinNetwork('net0', '10.166.0.2')
###############################################################################
ebgp.addRsPeers(100, [4])
ebgp.addPrivatePeerings(100, [4], [166], PeerRelationship.Provider)
###############################################################################
# Build nodes json
import base64
nodes = {}
for i in range(1, NUM_NODES + 1):
    nodes[f'node{i}'] = {'addr': f'10.166.{(i-1) // 254}.{i + 9}', 'port': 45025}
nodes_json = json.dumps(nodes)
nodes_b64  = base64.b64encode(nodes_json.encode()).decode()
# Write pretty local copy
with open('scale_nodes.json', 'w') as f:
    json.dump(nodes, f, indent=4)
build_cmd = f"python3 -c \"import json,base64; data=json.loads(base64.b64decode('{nodes_b64}').decode()); [open('/RaBAC/'+n,'w').write(json.dumps(data,indent=4)) for n in ['scale_nodes.json','nodes.json']]\""
###############################################################################
# CA node — static IP on net0
ca_host = (as166
           .createHost('ca_node')
           .joinNetwork('net0', address='10.166.0.253'))
ca_host.addSoftware('git')
ca_host.addSoftware('python3')
ca_host.addBuildCommand(f'git clone {REPO_URL} RaBAC')
ca_host.addBuildCommand('find RaBAC -mindepth 2 -type f -exec mv -n {} RaBAC/ \\; || true')
ca_host.addBuildCommand('chmod -R 777 RaBAC')
ca_host.addBuildCommand(build_cmd)
ca_host.addBuildCommand('apt-get install -y --no-install-recommends lftp python3-pip && apt-get clean && rm -rf /var/lib/apt/lists/*')
ca_host.addBuildCommand('pip3 install --no-cache-dir --break-system-packages -r RaBAC/requirements.txt')
ca_host.addBuildCommand('pip3 check || true')
ca_host.addBuildCommand(COPY_PYSYNCOBJ)
ca_host.appendStartCommand('until ip route | grep -q "10.166.0.0"; do sleep 1; done')
ca_host.appendStartCommand('cd /RaBAC && gunicorn --preload --workers 32 --timeout 120 --bind 0.0.0.0:5000 ca_server:app')
###############################################################################
# All nodes on net0
for i in range(1, NUM_NODES + 1):
    name = f'node{i:03d}'
    host = as166.createHost(name).joinNetwork('net0')
    host.addSoftware('git')
    host.addSoftware('python3')
    host.addBuildCommand(f'git clone {REPO_URL} RaBAC')
    host.addBuildCommand('find RaBAC -mindepth 2 -type f -exec mv -n {} RaBAC/ \\; || true')
    host.addBuildCommand('chmod -R 777 RaBAC')
    host.addBuildCommand(build_cmd)
    host.addBuildCommand('apt-get install -y --no-install-recommends lftp python3-pip && apt-get clean && rm -rf /var/lib/apt/lists/*')
    host.addBuildCommand('pip3 install --no-cache-dir --break-system-packages -r RaBAC/requirements.txt')
    host.addBuildCommand('pip3 check || true')
    host.addBuildCommand(COPY_PYSYNCOBJ)
    host.appendStartCommand('until ip route | grep -q "10.166.0.0"; do sleep 1; done')
    host.appendStartCommand(f'cd /RaBAC && python3 -u /RaBAC/scale_rabac.py node{i} RSA 2048 AES --no-crypto')
###############################################################################
# Client node: sends access requests to the nodes (run client.py inside it)
client = as166.createHost('client').joinNetwork('net0', address='10.166.100.10')
client.addSoftware('git')
client.addSoftware('python3')
client.addBuildCommand(f'git clone {REPO_URL} RaBAC')
###############################################################################
emu.addLayer(base)
emu.addLayer(routing)
emu.addLayer(ebgp)
emu.addLayer(ibgp)
emu.addLayer(ospf)
emu.addLayer(web)
emu.dump('base-component.bin')
emu.render()
emu.compile(Docker(), './output', override=True)
