# Mô phỏng mạng doanh nghiệp 5 site | Cisco Packet Tracer

Lab mạng cho một công ty có trụ sở Hà Nội và 4 chi nhánh: 7 router (gồm 1 router giả lập ISP), 3 switch Layer 3, 9 switch Layer 2 và 10 VLAN.

> **Trạng thái:** đã chạy trên Packet Tracer 9.0.0. Đạt 26/26 bài ping, gồm 6 bài khi tắt HQ-DSW1 rồi tắt thêm HQ-R1. Chi tiết ở [docs/test-plan.md](docs/test-plan.md), log gốc ở [docs/verification-log.txt](docs/verification-log.txt).

![Topology trong Packet Tracer](docs/topology.png)

## Sơ đồ

```mermaid
flowchart TB
  INET[Internet server 8.8.8.8] --- ISP((ISP))
  subgraph HQ[HQ Hà Nội · OSPF area 0]
    R1[HQ-R1] & R2[HQ-R2]
    D1[HQ-DSW1<br/>HSRP active 10-40] ===|LACP| D2[HQ-DSW2<br/>HSRP active 50-99]
    R1 --- D1 & D2
    R2 --- D1 & D2
    D1 & D2 --- A1[HQ-ASW1] & A2[HQ-ASW2] & S1[HQ-SSW1<br/>Server]
  end
  subgraph HCM[TP.HCM · area 10]
    HR[HCM-R1] --- HD[HCM-DSW1]
    HD ===|PAgP| HA1[HCM-ASW1] & HA2[HCM-ASW2]
    HA1 --- HA2
  end
  subgraph DN[Đà Nẵng · area 20]
    DR[DN-R1] --- DS1[DN-SW1] ===|LACP| DS2[DN-SW2]
  end
  subgraph HP[Hải Phòng · EIGRP 100]
    PR[HP-R1] --- PS[HP-SW1]
  end
  subgraph CT[Cần Thơ · area 30]
    CR[CT-R1] --- CS[CT-SW1]
  end
  ISP --- R1 & R2 & CR
  R1 ---|leased line| HR & DR
  R2 ---|leased line| HR & PR
  HR ---|backup| DR
  R1 -.->|GRE over IPsec| CR
```

## Công nghệ và lý do chọn

| Hạng mục | Triển khai | Vì sao |
|---|---|---|
| Inter-VLAN | SVI ở HQ, HCM; router-on-a-stick ở DN, HP, CT | Site lớn cần chuyển mạch L3, site nhỏ tiết kiệm thiết bị |
| STP | Rapid-PVST+, PortFast, BPDU Guard | STP root đặt trùng HSRP active để lưu lượng không đi vòng |
| EtherChannel | LACP (HQ, DN), PAgP (HCM) | So sánh chuẩn mở và chuẩn Cisco |
| HSRP v2 | Chia tải VLAN giữa 2 DSW, có track uplink | Mất một DSW người dùng vẫn có gateway |
| OSPF đa vùng | Area 0, 10, 20, 30; summary tại ABR; xác thực MD5 trên WAN | Giảm bảng định tuyến, chặn neighbor lạ |
| EIGRP | Hải Phòng, redistribute hai chiều tại một điểm duy nhất (HQ-R2) | Mô phỏng công ty mới sáp nhập; một điểm nên không lặp route |
| NAT/PAT | PAT tại HQ và CT; static PAT 80/443 cho web server; HQ-R2 dự phòng bằng floating static route (AD 200) | Cần Thơ ra Internet trực tiếp; HQ còn Internet khi mất HQ-R1 |
| VPN | GRE over IPsec, AES-256, HQ-R1 với CT-R1 | IPsec thuần không chở multicast OSPF, nên cần GRE |
| ACL | Cách ly Guest, bảo vệ Finance, chống giả mạo IP, giới hạn SSH | Đặc quyền tối thiểu |
| Bảo mật L2 | Port Security sticky, DHCP Snooping, native VLAN 999, tắt DTP và port thừa | Giảm rủi ro VLAN hopping, DHCP giả |
| Dịch vụ | DHCP chia dải trên 2 DSW, NTP, Syslog, SSHv2 | Gateway và DHCP cùng có dự phòng |

## Địa chỉ

Quy tắc: `10.<site>.<vlan>.0/24`, với HQ = 1, HCM = 2, DN = 3, HP = 4, CT = 5. Gateway luôn là `.1`.

| VLAN | Tên | HQ | HCM | DN | HP | CT |
|---|---|:-:|:-:|:-:|:-:|:-:|
| 10 | ADMIN | ✓ | | | | |
| 20 | HR | ✓ | ✓ | | | |
| 30 | FINANCE | ✓ | | | | |
| 40 | IT | ✓ | | ✓ | | |
| 50 | SALES | ✓ | ✓ | ✓ | ✓ | ✓ |
| 60 | MARKETING | ✓ | ✓ | | ✓ | |
| 70 | GUEST | ✓ | ✓ | ✓ | | ✓ |
| 80 | VOICE | ✓ | | | | |
| 90 | SERVERS | ✓ | | | | |
| 99 | MGMT | ✓ | ✓ | ✓ | ✓ | ✓ |

WAN dùng `10.255.0.0/30` trở đi, loopback `10.255.255.x/32`. Địa chỉ Internet lấy từ dải tài liệu RFC 5737.

## Dùng lab

Mở [packet-tracer/enterprise-network-lab.pkt](packet-tracer/enterprise-network-lab.pkt) bằng Packet Tracer 9.0 và chờ khoảng 1 phút cho mạng hội tụ. Tài khoản lab: `admin` / `Lab-Only-123`.

Muốn tự dựng lại từ đầu (bằng tay hoặc bằng script) thì xem [docs/build-guide.md](docs/build-guide.md).

Muốn đổi thiết kế thì sửa `tools/generate.py`, rồi chạy (Python 3.9+, không cần cài thêm gì):

```
python tools/generate.py
python tools/validate.py
```

`validate.py` đọc trực tiếp file `.cfg` để tìm IP trùng, hai đầu cáp lệch subnet/trunk/OSPF area, HSRP lệch STP root, DHCP cấp trùng và VPN không đối xứng. GitHub Actions chạy lại các bước này ở mỗi lần push.

## Giới hạn đã biết

- VPN chỉ kết thúc ở HQ-R1. Nếu HQ-R1 hỏng, Cần Thơ mất kết nối về HQ nhưng vẫn ra được Internet.
- Hải Phòng chỉ có một đường WAN.
- DHCP Snooping tắt trên HCM-ASW1, HCM-ASW2 và DN-SW2: Packet Tracer không cho đặt `ip dhcp snooping trust` trên Port-channel, nên bật lên sẽ chặn cả DHCP hợp lệ.
- Tunnel không đặt được `ip mtu` trong Packet Tracer. Trên thiết bị thật nên đặt `ip mtu 1400` để tránh phân mảnh.
- IKEv1, SHA-1 và DH group 5 được chọn để tương thích với Packet Tracer. Hệ thống thật nên dùng IKEv2, SHA-256 và DH group 14 trở lên.
- Mật khẩu trong repo là giá trị lab công khai, không dùng cho thiết bị thật.
