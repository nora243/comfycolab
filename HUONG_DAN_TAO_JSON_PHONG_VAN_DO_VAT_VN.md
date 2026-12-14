# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — PHỎNG VẤN ĐỒ VẬT & ĐỘNG VẬT VIỆT NAM (MINIMAX H3 DIRECTOR)

Tài liệu này là hướng dẫn thiết kế dòng video đột phá **Phóng Sự Phỏng Vấn Đồ Vật & Động Vật Biết Nói Ở Việt Nam** (Mockumentary Street/Home Interview) tối ưu cho **MiniMax H3 Director**:
- **Phong cách quay**: Giả phóng sự cầm tay bằng điện thoại (`raw handheld smartphone documentary footage`), hơi rung tự nhiên, ánh sáng đời thật Việt Nam, có bàn tay phóng viên cầm **micro mini bọc mút đen** dí sát vào đồ vật/động vật — **TUYỆT ĐỐI KHÔNG hoạt hình 3D / Pixar**.
- **Nhịp viral 7 cảnh tách lượt hỏi–đáp tuyệt đối — Chuẩn V2 (~36–38 giây/tập, tối thiểu `4s`/cảnh — CHỐNG LẪN THOẠI & CHỐNG AI TỰ NHỒI THOẠI NGOẠI NGỮ 100%)**:
  - **QUY TẮC SỐNG CÒN #1: TUYỆT ĐỐI CHỈ 1 NGƯỜI NÓI / 1 SHOT!**
  - **QUY TẮC SỐNG CÒN #2: MỐC TỐI THIỂU `4s` (`107f = 4.46s`) VÀ LẤP KÍN 85–92% THỜI LƯỢNG THỰC (`actual_sec`) Ở TỐC ĐỘ TIẾNG VIỆT TỰ NHIÊN `3.8 – 4.3 TỪ/GIÂY`, BẮT ĐẦU NÓI NGAY TỪ `0.2s`!**
    - Vì tiếng Việt đơn âm tiết, MiniMax H3 đọc tự nhiên khoảng **4 từ/giây**. Nếu để shot `5s–8s` mà chỉ có 9–15 từ (mất 2–3s để đọc), phần dư 3–4 giây trống sẽ khiến H3 **tự bịa thêm 1 lượt thoại tiếng Anh/Trung/Thái ở đầu clip** rồi mới đọc câu tiếng Việt ở cuối clip!
  - Sử dụng **1 nhân vật Phóng viên nữ trẻ người Việt (`CHAR_PV_REPORTER`, 24 tuổi, dùng chung cho mọi tập)** hỏi ngắn khít thời lượng, cắt sang cận mặt **Đồ vật/Động vật (`SCENE_PV...`, giọng Nam khác giới hoàn toàn)** trả lời khít thời lượng:
    1. **Cảnh 1 (`4s` → `107f = 4.46s` — PV nữ hỏi mở đầu)**: Chỉ PV nữ nói **15–17 từ** (`0.2s → 4.0s`).
    2. **Cảnh 2 (`5s` → `124f = 5.17s` — Đồ vật đáp Hook)**: Chỉ đồ vật nói **18–21 từ** (`0.2s → 4.8s`).
    3. **Cảnh 3 (`4s` → `107f = 4.46s` — PV nữ hỏi xoáy)**: Chỉ PV nữ nói **15–17 từ** (`0.2s → 4.0s`).
    4. **Cảnh 4 (`6s` → `158f = 6.58s` — Đồ vật kể khổ / Bóc phốt)**: Chỉ đồ vật nói **23–26 từ** (`0.2s → 5.9s`).
    5. **Cảnh 5 (`4s` → `107f = 4.46s` — PV nữ hỏi lời nhắn)**: Chỉ PV nữ nói **15–17 từ** (`0.2s → 4.0s`).
    6. **Cảnh 6 (`6s` → `158f = 6.58s` — Đồ vật cà khịa cao trào)**: Chỉ đồ vật nói **23–26 từ** (`0.2s → 5.9s`).
    7. **Cảnh 7 (`5s` → `124f = 5.17s` — Cú chốt hành động / Mic-drop)**: Chỉ đồ vật nói **12–14 từ** (`0.2s → 3.3s`), khóa miệng im lặng tuyệt đối từ `3.4s → 5.0s` để nổ hiệu ứng vật lý!
- **Tái sử dụng siêu tiết kiệm khi chạy hàng loạt**: Ảnh `CHAR_PV_REPORTER.png` dùng chung cho **TOÀN BỘ SERIES** (chỉ sinh 1 lần duy nhất!), mỗi tập mới chỉ cần sinh thêm **1 ảnh bối cảnh + 1 ảnh cận đồ vật**!

---

## 1. CẤU TRÚC JSON CHUẨN (`schema_version: "1.0"`, `workflow: "ref2va"`)

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "pv_01_cuc_nong_dieu_hoa",
    "title": "Phỏng Vấn Đồ Vật VN - Tập 01: Cục Nóng Điều Hòa Tháng 6",
    "aspect_ratio": "9:16",
    "style": "Raw handheld Vietnamese smartphone street-interview mockumentary footage, natural slightly shaky vertical 9:16 phone camera, authentic harsh daylight or real Vietnamese room lighting, zero Pixar/3D cartoon look, photorealistic weathered real-world textures with seamless live-action talking eyes and mouth, interviewer hand holding tiny black-foam microphone entering from frame edge, natural diegetic Vietnamese dialogue and real ambient sound only, no background music.",
    "non_diegetic_music": "None. Strictly raw handheld smartphone interview audio, natural Vietnamese dialogue, and authentic real-world ambient sound effects only; no background music."
  },
  "assets": {
    "SCENE_PV01_CUC_NONG": {
      "type": "environment",
      "file": "SCENE_PV01_CUC_NONG.png",
      "remove_bg": false,
      "gen_prompt": "..."
    }
  },
  "shots": [
    {
      "id": "PV01_SHOT_01",
      "title": "Hook: Nắng 41 Độ Mà Hỏi Nóng Không",
      "duration": 7,
      "workflow": "ref2va",
      "action_preset": "dialogue_fast",
      "refs": ["SCENE_PV01_CUC_NONG"],
      "prompt": {
        "subjects": "...",
        "summary": "...",
        "retention": "...",
        "detail": "...",
        "sound": "..."
      },
      "subs": [
        { "from": 0.3, "to": 3.0, "vi": "PV: Chào anh cục nóng, trưa 41 độ anh thấy sao?" },
        { "from": 3.2, "to": 6.6, "vi": "Hỏi thừa! Nắng muốn rụng cả ốc vít đây này!" }
      ]
    }
  ]
}
```

---

## 2. 6 BÍ QUYẾT KHIẾN VIDEO "NHÌN NHƯ THẬT & NỔ SHARE" TRÊN MINIMAX H3

### A. Bí quyết tạo ảnh gốc `assets.*.gen_prompt` (Chống giả hoạt hình 100%)
- **Bối cảnh 100% đời thực Việt Nam**: Ban công chung cư cũ nắng gắt, tường phòng trọ sinh viên sơn vôi bong nhẹ, bàn trà đá gỗ vỉa hè, sàn gạch men hoa văn xưa, cửa sắt nhà ống...
- **Khuôn mặt gắn liền chất liệu thật (Seamless Live-Action Integration)**:
  - Với **Đồ vật**: Đôi mắt và miệng **hòa lẫn vào đúng chất liệu thật** (như vỏ thép trắng ngả vàng bám bụi của cục nóng, hay nếp gấp da nâu sờn của chiếc ví) — ánh sáng, bóng đổ, bụi bẩn đè lên cả vùng mắt miệng (`photorealistic weathered metal/leather surface with subtle uncanny live-action expressive eyes and mouth seamlessly blended into the real material, strictly NOT cartoon, NOT Pixar, NOT 3D animation`).
  - Với **Động vật**: Giữ 100% giải phẫu động vật thật ngoài đời (`100% real-life photorealistic documentary macro photograph`), chỉ thêm biểu cảm ánh mắt tinh ranh/ngáo/bố đời cực tự nhiên.
- **Chiếc micro phóng viên làm "mỏ neo sự thật"**: Luôn có một bàn tay người Việt bình thường từ mép dưới khung hình đưa chiếc **micro cài áo mini bọc mút đen (`tiny black-foam mini interview microphone`)** tiến sát nhân vật. Chính chiếc micro nhỏ xíu này đánh lừa não người xem tưởng là clip phỏng vấn thật!
- **Cấm chữ/logo thương hiệu**: Không in logo hãng điều hòa, hãng ví, hay chữ trên tường.

### B. 6 Quy Tắc Sắt Khóa 100% Tiếng Việt Chuẩn (Chống Nói Tiếng Lạ & Chống Lẫn Thoại)
1. **TUYỆT ĐỐI 1 NGƯỜI NÓI / 1 SHOT (Bắt buộc 100%)**:
   - Trong `prompt.sound` chỉ được phép có **DUY NHẤT 1 câu thoại trong dấu ngoặc kép `\"...\"`**, gắn trực tiếp cho chủ thể đang hiển thị mặt/miệng trên màn hình (`<Subject 2>` ở shot Phóng viên hỏi, `<Subject 1>` ở shot Đồ vật trả lời).
   - Ở shot Đồ vật trả lời, ghi rõ: `The interviewer off-camera stays completely silent` — tuyệt đối không để giọng phóng viên chen vào.
   - Luôn tách **khác giới tính** giữa Phóng viên (`bright, clear, natural young Northern Vietnamese female voice (24yo)`) và Đồ vật/Động vật (`clear, natural ... Northern/Southern Vietnamese male voice`) để giọng nói tách bạch hoàn toàn xuyên suốt cả tập.
2. **Công thức V2 chống AI thoại 2 lần (BẮT ĐẦU NGAY `0.2s` & MẬT ĐỘ KHÍT `3.8 – 4.3 từ/giây`)**:
   - **Cấm để clip quá dài so với lời thoại!** Phải tính theo thời lượng thực `actual_sec` sau `snap_h3_frames` (24fps, lưới `17k + 5`) để câu thoại lấp kín **85–92%** clip:
     - Shot `4s` (`107f = 4.46s`, PV hỏi): `0.2s → 4.0s` (**15 – 17 từ**, ~3.9–4.3 từ/giây)
     - Shot `5s` (`124f = 5.17s`, Đồ vật đáp): `0.2s → 4.8s` (**18 – 21 từ**, ~3.9–4.3 từ/giây)
     - Shot `6s` (`158f = 6.58s`, Đồ vật kể/cà khịa): `0.2s → 5.9s` (**23 – 25 từ**, ~3.9–4.3 từ/giây)
     - Shot `5s` chốt hành động (`124f = 5.17s`): `0.2s → 3.3s` (**12 – 14 từ**, ~3.9–4.3 từ/giây) + `3.4s → 5.0s` khóa chặt miệng đóng im lặng cho hiệu ứng vật lý!
   - **CẤM dịch/tóm tắt nội dung lời thoại bằng tiếng Anh trong `summary` và `detail`** (vì khi có dòng tóm tắt tiếng Anh, H3 dễ tự đọc câu tiếng Anh đó ở đầu clip rồi mới đọc câu tiếng Việt ở cuối clip!). Trong `summary`/`detail` chỉ mô tả hành động & biểu cảm + cụm `speaks one continuous Vietnamese line immediately from 0.2s`.
   - Trong `sound`, luôn chèn câu khóa cấm ngoại ngữ: `Strictly ONE continuous spoken Vietnamese utterance starting immediately at 0.2s — zero English, zero Chinese, zero Thai, zero extra ad-libbed words before or after.`
3. **100% THUẦN VIỆT — CẤM từ ngoại lai, phiên âm lai căng & từ tượng thanh lạ trong `prompt.sound`**:
   - **CẤM** các từ dễ làm H3 trượt sang tiếng Anh/Trung/ngôn ngữ lạ: `"micro"`, `"ô-xy"`, `"phun tốp-ping"`, `"săn seo"`, `"mi-li"`, `"bill"`, `"sale"`, `"PHÙÙÙÙ!"`, `"VÈÈÈÈ!"`, `"TING-TING!"` trong ngoặc kép thoại.
   - **THAY BẰNG tiếng Việt thuần, dễ phát âm tròn vành rõ chữ**: `"cái máy quay"` / `"cái míc"`, `"thở không ra hơi"`, `"trà sữa đủ thứ"`, `"mua hàng giảm giá"`, `"hóa đơn tiền điện"`.
   - Mọi con số viết bằng chữ tiếng Việt thuần (`"bốn mươi mốt độ"`, `"mười sáu độ"`, `"ba triệu rưỡi"`, `"ngày hai lăm"`).
4. **Không gian giọng nói sạch tuyệt đối (Clean Vocal Space)**:
   - Mở đầu `prompt.sound` bằng: `"Quiet clean close-mic vocal audio with no music, very faint subtle ambient tone barely audible underneath."`
   - **CẤM** ghi `"loud continuous fan"`, `"loud rattling"`, `"muffled"`, `"distorted"`, `"radio/comms filter"` đè lên lúc đang nói — tiếng ồn lớn đè lên giọng sẽ phá sạch 6 thanh điệu tiếng Việt biến thành ngôn ngữ lạ!
   - Mọi SFX mạnh (quạt rồ ga phụt hơi nóng, tiếng cánh gián bay, tiếng chuông điện thoại) chỉ đặt **trước `0.5s`** hoặc **sau khi nhân vật đã dứt thoại hoàn toàn**.
5. **Khóa cú pháp giọng nói chuẩn đã kiểm chứng trên MiniMax H3**:
   - Trong `detail`: luôn có cụm `speaks clearly in natural spoken Vietnamese with crisp Vietnamese lip-sync`.
   - Trong `sound`: dùng đúng mẫu sạch:
     `From 0.6s to X.Xs, <Subject N> speaks clearly in natural Vietnamese in a <Voice Profile cố định>: \"<Câu thoại thuần Việt 8–19 từ>\"`
6. **TUYỆT ĐỐI KHÔNG dùng nhạc nền (`non_diegetic_music: None`)** để giữ trọn độ trong trẻo của tiếng Việt và chất phóng sự ngoài đời thật.

### C. Quy tắc thời lượng & `subs` chuẩn MiniMax H3 (`17k + 5` @ 24fps, tối thiểu `4s`)
- `4s` (`107f` = `4.46s`): dùng cho **PV hỏi**, thoại `0.2s → 4.0s` (`15–17 từ`).
- `5s` (`124f` = `5.17s`): dùng cho **Đồ vật đáp Hook** (`0.2s → 4.8s`, `18–21 từ`) hoặc **Cảnh chốt hành động** (`0.2s → 3.3s`, `12–14 từ` + `1.7s` hiệu ứng cuối).
- `6s` (`158f` = `6.58s`): dùng cho **Đồ vật kể khổ / Cao trào** (`0.2s → 5.9s`, `23–25 từ`).
- Luôn để lời phóng viên có tiền tố `PV:` trong `subs[].vi` để người xem tắt tiếng vẫn hiểu ngay câu hỏi & bật cười khi đọc câu trả lời!

---

## 3. KHO Ý TƯỞNG CHỐNG CẠN KỊCH BẢN (ĐÁNH TRÚNG TÂM LÝ NGƯỜI VIỆT)

- **Nhóm Đồ Vật Trong Nhà / Phòng Trọ**: Cục nóng điều hòa tháng 6, Ví tiền ngày 25 cuối tháng, Cái cân sức khỏe sau Tết, Ổ cắm điện 3 chấu bị cắm 8 phích, Quạt điện chạy 24/24 kêu cót két, Nồi cơm điện bị quên bật nút nấu, Đôi dép tổ ong huyền thoại, Cái đồng hồ báo thức 6h sáng bị tắt 9 lần, Chiếc xe máy cà tàng hết xăng vẫn cố chạy.
- **Nhóm Động Vật Cà Khịa Cực Duyên**: Con gián bay phòng trọ, Con muỗi vo ve đúng lúc tắt đèn, Chú chó cỏ canh cổng bị chê xấu, Con mèo mập đòi ăn lúc 3h sáng, Con thằn lằn rình trên trần nhà, Con gà trống gáy lúc 4h sáng.
- **Nhóm Công Sở / Học Đường**: Con chuột máy tính bị bấm điên cuồng lúc deadline, Ly trà sữa full topping bị hứa "nốt hôm nay giảm cân", Tờ lịch thứ Hai đầu tuần, Chiếc ghế văn phòng gánh dân IT ngồi 12 tiếng.

---

## 4. CÁCH CHẠY TRÊN MINIMAX H3 DIRECTOR

1. Mở **Tab 1 (Nhập kịch bản)** → chọn file trong `kich-ban/PHONG_VAN_VN/` (hoặc nạp nhiều tập vào **Tab 6 — Sản xuất hàng loạt**).
2. **Tab 2 (Ảnh tham chiếu)**: Sinh đúng **1 ảnh gốc duy nhất** cho cả tập → Kiểm tra xem đồ vật/động vật nhìn có chân thực, buồn cười và đúng vibe Việt Nam chưa (nếu chưa ưng bấm tạo lại nhanh 1 tấm trước khi render video!).
3. **Tab 3 (Tạo video H3)**: Các cảnh đã tự chọn sẵn **`dialogue_fast` (6 bước)** và `ref2va` → Bấm **Chạy tất cả**.
4. **Tab 5 (Hậu kỳ & Ghép video)**: Bật **`Tự động ghép cứng VietSub vào video`** (tắt "tên vật phẩm phía trên", tắt fade-out nhạc) → Chỉnh chữ trắng/vàng cỡ 36–40, vị trí `1/3 dưới (lower_third)` cho giống clip phỏng vấn TikTok/Reels thật → Bấm **Ghép video hoàn chỉnh**!

---

## 5. CHECKLIST 8 ĐIỂM TRƯỚC KHI XUẤT TẬP MỚI

1. Đọc `kich-ban/PHONG_VAN_VN/DANH_SACH_PHONG_VAN_VN_DA_DUNG.md` để **0% trùng nhân vật/chủ đề**.
2. Đủ **7 cảnh xen kẽ Phóng viên hỏi ↔ Đồ vật đáp (Chuẩn V2: `4-5-4-6-4-6-5s`, tối thiểu `4s`/cảnh, tổng ~37 giây)**: mỗi shot **TUYỆT ĐỐI CHỈ 1 NGƯỜI NÓI**, không bao giờ gộp 2 người nói chung 1 shot.
3. Dùng chung nhân vật phóng viên `CHAR_PV_REPORTER` (`remove_bg: true`) + ảnh bối cảnh `ENV_PV...` (`remove_bg: false`) + ảnh cận đồ vật `SCENE_PV...` (`remove_bg: false`), phong cách **raw handheld smartphone live-action** (không 3D/Pixar, không chữ/logo).
4. Mỗi cảnh dùng `workflow: "ref2va"`, `action_preset: "dialogue_fast"`.
5. Trong `prompt.sound`: bắt đầu nói **ngay từ `0.2s`**, tốc độ nói **khít `3.8 – 4.3 từ/giây`** (lấp kín 85–92% clip để AI không tự nhồi tiếng Anh/Trung/Thái vào đoạn trống!), **100% tiếng Việt thuần**, có câu khóa cấm ngoại ngữ (`zero English, zero Chinese, zero Thai`), và **không tóm tắt nội dung câu thoại bằng tiếng Anh** trong `summary`/`detail`.
6. **Clean Vocal Space**: không đặt tiếng ồn lớn (`loud continuous...`, `muffled`, `comms filter`) đè lên lúc nói; SFX mạnh chỉ đặt trước `0.5s` hoặc sau khi thoại đã dứt hẳn.
7. Mảng `subs[]` đồng bộ khớp câu thoại từng shot (`PV:` cho shot hỏi, không cần tiền tố ở shot trả lời), thời gian không vượt quá `duration`.
8. `non_diegetic_music` luôn tắt (`None`), kiểm tra JSON hợp lệ UTF-8 và chạy `validate_project` không lỗi.
