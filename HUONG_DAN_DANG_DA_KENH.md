# Hướng dẫn tạo file JSON chuẩn đăng video đa kênh (TikTok · YouTube Shorts · Facebook Reels)

Tài liệu này hướng dẫn chi tiết cách soạn **1 file JSON duy nhất** (UTF-8) để nhập vào mục **↗ Đăng đa kênh** trong Video Studio và tự động đăng hoặc **lên lịch đăng bài** lên cả 3 nền tảng:

- **TikTok Studio** (`tiktok`)
- **YouTube Shorts** (`youtube`)
- **Facebook Reels — Fanpage qua Meta Business Suite** (`facebook`)

File mẫu sẵn có trong dự án:
- `examples/tiktok-publish.example.json`
- `DangDaKenh/phong-van-nhanh-tap-5-10.json`

---

## 1. Cấu trúc tổng quát của file JSON

Một file JSON chuẩn gồm 6 khối chính:

```json
{
  "version": 1,
  "platforms": ["tiktok", "youtube", "facebook"],
  "profiles": {
    "tiktok": "hunterhearshort@gmail.com",
    "youtube": "hoangson.hut@gmail.com",
    "facebook": "giadungeur@gmail.com"
  },
  "pacing": {
    "preset": "natural",
    "delayBetweenVideosSec": [180, 420],
    "typingDelayMs": [45, 130],
    "actionDelayMs": [900, 2600],
    "reviewBeforePostSec": [4, 10],
    "longBreakEvery": 4,
    "longBreakSec": [600, 1200],
    "activeWindow": {
      "enabled": false,
      "start": "08:00",
      "end": "23:00"
    }
  },
  "tiktokSchedule": {
    "enabled": true,
    "maxPerDay": 4,
    "slots": ["08:00", "12:00", "16:00", "20:00"],
    "startDate": null
  },
  "youtubeSchedule": {
    "enabled": true,
    "maxPerDay": 6,
    "slots": ["08:00", "11:00", "14:00", "17:00", "20:00", "23:00"],
    "startDate": null
  },
  "facebookSchedule": {
    "enabled": true,
    "maxPerDay": 6,
    "slots": ["08:00", "11:00", "14:00", "17:00", "20:00", "23:00"],
    "startDate": null
  },
  "defaults": {
    "publishMode": "post",
    "visibility": "public",
    "allowComment": true,
    "allowReuse": true,
    "aiGenerated": true,
    "discloseContent": false,
    "waitForChecks": true,
    "maxChecksWaitSec": 90,
    "hashtags": ["phongvannhanh", "haihuoc", "xuhuong", "shorts"],
    "youtube": {
      "madeForKids": false,
      "alteredContent": false,
      "autoAddShortsTag": true,
      "tags": ["phỏng vấn nhanh", "hài hước", "shorts việt nam"]
    },
    "facebook": {
      "reel": true,
      "pageName": "Xưởng Gấu Bông",
      "assetId": "392477331111007"
    }
  },
  "videos": [
    {
      "id": "tap-01",
      "videoPath": "C:\\Users\\hoang\\Videos\\Phim ngắn\\tap-01.mp4",
      "title": "Tập 1: Tiêu đề video ngắn gọn",
      "description": "Mô tả hấp dẫn, có hook mạnh để thu hút người xem",
      "hashtags": ["doithuong", "giaitri"],
      "platforms": ["tiktok", "youtube", "facebook"],
      "publishMode": "post",
      "visibility": "public",
      "aiGenerated": true,
      "tiktok": {},
      "youtube": {
        "tags": ["từ khóa 1", "từ khóa 2"]
      },
      "facebook": {
        "reel": true,
        "tags": ["từ khóa facebook"]
      }
    }
  ]
}
```

> **Lưu ý về đường dẫn Windows trong JSON:** Dấu gạch chéo ngược `\` bắt buộc phải viết thành **2 dấu `\\`** (ví dụ `C:\\Users\\hoang\\Videos\\clip.mp4`) hoặc dùng dấu `/` (`C:/Users/hoang/Videos/clip.mp4`). Bạn cũng có thể dùng đường dẫn tương đối tính từ thư mục chứa file JSON (ví dụ `./videos/clip-01.mp4`).

---

## 2. Chi tiết từng khối cấu hình

### 2.1. Khối gốc: `version`, `platforms`, `profiles`

| Trường | Bắt buộc | Kiểu | Mô tả |
|---|---|---|---|
| `version` | Nên có | `number` | Luôn đặt là `1`. |
| `platforms` | Có | `string[]` | Danh sách kênh mặc định muốn đăng: `["tiktok", "youtube", "facebook"]`. Có thể chỉ chọn 1 hoặc 2 kênh (ví dụ `["tiktok", "youtube"]`). |
| `profiles` | Nên có | `object` | Ánh xạ tên profile (hoặc ID/email trong mục **Quản lý profile**) tương ứng từng kênh: `tiktok`, `youtube`, `facebook`. |

- Nếu 2 kênh dùng **2 profile khác nhau** (ví dụ TikTok dùng `hunterhearshort@gmail.com`, YouTube dùng `hoangson.hut@gmail.com`), tool sẽ chạy **song song 2 luồng trình duyệt độc lập**.
- Nếu 2 kênh dùng **cùng 1 profile** (ví dụ YouTube và Facebook cùng dùng `hoangson.hut@gmail.com`), tool tự xếp **chạy tuần tự** trên profile đó để tránh xung đột tab.

---

### 2.2. Kịch bản giãn cách & thao tác tay: `pacing`

Giúp quá trình đăng bài có nhịp độ giống người thật (gõ từng ký tự có nghỉ dấu câu, rê chuột tự nhiên, xem lại bài trước khi bấm nút, nghỉ giãn cách giữa các video).

| Trường | Kiểu | Mặc định (`natural`) | Mô tả |
|---|---|---|---|
| `preset` | `string` | `"natural"` | Hồ sơ có sẵn: `"fast_safe"` (nhanh vừa phải), `"natural"` (khuyên dùng), `"cautious"` (cẩn trọng cho kênh mới), hoặc `"custom"`. |
| `delayBetweenVideosSec` | `[min, max]` | `[180, 420]` | Khoảng thời gian nghỉ ngẫu nhiên (giây) giữa 2 video liên tiếp trên cùng một kênh (0–86400). |
| `typingDelayMs` | `[min, max]` | `[45, 130]` | Độ trễ (ms) khi gõ từng ký tự mô tả / tiêu đề / hashtag (10–2000). |
| `actionDelayMs` | `[min, max]` | `[900, 2600]` | Độ trễ (ms) giữa các thao tác click / chuyển bước (100–30000). |
| `reviewBeforePostSec` | `[min, max]` | `[4, 10]` | Thời gian cuộn nhẹ xem lại bài (giây) trước khi bấm Đăng / Lên lịch (0–300). |
| `longBreakEvery` | `number` | `4` | Cứ sau bao nhiêu video thì nghỉ dài một lần (`0` = tắt). |
| `longBreakSec` | `[min, max]` | `[600, 1200]` | Thời lượng mỗi lần nghỉ dài (giây). |
| `activeWindow` | `object` | `{ enabled: false, start: "08:00", end: "23:00" }` | Nếu `enabled: true`, tool chỉ thực hiện upload trong khung giờ này (định dạng `HH:mm`), ngoài giờ sẽ tự chờ đến giờ `start`. |

**Bảng thông số 3 preset dựng sẵn:**

| Preset | Giãn cách video | Tốc độ gõ | Trễ thao tác | Xem lại | Nghỉ dài |
|---|---|---|---|---|---|
| `fast_safe` | 60–150s | 30–80ms | 500–1400ms | 3–6s | Sau 5 video nghỉ 180–360s |
| `natural` | 180–420s | 45–130ms | 900–2600ms | 4–10s | Sau 4 video nghỉ 600–1200s |
| `cautious` | 420–900s | 60–160ms | 1500–3800ms | 8–16s | Sau 3 video nghỉ 1200–2100s |

---

### 2.3. Tính năng tự động lên lịch đăng bài: `tiktokSchedule`, `youtubeSchedule`, `facebookSchedule`

Khi bật `enabled: true`, tool sẽ **tự động dùng tính năng Lên lịch gốc (Schedule) của từng nền tảng** và phân bổ lần lượt từng video vào đúng khung giờ bạn cấu hình, đảm bảo **không vượt quá `maxPerDay` video mỗi ngày**.

| Trường | Kiểu | Mô tả |
|---|---|---|
| `enabled` | `boolean` | `true` để bật tự động lên lịch cho nền tảng tương ứng; `false` để dùng `publishMode` của từng video. |
| `maxPerDay` | `number` | Số video tối đa được xếp lịch trong 1 ngày (TikTok mặc định `4`, YouTube mặc định `6`, Facebook mặc định `6`). |
| `slots` | `string[]` | Danh sách khung giờ trong ngày theo giờ máy tính, định dạng `"HH:mm"` (cũng chấp nhận `"8h"`, `"12:00"`). Tool tự sắp xếp tăng dần và loại trùng. |
| `startDate` | `string \| null` | Ngày bắt đầu lên lịch theo định dạng `"YYYY-MM-DD"` (ví dụ `"2026-12-20"`). Để `null` để bắt đầu từ **hôm nay**. |
| `minLeadMinutes` | `number` *(tùy chọn)* | Khoảng đệm tối thiểu tính từ hiện tại (mặc định `20` phút cho TikTok/YouTube, `25` phút cho Facebook) để tránh khung giờ bị khóa trong lúc đang upload. |
| `maxDaysAhead` | `number` *(tùy chọn)* | Giới hạn số ngày tối đa tính từ hiện tại. |

#### Bảng quy định & mặc định của 3 nền tảng

| Quy định | TikTok (`tiktokSchedule`) | YouTube (`youtubeSchedule`) | Facebook (`facebookSchedule`) |
|---|---|---|---|
| Mặc định `maxPerDay` | **4 video/ngày** | **6 video/ngày** | **6 video/ngày** |
| Khung giờ mặc định | `08:00`, `12:00`, `16:00`, `20:00` | `08:00`, `11:00`, `14:00`, `17:00`, `20:00`, `23:00` | `08:00`, `11:00`, `14:00`, `17:00`, `20:00`, `23:00` |
| Bước phút cho phép | Chia hết cho **5 phút** (`00, 05, 10…`) | Chia hết cho **15 phút** (`00, 15, 30, 45`) | Từng **1 phút** (`00…59`) |
| Khoảng đệm tối thiểu | `20` phút (TikTok yêu cầu ≥ 15 phút) | `20` phút | `25` phút (Meta yêu cầu ≥ 20 phút) |
| Giới hạn xa nhất | Tối đa **10 ngày** tới (tối đa ~40 video nếu 4/ngày) | Tối đa **365 ngày** tới | Tối đa **29 ngày** tới (tối đa ~174 video nếu 6/ngày) |

**Cách hoạt động của bộ chia lịch:**
1. Nếu hiện tại là `07:50` ngày `17/12/2026`: khung `08:00` chỉ còn 10 phút (< `minLeadMinutes`), tool sẽ **tự động bỏ qua `08:00`** và xếp video đầu tiên vào khung hợp lệ kế tiếp (`12:00` trên TikTok, `11:00` trên YouTube & Facebook).
2. Khi đã xếp đủ `maxPerDay` video cho ngày hiện tại, video tiếp theo tự động sang khung giờ đầu tiên (`08:00`) của **ngày hôm sau**.
3. Bạn có thể **xem trước toàn bộ giờ hẹn (`⏰ HH:mm · DD/MM`)** ngay trên bảng hàng đợi sau khi nhập file JSON, và có thể bật/tắt hoặc sửa lại khung giờ ngay trên giao diện trước khi bấm **▶ Bắt đầu đăng**.
4. Nếu bạn chọn chế độ ghi đè **Chạy thử (`dry_run`)** trên giao diện khi đang bật lịch, tool vẫn chạy đủ quy trình chọn ngày/giờ trên Studio để kiểm tra khớp lịch rồi tự thoát mà **không bấm đăng/lên lịch thật**.

---

### 2.4. Giá trị mặc định chung: `defaults`

Mọi video trong `videos[]` sẽ tự kế thừa giá trị từ `defaults` nếu video đó không khai báo riêng.

| Trường | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `publishMode` | `string` | `"post"` | Chế độ đăng mặc định: `"post"` (đăng ngay), `"draft"` (lưu nháp), `"schedule"` (hẹn giờ), `"dry_run"` (chạy thử không đăng). |
| `visibility` | `string` | `"public"` | Quyền xem: `"public"`, `"unlisted"`, `"friends"`, `"private"`. *(Ánh xạ tự động: `unlisted` → `private` trên TikTok; `friends` → `unlisted` trên YouTube).* |
| `allowComment` | `boolean` | `true` | Cho phép bình luận (TikTok). |
| `allowReuse` | `boolean` | `true` | Cho phép tái sử dụng nội dung / Duet / Stitch (TikTok). |
| `aiGenerated` | `boolean` | `true` | Gắn nhãn nội dung tạo bằng AI (bật cả trên TikTok và YouTube `alteredContent`). |
| `discloseContent` | `boolean` | `false` | Bật mục "Disclose post content" trên TikTok. |
| `waitForChecks` | `boolean` | `true` | Chờ kiểm tra bản quyền & nội dung trước khi bấm Đăng/Lên lịch. |
| `maxChecksWaitSec` | `number` | `90` | Thời gian chờ kiểm tra tối đa (10–600 giây), hết giờ sẽ tự tiếp tục. |
| `location` | `string` | `""` | Địa điểm gắn vào bài đăng TikTok (để trống nếu không cần). |
| `hashtags` | `string[]` | `[]` | Danh sách hashtag dùng chung cho mọi video (không cần gõ dấu `#`, tool tự chuẩn hóa và loại trùng). |
| `youtube.madeForKids` | `boolean` | `false` | Chọn "Không dành cho trẻ em" (`false`) hoặc "Dành cho trẻ em" (`true`). |
| `youtube.alteredContent` | `boolean` | `false` | Đánh dấu "Nội dung đã thay đổi / dùng AI" trong phần Hiện thêm của YouTube Studio. |
| `youtube.autoAddShortsTag` | `boolean` | `true` | Tự động gắn `#Shorts` vào cuối tiêu đề (nếu còn đủ 100 ký tự) và cuối mô tả YouTube. |
| `youtube.tags` | `string[]` | `[]` | Danh sách thẻ từ khóa (Tags) dùng chung trên YouTube Studio (tổng tối đa ~480 ký tự). |
| `facebook.reel` | `boolean` | `true` | Đăng dạng Facebook Reels qua Meta Business Suite. |
| `facebook.pageName` | `string` | `"Xưởng Gấu Bông"` | Tên Fanpage dùng để xác minh/chuyển trang trên Meta Business Suite. |
| `facebook.assetId` | `string` | `"392477331111007"` | Mã `asset_id` trên URL Meta Business Suite (`business.facebook.com/latest/reels_composer?asset_id=...`) để mở thẳng đúng Fanpage. |
| `facebook.tags` | `string[]` | `[]` | Từ khóa bổ sung (tối đa 10 thẻ) trên Reels Composer. |

---

### 2.5. Danh sách video: `videos[]`

Mỗi file JSON chứa từ **1 đến 500 video**.

| Trường | Bắt buộc | Kiểu | Mô tả |
|---|---|---|---|
| `id` | Nên có | `string` | Mã định danh duy nhất (chữ không dấu, số, `_` hoặc `-`, tối đa 80 ký tự). Nếu bỏ trống sẽ tự đặt `video-001`, `video-002`… |
| `videoPath` | **Có** | `string` | Đường dẫn tuyệt đối hoặc tương đối đến file video (`.mp4`, `.mov`, `.mkv`, `.webm`, `.m4v`, `.avi`, `.wmv`, `.mpg`, `.mpeg`). *(Cũng chấp nhận tên trường `path` hoặc `file`).* |
| `title` | Nên có | `string` | Tiêu đề hiển thị trong hàng đợi và làm **Tiêu đề YouTube Shorts** (tối đa 100 ký tự trên YouTube). Nếu bỏ trống sẽ lấy tên file. Không ghi số tập. |
| `description` | Nên có | `string` | Mô tả bài đăng (tối đa 4.000 ký tự gồm hashtag trên TikTok, 5.000 ký tự trên YouTube). Mô tả hấp dẫn về video, không kêu gọi hành động. *(Cũng chấp nhận `caption`).* |
| `hashtags` | Không | `string[]` | Hashtag riêng của video, sẽ tự gộp với `defaults.hashtags` (và tự bỏ trùng nếu đã xuất hiện trong `description`). Đặt `inheritDefaultHashtags: false` nếu không muốn gộp hashtag mặc định. Tối đa 5 hashtags |
| `platforms` | Không | `string[]` | Ghi đè danh sách kênh riêng cho video này (ví dụ video này chỉ đăng `["tiktok", "facebook"]`). |
| `publishMode` | Không | `string` | Ghi đè chế độ đăng riêng (`post`, `draft`, `schedule`, `dry_run`). |
| `scheduleAt` | Khi hẹn giờ thủ công | `string \| null` | Hẹn giờ cố định riêng cho video theo dạng `"YYYY-MM-DD HH:mm"` (ví dụ `"2026-12-20 19:30"`) hoặc ISO 8601. Khi không bật auto-schedule mà dùng `publishMode: "schedule"` thì trường này bắt buộc. |
| `visibility` | Không | `string` | Ghi đè quyền xem riêng cho video (`public`, `unlisted`, `friends`, `private`). |
| `waitBeforeSec` | Không | `number \| null` | Ép số giây chờ riêng trước khi chạy video này (ghi đè `pacing.delayBetweenVideosSec`). |
| `tiktok` | Không | `object` | Ghi đè riêng cho TikTok (`description`, `hashtags`, `publishMode`, `scheduleAt`, `visibility`, `allowComment`, `allowReuse`, `aiGenerated`, `location`). |
| `youtube` | Không | `object` | Ghi đè riêng cho YouTube (`title`, `description`, `hashtags`, `tags`, `madeForKids`, `alteredContent`, `autoAddShortsTag`, `publishMode`, `scheduleAt`, `visibility`). |
| `facebook` | Không | `object` | Ghi đè riêng cho Facebook (`description`, `hashtags`, `tags`, `pageName`, `assetId`, `publishMode`, `scheduleAt`). |

---

## 3. Các tình huống sử dụng phổ biến

### Tình huống A: Đăng đồng thời 3 kênh + tự động lên lịch (TikTok 4/ngày, YouTube & Facebook 6/ngày)
- Đặt `"platforms": ["tiktok", "youtube", "facebook"]`.
- Bật `"enabled": true` ở cả 3 khối `tiktokSchedule`, `youtubeSchedule`, `facebookSchedule`.
- Trong từng video **không cần ghi `scheduleAt`** — hệ thống tự phân bổ toàn bộ khung giờ theo thứ tự danh sách `videos[]`.
- Trong Video Studio, đứng ở tab **Đa kênh (TT + YT + FB)** rồi bấm **▶ Bắt đầu đăng đa kênh**.

### Tình huống B: Cùng 1 file JSON nhưng chỉ muốn chạy riêng 1 kênh
- Bạn không cần sửa file JSON.
- Sau khi nhập file JSON, chỉ cần bấm sang tab **TikTok Studio**, **YouTube Shorts** hoặc **Facebook Reels** ở thanh trên cùng — nút chạy sẽ tự đổi thành **▶ Chỉ đăng TikTok / YouTube Shorts / Facebook Reels**.

### Tình huống C: Hẹn giờ cố định khác nhau cho từng kênh trên cùng 1 video
Tắt auto-schedule (`"enabled": false`) và khai báo trực tiếp trong từng object kênh:

```json
{
  "id": "tap-dac-biet",
  "videoPath": "C:\\Users\\hoang\\Videos\\tap-dac-biet.mp4",
  "title": "Tập đặc biệt cuối tuần",
  "description": "Đừng bỏ lỡ tập đặc biệt tối nay nhé!",
  "hashtags": ["tapdacbiet", "haihuoc"],
  "tiktok": {
    "publishMode": "schedule",
    "scheduleAt": "2026-12-20 20:00"
  },
  "youtube": {
    "publishMode": "schedule",
    "scheduleAt": "2026-12-20 19:30",
    "title": "Tập đặc biệt cuối tuần cực hài"
  },
  "facebook": {
    "publishMode": "schedule",
    "scheduleAt": "2026-12-20 20:15",
    "pageName": "Xưởng Gấu Bông",
    "assetId": "392477331111007"
  }
}
```

### Tình huống D: Test file JSON mới mà chưa muốn đăng thật
- Giữ nguyên file JSON, trên giao diện Video Studio đổi mục **Chế độ thực thi** sang **Chạy thử không đăng (Dry run)** (hoặc **Lưu bản nháp tất cả**), rồi bấm chạy để kiểm tra upload, gõ mô tả và chọn lịch.

---

## 4. Checklist tránh lỗi khi tự tạo file JSON

1. **Mã hóa UTF-8 (không lỗi dấu tiếng Việt):** Lưu file bằng UTF-8 trong VS Code / Notepad++.
2. **Dấu phẩy cuối mảng/object:** JSON chuẩn **không cho phép dấu phẩy thừa** (trailing comma) trước `]` hoặc `}`.
3. **Thoát dấu `\` trong đường dẫn Windows:** Luôn dùng `\\` (ví dụ `C:\\Users\\hoang\\Videos\\clip.mp4`).
4. **Không trùng `id`:** Mỗi phần tử trong `videos[]` phải có `id` duy nhất, chỉ chứa `a-z`, `A-Z`, `0-9`, `_`, `-`.
5. **File video phải tồn tại thực tế:** Tool kiểm tra file ngay lúc **Nhập file JSON** và báo rõ dòng video nào bị sai đường dẫn hoặc rỗng (0 byte).
6. **Chú ý giới hạn lịch của từng nền tảng:**
   - **TikTok:** tối đa **10 ngày** tới, phút chia hết cho **5**. Nếu bạn có 50 video với mức 4 video/ngày (cần 13 ngày), hãy chia thành 2 file JSON (file 1 tối đa ~36–40 video).
   - **YouTube:** phút chia hết cho **15** (`00`, `15`, `30`, `45`).
   - **Facebook:** tối đa **29 ngày** tới, cách hiện tại tối thiểu **20–25 phút**.
7. **Lấy `assetId` khi muốn đăng sang Fanpage Facebook khác:** Mở `https://business.facebook.com/latest/reels_composer`, chuyển sang Fanpage mong muốn, nhìn trên thanh địa chỉ sẽ thấy `?asset_id=XXXXXXXXXXXX` → dán số đó vào `facebook.assetId` và điền tên Fanpage vào `facebook.pageName`.
