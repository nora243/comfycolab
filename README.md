# ComfyColab — MiniMax H3 Director

Bộ công cụ Windows tự động hóa sản xuất video **MiniMax H3** trên **ComfyUI + Google Colab Pro** (hỗ trợ đa tài khoản, đa GPU song song, quản lý ảnh tham chiếu, võ thuật/hành động chuyên dụng và thông báo Telegram).

---

## 1. Tính năng nổi bật

- **Giao diện Desktop Windows (`Start-H3Director.bat`)**: Điều khiển toàn bộ quy trình từ kịch bản JSON đến video hoàn chỉnh, không cần thao tác tay từng node trên ComfyUI.
- **Quản lý đa Profile & Đa GPU thông minh**:
  - Hỗ trợ nhiều tài khoản Google Colab độc lập (`OAuth ADC`), tài khoản Colab mặc định hoặc ComfyUI Local/LAN/Tunnel (`Custom URL`).
  - **Tự động xin lại GPU mỗi 10 giây** khi Colab hết GPU trống, hiển thị đếm ngược trực tiếp và cho phép bấm **`✖ Hủy chờ GPU`** bất cứ lúc nào.
  - **Worker Pool đa GPU**: Tự động chia các cảnh cho những GPU đang rảnh (kiểm tra `/queue` thực tế, ưu tiên GPU mạnh hơn và giữ thứ tự phụ thuộc `@PREV_LAST_FRAME`).
- **Quản lý Ảnh tham chiếu linh động (`assets\`)**:
  - Phân biệt rõ ảnh nhân vật (`remove_bg: true` → tự tách nền xám `H3AutoNeutralBG`) và ảnh bối cảnh/khung đầu (`remove_bg: false` → giữ nguyên nền).
  - Tự động tạo ảnh còn thiếu bằng **MiniMax H3 Image (T2I)** hoặc chỉnh sửa/đổi trang phục nhân vật bằng **MiniMax H3 Image Edit** (`<Picture 1..3>`).
  - Trích xuất khung hình bất kỳ từ video đã render hoặc video trên máy để dùng làm ảnh tham chiếu cho cảnh tiếp theo.
- **Chế độ Võ thuật / Hành động cho từng phân cảnh**:
  - Tích hợp sẵn bộ LoRA hành động trên Colab (`H3_COMBAT_V3`, `Bunny_weapon_combatV1`, `GunFu`) cùng preset sampler `euler/beta` hoặc `res_multistep/simple`.
  - Tùy chọn gắn video mẫu chuyển động (`<Video 1>`) và âm thanh (`<Audio 1>`) cho từng cảnh.
- **Thông báo Telegram Bot & Hậu kỳ**:
  - Tự động gửi tin nhắn Telegram khi tác vụ hoàn thành hoặc gặp lỗi dừng.
  - Tự động Resume các cảnh chưa xong, xuất phụ đề `.SRT` và ghép video hoàn chỉnh bằng FFmpeg.

---

## 2. Yêu cầu hệ thống & Cài đặt lần đầu

- **Hệ điều hành**: Windows 10 / 11
- **Python**: 3.10 trở lên (có sẵn `tkinter`, `pip`)
- **Tài khoản**: Google Colab Pro (khuyến nghị) hoặc máy chủ ComfyUI có sẵn MiniMax H3

### Các bước cài đặt:
1. Click đúp **`Setup-FirstTime.bat`** để cài đặt `google-colab-cli`, xác thực tài khoản Google mặc định (`acc1`) và kiểm tra SSH key.
2. Cài các thư viện Python dùng cho giao diện desktop (nếu chưa có):
   ```powershell
   pip install pillow requests websocket-client opencv-python
   ```
3. *(Tùy chọn)* Nếu muốn dùng tính năng **Ghép video (FFmpeg)** trong Tab 4, cài đặt `ffmpeg` và thêm vào `PATH` của Windows.

---

## 3. Hướng dẫn sử dụng MiniMax H3 Director

Mở phần mềm bằng cách click đúp **`Start-H3Director.bat`**.

### Bước 1 — Kết nối GPU (Tab `1. Kết nối & GPU (Profiles)`)
1. Chọn profile có sẵn (`acc1`) hoặc bấm **`+ Tạo Profile mới...`** để thêm tài khoản Google Colab thứ 2, thứ 3... hoặc thêm ComfyUI URL trực tiếp.
2. Với profile Colab mới tạo, bấm **`🔑 Đăng nhập Google`**, mở link xác thực (nên dùng cửa sổ Ẩn danh của đúng tài khoản Google đó) và dán mã xác thực.
3. Chọn GPU ưu tiên (`AUTO`, `G4`, `L4`, `A100`) rồi bấm **`▶ Khởi động & Kết nối GPU`** (hoặc dùng thanh chọn nhanh ở phía trên).
   - Nếu Colab tạm hết GPU trống, phần mềm sẽ **tự động yêu cầu lại sau mỗi 10 giây** cho đến khi cấp được GPU và khởi chạy ComfyUI xong.
   - Bấm **`✖ Hủy chờ GPU`** nếu muốn dừng chờ giữa chừng.
   - Nếu ComfyUI đã chạy sẵn từ trước, bấm **`🔗 Kết nối nhanh`** để gắn lại ngay lập tức.
4. Khi không dùng nữa, bấm **`⏹ Ngắt & TẮT GPU Colab`** để dừng tính Compute Units.

### Bước 2 — Chuẩn bị Ảnh tham chiếu (Tab `2. Ảnh tham chiếu (Assets)`)
- Chọn file kịch bản JSON ở thanh trên cùng (mặc định tự mở `kich-ban\gate_keeper_tap_3_canh_1-5_standard.json`).
- Ảnh tham chiếu được lưu mặc định trong thư mục **`assets\`**.
- Với mỗi Asset:
  - Tích **`Tách nền xám`** (`remove_bg = true`) cho ảnh nhân vật cần tách khỏi nền cũ.
  - Bỏ tích cho ảnh bối cảnh hoặc khung đầu (`start_frame` / `environment`).
- Nếu thiếu file ảnh:
  - Bấm **`🎨 Tạo ảnh bằng T2I`** (hoặc **`Tạo tất cả ảnh thiếu`**) để tạo mới từ `gen_prompt`.
  - Bấm **`🖌 Tạo ảnh bằng Edit Image...`** để tạo biến thể từ ảnh nhân vật có sẵn (ví dụ giữ nguyên khuôn mặt `<Picture 1>` và đổi sang trang phục mới).
  - Bấm **`🎞 Lấy frame từ Video...`** để trích 1 khung hình từ video làm ảnh asset.

### Bước 3 — Quản lý Cảnh & Render (Tab `3. Danh sách Cảnh & Render (Shots)`)
- **Import / Sắp xếp cảnh**:
  - Bấm **`+ Import JSON`** để dán đoạn JSON của 1 hoặc nhiều cảnh mới vào kịch bản.
  - Dùng nút **`▲ Lên` / `▼ Xuống`** để đổi vị trí cảnh, **`✕ Xóa`** để xóa cảnh.
- **Chỉnh ảnh tham chiếu `<Picture 1..N>` linh động**:
  - Ngay dưới tiêu đề cảnh có dải thẻ `<Picture 1>`, `<Picture 2>`... Bạn có thể thêm từ Asset, chọn ảnh từ máy, trích frame từ video bất kỳ, thêm `@PREV_LAST_FRAME` (lấy frame cuối của cảnh trước), đổi thứ tự `◀ / ▶`, bật/tắt `BG` hoặc thay thế nhanh từng slot.
- **Chế độ hành động / võ thuật & Video mẫu**:
  - Chọn **`Chế độ cảnh`** riêng cho từng cảnh: `Mặc định`, `Thoại / Nhanh (6 bước)`, `🥋 Võ thuật`, `🥋 Võ thuật gắt`, `🗡 Vũ khí lạnh`, `🔫 Đấu súng`.
  - Có thể gắn **`Video mẫu (<Video 1>)`** cho các cảnh cần tham chiếu chuyển động và tích dùng kèm âm thanh `<Audio 1>` nếu muốn.
- **Chạy Render**:
  - Bấm **`Kiểm tra kịch bản`** để rà soát lỗi thiếu file hoặc sai `<Picture N>`.
  - Bấm **`▶ Chạy tất cả (Đa GPU)`** để phân chia tự động tất cả cảnh chưa xong cho các GPU đang sẵn sàng (hỗ trợ tự động Resume, bỏ qua cảnh đã render xong).
  - Hoặc bấm **`▶ Render cảnh này`** / **`↻ Render lại (Seed mới)`** cho từng cảnh riêng lẻ.

### Bước 4 — Cài đặt, Telegram Bot & Hậu kỳ (Tab `4. Cài đặt & Hậu kỳ`)
- **Cấu hình Render**: Chọn Sampler (`pika_flex` 6 bước / `turbo` / `full` 20 bước), độ phân giải (`0.5`, `0.75`, `0.98` MP), `H3AutoColorBalance`, `Upscale 2x RealESRGAN`, `Realism LoRA` và bộ cấu hình mặc định cho **Combat LoRA**.
- **Thông báo Telegram Bot**:
  1. Dán **Bot Token** và tích chọn báo khi hoàn thành / báo khi có lỗi dừng.
  2. Nhắn `/start` hoặc `hi` cho bot trên Telegram rồi bấm **`🔍 Tự dò Chat ID`** (hoặc dán thẳng Chat ID vào ô).
  3. Bấm **`📨 Gửi tin nhắn thử`** để kiểm tra kết nối.
- **Hậu kỳ**: Bấm **`📝 Xuất phụ đề .SRT`** hoặc **`🎞 Ghép video hoàn chỉnh (FFmpeg)`** (video kết quả lưu tại `outputs\<project_id>\`).

---

## 4. Cấu trúc kịch bản JSON chuẩn

Tham khảo file mẫu: `kich-ban\gate_keeper_tap_3_canh_1-5_standard.json`

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "ten_du_an",
    "title": "Tiêu đề phim",
    "aspect_ratio": "9:16",
    "style_prefix": "Phong cách chung của toàn bộ các cảnh..."
  },
  "assets": {
    "CHAR_LEO": {
      "type": "character",
      "file": "CHAR_LEO.png",
      "remove_bg": true,
      "gen_prompt": "Prompt tạo ảnh nhân vật nếu thiếu..."
    },
    "ENV_ROOM": {
      "type": "environment",
      "file": "ENV_ROOM.png",
      "remove_bg": false
    }
  },
  "shots": [
    {
      "id": "SHOT_01",
      "title": "Tên cảnh 1",
      "duration": 8,
      "workflow": "ref2va",
      "action_preset": "default",
      "refs": ["ENV_ROOM", "CHAR_LEO"],
      "prompt": {
        "subjects": "Subject 1: <Picture 2>...",
        "summary": "Tóm tắt cảnh...",
        "retention": "Mục tiêu thị giác...",
        "detail": "Mô tả chi tiết hành động và chuyển động máy quay...",
        "sound": "Thoại nhân vật và âm thanh nền..."
      }
    }
  ]
}
```

> **Lưu ý về thứ tự `<Picture N>`**: Phần mềm ánh xạ chính xác phần tử thứ `N` trong mảng `refs` thành `<Picture N>` trong ComfyUI (`refs[0]` → `<Picture 1>`, `refs[1]` → `<Picture 2>`, ...).

### Tự động trích xuất frame từ video làm ảnh tham chiếu (đồng bộ bối cảnh giữa các phân cảnh)

Khi AI viết kịch bản, có thể khai báo lấy một khung hình (frame) bất kỳ từ video của các phân cảnh trước (cùng kịch bản) hoặc từ file video đã render sẵn để làm ảnh tham chiếu cho các cảnh sau theo **2 cách**:

#### Cách 1: Khai báo `from_video` trong `assets` (khuyên dùng khi nhiều cảnh dùng chung 1 bối cảnh)
```json
"assets": {
  "ENV_CHAMBER_AFTER_TRAP": {
    "type": "environment",
    "remove_bg": false,
    "from_video": {
      "source": "shot:SHOT_08",
      "frame": 168
    }
  },
  "ENV_PREV_EPISODE_HALL": {
    "type": "start_frame",
    "remove_bg": false,
    "from_video": {
      "source": "gatekeeper_ep03_act1/EP3_SHOT_05.mp4",
      "time_sec": 4.5
    }
  }
}
```
Sau đó các cảnh sau chỉ cần đưa `"ENV_CHAMBER_AFTER_TRAP"` hoặc `"ENV_PREV_EPISODE_HALL"` vào mảng `"refs"`. Không cần chuẩn bị trước file PNG (có thể bỏ qua trường `"file"`, hoặc điền tên file nếu muốn tool xuất PNG cố định ra thư mục `assets\`).

#### Cách 2: Cú pháp ngắn `@FRAME:<nguồn>:<mốc>` trực tiếp trong `shots[].refs` (dùng nhanh 1 lần)
```json
"refs": [
  "@FRAME:SHOT_06:120",
  "@FRAME:SHOT_06:3.5s",
  "@FRAME:SHOT_06:last",
  "@FRAME:gatekeeper_ep03_act1/EP3_SHOT_05.mp4:50%",
  "CHAR_LEO"
]
```
*(Thẻ `@FRAME:...` mặc định có `type = "start_frame"` và `remove_bg = false`. Vẫn hỗ trợ `@PREV_LAST_FRAME` để lấy frame cuối của cảnh liền trước.)*

#### Quy tắc khai báo `<nguồn>` và `<mốc>` chọn frame
| Thành phần | Giá trị hỗ trợ | Ví dụ / Ý nghĩa |
| :--- | :--- | :--- |
| **`source` / `<nguồn>`** | `shot:<SHOT_ID>` hoặc `<SHOT_ID>` | Lấy từ video đầu ra của cảnh `<SHOT_ID>` trong cùng kịch bản. |
| | `<tên_file.mp4>` hoặc đường dẫn tương đối/tuyệt đối | Tự dò trong `outputs\<project_id>\`, `outputs\`, gốc dự án, `assets\`, hoặc đường dẫn tuyệt đối. |
| **Mốc frame (`frame` / `time_sec` / `position`)** | Số nguyên (`0`, `120`, `-1`, `-12`) | Index frame tính từ `0`; số âm tính ngược từ cuối (`-1` = frame cuối). Trong `@FRAME:` có thể viết `120` hoặc `120f`. |
| | Số giây (`3.5` hoặc `"3.5s"`, `"-1.0s"`) | Quy đổi tự động theo FPS thực của video (`round(giây * fps)`). |
| | Từ khóa / phần trăm | `"first"` (`"start"`), `"middle"` (`"mid"`), `"last"` (`"end"`), hoặc `"75%"`. Nếu bỏ trống mốc trong `@FRAME:` mặc định là `"last"`. |

- **Tự động xếp lịch Đa GPU**: Khi bấm **▶ Chạy tất cả (Đa GPU)**, phần mềm tự phân tích các phụ thuộc (`@PREV_LAST_FRAME`, `@FRAME:...`, `from_video`) — các cảnh phụ thuộc sẽ tự động chờ toàn bộ cảnh nguồn render xong mới bắt đầu trích frame và chạy.
- **Lưu ý cho AI khi tạo kịch bản**: Với video **đã có sẵn**, có thể chỉ định chính xác số `frame`. Với các cảnh **chưa render** trong cùng batch, nên ưu tiên dùng `time_sec` (hoặc `"3.5s"`, `"last"`, `"75%"`) khớp với mốc thời gian mô tả trong `prompt.detail`. Tránh tự tham chiếu chính mình hoặc tạo phụ thuộc vòng lặp giữa các cảnh.

---

## 5. Khởi chạy ComfyUI thủ công (CLI Scripts)

Nếu chỉ muốn mở giao diện web ComfyUI trực tiếp trên trình duyệt mà không dùng app Desktop:
- **`Start-ComfyH3.bat`**: Mở phiên Colab GPU, khởi chạy ComfyUI + 8 workflow Pro và mở tunnel.
- **`Download-Outputs.bat`**: Kéo toàn bộ video/ảnh đã tạo từ Colab về thư mục `outputs\`.
- **`Stop-ComfyH3.bat`**: Tải kết quả về và tắt GPU Colab.

---

## 6. Cấu trúc thư mục

```text
ComfyColab/
├── h3_director/            # Mã nguồn ứng dụng Windows Desktop (Tkinter)
│   ├── app.py              # Giao diện chính 4 Tab
│   ├── colab_manager.py    # Quản lý đa Profile Colab, OAuth, retry 10s, SSH/CF tunnel
│   ├── worker_pool.py      # Điều phối đa GPU song song theo hàng đợi thực tế
│   ├── comfy_client.py     # Giao tiếp HTTP/WebSocket ComfyUI, cache upload ảnh/video
│   ├── workflow_builder.py # Dựng workflow API MiniMax H3 (Video/T2I/Edit/Combat LoRA)
│   ├── telegram_notifier.py# Gửi thông báo hoàn thành & lỗi qua Telegram Bot
│   ├── video_frames.py     # Đọc & trích khung hình video bằng OpenCV
│   ├── postprocess.py      # Xuất phụ đề SRT & ghép video FFmpeg
│   └── schema.py           # Đọc, chuẩn hóa, import & kiểm tra kịch bản JSON
├── colab/                  # Script bootstrap cài đặt ComfyUI, node & LoRA trên Colab
├── scripts/                # PowerShell & Python OAuth helper cho CLI launcher
├── kich-ban/               # Kịch bản JSON mẫu
├── assets/                 # Thư mục mặc định chứa ảnh tham chiếu nhân vật/bối cảnh
├── outputs/                # Video đầu ra, state.json, file .srt (tự bỏ qua khi push Git)
└── .cache/                 # Dữ liệu đăng nhập OAuth, profiles, telegram_config (không commit Git)
```
