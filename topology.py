
from mininet.net import Mininet
from mininet.node import RemoteController, OVSKernelSwitch
from mininet.topo import Topo
from mininet.log import setLogLevel, info
from mininet.cli import CLI
import time

class DiscoveryTopo(Topo):
    def build(self):
        # Two switches
        s1 = self.addSwitch('s1', cls=OVSKernelSwitch,
                             protocols='OpenFlow13')
        s2 = self.addSwitch('s2', cls=OVSKernelSwitch,
                             protocols='OpenFlow13')

        # Four hosts
        h1 = self.addHost('h1', ip='10.0.0.1/24')
        h2 = self.addHost('h2', ip='10.0.0.2/24')
        h3 = self.addHost('h3', ip='10.0.0.3/24')
        h4 = self.addHost('h4', ip='10.0.0.4/24')

        # Links: h1,h2 -> s1 | h3,h4 -> s2 | s1-s2
        self.addLink(h1, s1)
        self.addLink(h2, s1)
        self.addLink(h3, s2)
        self.addLink(h4, s2)
        self.addLink(s1, s2)

def run():
    topo = DiscoveryTopo()
    net  = Mininet(topo=topo,
                   controller=RemoteController('c0',
                               ip='127.0.0.1',
                               port=6633),   # ← FIXED PORT
                   switch=OVSKernelSwitch)
    net.start()

    info("\n*** Topology started. Hosts: h1=10.0.0.1, "
         "h2=10.0.0.2, h3=10.0.0.3, h4=10.0.0.4\n")

    # ── IMPORTANT: wait for controller to install flows ──
    info("*** Waiting 5s for controller to stabilise...\n")
    time.sleep(5)

    # ── SCENARIO 1: Normal connectivity ──────────────────
    info("\n[SCENARIO 1] Testing full connectivity (pingall)...\n")
    net.pingAll()

    # ── Wait for flow rules to propagate ─────────────────
    time.sleep(3)

    # ── SCENARIO 2: iperf throughput ─────────────────────
    info("\n[SCENARIO 2] iperf throughput test h1 -> h3...\n")
    h1 = net.get('h1')
    h3 = net.get('h3')

    # Start iperf server on h3 manually, then run client
    h3.cmd('iperf -s -p 5001 &')
    time.sleep(2)                          # give server time to start
    result = h1.cmd('iperf -c 10.0.0.3 -p 5001 -t 5')
    info(result + "\n")

    # ── SCENARIO 3: Blocked host (optional) ──────────────
    info("\n[SCENARIO 3] Show flow tables (dpctl dump-flows)...\n")
    for sw in ['s1', 's2']:
        info(f"\n--- {sw} flow table ---\n")
        info(net.get(sw).cmd('ovs-ofctl -O OpenFlow13 dump-flows ' + sw) + "\n")

    info("\n*** Opening CLI for manual testing...\n")
    CLI(net)
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    run()


# before demo
# pkill -f ryu
# pkill -f mininet
# sudo mn -c

# T1
# cd ~/host-discovery-sdn
# source ~/ryu-env-39/bin/activate
# ryu-manager controller.py --ofp-tcp-listen-port 6633

# T2
# cd ~/host-discovery-sdn
# sleep 2
# sudo python3 topology.py

# if scenario 3 is showing then in new terminal
# sh ovs-ofctl -O OpenFlow13 dump-flows s1
# sh ovs-ofctl -O OpenFlow13 dump-flows s2