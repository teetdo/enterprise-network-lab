#!/usr/bin/env python3
"""Kiểm tra tĩnh configs/*.cfg theo docs/cabling.csv (chỉ dùng thư viện chuẩn).

Đọc trực tiếp file .cfg, không import generate.py, nên bắt được cả lỗi của bộ sinh.
Đây là kiểm tra tính nhất quán, không thay thế việc chạy lab trong Packet Tracer.
"""
import csv
import re
import sys
from collections import defaultdict
from ipaddress import ip_address, ip_interface
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
errors = []


def check(ok, msg):
    if not ok:
        errors.append(msg)


def expand(name):
    """'range FastEthernet0/1 - 4' -> 4 tên cổng."""
    m = re.fullmatch(r"range (\D+\d+/)(\d+) - (\d+)", name)
    return [f"{m[1]}{i}" for i in range(int(m[2]), int(m[3]) + 1)] if m else [name]


def parse(path):
    d = {"if": defaultdict(list), "blocks": defaultdict(list), "top": []}
    current = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(" "):
            for sink in current:
                sink.append(line.strip())
            continue
        d["top"].append(line)
        if line.startswith("interface "):
            current = [d["if"][n] for n in expand(line[10:])]
        else:
            current = [d["blocks"][line]]
    return d


def find(lines, pattern):
    return [m.groups() if m.re.groups > 1 else m[1] for m in (re.fullmatch(pattern, x) for x in lines) if m]


def addr(lines):
    got = find(lines, r"ip address (\S+) (\S+)")
    return ip_interface(f"{got[0][0]}/{got[0][1]}") if got else None


def wildcard_match(ip, net, wild):
    ip, net, wild = (int(ip_address(x)) for x in (ip, net, wild))
    return (ip | wild) == (net | wild)


def ospf_area(dev, ip):
    for net, wild, area in find(dev["blocks"].get("router ospf 1", []), r"network (\S+) (\S+) area (\d+)"):
        if wildcard_match(ip, net, wild):
            return int(area)
    return None


def ospf_state(dev, name, ip):
    """(area, có lập neighbor không) của một cổng."""
    block = dev["blocks"].get("router ospf 1", [])
    area = ospf_area(dev, ip)
    if "passive-interface default" in block:
        active = f"no passive-interface {name}" in block
    else:
        active = f"passive-interface {name}" not in block
    return area, area is not None and active


dev = {p.stem: parse(p) for p in sorted((ROOT / "configs").glob("*.cfg"))}
cables = list(csv.DictReader((ROOT / "docs/cabling.csv").open(encoding="utf-8")))
hosts = list(csv.DictReader((ROOT / "docs/hosts.csv").open(encoding="utf-8")))

# 1. Không trùng IP
seen = {}
for n, d in dev.items():
    for i, lines in d["if"].items():
        a = addr(lines)
        if a:
            check(a.ip not in seen, f"Trùng IP {a.ip}: {n} {i} và {seen.get(a.ip)}")
            seen[a.ip] = f"{n} {i}"

# 2. Hai đầu mỗi sợi cáp khớp nhau
used = set()
for c in cables:
    a, pa, b, pb = c["device_a"], c["port_a"], c["device_b"], c["port_b"]
    tag = f"{a} {pa} <-> {b} {pb}"
    for end in ((a, pa), (b, pb)):
        check(end not in used, f"Cổng cắm hai lần: {end}")
        used.add(end)
        check(end[1] in dev[end[0]]["if"], f"{end[0]} thiếu cấu hình {end[1]}")
    la, lb = dev[a]["if"][pa], dev[b]["if"][pb]
    check("shutdown" not in la + lb, f"{tag}: một đầu đang shutdown")
    ia, ib = addr(la), addr(lb)
    if ia or ib:
        check(ia and ib and ia.network == ib.network and ia.ip != ib.ip, f"{tag}: sai subnet {ia} / {ib}")
        if ia and ib:
            check(ospf_state(dev[a], pa, ia.ip) == ospf_state(dev[b], pb, ib.ip), f"{tag}: lệch OSPF area/passive")
        for p in (r"ip ospf message-digest-key (.+)", r"ip ospf (authentication .+)"):
            check(find(la, p) == find(lb, p), f"{tag}: lệch xác thực OSPF")
    else:
        def trunk(device, port, lines):
            if "switchport mode trunk" in lines:
                return find(lines, r"switchport trunk allowed vlan (\S+)"), find(lines, r"switchport trunk native vlan (\d+)")
            subs = [(k, v) for k, v in dev[device]["if"].items() if k.startswith(port + ".")]
            tags = [t for _, v in subs for t in find(v, r"encapsulation dot1Q (\d+).*")]
            native = [t for _, v in subs for t in find(v, r"encapsulation dot1Q (\d+) native")]
            return [",".join(tags)], native
        check(trunk(a, pa, la) == trunk(b, pb, lb), f"{tag}: lệch trunk")
    ga, gb = (find(x, r"channel-group \d+ mode (\S+)") for x in (la, lb))
    modes = {tuple(ga), tuple(gb)}
    check(modes in ({()}, {("active",)}, {("active",), ("passive",)}, {("desirable",)}, {("desirable",), ("auto",)}),
          f"{tag}: EtherChannel mode không ghép được {modes}")

# 3. VLAN dùng trên cổng phải tồn tại; ACL/crypto map được gọi phải được định nghĩa
for n, d in dev.items():
    vlans = {x[5:] for x in d["top"] if x.startswith("vlan ")}
    acls = {x.split()[-1] for x in d["top"] if x.startswith("ip access-list")}
    for i, lines in d["if"].items():
        for v in find(lines, r"switchport (?:access|voice) vlan (\d+)"):
            check(v in vlans, f"{n} {i}: VLAN {v} chưa tạo")
        for x in find(lines, r"ip access-group (\S+) (?:in|out)"):
            check(x in acls, f"{n} {i}: ACL {x} chưa định nghĩa")
        for x in find(lines, r"crypto map (\S+)"):
            check(any(t.startswith(f"crypto map {x} ") for t in d["top"]), f"{n} {i}: crypto map {x} chưa định nghĩa")
    for lines in d["blocks"].values():
        for x in find(lines, r"access-class (\S+) in") + find(lines, r"match address (\S+)"):
            check(x in acls, f"{n}: ACL {x} chưa định nghĩa")
    if n != "ISP":
        check("ip ssh version 2" in d["top"], f"{n}: thiếu SSHv2")
        for k in ("line vty 0 4", "line vty 5 15"):
            check("transport input ssh" in d["blocks"].get(k, []), f"{n}: {k} chưa khoá SSH")

# 4. HSRP: chung VIP, khác priority, active trùng STP root
d1, d2 = dev["HQ-DSW1"], dev["HQ-DSW2"]
svis = sorted({i for i in d1["if"] if i.startswith("Vlan")} | {i for i in d2["if"] if i.startswith("Vlan")})
for i in svis:
    v = i[4:]
    vip = [find(d["if"][i], rf"standby {v} ip (\S+)") for d in (d1, d2)]
    pri = [int(find(d["if"][i], rf"standby {v} priority (\d+)")[0]) for d in (d1, d2)]
    check(vip[0] and vip[0] == vip[1], f"HSRP {i}: VIP lệch {vip}")
    check(pri[0] != pri[1], f"HSRP {i}: trùng priority")
    root = [v in ",".join(find(d["top"], r"spanning-tree vlan (\S+) root primary")).split(",") for d in (d1, d2)]
    check(root == [pri[0] > pri[1], pri[1] > pri[0]], f"{i}: STP root không trùng HSRP active")
check(len(svis) == 10, f"HQ có {len(svis)} VLAN, cần 10")

# 5. DHCP: hai DSW không cấp trùng dải; default-router là gateway thật
gateways = {str(a) for a in seen} | {x for d in (d1, d2) for l in d["if"].values() for x in find(l, r"standby \d+ ip (\S+)")}
leases = defaultdict(set)
for n, d in dev.items():
    ex = [(int(ip_address(a)), int(ip_address(b))) for a, b in find(d["top"], r"ip dhcp excluded-address (\S+) (\S+)")]
    for name, lines in d["blocks"].items():
        if not name.startswith("ip dhcp pool"):
            continue
        net, mask = find(lines, r"network (\S+) (\S+)")[0]
        gw = find(lines, r"default-router (\S+)")[0]
        check(gw in gateways, f"{n} {name}: gateway {gw} không tồn tại")
        for h in ip_interface(f"{net}/{mask}").network.hosts():
            if not any(a <= int(h) <= b for a, b in ex):
                check(h not in leases or n in leases[h], f"DHCP cấp trùng {h}: {n} và {leases[h]}")
                check(h not in seen and str(h) not in gateways, f"DHCP {n} cấp địa chỉ đang dùng {h}")
                leases[h].add(n)

# 6. IPsec: hai đầu đối xứng
r1, ct = dev["HQ-R1"], dev["CT-R1"]
pol = "crypto isakmp policy 10"
check(r1["blocks"][pol] == ct["blocks"][pol], "IKE policy lệch")
key = [find(d["top"], r"crypto isakmp key (\S+) address (\S+)")[0] for d in (r1, ct)]
check(key[0][0] == key[1][0], "PSK lệch")
ts = [find(d["top"], r"crypto ipsec transform-set \S+ (.+)") for d in (r1, ct)]
check(ts[0] == ts[1], "Transform-set lệch")
acl = [find(d["blocks"]["ip access-list extended GRE-VPN"], r"permit gre host (\S+) host (\S+)")[0] for d in (r1, ct)]
check(acl[0] == acl[1][::-1], "Crypto ACL không đối xứng")
wan = [addr(r1["if"]["GigabitEthernet0/2"]), addr(ct["if"]["Serial0/0/0"])]
for d, own, peer, k in ((r1, wan[0], wan[1], key[0]), (ct, wan[1], wan[0], key[1])):
    dst = find(d["if"]["Tunnel0"], r"tunnel destination (\S+)")[0]
    check(dst == k[1] == str(peer.ip), f"Peer VPN sai: {dst} / {k[1]} / {peer.ip}")
t1, t2 = addr(r1["if"]["Tunnel0"]), addr(ct["if"]["Tunnel0"])
check(t1.network == t2.network, "Tunnel0 khác subnet")
check(ospf_state(r1, "Tunnel0", t1.ip) == ospf_state(ct, "Tunnel0", t2.ip) == (30, True), "Tunnel0 lệch OSPF area 30")

# 7. Host cắm đúng VLAN, đúng cổng đang mở
for h in hosts:
    lines = dev[h["device"]]["if"].get(h["port"], [])
    check(lines and "shutdown" not in lines, f"{h['host']}: cổng không dùng được")
    check((h["device"], h["port"]) not in used, f"{h['host']}: cổng đã dùng cho uplink")
    if h["vlan"] != "-":
        check(f"switchport access vlan {h['vlan']}" in lines, f"{h['host']}: sai VLAN")

for e in errors:
    print("LỖI:", e)
print(f"{len(dev)} thiết bị, {len(cables)} liên kết, {len(hosts)} host, {len(errors)} lỗi")
sys.exit(bool(errors))
