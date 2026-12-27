# Kế hoạch nghiệm thu

Chưa chạy: điền cột Kết quả sau khi thử trong Packet Tracer.

| # | Bài thử | Lệnh / thao tác | Kỳ vọng | Kết quả |
|---|---|---|---|---|
| 1 | VLAN, trunk | `show vlan brief`, `show interfaces trunk` | Đủ 10 VLAN ở HQ, native 999 | |
| 2 | EtherChannel | `show etherchannel summary` | Port-channel `SU`, thành viên `P` | |
| 3 | STP | `show spanning-tree vlan 10` / `vlan 50` | Root là HQ-DSW1 / HQ-DSW2 | |
| 4 | HSRP | `show standby brief` | DSW1 active VLAN 10-40, DSW2 active 50-99 | |
| 5 | DHCP | PC-HR chọn DHCP | IP `10.1.20.x`, gateway `10.1.20.1` | |
| 6 | OSPF | `show ip ospf neighbor` trên HQ-R1 | FULL với 2 DSW, HCM, DN và CT qua Tunnel0 | |
| 7 | Tóm tắt route | `show ip route ospf` trên HQ-R1 | `10.2.0.0/16`, `10.3.0.0/16` là O IA | |
| 8 | EIGRP, redistribute | `show ip route` trên HP-R1 và HCM-R1 | HP có D EX; HCM có `10.4.x.0` là O E2 | |
| 9 | Liên site | PC-HR ping host ở HCM, DN, HP, CT | Thành công | |
| 10 | PAT | PC-SALES mở `http://8.8.8.8`; `show ip nat translations` | Có bản dịch | |
| 11 | Static PAT | INET-SRV mở `http://203.0.113.2` | Trang web của SRV1 | |
| 12 | IPsec | PC-HR ping CT-PC1; `show crypto ipsec sa` | Bộ đếm encaps/decaps tăng | |
| 13 | Guest | PC-GUEST ping `10.1.90.10`, rồi `8.8.8.8` | Bị chặn, rồi thành công | |
| 14 | Finance | PC-SALES và PC-IT ping PC-FIN | Bị chặn; thành công | |
| 15 | SSH | SSH vào HQ-R1 từ PC-IT và PC-SALES | Được; bị từ chối | |
| 16 | Port Security | Cắm máy lạ vào port server của SRV1 | Gói bị chặn, bộ đếm violation tăng | |
| 17 | Dự phòng HSRP | Tắt HQ-DSW1 khi PC-HR đang ping `8.8.8.8` | Gián đoạn ngắn rồi thông | |
| 18 | Dự phòng WAN | `shutdown` Serial0/0/0 của HCM-R1 | HCM về HQ qua đường còn lại | |
