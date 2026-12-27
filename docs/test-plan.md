# Kết quả nghiệm thu

Chạy ngày 28/12/2026 trên Packet Tracer 9.0.0. Log gốc: [verification-log.txt](verification-log.txt).

| # | Bài thử | Lệnh / thao tác | Kỳ vọng | Kết quả |
|---|---|---|---|---|
| 1 | VLAN, trunk | `show vlan brief`, `show interfaces trunk` | Đủ 10 VLAN ở HQ, native 999 | Đạt |
| 2 | EtherChannel | `show etherchannel summary` | Port-channel `SU`, thành viên `P` | Đạt: HQ, HCM, DN đều `SU` |
| 3 | STP | `show spanning-tree vlan 10` / `vlan 50` | Root là HQ-DSW1 / HQ-DSW2 | Đạt |
| 4 | HSRP | `show standby brief` | DSW1 active VLAN 10-40, DSW2 active 50-99 | Đạt |
| 5 | DHCP | PC-HR chọn DHCP | IP `10.1.20.x`, gateway `10.1.20.1` | Đạt: 14/14 PC nhận IP |
| 6 | OSPF | `show ip ospf neighbor` trên HQ-R1 | FULL với 2 DSW, HCM, DN và CT qua Tunnel0 | Đạt: 5 neighbor FULL |
| 7 | Tóm tắt route | `show ip route ospf` trên HQ-R1 | `10.2.0.0/16`, `10.3.0.0/16` là O IA | Đạt |
| 8 | EIGRP, redistribute | `show ip route` trên HP-R1 và HCM-R1 | HP có D EX; HCM có `10.4.x.0` là O E2 | Đạt |
| 9 | Liên site | PC-HR ping host ở HCM, DN, HP, CT | Thành công | Đạt |
| 10 | PAT | PC-SALES mở `http://8.8.8.8`; `show ip nat translations` | Có bản dịch | Ping đạt; chưa thử trình duyệt |
| 11 | Static PAT | INET-SRV mở `http://203.0.113.2` | Trang web của SRV1 | Đạt: TCP 80 mở (thử bằng telnet) |
| 12 | IPsec | PC-HR ping CT-PC1; `show crypto ipsec sa` | Bộ đếm encaps/decaps tăng | Đạt: 103 encaps, 81 decaps |
| 13 | Guest | PC-GUEST ping `10.1.90.10`, rồi `8.8.8.8` | Bị chặn, rồi thành công | Đạt |
| 14 | Finance | PC-SALES và PC-IT ping PC-FIN | Bị chặn; thành công | Đạt |
| 15 | SSH | SSH vào HQ-R1 từ PC-IT và PC-SALES | Được; bị từ chối | Đạt: PC-IT được hỏi mật khẩu, PC-SALES bị từ chối |
| 16 | Port Security | Cắm máy lạ vào port server của SRV1 | Gói bị chặn, bộ đếm violation tăng | Chưa thử; `show port-security` cho thấy đã bật |
| 17 | Dự phòng HSRP | Tắt HQ-DSW1 khi PC-HR đang ping `8.8.8.8` | Gián đoạn ngắn rồi thông | Đạt: ping 4/4 sau khi hội tụ, chưa đo thời gian gián đoạn |
| 18 | Dự phòng WAN | `shutdown` Serial0/0/0 của HCM-R1 | HCM về HQ qua đường còn lại | Đạt theo cách khác: tắt hẳn HQ-R1, HCM và DN vẫn về được HQ |

Ngoài bảng trên:

- 26/26 bài ping cho kết quả đúng kỳ vọng, gồm 3 bài phải bị chặn.
- SSH từ Internet vào HQ-R1 bị đóng kết nối, không hiện lời hỏi mật khẩu. Log ghi `APP FAIL` cho bài này vì ban đầu dự đoán thông báo là `timed out`, còn Packet Tracer trả về `closed by foreign host`.
- Đã đóng rồi mở lại file `.pkt`: EtherChannel tự lên, HCM-PC1 ping được SRV1 và `8.8.8.8`.
