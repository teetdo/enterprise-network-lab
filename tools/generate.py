#!/usr/bin/env python3
"""Sinh cấu hình Cisco IOS cho toàn bộ lab từ một nguồn dữ liệu duy nhất.

    python tools/generate.py          # ghi configs/*.cfg và docs/*.csv
    python tools/generate.py --check  # báo lỗi nếu file đã commit bị lệch
"""
import csv
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Mật khẩu CHỈ dùng cho lab mô phỏng. Không dùng lại trên thiết bị thật.
LAB_SECRET, LAB_PSK, LAB_OSPF_KEY = "Lab-Only-123", "LabOnlyPsk123", "LabOspf1"

VLANS = {10: "ADMIN", 20: "HR", 30: "FINANCE", 40: "IT", 50: "SALES",
         60: "MARKETING", 70: "GUEST", 80: "VOICE", 90: "SERVERS", 99: "MGMT"}
PARKING = 999  # native VLAN của trunk + nơi "đỗ" port không dùng (không tính vào 10 VLAN)

SITES = {"HQ": 1, "HCM": 2, "DN": 3, "HP": 4, "CT": 5}
SITE_VLANS = {"HQ": list(VLANS), "HCM": [20, 50, 60, 70, 99], "DN": [40, 50, 70, 99],
              "HP": [50, 60, 99], "CT": [50, 70, 99]}
SRV = "10.1.90.10"

# Thiết bị A, cổng A, thiết bị B, cổng B, loại cáp, ghi chú
LINKS = [
    ("HQ-R1", "GigabitEthernet0/0", "HQ-DSW1", "GigabitEthernet0/1", "copper", "10.1.255.0/30"),
    ("HQ-R1", "GigabitEthernet0/1", "HQ-DSW2", "GigabitEthernet0/1", "copper", "10.1.255.4/30"),
    ("HQ-R2", "GigabitEthernet0/0", "HQ-DSW1", "GigabitEthernet0/2", "copper", "10.1.255.8/30"),
    ("HQ-R2", "GigabitEthernet0/1", "HQ-DSW2", "GigabitEthernet0/2", "copper", "10.1.255.12/30"),
    ("ISP", "GigabitEthernet0/0", "HQ-R1", "GigabitEthernet0/2", "copper", "203.0.113.0/30"),
    ("ISP", "GigabitEthernet0/1", "HQ-R2", "GigabitEthernet0/2", "copper", "203.0.113.4/30"),
    ("ISP", "Serial0/0/0", "CT-R1", "Serial0/0/0", "serial", "198.51.100.0/30"),
    ("HQ-R1", "Serial0/0/0", "HCM-R1", "Serial0/0/0", "serial", "10.255.0.0/30"),
    ("HQ-R2", "Serial0/0/0", "HCM-R1", "Serial0/0/1", "serial", "10.255.0.4/30"),
    ("HQ-R1", "Serial0/0/1", "DN-R1", "Serial0/0/0", "serial", "10.255.0.8/30"),
    ("HCM-R1", "GigabitEthernet0/2", "DN-R1", "GigabitEthernet0/2", "copper", "10.255.0.12/30"),
    ("HQ-R2", "Serial0/0/1", "HP-R1", "Serial0/0/0", "serial", "10.255.0.16/30"),
    ("HCM-R1", "GigabitEthernet0/0", "HCM-DSW1", "GigabitEthernet0/1", "copper", "10.2.255.0/30"),
    ("HQ-DSW1", "FastEthernet0/23", "HQ-DSW2", "FastEthernet0/23", "copper", "LACP Po1"),
    ("HQ-DSW1", "FastEthernet0/24", "HQ-DSW2", "FastEthernet0/24", "copper", "LACP Po1"),
]
for _i, _s in enumerate(("HQ-ASW1", "HQ-ASW2", "HQ-SSW1"), 1):
    LINKS += [("HQ-DSW1", f"FastEthernet0/{_i}", _s, "GigabitEthernet0/1", "copper", "trunk"),
              ("HQ-DSW2", f"FastEthernet0/{_i}", _s, "GigabitEthernet0/2", "copper", "trunk")]
LINKS += [
    ("HCM-DSW1", "FastEthernet0/21", "HCM-ASW1", "FastEthernet0/23", "copper", "PAgP Po1"),
    ("HCM-DSW1", "FastEthernet0/22", "HCM-ASW1", "FastEthernet0/24", "copper", "PAgP Po1"),
    ("HCM-DSW1", "FastEthernet0/19", "HCM-ASW2", "FastEthernet0/23", "copper", "PAgP Po2"),
    ("HCM-DSW1", "FastEthernet0/20", "HCM-ASW2", "FastEthernet0/24", "copper", "PAgP Po2"),
    ("HCM-ASW1", "GigabitEthernet0/1", "HCM-ASW2", "GigabitEthernet0/1", "copper", "trunk dự phòng (STP block)"),
    ("DN-R1", "GigabitEthernet0/0", "DN-SW1", "GigabitEthernet0/1", "copper", "trunk 802.1Q"),
    ("DN-SW1", "FastEthernet0/23", "DN-SW2", "FastEthernet0/23", "copper", "LACP Po1"),
    ("DN-SW1", "FastEthernet0/24", "DN-SW2", "FastEthernet0/24", "copper", "LACP Po1"),
    ("HP-R1", "GigabitEthernet0/0", "HP-SW1", "GigabitEthernet0/1", "copper", "trunk 802.1Q"),
    ("CT-R1", "GigabitEthernet0/0", "CT-SW1", "GigabitEthernet0/1", "copper", "trunk 802.1Q"),
]

# switch: (site, IP cuối của VLAN 99, {vlan: (port đầu, port cuối)}, port uplink đơn, [(Po, a, b, mode)])
ACCESS = {
    "HQ-ASW1": ("HQ", 11, {10: (1, 4), 20: (5, 8), 30: (9, 12), 40: (13, 16)}, ["GigabitEthernet0/1", "GigabitEthernet0/2"], []),
    "HQ-ASW2": ("HQ", 12, {50: (1, 4), 60: (5, 8), 70: (9, 12)}, ["GigabitEthernet0/1", "GigabitEthernet0/2"], []),
    "HQ-SSW1": ("HQ", 13, {90: (1, 4)}, ["GigabitEthernet0/1", "GigabitEthernet0/2"], []),
    "HCM-ASW1": ("HCM", 11, {20: (1, 4), 50: (5, 8)}, ["GigabitEthernet0/1"], [(1, 23, 24, "auto")]),
    "HCM-ASW2": ("HCM", 12, {60: (1, 4), 70: (5, 8)}, ["GigabitEthernet0/1"], [(1, 23, 24, "auto")]),
    "DN-SW1": ("DN", 11, {40: (1, 4), 50: (5, 8)}, ["GigabitEthernet0/1"], [(1, 23, 24, "active")]),
    "DN-SW2": ("DN", 12, {50: (1, 4), 70: (5, 8)}, [], [(1, 23, 24, "active")]),
    "HP-SW1": ("HP", 11, {50: (1, 4), 60: (5, 8)}, ["GigabitEthernet0/1"], []),
    "CT-SW1": ("CT", 11, {50: (1, 4), 70: (5, 8)}, ["GigabitEthernet0/1"], []),
}

# host, switch, port, VLAN, IP
HOSTS = [
    ("SRV1", "HQ-SSW1", "FastEthernet0/1", 90, SRV),
    ("PC-ADMIN", "HQ-ASW1", "FastEthernet0/1", 10, "DHCP"), ("PC-HR", "HQ-ASW1", "FastEthernet0/5", 20, "DHCP"),
    ("PC-FIN", "HQ-ASW1", "FastEthernet0/9", 30, "DHCP"), ("PC-IT", "HQ-ASW1", "FastEthernet0/13", 40, "DHCP"),
    ("PC-SALES", "HQ-ASW2", "FastEthernet0/1", 50, "DHCP"), ("PC-MKT", "HQ-ASW2", "FastEthernet0/5", 60, "DHCP"),
    ("PC-GUEST", "HQ-ASW2", "FastEthernet0/9", 70, "DHCP"),
    ("HCM-PC1", "HCM-ASW1", "FastEthernet0/1", 20, "DHCP"), ("HCM-PC2", "HCM-ASW2", "FastEthernet0/1", 60, "DHCP"),
    ("DN-PC1", "DN-SW1", "FastEthernet0/1", 40, "DHCP"), ("DN-PC2", "DN-SW2", "FastEthernet0/1", 50, "DHCP"),
    ("HP-PC1", "HP-SW1", "FastEthernet0/1", 50, "DHCP"),
    ("CT-PC1", "CT-SW1", "FastEthernet0/1", 50, "DHCP"), ("CT-GUEST", "CT-SW1", "FastEthernet0/5", 70, "DHCP"),
    ("INET-SRV", "ISP", "GigabitEthernet0/2", "-", "8.8.8.8"),
]

M24, M30, M32 = "255.255.255.0", "255.255.255.252", "255.255.255.255"


def base(name, routing=False):
    out = [f"hostname {name}", "no ip domain-lookup", "service password-encryption",
           "service timestamps log datetime msec", f"enable secret {LAB_SECRET}",
           f"username admin privilege 15 secret {LAB_SECRET}", "ip domain-name lab.local",
           "crypto key generate rsa general-keys modulus 2048", "ip ssh version 2",
           "banner motd #Authorized access only#"]
    return out + (["ip routing"] if routing else []) + ["!"]


def mgmt():
    return ["ip access-list standard VTY-ACCESS", " remark Chi IT (VLAN 40) va MGMT (VLAN 99) moi site",
            " permit 10.0.40.0 0.255.0.255", " permit 10.0.99.0 0.255.0.255", " deny any", "!",
            "line con 0", " login local", " logging synchronous", " exec-timeout 10 0",
            "line vty 0 4", " access-class VTY-ACCESS in", " login local", " transport input ssh", " exec-timeout 10 0",
            "line vty 5 15", " access-class VTY-ACCESS in", " login local", " transport input ssh",
            "!", f"logging host {SRV}", f"ntp server {SRV}"]


def iface(name, ip=None, mask=M30, desc="", extra=(), l3switch=False):
    out = [f"interface {name}"]
    if desc:
        out.append(f" description {desc}")
    if l3switch:
        out.append(" no switchport")
    if ip:
        out.append(f" ip address {ip} {mask}")
    return out + [f" {e}" for e in extra] + [" no shutdown", "!"]


def loopback(ip):
    return ["interface Loopback0", f" ip address {ip} {M32}", "!"]


def guest_acl():
    return ["ip access-list extended GUEST-IN", " permit udp any eq bootpc any eq bootps",
            " deny ip any 10.0.0.0 0.255.255.255", " permit ip any any", "!"]


def outside_acl(own_ip):
    return ["ip access-list extended OUTSIDE-IN", " remark Chong gia mao dia chi va chan quan tri tu Internet",
            " deny ip 10.0.0.0 0.255.255.255 any", " deny ip 172.16.0.0 0.15.255.255 any",
            " deny ip 192.168.0.0 0.0.255.255 any", f" deny tcp any host {own_ip} eq 22",
            f" deny tcp any host {own_ip} eq telnet", " permit ip any any", "!"]


def nat(outside):
    return ["ip access-list standard NAT-INSIDE", " permit 10.0.0.0 0.255.255.255", "!",
            f"ip nat inside source list NAT-INSIDE interface {outside} overload"]


def ipsec(local, peer):
    return ["crypto isakmp policy 10", " encryption aes 256", " hash sha", " authentication pre-share",
            " group 5", " lifetime 3600", f"crypto isakmp key {LAB_PSK} address {peer}",
            "crypto ipsec transform-set TS-AES256 esp-aes 256 esp-sha-hmac", "!",
            "ip access-list extended GRE-VPN", f" permit gre host {local} host {peer}", "!",
            "crypto map CMAP 10 ipsec-isakmp", f" set peer {peer}", " set transform-set TS-AES256",
            " match address GRE-VPN", "!"]


def dhcp(site, excluded, gw=1):
    n, out = SITES[site], []
    pools = [v for v in SITE_VLANS[site] if v not in (90, 99)]
    for v in pools:
        out += [f"ip dhcp excluded-address 10.{n}.{v}.{a} 10.{n}.{v}.{b}" for a, b in excluded]
    for v in pools:
        out += [f"ip dhcp pool {VLANS[v]}", f" network 10.{n}.{v}.0 {M24}", f" default-router 10.{n}.{v}.{gw}",
                f" dns-server {'8.8.8.8' if v == 70 else SRV}"]
    return out + ["!"]


def vlan_db(site):
    out = []
    for v in SITE_VLANS[site]:
        out += [f"vlan {v}", f" name {VLANS[v]}"]
    return out + [f"vlan {PARKING}", " name PARKING", "!"]


def trunk(site, l3=False):
    return ([" switchport trunk encapsulation dot1q"] if l3 else []) + [
        " switchport mode trunk", f" switchport trunk native vlan {PARKING}",
        " switchport trunk allowed vlan " + ",".join(map(str, SITE_VLANS[site] + [PARKING])),
        " switchport nonegotiate"]


OSPF_MD5 = ["ip ospf authentication message-digest", f"ip ospf message-digest-key 1 md5 {LAB_OSPF_KEY}"]


def ospf(rid, nets, active, extra=()):
    return ["router ospf 1", f" router-id {rid}", " log-adjacency-changes", " auto-cost reference-bandwidth 1000",
            " passive-interface default"] + [f" no passive-interface {a}" for a in active] + \
           [f" network {n} {w} area {a}" for n, w, a in nets] + [f" {e}" for e in extra] + ["!"]


def subifs(site):
    n, out = SITES[site], ["interface GigabitEthernet0/0", " description Trunk toi switch", " no shutdown", "!"]
    for v in SITE_VLANS[site]:
        out += [f"interface GigabitEthernet0/0.{v}", f" description {VLANS[v]}", f" encapsulation dot1Q {v}",
                f" ip address 10.{n}.{v}.1 {M24}"]
        if v == 70:
            out.append(" ip access-group GUEST-IN in")
        if site == "CT":
            out.append(" ip nat inside")
        out.append("!")
    return out + [f"interface GigabitEthernet0/0.{PARKING}", f" encapsulation dot1Q {PARKING} native", "!"]


def hq_router(k):
    r1 = k == 1
    name, out_ip, isp = ("HQ-R1", "203.0.113.2", "203.0.113.1") if r1 else ("HQ-R2", "203.0.113.6", "203.0.113.5")
    lan = (1, 5) if r1 else (9, 13)
    c = base(name) + outside_acl(out_ip) + (ipsec(out_ip, "198.51.100.2") if r1 else [])
    c += loopback(f"10.255.255.{k}")
    for i, h in enumerate(lan):
        c += iface(f"GigabitEthernet0/{i}", f"10.1.255.{h}", desc=f"Toi HQ-DSW{i + 1}", extra=["ip nat inside"])
    c += iface("GigabitEthernet0/2", out_ip, desc="Internet qua ISP",
               extra=["ip nat outside", "ip access-group OUTSIDE-IN in"] + (["crypto map CMAP"] if r1 else []))
    ser = ["clock rate 2000000", "ip nat inside"]
    c += iface("Serial0/0/0", "10.255.0.1" if r1 else "10.255.0.5", desc="Leased line toi HCM-R1", extra=ser + OSPF_MD5)
    if r1:
        c += iface("Serial0/0/1", "10.255.0.9", desc="Leased line toi DN-R1", extra=ser + OSPF_MD5)
        c += iface("Tunnel0", "10.255.0.21", desc="GRE over IPsec toi CT-R1",
                   extra=["ip mtu 1400", "tunnel source GigabitEthernet0/2", "tunnel destination 198.51.100.2"])
        nets = [("10.1.255.0", "0.0.0.7", 0), ("10.255.0.0", "0.0.0.3", 0), ("10.255.0.8", "0.0.0.3", 0),
                ("10.255.255.1", "0.0.0.0", 0), ("10.255.0.20", "0.0.0.3", 30)]
        c += ospf("10.255.255.1", nets, ["GigabitEthernet0/0", "GigabitEthernet0/1", "Serial0/0/0", "Serial0/0/1", "Tunnel0"],
                  ["area 30 range 10.5.0.0 255.255.0.0", "default-information originate metric 10"])
    else:
        c += iface("Serial0/0/1", "10.255.0.17", desc="Leased line toi HP-R1 (EIGRP)", extra=ser)
        nets = [("10.1.255.8", "0.0.0.7", 0), ("10.255.0.4", "0.0.0.3", 0), ("10.255.255.2", "0.0.0.0", 0)]
        c += ospf("10.255.255.2", nets, ["GigabitEthernet0/0", "GigabitEthernet0/1", "Serial0/0/0"],
                  ["redistribute eigrp 100 metric 100 subnets", "default-information originate metric 50"])
        c += ["router eigrp 100", " eigrp router-id 10.255.255.2", " no auto-summary", " network 10.255.0.16 0.0.0.3",
              " redistribute ospf 1 metric 2000 2000 255 1 1500", " redistribute static metric 2000 2000 255 1 1500", "!"]
    c += [f"ip route 0.0.0.0 0.0.0.0 {isp}"] + nat("GigabitEthernet0/2")
    if r1:
        c += [f"ip nat inside source static tcp {SRV} {p} {out_ip} {p}" for p in (80, 443)]
    return c + ["!"] + mgmt()


def hq_dsw(k):
    c = base(f"HQ-DSW{k}", True) + vlan_db("HQ")
    prim, sec = ("10,20,30,40", "50,60,70,80,90,99") if k == 1 else ("50,60,70,80,90,99", "10,20,30,40")
    c += ["spanning-tree mode rapid-pvst", f"spanning-tree vlan {prim} root primary",
          f"spanning-tree vlan {sec} root secondary", "!"]
    c += guest_acl()
    c += ["ip access-list extended FINANCE-OUT", " remark Chi ADMIN, IT va SERVERS duoc chu dong vao VLAN 30",
          " permit ip 10.1.10.0 0.0.0.255 any", " permit ip 10.0.40.0 0.255.0.255 any",
          " permit ip 10.1.90.0 0.0.0.255 any", " permit tcp any any established", " permit icmp any any echo-reply",
          " permit udp any eq domain any", " deny ip any any", "!"]
    c += dhcp("HQ", [(1, 20), (131, 254)] if k == 1 else [(1, 130)])
    c += ["interface range FastEthernet0/23 - 24", " description LACP peer-link"] + trunk("HQ", True) + \
         [" channel-group 1 mode active", "!", "interface Port-channel1"] + trunk("HQ", True) + ["!"]
    c += ["interface range FastEthernet0/1 - 3", " description Trunk toi access switch"] + trunk("HQ", True) + ["!"]
    c += ["interface range FastEthernet0/4 - 22", f" switchport access vlan {PARKING}", " switchport mode access", " shutdown", "!"]
    for i, h in enumerate((2, 10) if k == 1 else (6, 14), 1):
        c += iface(f"GigabitEthernet0/{i}", f"10.1.255.{h}", desc=f"Routed uplink toi HQ-R{i}", l3switch=True)
    for v in VLANS:
        active = (v <= 40) == (k == 1)
        c += [f"interface Vlan{v}", f" description {VLANS[v]}", f" ip address 10.1.{v}.{k + 1} {M24}"]
        c += [" ip access-group GUEST-IN in"] if v == 70 else []
        c += [" ip access-group FINANCE-OUT out"] if v == 30 else []
        c += [" standby version 2", f" standby {v} ip 10.1.{v}.1", f" standby {v} priority {110 if active else 100}",
              f" standby {v} preempt"]
        # Mất cả hai uplink (-10 mỗi uplink) thì nhường vai trò active
        c += [f" standby {v} track GigabitEthernet0/1", f" standby {v} track GigabitEthernet0/2"] if active else []
        c += [" no shutdown", "!"]
    c += ospf(f"10.255.255.1{k}", [("10.1.0.0", "0.0.255.255", 0)], ["GigabitEthernet0/1", "GigabitEthernet0/2"])
    return c + mgmt()


def hcm_r1():
    c = base("HCM-R1") + loopback("10.255.255.3")
    c += iface("GigabitEthernet0/0", "10.2.255.1", desc="Toi HCM-DSW1")
    c += iface("GigabitEthernet0/2", "10.255.0.13", desc="Backup toi DN-R1", extra=OSPF_MD5)
    c += iface("Serial0/0/0", "10.255.0.2", desc="Toi HQ-R1", extra=OSPF_MD5)
    c += iface("Serial0/0/1", "10.255.0.6", desc="Toi HQ-R2", extra=OSPF_MD5)
    c += ospf("10.255.255.3", [("10.255.0.0", "0.0.0.7", 0), ("10.255.0.12", "0.0.0.3", 0),
                               ("10.255.255.3", "0.0.0.0", 0), ("10.2.0.0", "0.0.255.255", 10)],
              ["GigabitEthernet0/0", "GigabitEthernet0/2", "Serial0/0/0", "Serial0/0/1"],
              ["area 10 range 10.2.0.0 255.255.0.0"])
    return c + mgmt()


def hcm_dsw1():
    c = base("HCM-DSW1", True) + vlan_db("HCM")
    vl = ",".join(map(str, SITE_VLANS["HCM"]))
    c += ["spanning-tree mode rapid-pvst", f"spanning-tree vlan {vl} root primary", "!"]
    c += guest_acl() + dhcp("HCM", [(1, 20)])
    for po, a, b in ((1, 21, 22), (2, 19, 20)):
        c += [f"interface range FastEthernet0/{a} - {b}", f" description PAgP toi HCM-ASW{po}"] + trunk("HCM", True) + \
             [f" channel-group {po} mode desirable", "!", f"interface Port-channel{po}"] + trunk("HCM", True) + ["!"]
    c += ["interface range FastEthernet0/1 - 18", f" switchport access vlan {PARKING}", " switchport mode access", " shutdown", "!"]
    c += iface("GigabitEthernet0/1", "10.2.255.2", desc="Routed uplink toi HCM-R1", l3switch=True)
    c += ["interface GigabitEthernet0/2", f" switchport access vlan {PARKING}", " switchport mode access", " shutdown", "!"]
    for v in SITE_VLANS["HCM"]:
        c += [f"interface Vlan{v}", f" description {VLANS[v]}", f" ip address 10.2.{v}.1 {M24}"]
        c += [" ip access-group GUEST-IN in"] if v == 70 else []
        c += [" no shutdown", "!"]
    return c + ospf("10.255.255.13", [("10.2.0.0", "0.0.255.255", 10)], ["GigabitEthernet0/1"]) + mgmt()


def dn_r1():
    c = base("DN-R1") + guest_acl() + dhcp("DN", [(1, 20)]) + loopback("10.255.255.4") + subifs("DN")
    c += iface("GigabitEthernet0/2", "10.255.0.14", desc="Backup toi HCM-R1", extra=OSPF_MD5)
    c += iface("Serial0/0/0", "10.255.0.10", desc="Toi HQ-R1", extra=OSPF_MD5)
    c += ospf("10.255.255.4", [("10.255.0.8", "0.0.0.7", 0), ("10.255.255.4", "0.0.0.0", 0), ("10.3.0.0", "0.0.255.255", 20)],
              ["GigabitEthernet0/2", "Serial0/0/0"], ["area 20 range 10.3.0.0 255.255.0.0"])
    return c + mgmt()


def hp_r1():
    c = base("HP-R1") + dhcp("HP", [(1, 20)]) + loopback("10.255.255.5") + subifs("HP")
    c += iface("Serial0/0/0", "10.255.0.18", desc="Toi HQ-R2 (EIGRP)")
    c += ["router eigrp 100", " eigrp router-id 10.255.255.5", " no auto-summary", " passive-interface default",
          " no passive-interface Serial0/0/0", " network 10.4.0.0 0.0.255.255", " network 10.255.0.16 0.0.0.3",
          " network 10.255.255.5 0.0.0.0", "!"]
    return c + mgmt()


def ct_r1():
    c = base("CT-R1") + guest_acl() + outside_acl("198.51.100.2") + ipsec("198.51.100.2", "203.0.113.2")
    c += dhcp("CT", [(1, 20)]) + loopback("10.255.255.6") + subifs("CT")
    c += iface("Serial0/0/0", "198.51.100.2", desc="Internet qua ISP",
               extra=["ip nat outside", "ip access-group OUTSIDE-IN in", "crypto map CMAP"])
    c += iface("Tunnel0", "10.255.0.22", desc="GRE over IPsec toi HQ-R1",
               extra=["ip mtu 1400", "tunnel source Serial0/0/0", "tunnel destination 203.0.113.2"])
    c += ospf("10.255.255.6", [("10.255.0.20", "0.0.0.3", 30), ("10.255.255.6", "0.0.0.0", 30), ("10.5.0.0", "0.0.255.255", 30)],
              ["Tunnel0"])
    return c + ["ip route 0.0.0.0 0.0.0.0 198.51.100.1"] + nat("Serial0/0/0") + ["!"] + mgmt()


def isp():
    c = ["hostname ISP", "no ip domain-lookup", "!"]
    c += iface("GigabitEthernet0/0", "203.0.113.1", desc="HQ-R1") + iface("GigabitEthernet0/1", "203.0.113.5", desc="HQ-R2")
    c += iface("GigabitEthernet0/2", "8.8.8.1", M24, "Internet server")
    return c + iface("Serial0/0/0", "198.51.100.1", desc="CT-R1", extra=["clock rate 2000000"])


def access(name):
    site, host, ports, ups, pos = ACCESS[name]
    n, vl = SITES[site], ",".join(map(str, SITE_VLANS[site]))
    c = base(name) + vlan_db(site) + ["spanning-tree mode rapid-pvst"]
    if name in ("DN-SW1", "HP-SW1", "CT-SW1"):
        c.append(f"spanning-tree vlan {vl} root primary")
    c += ["ip dhcp snooping", f"ip dhcp snooping vlan {vl}", "no ip dhcp snooping information option", "!"]
    for u in ups:
        c += [f"interface {u}", " description Uplink trunk"] + trunk(site) + [" ip dhcp snooping trust", " no shutdown", "!"]
    for po, a, b, mode in pos:
        c += [f"interface range FastEthernet0/{a} - {b}", " description EtherChannel"] + trunk(site) + \
             [" ip dhcp snooping trust", f" channel-group {po} mode {mode}", "!", f"interface Port-channel{po}"] + \
             trunk(site) + [" ip dhcp snooping trust", "!"]
    for v, (a, b) in ports.items():
        voice = site == "HQ" and v in (50, 60)
        c += [f"interface range FastEthernet0/{a} - {b}", f" description {VLANS[v]}", " switchport mode access",
              f" switchport access vlan {v}"] + ([" switchport voice vlan 80"] if voice else []) + \
             [" switchport port-security", f" switchport port-security maximum {1 if v == 90 else 3 if voice else 2}",
              " switchport port-security mac-address sticky", " switchport port-security violation restrict",
              " ip dhcp snooping limit rate 15", " spanning-tree portfast", " spanning-tree bpduguard enable", "!"]
    first = max(b for _, b in ports.values()) + 1
    last = 22 if pos else 24
    c += [f"interface range FastEthernet0/{first} - {last}", f" switchport access vlan {PARKING}",
          " switchport mode access", " shutdown", "!"]
    for g in ("GigabitEthernet0/1", "GigabitEthernet0/2"):
        if g not in ups:
            c += [f"interface {g}", f" switchport access vlan {PARKING}", " switchport mode access", " shutdown", "!"]
    c += ["interface Vlan99", f" ip address 10.{n}.99.{host} {M24}", " no shutdown", "!", f"ip default-gateway 10.{n}.99.1"]
    return c + mgmt()


def devices():
    d = {"ISP": isp(), "HQ-R1": hq_router(1), "HQ-R2": hq_router(2), "HQ-DSW1": hq_dsw(1), "HQ-DSW2": hq_dsw(2),
         "HCM-R1": hcm_r1(), "HCM-DSW1": hcm_dsw1(), "DN-R1": dn_r1(), "HP-R1": hp_r1(), "CT-R1": ct_r1()}
    d.update({n: access(n) for n in ACCESS})
    return d


def to_csv(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def files():
    f = {f"configs/{n}.cfg": "\n".join(c + ["end", ""]) for n, c in devices().items()}
    f["docs/cabling.csv"] = to_csv(["device_a", "port_a", "device_b", "port_b", "cable", "note"], LINKS)
    f["docs/hosts.csv"] = to_csv(["host", "device", "port", "vlan", "ip"], HOSTS)
    return f


if __name__ == "__main__":
    stale = []
    for rel, text in files().items():
        p = ROOT / rel
        if "--check" in sys.argv:
            if not p.exists() or p.read_text(encoding="utf-8") != text:
                stale.append(rel)
        else:
            p.parent.mkdir(exist_ok=True)
            p.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        sys.exit("Lệch so với generate.py: " + ", ".join(stale))
    print(f"OK: {len(files())} file")
