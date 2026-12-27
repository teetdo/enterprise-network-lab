# Xử lý sự cố khi dựng lab

## 1. EtherChannel trên switch 3560 ở trạng thái `SD`

- **Triệu chứng:** `show etherchannel summary` báo `Po1(SD)`, port thành viên là `(s)`. PC ở HCM không nhận được DHCP. HQ vẫn chạy vì còn đường qua access switch.
- **Dấu hiệu trong log:** `%EC-5-L3DONTBNDL2: Fa0/23 suspended: LACP currently not enabled on the remote port`.
- **Nguyên nhân:** port vào channel-group khi đầu kia chưa cấu hình, rồi kẹt ở trạng thái suspended. `shutdown` / `no shutdown` không đủ để phục hồi.
- **Xử lý:** trên từng port, chạy `no channel-group 1` rồi `channel-group 1 mode active` (HCM dùng `desirable`).
- **Kiểm tra:** Port-channel thành `SU`, thành viên thành `(P)`.

## 2. PC sau Port-channel không nhận được DHCP

- **Triệu chứng:** DN-PC2 nằm sau DN-SW2 không có IP, dù EtherChannel đã `SU`; DN-PC1 ở DN-SW1 vẫn bình thường.
- **Nguyên nhân (suy luận):** DHCP Snooping chặn gói Offer/ACK đến từ port không tin cậy. Packet Tracer từ chối lệnh `ip dhcp snooping trust` trên Port-channel, nên uplink bị coi là không tin cậy.
- **Xử lý:** tắt DHCP Snooping trên ba switch có uplink là Port-channel. Trên thiết bị thật thì đặt trust trên Port-channel và giữ snooping.
- **Kiểm tra:** cả 14 PC nhận đúng IP.

## 3. OSPF không chạy được qua Tunnel khi dùng `passive-interface default`

- **Triệu chứng:** Packet Tracer từ chối `no passive-interface Tunnel0`, nên Tunnel luôn passive và không thể lập neighbor với Cần Thơ.
- **Xử lý:** trên HQ-R1 và CT-R1, bỏ `passive-interface default` và khai báo passive cho từng cổng LAN và loopback.
- **Kiểm tra:** `show ip ospf neighbor` trên HQ-R1 có `10.255.255.6` ở trạng thái FULL qua Tunnel0.

## 4. NAT dịch cả lưu lượng giữa các site

- **Triệu chứng:** `show ip nat translations` trên HQ-R1 có bản dịch cho gói NTP và Syslog đi từ `10.x` tới `10.1.90.10`.
- **Nguyên nhân:** lúc OSPF chưa hội tụ, gói nội bộ đi theo default route ra cổng `ip nat outside`, và ACL cũ cho phép mọi nguồn `10.0.0.0/8`.
- **Xử lý:** đổi sang extended ACL, `deny ip 10.0.0.0/8 10.0.0.0/8` trước rồi mới `permit`.
- **Kiểm tra:** bảng NAT không còn bản dịch nội bộ.

## 5. Hai đường ra Internet và static PAT

- **Vấn đề:** Packet Tracer không nhận `default-information originate metric`, nên HQ-R1 và HQ-R2 sẽ quảng bá default route ngang nhau. Gói trả lời của web server có thể ra nhầm HQ-R2 và bị dịch sang địa chỉ khác.
- **Xử lý:** HQ-R2 dùng floating static route với AD 200. Bình thường nó theo default route OSPF (AD 110) từ HQ-R1, và chỉ tự ra Internet khi HQ-R1 mất.
- **Kiểm tra:** tắt HQ-R1, PC-HR vẫn ping được `8.8.8.8`.
