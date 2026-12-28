# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — TRUYỆN TÂM LINH VIỆT NAM (9:16 POV + VIENEU-TTS + SONG NGỮ VI/EN)

Tài liệu này là hướng dẫn thiết kế dòng video ngắn **Truyện Tâm Linh Việt Nam** (`1–2 phút`, tỷ lệ dọc `9:16`) tối ưu cho **MiniMax H3 Director + lồng tiếng hậu kỳ VieNeu-TTS v3 Turbo + xuất phụ đề song ngữ `_vi.srt` / `_en.srt`**.

---

## 1. TRIẾT LÝ CHỦ ĐỀ & ĐỊNH VỊ

- **Định dạng & thời lượng chuẩn**:
  - Tỷ lệ dọc **`9:16`** (tối ưu TikTok, Facebook Reels, YouTube Shorts).
  - Chuẩn mặc định **10 cảnh** (`9-10-10-10-10-10-10-10-10-9s` → thực tế theo lưới frame MiniMax H3 đạt **`~99.8s`**, hoặc `8-10-10-10-10-10-10-10-10-9s` → **`~98.4s`**), nằm đẹp giữa khung **1–2 phút** và giữ nhịp kể chặt chẽ.
  - Mỗi cảnh dùng `workflow: "ref2va"`, `action_preset: "dialogue_fast"`, 1 ảnh tham chiếu `start_frame` (`remove_bg: false`).
- **Hình ảnh POV Việt Nam gần gũi (0% cận mặt người nói — 0% mặt ma quỷ CGI)**:
  - 100% **góc nhìn thứ nhất (Smartphone / GoPro chest-mounted POV)** quay bằng ống kính rộng **16–20mm**, hạt phim đêm tự nhiên, nhịp rung nhẹ như người thật đang bước đi hoặc cầm đèn pin.
  - Tiền cảnh luôn có **mỏ neo bàn tay người Việt & đạo cụ đời thường** (chìa khóa xe, khuy áo mưa, bật lửa, nén nhang, tay lái xe máy, ly nước, cành tre, gậy gỗ...) để khán giả cảm nhận ngay đây là thước phim đời thật.
  - **Yếu tố tâm linh gợi rợn tinh tế**: chủ yếu khai thác dấu hiệu vật lý kỳ lạ (đèn chớp, khói nhang cuộn khác thường, đồ vật tự xoay/dịch chuyển, dấu chân ướt, khe cửa hắt bóng chân, giọt nước dột bất thường) và đôi khi thoáng thấy **bóng lưng / bóng phản chiếu mờ xa** trong gương cũ, kính tủ chén hoặc sương mù. **Tuyệt đối không** tạo cận mặt ma quỷ giả tạo, không máu me/bạo lực.
  - **Cấm tuyệt đối chữ/số/logo/HUD đọc được** trong ảnh & video (`zero CGI HUD, zero floating UI, zero readable text, zero brand logos, zero watermarks`).
  - **Quy tắc Chống Chi Tiết Vô Lý (Bắt buộc — Vật lý, Ánh sáng & Giải phẫu POV)**:
    1. **Cấm bẫy giải phẫu bàn chân / buộc giày góc nhìn thứ nhất**: AI rất hay vẽ chiếc giày rỗng không có chân khi gặp prompt buộc dây giày (`sneaker laces`, `shoelaces`) hoặc đưa mũi chân gạt đồ (`sneaker toe`, `shoe toe`). **Thay bằng thao tác thuần bàn tay tự nhiên** (cầm chìa khóa xe, cài khuy áo mưa, cầm quai mũ bảo hiểm, dùng cành tre/que gỗ gạt lá...). *(Ngoại lệ: dấu vết vật chứng trên nền như dấu chân bùn trên ván gỗ vẫn được phép.)*
    2. **Cấm cầm `"smartphone flashlight"` / `"phone light"` lộ rõ trong khung hình**: AI rất hay vẽ điện thoại bị cầm ngược hoặc phát tia sáng phóng ngang từ viền màn hình. Nếu cần nguồn sáng đèn pin, chỉ dùng **chùm sáng LED hẹp chiếu từ ngoài khung hình (`off-camera narrow white LED beam entering from bottom edge — zero smartphone visible`)** hoặc **đèn pin trụ đen nhỏ (`compact black cylindrical LED flashlight`)**.
    3. **Khóa logic thời điểm ánh sáng & đèn pin**: **TUYỆT ĐỐI KHÔNG** kết hợp đèn pin/torch với các bối cảnh có `pre-dawn`, `dawn`, `twilight`, `morning`, `blue-gray early daylight`, hoặc khi đèn đường / đèn tuýp / đèn dầu **đang bật sáng**. Đèn pin chỉ được phép xuất hiện trong bối cảnh **đêm tối đen hoàn toàn (`pitch-black night, ink-black night sky, zero daylight, zero blue sky, all ceiling/street lights switched OFF`)**.
- **Sắc thái cốt truyện đa dạng (sạch kiểm duyệt, dễ viral)**:
  - Kể chuyện theo ngôi thứ nhất (**"tôi"**), xoay vòng linh hoạt giữa 2 gu:
    - **Gu A — Rợn gáy có cú lật ám ảnh**: Hồi hộp, bất an tăng dần → cú lật lạnh sống lưng hoặc kết mở rợn tóc gáy.
    - **Gu B — Tâm linh báo mộng / nhân quả / bảo vệ**: Mở đầu và cao trào vẫn hồi hộp nổi da gà suốt 7 cảnh đầu → cú lật cuối thấm thía, ấm áp (người khuất mặt báo điềm, nhắc nhở, che chở).

---

## 2. CẤU TRÚC GIỮ CHÂN 10 CẢNH (4 HỒI) & 5 CÔNG THỨC HOOK 3 GIÂY ĐẦU

### A. Khung 10 cảnh chuẩn (`9-10-10-10-10-10-10-10-10-9s`)

| Cảnh | Thời lượng | Vai trò giữ chân | Yêu cầu cốt truyện & hình ảnh |
| :---: | :---: | :--- | :--- |
| **01** | `9s` | **Hook 3 giây không lướt** | Mở thẳng vào nghịch lý / hiện tượng tâm linh khó tin giữa bối cảnh VN cực quen thuộc + gợi câu hỏi ngầm khiến người xem bắt buộc xem tiếp. |
| **02** | `10s` | **Bối cảnh & Gieo manh mối** | Thiết lập hoàn cảnh đời thường và **cài khéo 1 chi tiết nhỏ** (vị trí/hướng đồ vật, lời dặn cũ, dấu vết) để Cảnh 09 lật lại tạo hiệu ứng bất ngờ. |
| **03** | `10s` | **Điềm lạ thứ nhất** | Dấu hiệu bất thường đầu tiên xuất hiện (tiếng động khuya, vật khẽ rung, đèn chập chờn). Nhân vật vẫn cho rằng do trùng hợp. |
| **04** | `10s` | **Kiểm tra & Dấu vết vô lý** | Bàn tay POV kiểm tra hiện trường → trống trơn không bóng người, nhưng **chi tiết gieo ở Cảnh 02 tự biến đổi trái quy luật**. |
| **05** | `10s` | **Mid-point Hook (~0:45)** | Chống tụt retention giữa video: quay lại đúng bối cảnh gốc (`edit_refs`), hiện tượng lặp lại gần hơn / rõ hơn / rợn hơn. |
| **06** | `10s` | **Dồn nén trước bão** | Âm thanh tự nhiên (dế, gió) chợt im bặt bất thường; nhân vật lần theo nguồn âm thanh lạ tiến vào trọng tâm biến cố. |
| **07** | `10s` | **Cao trào biến cố (Climax SFX)** | Khoảnh khắc thót tim đỉnh điểm (tia lửa, tiếng gõ/đập, bóng mờ thoáng qua kính/gương/sương). **Nhịp 1 (`0.4–2.3s`) bắt buộc là SFX thuần trong ngoặc** `"(...!!)"` để VieNeu-TTS tự im lặng nhường 100% âm lượng cho tiếng động thật của H3. |
| **08** | `10s` | **Xử lý tức thời / Vật chứng** | Phản ứng nhanh của nhân vật để vượt qua nguy hiểm, hoặc chuyển nhịp sang thời điểm đối chiếu vật chứng. |
| **09** | `10s` | **Cú lật cốt truyện (Twist Reveal)** | Đối chiếu trực tiếp với manh mối đã gieo từ Cảnh 01–02 → lật ngửa sự thật khiến khán giả nổi da gà hoặc vỡ òa cảm xúc. |
| **10** | `9s` | **Kết mở & Câu hỏi trải nghiệm** | **KHÔNG đọc CTA follow/đăng ký kênh**. Chia đúng **2 nhịp gọn thoáng** (`to <= 8.4s`, tổng **tối đa 22–26 tiếng**): Nhịp 1 chốt dư âm ngắn gọn → Nhịp 2 hỏi chạm trải nghiệm thật để kéo bình luận tự nhiên. |

### B. 5 Công thức Hook 3 giây đầu (Cảnh 01)

1. **Nghịch lý hiện tại – quá khứ**: *"Bà ngoại mất ba năm, nhưng đêm mưa tuần trước tôi nghe rõ tiếng dép tổ ong ngoài hiên."*
2. **Lời dặn cũ bị lỡ phạm**: *"Hồi mới dọn trọ, chủ nhà chỉ dặn một câu về chiếc gương sau cánh tủ, tiếc là tôi không nghe."*
3. **Hiện tượng lặp lại nhiều đêm liền**: *"Ba đêm liền đúng hai giờ sáng, đôi dép trước cửa phòng tôi lại tự quay mũi ngược ra ngoài."*
4. **Khoảnh khắc phát hiện sai sai**: *"Chở khách về con hẻm cụt lúc khuya, tôi tưởng chị ấy ngủ gật, cho tới khi nhìn vào gương chiếu hậu."*
5. **Món đồ cũ mang theo chuyện lạ**: *"Tôi mua chiếc quạt đồng cũ ngoài chợ đồ xưa vì giá rẻ, mà không biết chủ cũ chưa từng rời đi."*

---

## 3. HỆ THỐNG KHÓA ĐỒNG BỘ BỐI CẢNH 2 LỚP (CHỐNG LỆCH PHA)

Để 2 phân cảnh cùng một căn phòng, khoảng hiên hay con hẻm **giữ nguyên kiến trúc, màu tường, gạch nền, vị trí cửa/đồ vật và ánh sáng**, mọi kịch bản bắt buộc áp dụng đồng thời **2 lớp khóa**:

### Quy tắc tổ chức Master Location Anchors
- Mỗi tập 10 cảnh chỉ xoay quanh **2 đến tối đa 3 bối cảnh chuẩn** (`LOC_A`, `LOC_B`, tùy chọn `LOC_C`).
- Nếu cùng một căn nhà nhưng cần **2 góc máy quay ngược chiều nhau (180°)** (ví dụ: nhìn ra cửa hiên so với nhìn vào giường ngủ), hãy tách làm **2 Master Anchor riêng** dùng chung bảng màu tường/gạch — **không ép `edit_refs` xoay 180°** vì dễ gây biến dạng bố cục.

### Lớp 1 — Location Bible (Khóa mô tả bất biến)
Trước khi viết JSON, khai báo **6 thông số bất biến** cho từng `LOC_X`:
1. Kiến trúc tổng thể & góc máy POV
2. Màu tường, loại gạch nền & chất liệu bề mặt
3. 3–4 mốc vật thể cố định theo vị trí **trái – giữa – phải**
4. Nguồn sáng chính & nhiệt độ màu đèn
5. Bàn tay POV & đạo cụ đặc trưng
6. Thời tiết / không khí bao quanh

**Quy tắc bắt buộc**: Sao chép **nguyên văn** khối mô tả bất biến của `LOC_X` vào `gen_prompt`, `prompt.retention` và `prompt.detail` của mọi cảnh thuộc cùng `LOC_X`.

### Lớp 2 — Khóa ảnh gốc bằng `edit_refs` (`edit_refs_required: true`)
- Cảnh đầu tiên xuất hiện tại `LOC_X` sinh ảnh nền chuẩn bằng T2I (`TTLXX_LOC_X_BASE`).
- Mọi cảnh sau quay lại `LOC_X` (dù đổi từ đêm sang rạng sáng hay thay đổi trạng thái đồ vật) **bắt buộc** khai báo:
  ```json
  "edit_refs": ["TTLXX_LOC_X_BASE"],
  "edit_refs_required": true
  ```
  - Luôn ghi **exact Asset ID** (không kèm đuôi `.png`) để `batch_production.py` và Tab 2 phân giải chuẩn xác.
  - Mở đầu `gen_prompt` bằng câu khóa:
    > `"Edit the photograph in <Picture 1>. Keep the exact same camera angle, architectural layout, wall color, floor tiles, door/window/furniture positions, and fixed landmarks from <Picture 1> completely identical..."`
  - Sau câu khóa, **chỉ mô tả những thay đổi đúng theo diễn biến cảnh** (ánh sáng thời điểm mới, dấu vết/vật chứng xuất hiện, cử chỉ bàn tay POV).
- **Lợi thế Đa GPU**: Khi chạy Tab 6 (`batch_production.py`), hệ thống tự tạo 2–3 ảnh `BASE` trước → chạy MiniMax H3 Image Edit cho các ảnh con cùng bối cảnh → sau đó **cả 10 cảnh video vẫn render song song 100% trên Đa GPU** (khác với `@PREV_LAST_FRAME` buộc phải chạy tuần tự).

### Lớp 3 (Tùy chọn cho VideoStudio / Gemini Desktop) — Gắn `"extend_from_prev": true`
Trường `"extend_from_prev": true` hoàn toàn tương thích ngược với MiniMax H3 Director (`schema.py` bỏ qua an toàn), và giúp **VideoStudio** ở chế độ **Nhiệm vụ (`desktopTaskMode`)** chủ động kích hoạt **Gemini Extend Video** để nối liền chuyển động & bối cảnh từ frame cuối của cảnh trước (rồi tự động cắt bỏ đúng đoạn đầu trùng lặp khi tải về).
- **Chỉ gắn `"extend_from_prev": true` khi thỏa mãn ĐỦ 3 điều kiện**:
  1. **Cùng chính xác 1 bối cảnh `LOC_X`** với cảnh ngay trước đó (`TTLXX_LOC_X_*`).
  2. **Cùng thời điểm liên tục** (KHÔNG nhảy thời gian kiểu đêm tối → bình minh sáng, KHÔNG đổi trạng thái ánh sáng đột ngột).
  3. **Tối đa 1 lần Extend liên tiếp (cặp 2 cảnh = ~20s)** — TUYỆT ĐỐI KHÔNG gắn 2 cảnh `extend_from_prev: true` nối đuôi nhau (`S02` nối `S01` thì `S03` phải là clip độc lập).
- Với các cảnh không gắn cờ này, VideoStudio tự động gọt bỏ tiền tố `"Edit the photograph in <Picture 1>..."` và khóa rõ yêu cầu tạo clip độc lập mới để tránh Gemini tự Extend nhầm.

---

## 4. QUY TẮC ÂM THANH 0% THOẠI H3 & ĐỊNH MỨC `subs[]` SONG NGỮ (`vi` + `en`)

### A. Khóa cứng 0% thoại ở MiniMax H3
- `project.non_diegetic_music`:
  `"None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."`
- Mọi `shots[].prompt.sound` **BẮT BUỘC** mở đầu bằng đúng câu khóa:
  `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro/smartphone diegetic ambient soundscape and realistic foley SFX only.`
- **Cấm tuyệt đối** dấu ngoặc kép thoại `"..."` và các từ khóa giọng nói ở dạng khẳng định (`narrates`, `speaks`, `whispers`, `mutters`, `screams`, `male voice`, `female voice`, `voiceover`, `human vocal`) trong `summary`, `detail`, `sound`. *(Tránh cả những cụm ẩn dụ như `"whispering wind"` — thay bằng `"soft rustling night breeze"` để H3 không bị kích hoạt sinh tiếng người.)*
- **Thiết kế âm thanh 3 lớp đặc trưng Việt Nam theo mốc giây (`0.0s → duration`)**:
  - *Lớp 1 — Nền không gian*: mưa rơi mái ngói/tôn, tiếng dế/ếch đêm quê, gió lùa qua rặng chuối, chó sủa xa, quạt trần cọt kẹt...
  - *Lớp 2 — Foley cận cảnh POV*: tiếng chốt cửa gỗ/sắt, dép nhựa lẹp kẹp trên gạch ướt, sột soạt chăn vải, công tắc đèn, tiếng bật đèn pin, que nhang chạm diêm...
  - *Lớp 3 — Điểm nhấn SFX*: ghi rõ mốc giây (`at 0.9s`, `from 2.0s to 4.5s`), đặc biệt dồn lực ở Cảnh 07.

### B. Định mức phụ đề song ngữ (`vi` cho VieNeu-TTS + `en` cho EngSub)
- Mỗi phần tử trong `subs[]` bắt buộc có đủ 4 khóa: `"from"`, `"to"`, `"vi"`, `"en"`.
- **`"vi"` (chuẩn VieNeu-TTS v3 Turbo — đọc liền mạch theo cảnh)**:
  - Viết **100% bằng chữ tiếng Việt tự nhiên**, **TUYỆT ĐỐI KHÔNG chứa chữ số raw (`\d`)**, không viết tắt (viết `ba năm`, `một giờ sáng`, `ba tiếng gõ` — không viết `3 năm`, `1h sáng`, `3 tiếng`).
  - **Định mức mật độ chữ chống giật cục (đã kiểm chứng trên giọng kể `Thái Sơn` / `Thiện Minh`)**:
    - Cảnh `10s`: **`26–32 tiếng`** (chia **3 dòng phụ đề ngắn đẹp**, khoảng cách giữa các dòng trong cùng cảnh **`0.15–0.25s`**).
    - Cảnh `9s`: **`22–28 tiếng`** (chia **2 dòng gọn**, cách nhau **`0.15–0.25s`**).
    - Bộ lồng tiếng (`merge_shot_cues=True`) sẽ **tự động gom các dòng trong cùng 1 cảnh thành 1 hơi đọc duy nhất** để giữ liền mạch cao độ và cảm xúc, trong khi phụ đề `.SRT` và chữ trên video vẫn tách từng dòng ngắn dễ đọc!
  - Dòng cuối **`to <= duration - 0.3s`** (riêng **Cảnh 10 bắt buộc `to <= duration - 0.5s`**).
- **`"en"` (chuẩn xuất `_en.srt`)**:
  - Dịch tự nhiên, giàu sắc thái kể chuyện tâm linh (ngắn gọn, khớp nhịp đọc của từng cảnh).
- **Cảnh 07 (Cao trào SFX)**:
  - Chia **3 nhịp**:
    - Nhịp 1 (`0.3 → 2.2`): SFX thuần trong ngoặc tròn khớp `_PURE_SFX_CAPTION_RE`, VD: `"vi": "(RẮC... ĐOÀNG!! ⚡💧)"`, `"en": "(CRACK... BOOM!! ⚡💧)"` để `clean_caption_for_tts(..., skip_sfx_captions=True)` trả về `""` (bộ gom tự ngắt nhóm ngay tại dòng SFX, nhường 100% tiếng nổ H3).
    - Nhịp 2 (`2.4 → 5.9`) & Nhịp 3 (`6.1 → 9.6`): **20–24 tiếng**, được gom đọc liền mạch 1 hơi ngay sau tiếng nổ.
- **Cảnh 10 (Kết mở, 0% CTA)**:
  - Chia **đúng 2 nhịp thoáng** (`0.3 → 4.1` và `4.3 → 8.4`), tổng toàn bộ Cảnh 10 **`≤ 26 tiếng`**, không chứa từ khóa kêu gọi theo dõi/đăng ký kênh.

---

## 5. MẪU CẤU TRÚC JSON CHUẨN (`schema_version: "1.0"`)

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "ttl_01_ten_tap",
    "title": "Truyện Tâm Linh Việt Nam - Tập 01: Tên Câu Chuyện",
    "aspect_ratio": "9:16",
    "style": "Raw vertical 9:16 first-person smartphone/GoPro chest-mounted POV documentary footage ..., zero talking faces, zero CGI ghosts, zero readable text, strictly zero human speech, zero voiceover, zero narration, no background music.",
    "non_diegetic_music": "None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."
  },
  "assets": {
    "TTL01_LOC_A_BASE": {
      "type": "start_frame",
      "file": "TTL01_LOC_A_BASE.png",
      "remove_bg": false,
      "gen_prompt": "Vertical 9:16 raw first-person smartphone POV photograph of [KHỐI MÔ TẢ BẤT BIẾN LOC_A] ..."
    },
    "TTL01_LOC_A_S04": {
      "type": "start_frame",
      "file": "TTL01_LOC_A_S04.png",
      "remove_bg": false,
      "edit_refs": ["TTL01_LOC_A_BASE"],
      "edit_refs_required": true,
      "gen_prompt": "Edit the photograph in <Picture 1>. Keep the exact same camera angle, architectural layout, wall color, floor tiles, door/window/furniture positions, and fixed landmarks from <Picture 1> completely identical. [CHỈ MÔ TẢ THAY ĐỔI MỚI] ..."
    }
  },
  "shots": [
    {
      "id": "TTL01_SHOT_01",
      "title": "Hook: ...",
      "duration": 9,
      "workflow": "ref2va",
      "action_preset": "dialogue_fast",
      "refs": ["TTL01_LOC_A_BASE"],
      "prompt": {
        "subjects": "<Subject 1> is ... in <Picture 1>.",
        "summary": "[reference generation] A nine-second raw first-person POV hook with ... and zero speech.",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - exact ... [KHỐI MÔ TẢ BẤT BIẾN LOC_A] ... from <Picture 1>; zero faces, zero HUD, zero readable text.",
        "detail": "Vertical 9:16 raw handheld smartphone POV documentary cinematography, ..., no cuts.\n\n[Shot 1] First-person POV from <Picture 1>. ...",
        "sound": "Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro/smartphone diegetic ambient soundscape and realistic foley SFX only. ..."
      },
      "subs": [
        {
          "from": 0.3,
          "to": 4.2,
          "vi": "Câu hook nhịp một viết hoàn toàn bằng chữ.",
          "en": "Natural English subtitle matching beat one."
        },
        {
          "from": 4.5,
          "to": 8.6,
          "vi": "Câu hook nhịp hai gợi tò mò để giữ chân người xem.",
          "en": "Natural English hook subtitle for beat two."
        }
      ]
    }
    {
      "id": "TTL01_SHOT_02",
      "title": "Nối tiếp liền mạch cùng bối cảnh: ...",
      "duration": 10,
      "extend_from_prev": true,
      "workflow": "ref2va",
      "action_preset": "dialogue_fast",
      "refs": ["TTL01_LOC_A_S02"],
      "prompt": { "..." : "..." },
      "subs": [ "..." ]
    }
  ]
}
```
*(Lưu ý: `"extend_from_prev": true` là trường tùy chọn, chỉ gắn cho cặp 2 cảnh liên tiếp cùng `LOC_X` và cùng thời điểm ánh sáng — tối đa 1 lần nối liên tiếp.)*

---

## 6. GỢI Ý CÀI ĐẶT TAB 5 (LỒNG TIẾNG VIENEU-TTS, BGM & XUẤT `.SRT` SONG NGỮ)

- **Lồng tiếng AI**: Bật **`VieNeu-TTS v3 Turbo`**, chọn giọng **Nam trầm** hoặc **Nữ kể chuyện đêm khuya**, tốc độ `1.0`, bật **`skip_sfx_captions = True`**.
- **Trộn âm lượng**:
  - `sfx_duck_level = 0.42` (khi VieNeu đọc, tiếng nền môi trường tự hạ xuống; tới nhịp SFX Cảnh 07 VieNeu im lặng để tiếng động thật H3 bật 100%).
  - `bgm_duck_level = 0.38`.
- **Nhạc nền BGM gợi ý** (âm lượng nền nhẹ `0.08–0.12`, có sẵn trong thư mục `bgm/01_bi_an_kinh_di/`):
  - `Dark_Fog.mp3` — bí ẩn, sương mù đêm mưa (hợp cả Gu A và Gu B).
  - `Lightless_Dawn.mp3` — rợn nhẹ, sâu lắng (rất hợp Gu B báo mộng / nhân quả).
  - `Echoes_of_Time.mp3` — hoài niệm, u tịch (hợp nhà cổ, bàn thờ, kỷ vật).
  - `Shadowlands_1_Horizon.mp3` — căng dần chậm rãi (hợp Gu A rợn gáy).
  - `Deep_Noise.mp3` — nền trầm tĩnh rợn gáy (hợp cảnh đêm khuya vắng lặng).
- **Xuất phụ đề song ngữ `.SRT` (VI + EN)**:
  - Tích **`Xuất kèm file .SRT đồng bộ (VI + EN)`** khi ghép video để xuất đồng thời `<tên>_vi.srt` và `<tên>_en.srt`.
  - Khi cần xuất riêng phụ đề không encode lại video, bấm **`📝 Chỉ xuất .SRT (VI+EN)`** ở Tab 5.

---

## 7. CHECKLIST 12 ĐIỂM BẮT BUỘC TRƯỚC KHI XUẤT JSON

1. Kiểm tra `kich-ban/TRUYEN_TAM_LINH_VN/DANH_SACH_TRUYEN_TAM_LINH_VN_DA_DUNG.md` (và đối chiếu `NOI_QUY_SINH_TON`) để **0% trùng ý tưởng/bối cảnh**.
2. Đủ **10 ảnh `start_frame` (`remove_bg: false`, `.png` duy nhất)** và **10 cảnh** (`9-10-10-10-10-10-10-10-10-9s` hoặc `8-10-10-10-10-10-10-10-10-9s`), `aspect_ratio: "9:16"`, `workflow: "ref2va"`, `action_preset: "dialogue_fast"`.
3. **Khóa đồng bộ 2 lớp**: Tối đa **2–3 Master Location Anchors** (`LOC_A/B/C`); sao chép nguyên văn khối mô tả bất biến của từng `LOC_X` vào mọi cảnh chung bối cảnh; mọi ảnh con quay lại `LOC_X` khai báo đúng `"edit_refs": ["TTLXX_LOC_X_BASE"]` và `"edit_refs_required": true`.
4. **0% cận mặt người nói, 0% ma quỷ CGI giả tạo, 0% HUD/chữ/logo/biển số đọc được**: chỉ mỏ neo bàn tay người Việt, dấu hiệu vật lý và bóng mờ xa khi cần.
5. **0% chi tiết vô lý (vật lý, ánh sáng & giải phẫu POV)**: không buộc dây giày / mũi chân POV; không cầm `smartphone flashlight` / `phone light` lộ trong khung hình; không dùng đèn pin chung với `pre-dawn` / `dawn` / `twilight` / `morning` / `blue-gray` / đèn đường / đèn tuýp đang bật.
6. **Gắn `"extend_from_prev": true` chuẩn xác**: không bao giờ gắn ở Cảnh 01; không bao giờ gắn 2 cảnh liên tiếp (tối đa 1 lần Extend = cặp 2 cảnh); chỉ gắn khi cùng `LOC_X` và cùng thời điểm ánh sáng liên tục.
7. **0% thoại ở H3**: `non_diegetic_music` tắt nhạc; mọi `prompt.sound` mở đầu bằng đúng câu khóa cấm thoại; không dấu ngoặc kép `"..."`, không từ khóa giọng nói khẳng định trong `summary`, `detail`, `sound`.
8. **Mọi cảnh đều nhắc `<Picture 1>`** trong `prompt.subjects`, `prompt.retention` và `prompt.detail`.
9. **Cảnh 07 (Cao trào SFX)** có nhịp 1 thuần SFX dạng `"(...!!)"` khiến `clean_caption_for_tts(..., skip_sfx_captions=True)` trả về `""`.
10. **Chuẩn song ngữ & VieNeu-TTS trong `subs[]`**: 100% dòng có cả `"vi"` và `"en"` không rỗng; mốc thời gian tăng dần, không chồng lấn, khoảng cách trong cùng cảnh **`0.15–0.25s`**, `to <= duration - 0.3`; `"vi"` không chứa chữ số raw (`\d`) và đạt mật độ **`26–32 tiếng / cảnh 10s`** (`22–28 tiếng / cảnh 9s`, `20–24 tiếng` sau SFX Cảnh 07) để đọc liền mạch 1 hơi mỗi cảnh.
11. **Cảnh 10 (Kết mở, 0% CTA)**: đúng 2 nhịp gọn thoáng, tổng **`≤ 26 tiếng`**, `to <= duration - 0.5`, không có câu kêu gọi theo dõi/đăng ký kênh.
12. Chạy kiểm định tự động (`schema.validate_project`, `batch_production.build_batch_plan`, `tts_dubbing.clean_caption_for_tts`, kiểm tra chống vô lý & `extend_from_prev`, xuất `_vi.srt` / `_en.srt`) không lỗi, không cảnh báo và cập nhật bảng `DANH_SACH_TRUYEN_TAM_LINH_VN_DA_DUNG.md`.
