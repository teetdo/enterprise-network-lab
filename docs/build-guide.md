# Dựng lab trong Packet Tracer

Có hai cách: chạy script (tự động, khoảng 12 phút) hoặc làm tay theo các mục 1 đến 5.

## Cách tự động

`packet-tracer/build_lab.js` dựng thiết bị, đi dây, nạp cấu hình, chạy bài thử và lưu `.pkt` cùng log vào thư mục lưu mặc định. Script chỉ chạy khi workspace trống. Phần kích hoạt license tự trả lời `yes` cho điều khoản dùng thử của router mô phỏng.

1. **Extensions → Scripting → New PT Script Module**.
2. Tab **General**, mục Security: chọn Application, File Operations, Change User Interface, Get Network Info, Change Network Info, Miscellaneous UI.
3. Tab **Script Engine**: bấm **+**, dán nội dung file script.
4. Tab **Info**: **Export** ra file `.pts`, chọn **Yes** khi được hỏi thêm module, rồi bấm **Start**.
5. Khi log có dòng `== DONE`, gỡ module trong **Configure PT Script Modules**. Lúc này HQ-DSW1 và HQ-R1 đang tắt do bài thử dự phòng, nên hãy mở lại file `.pkt` đã lưu.

## 1. Thiết bị

| Loại | Model | Thiết bị |
|---|---|---|
| Router | 2911 | ISP, HQ-R1, HQ-R2, HCM-R1, DN-R1, HP-R1, CT-R1 |
| Switch L3 | 3560-24PS | HQ-DSW1, HQ-DSW2, HCM-DSW1 |
| Switch L2 | 2960-24TT | HQ-ASW1, HQ-ASW2, HQ-SSW1, HCM-ASW1, HCM-ASW2, DN-SW1, DN-SW2, HP-SW1, CT-SW1 |

Tắt nguồn mỗi router, gắn module **HWIC-2T** vào khe 0 (cổng thành `Serial0/0/0` và `Serial0/0/1`), rồi bật lại.

## 2. Đi dây

Theo [cabling.csv](cabling.csv) và [hosts.csv](hosts.csv). Với cáp serial, đầu DCE nằm ở `device_a`, là đầu có lệnh `clock rate`.

## 3. Bật license bảo mật (HQ-R1 và CT-R1)

Phải làm trước khi dán cấu hình, nếu không các lệnh `crypto` của IPsec sẽ bị từ chối.

```
configure terminal
license boot module c2900 technology-package securityk9
! trả lời yes
end
write memory
reload
```

Kiểm tra bằng `show version`: dòng `security` phải là `securityk9`.

## 4. Dán cấu hình

Vào `configure terminal`, dán file `configs/<tên thiết bị>.cfg`, rồi `write memory`. Thứ tự gợi ý: ISP, router, switch L3, switch L2.

Nếu `show etherchannel summary` trên switch 3560 báo `SD`, port đã bị treo do đầu kia chưa cấu hình xong. Vào từng port, chạy `no channel-group <số>` rồi `channel-group <số> mode <mode>` lại.

## 5. Host

- PC: chọn DHCP.
- SRV1: `10.1.90.10/24`, gateway `10.1.90.1`; bật HTTP, HTTPS, DNS, NTP và Syslog.
- INET-SRV: `8.8.8.8/24`, gateway `8.8.8.1`; bật HTTP và DNS.
