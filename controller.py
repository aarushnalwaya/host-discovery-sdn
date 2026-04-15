"""
Host Discovery Service - SDN Controller using Ryu
Detects hosts, maintains host database, displays host info dynamically.
"""

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER
from ryu.controller.handler import set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4, arp
from ryu.lib import mac
import time
import datetime


class HostDiscoveryController(app_manager.RyuApp):
    """
    Ryu controller that discovers and tracks hosts in the SDN network.
    - Listens for packet_in events
    - Learns MAC → port mapping (like a learning switch)
    - Tracks IP addresses via ARP packets
    - Maintains a host database with timestamps
    """

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super(HostDiscoveryController, self).__init__(*args, **kwargs)

        # mac_to_port[dpid][mac] = port
        self.mac_to_port = {}

        # host_db[mac] = {ip, dpid, port, first_seen, last_seen, packet_count}
        self.host_db = {}

        self.logger.info("=" * 60)
        self.logger.info("   Host Discovery Service Controller Started")
        self.logger.info("=" * 60)

    # ------------------------------------------------------------------ #
    #  Switch connects → install a table-miss flow entry                   #
    # ------------------------------------------------------------------ #
    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        # Table-miss: send all unmatched packets to controller
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self._add_flow(datapath, priority=0, match=match, actions=actions)
        self.logger.info("[SWITCH] Switch %s connected.", datapath.id)

    # ------------------------------------------------------------------ #
    #  Helper: install a flow rule on a switch                             #
    # ------------------------------------------------------------------ #
    def _add_flow(self, datapath, priority, match, actions, idle_timeout=0, hard_timeout=0):
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        inst = [parser.OFPInstructionActions(
            ofproto.OFPIT_APPLY_ACTIONS, actions)]

        mod = parser.OFPFlowMod(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=inst,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout
        )
        datapath.send_msg(mod)

    # ------------------------------------------------------------------ #
    #  packet_in handler — core of host discovery                          #
    # ------------------------------------------------------------------ #
    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match['in_port']
        dpid = datapath.id

        # Parse the raw packet
        pkt = packet.Packet(msg.data)
        eth_pkt = pkt.get_protocol(ethernet.ethernet)

        if eth_pkt is None:
            return

        src_mac = eth_pkt.src
        dst_mac = eth_pkt.dst

        # Ignore LLDP and multicast frames
        if eth_pkt.ethertype == 0x88cc:
            return

        # ── 1. MAC learning ──────────────────────────────────────────── #
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src_mac] = in_port

        # ── 2. Host Discovery: update host database ───────────────────── #
        now = time.time()
        is_new_host = src_mac not in self.host_db

        if is_new_host:
            self.host_db[src_mac] = {
                'mac': src_mac,
                'ip': None,
                'dpid': dpid,
                'port': in_port,
                'first_seen': now,
                'last_seen': now,
                'packet_count': 1
            }
        else:
            # Update existing host entry
            self.host_db[src_mac]['last_seen'] = now
            self.host_db[src_mac]['packet_count'] += 1
            self.host_db[src_mac]['port'] = in_port
            self.host_db[src_mac]['dpid'] = dpid

        # ── 3. Extract IP from ARP packets ───────────────────────────── #
        arp_pkt = pkt.get_protocol(arp.arp)
        ip_pkt = pkt.get_protocol(ipv4.ipv4)

        if arp_pkt:
            src_ip = arp_pkt.src_ip
            self.host_db[src_mac]['ip'] = src_ip
            if is_new_host:
                self._log_new_host(src_mac, src_ip, dpid, in_port, "ARP")

        elif ip_pkt:
            src_ip = ip_pkt.src
            self.host_db[src_mac]['ip'] = src_ip
            if is_new_host:
                self._log_new_host(src_mac, src_ip, dpid, in_port, "IPv4")

        elif is_new_host:
            self._log_new_host(src_mac, None, dpid, in_port, "L2")

        # ── 4. Forward the packet (learning switch logic) ─────────────── #
        if dst_mac in self.mac_to_port[dpid]:
            out_port = self.mac_to_port[dpid][dst_mac]

            # Install a flow rule so future packets don't hit controller
            actions = [parser.OFPActionOutput(out_port)]
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst_mac, eth_src=src_mac)
            self._add_flow(datapath, priority=1, match=match,
                           actions=actions, idle_timeout=30, hard_timeout=60)
        else:
            # Flood — destination unknown
            out_port = ofproto.OFPP_FLOOD

        actions = [parser.OFPActionOutput(out_port)]
        data = msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None

        out = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data
        )
        datapath.send_msg(out)

        # ── 5. Print host table every 10 packets ─────────────────────── #
        total_pkts = sum(h['packet_count'] for h in self.host_db.values())
        if total_pkts % 10 == 0:
            self.display_host_table()

    # ------------------------------------------------------------------ #
    #  Log a newly discovered host                                         #
    # ------------------------------------------------------------------ #
    def _log_new_host(self, mac_addr, ip_addr, dpid, port, proto):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.logger.info(
            "[HOST JOIN] %s  MAC=%-18s  IP=%-15s  Switch=%s  Port=%s  Proto=%s",
            ts,
            mac_addr,
            ip_addr if ip_addr else "Unknown",
            dpid,
            port,
            proto
        )
        self.display_host_table()

    # ------------------------------------------------------------------ #
    #  Display formatted host database                                     #
    # ------------------------------------------------------------------ #
    def display_host_table(self):
        self.logger.info("")
        self.logger.info("=" * 75)
        self.logger.info("  HOST DISCOVERY DATABASE  —  %d host(s) known",
                         len(self.host_db))
        self.logger.info("=" * 75)
        self.logger.info("  %-18s %-15s %-8s %-6s %-8s %s",
                         "MAC", "IP", "Switch", "Port", "Packets", "Last Seen")
        self.logger.info("-" * 75)

        for entry in self.host_db.values():
            last = datetime.datetime.fromtimestamp(
                entry['last_seen']).strftime("%H:%M:%S")
            self.logger.info("  %-18s %-15s %-8s %-6s %-8d %s",
                             entry['mac'],
                             entry['ip'] if entry['ip'] else "Unknown",
                             entry['dpid'],
                             entry['port'],
                             entry['packet_count'],
                             last)
        self.logger.info("=" * 75)
        self.logger.info("")