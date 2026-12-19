# Kho lưu trữ tiện ích vBook (`archive/`)

Chứa **28 tiện ích** tạm chuyển ra khỏi `plugin.json` chính (ngày 2026-12-20) vì trang chết, tên miền bị park quảng cáo ParkLogic, bị chặn 403/522, thiếu script hoặc đóng bản web. **Không xoá file nào** — có thể quét thử lại khi rảnh.

## Quét thử lại khi rảnh

```powershell
node D:\Github\Novel-Convert\.agents\skills\vbook-ext-qa\scripts\ext_e2e.js C:\Users\MTS\vbook-extension-repo\archive\ext --jobs 4 --timeout 25 --json C:\Users\MTS\vbook-work\qa\archive-rescan.json
```

Nếu gói nào sống lại (`OK` / `LOGIN`):
1. Chuyển thư mục `archive/ext/<dir>` về lại `ext/<dir>`.
2. Khôi phục `entry` vào `plugin.json` và `lock` vào `lock.json` từ `archive/archive.json`.
3. Xoá mục tương ứng khỏi `archive/archive.json`.

## Chi tiết từng mục

Xem `archive/archive.json` (có `category`, `reason`, `alt_candidate`, `archived_at`, bản sao `entry` và `lock`).

4 mục có **tên miền thay thế đang sống (nhưng gói `encrypt: true`, cần thử trong LDPlayer)**:
- `HentaiVN` → `https://hentaivnreal.com` (`Will Sun` v3)
- `Net Truyện` → `https://nettruyenviet10.com` (`Will Sun` v2)
- `Mê Đọc Truyện Chữ` / `Mê Đọc Truyện Tranh` → `https://medoctruyen.vn/` (`ivanzzz` v5)
