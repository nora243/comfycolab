# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — HÀNH TRÌNH VÙNG CẤM (16:9 VIDEO DÀI + VIENEU-TTS)

Tài liệu này là hướng dẫn thiết kế dòng video dài ngang **`16:9` — "Hành Trình Vùng Cấm"** (Behind-the-Scenes Industrial Documentary) tối ưu cho **MiniMax H3 Director + lồng tiếng hậu kỳ VieNeu-TTS v3 Turbo**:

- **Triết lý hình ảnh (100% ĐIỆN ẢNH TÀI LIỆU HẬU TRƯỜNG — 0% MẶT NGƯỜI NÓI)**:
  - Toàn bộ khung hình dùng tỷ lệ ngang **`16:9` widescreen**, quay theo phong cách phim tài liệu công nghiệp chân thực bằng ống kính prime **24mm** (đại cảnh hạ tầng), **35mm** (trung cảnh dây chuyền) và **50mm macro** (cận cảnh cơ khí / phòng lab / chi tiết vật liệu).
  - Chỉ xuất hiện **bàn tay đeo găng** ở cận cảnh hoặc **bóng dáng mờ xa** của kỹ thuật viên — **TUYỆT ĐỐI KHÔNG** quay cận mặt người nói chuyện (0% lỗi lệch khẩu hình khi lồng giọng VieNeu-TTS).
  - **Không CGI HUD, không giao diện nổi, không chữ/số/logo/mã vạch đọc được, không watermark** (`zero CGI HUD, zero floating UI, zero readable text, zero brand logos, zero watermarks`).
- **Triết lý âm thanh (KHÓA CỨNG 0% THOẠI Ở H3 → NHƯỜNG SÂN CHO VIENEU-TTS)**:
  - Video gốc MiniMax H3 **TUYỆT ĐỐI KHÔNG sinh lời thoại, giọng thuyết minh hay nhạc nền** (`Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music`).
  - Khai thác tối đa **âm thanh hiện trường công nghiệp & foley chân thực** (tiếng băng chuyền, khí nén, nước xả, máy nghiền, lò nung, phòng thí nghiệm...).
  - Toàn bộ lời dẫn đặt trong mảng `subs[]` để **Tab 5 (VieNeu-TTS v3 Turbo)** lồng giọng thuyết minh trầm ấm, rõ ràng và khớp thời gian từng cảnh.

---

## 1. CHUẨN THỜI LƯỢNG MỚI (NÂNG TỪ 18 CẢNH → 20 CẢNH)

- **Chuẩn hiện hành (từ Tập 04 trở đi)**: **20 cảnh × 10 giây = 200 giây (3 phút 20 giây)** *(thực tế theo lưới khung hình MiniMax H3 `10s ≈ 10.125s` là ~3 phút 22 giây)*.
  - *(Lưu ý: Các tập đầu `htvc_01` – `htvc_03` là bản thử nghiệm chuẩn cũ `18 cảnh × 10 giây = 3 phút 00 giây`.)*
- **20 ảnh keyframe `start_frame` độc lập** (`type: "start_frame"`, `remove_bg: false`), mỗi ảnh ánh xạ đúng 1 cảnh (`refs: ["HTVCXX_SYY_..."]`), `workflow: "ref2va"`, `action_preset: "dialogue_fast"`.

---

## 2. CẤU TRÚC KỂ CHUYỆN CHUẨN 20 CẢNH (3 PHÚT 20 GIÂY)

| Cảnh | Thời lượng | Vai trò | Yêu cầu nội dung & hình ảnh |
| :---: | :---: | :--- | :--- |
| **01** | `10s` | **Hook đời thường gây tò mò** | Mở bằng vật thể/bối cảnh quen thuộc mỗi ngày + con số hoặc câu hỏi kích thích trí tò mò ngay 5 giây đầu. |
| **02** | `10s` | **Bước vào Vùng Cấm** | Vượt qua cánh cửa an ninh / đường hầm ngầm / hàng rào tiến vào thế giới thực tế ít ai từng thấy. |
| **03–04** | `2 × 10s` | **Chặng 1 (A & B)** | Tiếp nhận & tách lọc / kiểm định an toàn ban đầu (A: toàn cảnh khu vực, B: cận cảnh/macro kỹ thuật). |
| **05–06** | `2 × 10s` | **Chặng 2 (A & B)** | Quy mô hạ tầng / dây chuyền công nghiệp khổng lồ (A: đại cảnh, B: cơ chế vận hành chi tiết). |
| **07–08** | `2 × 10s` | **Chặng 3 (A & B)** | Cơ chế phân tách / tháo dỡ / xử lý cơ học tinh vi (A: quy trình chính, B: cận cảnh công đoạn). |
| **09–10** | `2 × 10s` | **Chặng 4 (A & B)** | Quá trình chuyển hóa cốt lõi (sinh học / hóa học / vật lý / khai thác bộ phận đắt giá nhất). |
| **11–12** | `2 × 10s` | **Chặng 5 (A & B)** | Tinh lọc / tách chiết / kiểm tra chất lượng nghiêm ngặt. |
| **13–14** | `2 × 10s` | **Chặng 6 (A & B)** | Xử lý công đoạn nặng / tái chế năng lượng hoặc vật liệu quy mô lớn. |
| **15** | `10s` | **Chi tiết bất ngờ / Tiền cao trào** | Bước chuyển tiếp hoặc sự thật khoa học ít người biết trước khi nổ cao trào. |
| **16** | `10s` | **Cú lật cao trào (Climax SFX Shot)** | Khoảnh khắc thị giác bùng nổ nhất tập. **Nhịp 1 (`0.3–1.8s`) dùng caption SFX thuần trong ngoặc** như `"(ÀO ÀO ÀO!! 💧✨)"` hoặc `"(RẮC... RẦM!! ✈️⚡)"` để VieNeu-TTS tự im lặng (`skip_sfx_captions=True`), nhường 100% âm lượng cho tiếng động thật của H3. Nhịp 2 (`2.0–5.8s`) & Nhịp 3 (`6.0–9.8s`) giải thích ngắn gọn cao trào. |
| **17** | `10s` | **Thành quả & Đối chiếu ấn tượng** | Cận cảnh kết quả cuối cùng hoặc so sánh trực quan mãn nhãn. |
| **18** | `10s` | **Tận dụng triệt để / Vòng tuần hoàn phụ** | Các sản phẩm phụ được tái sinh (điện năng, phân bón, kim loại phụ, linh kiện tái sử dụng...). |
| **19** | `10s` | **Góc nhìn tương lai / Mẹo thực tế** | Liên hệ thực tế đời thường giúp người xem áp dụng ngay hoặc thay đổi góc nhìn. |
| **20** | `10s` | **Kết đẹp & CTA tương tác** | Khép vòng tròn bằng hình ảnh đời thường ấm áp. Chia **3 nhịp ngắn gọn**: `0.2–3.2s` thông điệp chốt → `3.5–6.5s` câu hỏi kéo bình luận → `6.8–9.6s` CTA đăng ký kênh + nhá hàng tập sau. |

> **Mẹo dựng nhịp hình**: Ở mỗi cặp Chặng (A & B), luôn luân phiên tiêu cự (`24mm` đại cảnh → `35mm` trung cảnh động → `50mm` macro cực sắc) để video 3 phút 20 giây luôn cuốn hút, không bị đều đều.

---

## 3. QUY TẮC ÂM THANH 0% THOẠI H3 & ĐỊNH MỨC VIENEU-TTS (`subs[]`)

### A. Khóa cứng 0% thoại ở MiniMax H3
- `project.non_diegetic_music`:
  `"None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."`
- Mọi `shots[].prompt.sound` **BẮT BUỘC** mở đầu bằng đúng câu khóa:
  `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive cinematic diegetic ambient soundscape and realistic foley SFX only.`
- **Cấm tuyệt đối** đặt dấu ngoặc kép thoại `"..."` hoặc các từ khóa giọng nói (`narrates`, `speaks`, `whispers`, `mutters`, `screams`, `male voice`, `female voice`, `voiceover`) trong `summary`, `detail`, `sound`.
- Mô tả rõ **lớp âm nền không gian** + **foley cơ khí/vật lý** kèm mốc giây cụ thể (VD: `at 3.2s`, `from 0.4s to 2.2s`).

### B. Định mức phụ đề song ngữ (`vi` cho VieNeu-TTS + `en` cho EngSub)
- Mỗi dòng trong `subs[]` **gồm cả `"vi"` và `"en"`**:
  - `"vi"`: lời thuyết minh tiếng Việt dùng để xuất `_vi.srt` và lồng giọng **VieNeu-TTS v3 Turbo**. **BẮT BUỘC viết số và đơn vị bằng chữ tiếng Việt tự nhiên** (VD: `hai mươi bốn giờ`, `chín mươi lăm phần trăm`, `bảy trăm độ`, `hai mươi lăm năm`) — **không để chữ số/ký hiệu raw** (`24h`, `95%`, `700°C`) để VieNeu-TTS phát âm chuẩn xác 100%.
  - `"en"`: phụ đề tiếng Anh ngắn gọn, tự nhiên chuẩn phim tài liệu dùng để xuất `_en.srt` (được phép dùng chữ số gọn đẹp như `24 hours`, `95%`, `700°C`, `25 years`). Riêng nhịp SFX Cảnh 16 dịch tương ứng trong ngoặc như `"(ROARING RUSH!! 💧✨)"`.
- **Cảnh thường (`10s`)**: Chia đúng **2 nhịp phụ đề**:
  - Nhịp 1: `0.2` → `4.8` (`4.6s`)
  - Nhịp 2: `5.1` → `9.8` (`4.7s`)
  - Khoảng nghỉ giữa 2 dòng tối thiểu `0.25s–0.30s`.
- **Cảnh cao trào (Cảnh 16, `10s`)**: Chia **3 nhịp**:
  - Nhịp 1 (`0.3` → `1.8`): SFX thuần trong ngoặc `"(...!!)"` (bỏ qua bởi VieNeu-TTS).
  - Nhịp 2 (`2.0` → `5.8`) & Nhịp 3 (`6.0` → `9.8`): lời dẫn ngắn gọn, giàu năng lượng.
- **Cảnh kết & CTA (Cảnh 20, `10s`)**: Chia **3 nhịp gọn**:
  - Nhịp 1 (`0.2` → `3.2`): thông điệp chốt.
  - Nhịp 2 (`3.5` → `6.5`): câu hỏi kéo bình luận.
  - Nhịp 3 (`6.8` → `9.6`): CTA đăng ký kênh + nhá hàng tập sau.
- **Tốc độ đọc tiếng Việt**: Mỗi nhịp đọc giữ **`11–16 tiếng`** (~`2.5–3.5 tiếng/giây`, **tuyệt đối không vượt `3.8 tiếng/giây`**) để VieNeu-TTS đọc mượt, có độ thở tự nhiên của phim tài liệu.

---

## 4. MẪU CẤU TRÚC JSON CHUẨN (`schema_version: "1.0"`)

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "htvc_04_ten_du_an",
    "title": "Tiêu Đề Hấp Dẫn Của Tập Hành Trình Vùng Cấm",
    "aspect_ratio": "16:9",
    "style": "Horizontal 16:9 widescreen hyper-realistic cinematic behind-the-scenes industrial documentary cinematography shot on 24mm, 35mm, and 50mm macro prime lenses, ..., gloved hands and distant blurred silhouettes only without close-up talking faces, strictly photorealistic documentary realism (zero CGI HUD, zero floating UI, zero readable text, logos, or labels, zero watermarks), pure immersive diegetic industrial ambient soundscape and realistic foley SFX only, strictly zero human speech, zero voiceover, zero narration, no background music.",
    "non_diegetic_music": "None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."
  },
  "assets": {
    "HTVC04_S01_KEYFRAME": {
      "type": "start_frame",
      "file": "HTVC04_S01_KEYFRAME.png",
      "remove_bg": false,
      "gen_prompt": "Horizontal 16:9 widescreen ... Crisp 35mm cinema realism, zero faces, zero readable text, zero HUD, zero watermarks."
    }
  },
  "shots": [
    {
      "id": "HTVC04_SHOT_01",
      "title": "Hook: ...",
      "duration": 10,
      "workflow": "ref2va",
      "action_preset": "dialogue_fast",
      "refs": ["HTVC04_S01_KEYFRAME"],
      "prompt": {
        "subjects": "<Subject 1> is ... in <Picture 1>.",
        "summary": "[reference generation] A ten-second ... with ... and zero speech.",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - ... from <Picture 1>; zero faces, zero readable text, zero HUD.",
        "detail": "Horizontal 16:9 widescreen hyper-realistic documentary cinematography, ..., no cuts.\n\n[Shot 1] Continuous live-action shot from <Picture 1>. From zero to ten seconds, ...",
        "sound": "Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive cinematic diegetic ambient soundscape and realistic foley SFX only. ..."
      },
      "subs": [
        {
          "from": 0.2,
          "to": 4.8,
          "vi": "Câu dẫn nhịp một viết hoàn toàn bằng chữ tự nhiên.",
          "en": "Natural, concise English documentary subtitle for beat one."
        },
        {
          "from": 5.1,
          "to": 9.8,
          "vi": "Câu dẫn nhịp hai nối mạch sang cảnh tiếp theo.",
          "en": "Natural subtitle bridging smoothly into the next scene."
        }
      ]
    }
  ]
}
```

---

## 5. GỢI Ý CÀI ĐẶT TAB 5 (LỒNG TIẾNG & HẬU KỲ)

- Bật **Lồng tiếng AI (`VieNeu-TTS v3 Turbo`)**, giọng **Nam trầm tài liệu**, tốc độ `1.0`, bật **`skip_sfx_captions = True`**.
- `sfx_duck_level = 0.42–0.45`: khi có thuyết minh, âm thanh công nghiệp tự hạ xuống làm nền sâu; đến nhịp SFX thuần ở Cảnh 16, VieNeu-TTS im lặng để tiếng động thật của H3 bùng lên 100%.
- Phối nhạc nền tài liệu khoa học / khám phá nhẹ (`0.10–0.15`) từ kho `bgm/` ở Tab 5.
- Tỷ lệ xuất `16:9` ngang, có thể xuất bản `dub_nosub` (không phụ đề cứng) hoặc `vietsub` tùy kênh YouTube/Facebook.
- **Xuất phụ đề song ngữ `.SRT` (VI + EN)**:
  - Khi tích **`Xuất kèm file .SRT đồng bộ (VI + EN)`** và ghép video, Tab 5 tự động xuất cả `<tên>_vi.srt` và `<tên>_en.srt` (cùng bản mặc định `<tên>.srt` để trình phát tự nhận).
  - Nếu chỉ cần xuất file phụ đề (không ghép/encode lại video), bấm nút **`📝 Chỉ xuất .SRT (VI+EN)`** ở góc dưới phải Tab 5 (hoạt động cho cả 1 kịch bản đơn lẻ lẫn hàng loạt file JSON trong hàng đợi).

---

## 6. CHECKLIST 8 ĐIỂM BẮT BUỘC TRƯỚC KHI XUẤT JSON

1. Kiểm tra `kich-ban/HANH_TRINH_VUNG_CAM/DANH_SACH_HANH_TRINH_VUNG_CAM_DA_DUNG.md` để **0% trùng chủ đề**.
2. Đủ **20 ảnh `start_frame` (`remove_bg: false`, `.png` duy nhất)** và **20 cảnh × 10 giây** (`aspect_ratio: "16:9"`, `workflow: "ref2va"`, `action_preset: "dialogue_fast"`).
3. **0% cận mặt người nói, 0% HUD/chữ/logo đọc được**: chỉ bàn tay đeo găng hoặc bóng người mờ xa.
4. **0% thoại ở H3**: `non_diegetic_music` tắt nhạc; mọi `prompt.sound` mở đầu bằng đúng câu khóa cấm thoại; không ngoặc kép `"..."`, không từ khóa giọng nói trong `summary`, `detail`, `sound`.
5. **Mọi cảnh đều nhắc `<Picture 1>`** trong `prompt.subjects`, `prompt.retention` và `prompt.detail`.
6. **Cảnh 16 (Cao trào)** có nhịp đầu SFX thuần dạng `"(...!!)"` mà `clean_caption_for_tts(..., skip_sfx_captions=True)` trả về `""`.
7. **Chuẩn song ngữ & VieNeu-TTS trong `subs[]`**: mọi dòng đều có cả `"vi"` và `"en"` không rỗng; mốc thời gian tăng dần, không chồng lấn, khoảng nghỉ `>= 0.2s`, `to <= 9.8`; riêng `"vi"` giữ tốc độ đọc **`<= 3.8 tiếng/giây`** và **không chứa chữ số raw** (`\d`).
8. Chạy `h3_director.schema.validate_project` không lỗi, không cảnh báo và cập nhật bảng `DANH_SACH_HANH_TRINH_VUNG_CAM_DA_DUNG.md`.
