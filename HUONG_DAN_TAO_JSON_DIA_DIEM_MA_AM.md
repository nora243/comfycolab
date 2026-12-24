# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — KHÁM PHÁ ĐỊA ĐIỂM MA ÁM THẾ GIỚI (POV URBEX TÂM LINH — ÁM ẢNH BẰNG CÂU CHUYỆN)

Tài liệu này là hướng dẫn thiết kế dòng video mới **GoPro POV "Khám Phá Địa Điểm Ma Ám Nổi Tiếng Thế Giới"** cho khán giả Việt Nam trên **MiniMax H3 Director**, theo chuẩn **KHÔNG THOẠI Ở H3 — 100% ÂM THANH HIỆN TRƯỜNG + KỂ CHUYỆN ÁM ẢNH BẰNG VIENEU-TTS / VIETSUB — 0% MA QUỶ MÁU ME**:

- **Triết lý hình ảnh**: 100% **góc nhìn thứ nhất gắn ngực / gắn đầu (Raw First-Person GoPro Hero 12 Urbex / Night Expedition POV)**, ống kính góc rộng 16mm hơi cong tự nhiên, hạt phim thiếu sáng chân thực, nhịp bước chân & nhịp thở nhẹ.
- **Triết lý nội dung (ĐIỂM KHÁC BIỆT CỐT LÕI)**:
  - **Không cần địa điểm có thật ngoài đời** — ưu tiên xây dựng các địa điểm nghe cực kỳ chân thực mang tầm quốc tế (Thụy Sĩ, Pháp, Nhật Bản, Scotland, Na Uy, Romania, Chile...) kèm mốc năm, hồ sơ đóng cửa và truyền thuyết riêng.
  - **Gây hồi hộp, kích thích và ám ảnh hoàn toàn bằng câu chuyện kể + "chi tiết lệch nhịp" (Liminal Uncanny Realism)** — **TUYỆT ĐỐI KHÔNG** dọa bằng hình ảnh ma quỷ, quái vật, bóng người hiện hình, xác chết, máu me hay jumpscare rẻ tiền.
- **Triết lý âm thanh (KHÓA CỨNG 0% THOẠI Ở H3 → NHƯỜNG SÂN CHO VIENEU-TTS)**:
  - Video gốc MiniMax H3 **TUYỆT ĐỐI KHÔNG sinh lời thoại, giọng đọc thuyết minh hay tiếng người** (`zero human speech, zero voiceover, zero narration, zero vocal sounds`).
  - Khai thác tối đa **3 lớp âm thanh hiện trường nhập vai** (gió lùa, gỗ mục co giãn, nước nhỏ giọt, tiếng bốt đạp bụi, nốt đàn đơn độc, chốt cửa đồng, gió đường hầm...).
  - Toàn bộ câu chuyện bí ẩn, truyền thuyết và cú twist rợn gáy đặt trong `subs[]` để **Tab 5 (VieNeu-TTS v3 Turbo)** lồng giọng trầm kể chuyện chậm rãi, khớp dòng thời gian và ghép cứng VietSub.

---

## 1. BẢN SẮC THỊ GIÁC & MỎ NEO TIỀN CẢNH (FOREGROUND EXPLORER ANCHORS)

Mọi ảnh keyframe `start_frame` (`remove_bg: false`) phải tạo được cảm giác *"người xem đang thực sự tự bước chân vào nơi này lúc nửa đêm"*:

1. **Góc máy GoPro Urbex đêm thực tế**:
   - `Vertical 9:16 raw first-person GoPro Hero 12 chest-mount POV documentary photograph...`
   - Ống kính rộng 16mm, độ nhiễu hạt thiếu sáng chân thực (`authentic low-light expedition documentary grain`), ánh sáng chính đến từ luồng **đèn pin LED siêu sáng** cắt xuyên qua bụi mịn và sương lạnh trong không gian hoàn toàn tối tăm.
2. **Đôi bàn tay người thám hiểm ở tiền cảnh**:
   - Đeo găng thám hiểm / chiến thuật tối màu (`matte-black / charcoal / weathered outdoor explorer utility gloves`).
   - Đạo cụ thực tế đặt tự nhiên ở cạnh dưới khung hình: đèn pin chiến thuật đen nhám, la bàn cơ, chìa khóa sắt rỉ, máy ghi âm cổ, ống nhòm, máy ảnh phim cổ — **tuyệt đối không có chữ, số đọc được hay logo thương hiệu**.
3. **Mẹo kỹ thuật Prompt AI chống "rò rỉ token" (Token Bleeding)**:
   - **KHÔNG** viết các từ khóa nhạy cảm ngay cả ở dạng phủ định (như `no blood`, `no corpses`, `no demons`, `no ghosts`, `no skeletons`) trong `gen_prompt` hoặc `prompt.*`, vì mô hình T2I/I2V có thể vô tình kích hoạt chính các hình ảnh đó!
   - Thay vào đó, mô tả trực diện **sự trống rỗng tĩnh mịch của kiến trúc bỏ hoang**:
     `completely deserted empty interior, uninhabited abandoned architecture frozen in time, thick untouched dust, quiet stillness`
   - Và khóa gọn phần cuối bằng cụm an toàn:
     `zero people, zero human figures, zero silhouettes, zero HUD, zero readable text, zero logos, zero watermarks`

---

## 2. NGHỆ THUẬT "CHI TIẾT LỆCH NHỊP" (6 NHÓM DẤU HIỆU ÁM ẢNH KHÔNG MA QUỶ)

Sức mạnh của dòng phim này nằm ở khoảnh khắc não người xem tự nhận ra **"có gì đó không đúng với thực tế vật lý / lịch sử"** trong một căn phòng hoàn toàn trống trơn:

| Nhóm | Cơ chế gây rợn gáy | Ví dụ hình ảnh & SFX (100% sạch kiểm duyệt) |
|---|---|---|
| **1. Chuyển động tự phát trong không gian tĩnh** | Vật thể nặng tự dịch chuyển khi không hề có gió hay người tác động. | Chiếc ghế bành gỗ tự đung đưa cọt kẹt; cánh cửa nặng tự khép chốt `CẠCH`; rèm nhung khẽ phồng dù cửa đóng kín; xích đu rỉ tự lắc. |
| **2. Âm thanh đơn độc không nguồn phát** | Một âm thanh sắc nét vang lên trong không gian chết lặng hàng chục năm. | Một phím đại dương cầm phủ bụi tự lún xuống vang nốt trầm; đồng hồ rỉ sét gõ đúng 1 nhịp; đĩa than cũ tự quay cọt kẹt; tiếng bước chân khô khốc trên trần gỗ. |
| **3. Dấu vết "vừa mới có mặt"** | Bằng chứng vật lý còn nóng/ướt xuất hiện giữa lớp bụi đóng băng nhiều thập kỷ. | Vệt tuyết tan còn ướt trên lớp bụi 47 năm; tách trà còn làn hơi mỏng giữa phòng lạnh giá; vết mờ ấm trên ô kính đóng băng; ghế nhung vừa gập lên. |
| **4. Thiết bị & Vật lý lệch pha** | Dụng cụ đo lường hoặc hạ tầng chết điện phản ứng bất thường. | Kim la bàn quay vòng loạn xạ; bảng đèn cắt điện 38 năm tự nháy 1 nhịp cam yếu ớt; vũng nước dưới chân rung sóng tròn dồn dập khi nghe tiếng tàu vô hình. |
| **5. Mâu thuẫn với hồ sơ lịch sử** *(chốt bằng lời kể)* | Sự kiện vừa chứng kiến mâu thuẫn hoàn toàn với thực tế đã xác nhận. | Cây đàn vừa vang tiếng thực chất đã bị tháo sạch dây từ năm 1965; căn phòng vừa bước vào đã bị xây tường bịt kín từ 40 năm trước. |
| **6. Tín hiệu xa khi rút lui** *(Cảnh 5)* | Khi tưởng đã thoát an toàn, một chi tiết nhỏ từ xa phá vỡ sự yên tâm. | Bước ra khoảng tuyết sương sớm quay lại nhìn tòa nhà tối đen — đúng 1 ô cửa sổ tầng trên vừa phụt tắt ánh đèn vàng mờ. |

---

## 3. CẤU TRÚC KỂ CHUYỆN CHUẨN 5 CẢNH (`< 45 GIÂY/TẬP`) & HOOK 0–2 GIÂY ĐẦU

MiniMax H3 căn khung hình theo lưới `17k + 5` ở `24fps` (`8s ≈ 8.00s`, `9s ≈ 9.42s`, `10s ≈ 10.12s`). Do đó cấu trúc chuẩn nhất là **5 cảnh `8-8-8-10-9s` → thực tế ~43.54s** *(hoặc tùy chọn bản gọn 4 cảnh `8-9-10-9s` → ~37.0s)*:

> **MẸO DỰNG HẬU KỲ — COLD OPEN `0.5–1.0s` GIỮ CHÂN TỨC THÌ**:
> Khi dựng hậu kỳ (Tab 5 hoặc trình dựng video), cắt **`0.5–1.0s` âm thanh SFX đắt nhất từ Cảnh 4** (VD tiếng cửa sập `"KÉT... CẠCH!!"`, nốt piano `"TÙNG!!"`, tiếng phanh thép `"KÍT!!"`) đặt lên ngay **`0.0–0.5s` đầu tiên** trên màn hình đen rồi mới mở hình vào Cảnh 1. Kỹ thuật này khiến người xem khựng ngón tay ngay lập tức trước khi kịp lướt qua.

1. **Cảnh 1 (`8s` — Hook Sốc 0–2s + Hành Động Vào Cửa Ngay)**:
   - **CẤM mở đầu hiền lành bằng giới thiệu địa danh** (VD: *"Khách sạn X trên đỉnh tuyết..."*) hoặc đứng ngoài lia đèn suốt 3–4 giây đầu.
   - **Vào thẳng hành động từ `0.0–2.5s`**: Đôi tay đẩy cánh cửa sắt/gỗ mở rộng hoặc lao xuống cầu thang tối ngay từ giây đầu kèm **1 âm thanh hiện trường sắc nét ở `0.3–1.6s`** (bản lề rít, xích va, nước nhỏ giọt + bước chân).
   - `subs[]` **ném thẳng sự kiện gây sốc / con số bí ẩn ở nhịp 1 (`0.2–4.0s`)** (VD: *"Năm 79, 38 người biến mất sau một đêm."*), đẩy tên địa điểm xuống nhịp 2 (`4.3–7.7s`) hoặc bỏ luôn nếu không cần.
2. **Cảnh 2 (`8s` — Khám Phá Không Gian Bỏ Hoang + Đồng Bộ Đạo Cụ)**:
   - Đèn pin quét chậm qua kiến trúc tráng lệ đổ nát phủ bụi dày đặc (sảnh ăn cổ, khán phòng 800 ghế, sân ga ngầm).
   - **Mọi đạo cụ nhắc trong `subs[]` bắt buộc phải có mặt rõ trong `gen_prompt` & `prompt.detail`** (VD phụ đề nói *"hành lý vẫn để nguyên dưới sàn"* thì `gen_prompt` bắt buộc tả `abandoned vintage leather suitcases and dusty travel trunks resting beside the tables`).
   - `subs[]` gieo chi tiết hồ sơ/truyền thuyết nối thẳng sang dấu hiệu ở Cảnh 3–4.
3. **Cảnh 3 (`8s` — Dấu Hiệu Phi Lý Đầu Tiên & Gieo Chi Tiết Rewatch)**:
   - Bước chân chậm lại, luồng đèn pin khựng vào **1 chi tiết lệch nhịp nhỏ nhưng sắc lẹm** nối thẳng với câu chuyện nền (vệt tuyết tan một chiều chỉ đi vào phòng 404 không có dấu ra, nắp đàn vừa mở, kim la bàn quay loạn xạ + bảng đèn chớp cam).
4. **Cảnh 4 (`10s` — Cao Trào Âm Thanh Ngoài Khung Hình & Chống Morphing)**:
   - **Tận dụng âm thanh ngoài khung hình (Off-Screen Sound) để giảm tải cho AI**: **CẤM** nhồi nhiều chuyển động phức tạp cùng lúc trong 10 giây (VD vừa ghế tự lắc + vừa cửa đóng trong khung + vừa whip-pan 360° → cực dễ lỗi biến dạng không gian/morphing).
   - **Công thức chuẩn 1 cú máy mượt**: Camera khóa ổn định vào **1 chủ thể dị thường duy nhất** (chiếc ghế đang tự lắc / phím đàn tự lún). Biến cố thứ hai (cửa sau lưng đóng `KÉT... CẠCH`, ghế tầng 2 gập `CỘP`) diễn ra **ngoài khung hình (off-screen)**.
   - Nhịp đầu **`0.4–2.0s`**: Dùng caption SFX thuần dạng `"(KÉT... CẠCH!! 🚪❄️)"`, `"(TÙNG!! CỘP!! 🎹❄️)"` hoặc `"(KÍT... ÙÙ!! 🚇❄️)"` để **VieNeu-TTS tự im lặng (`skip_sfx_captions: True`)**, nhường 100% âm lượng cho tiếng động thật của H3!
   - **`2.2–6.0s`**: Camera chỉ giật nhẹ xoay 1 góc kiểm soát xác nhận kết quả (cửa sau lưng đã đóng kín / ban công tầng 2 trống không), rồi lia chậm trở lại chủ thể chính (`6.0–10.0s`) trong căn phòng hoàn toàn trống rỗng.
5. **Cảnh 5 (`9s` — Rút Lui Liền Mạch Thời Gian + Twist + In-Story Rewatch CTA)**:
   - **Giữ nguyên liên tục thời gian, thời tiết & đèn pin (Continuity Rule)**: Nếu Cảnh 1–4 là nửa đêm (`midnight`) và nhân vật vừa hoảng loạn chạy ra ngoài, Cảnh 5 **BẮT BUỘC giữ nguyên bối cảnh nửa đêm + cùng thời tiết (tuyết rơi dày / mưa đêm) + đèn pin VẪN ĐANG BẬT hơi rung do bước lùi vội**. Ngoại lệ duy nhất được đổi sang sáng là khi *chính cú twist của tập là hiện tượng lạc mất thời gian* (như Tập 03 — và lúc đó đèn pin trên tay vẫn phải còn bật).
   - **BẮT BUỘC CHỈ CHIA ĐÚNG 2 NHỊP PHỤ ĐỀ** (tổng tối đa **25 tiếng đọc thực tế**, kết thúc `to <= 8.5s`):
     - Nhịp 1 (`0.3–4.1s`): **Cú Twist ám ảnh đọng lại** trong đầu người xem.
     - Nhịp 2 (`4.5–8.4s`): **Câu hỏi bí ẩn gắn chặt với cốt truyện (In-Story Rewatch CTA)** kích thích bình luận suy đoán hoặc tua lại kiểm tra — **LOẠI BỎ các câu CTA công nghiệp** (như *"Trả 500 triệu bạn dám vào không?"* hay *"Theo dõi kênh nhé!"*).
       - *Ví dụ chuẩn*: *"Khách sạn cắt điện từ năm 79... ai vừa tắt đèn?"*, *"Vậy thứ gì vừa đánh nốt trầm giữa nhà hát trống?"*, *"Tôi ở dưới đó năm phút... hay đã mất mấy tiếng?"*

---

## 4. QUY TẮC ÂM THANH 0% THOẠI Ở H3 & ĐỊNH MỨC VIENEU-TTS TÂM LINH

### A. Khóa âm thanh MiniMax H3 (3 lớp diegetic)
- Trong `project.non_diegetic_music`:
  `"None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."`
- Mở đầu **mọi** `shots[].prompt.sound` bằng đúng câu khóa:
  `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro diegetic ambient soundscape and realistic foley SFX only.`
- **Không** đặt dấu ngoặc kép thoại `"..."` và **không** dùng từ khóa giọng nói (`narrates`, `speaks`, `whispers`, `mutters`, `screams`, `male voice`, `female voice`, `voiceover`) trong `summary`, `detail`, `sound`.
- Xây dựng đủ **3 lớp âm thanh theo mốc giây**:
  - **Lớp 1 — Ambient Bed**: gió núi rít qua khe cửa vỡ, không gian hầm đá vang rỗng, nước nhỏ giọt đều, gỗ mục co giãn trong lạnh giá.
  - **Lớp 2 — First-Person Explorer Foley**: giày bốt đạp bụi khô / tuyết đóng băng / sỏi ướt, tiếng bấm công tắc đèn pin, tiếng sột soạt găng tay & áo khoác gió.
  - **Lớp 3 — Psychological Impact SFX** *(mở sớm ở Cảnh 1 `0.3–1.6s` và đỉnh ngoài khung hình ở Cảnh 4)*: tiếng bản lề rỉ `KÉT` + chốt cửa `CẠCH`, một nốt piano trầm ngân dài khắp vòm trần, tiếng phanh thép vang rền trong đường hầm rỗng...

### B. Định mức tốc độ đọc cho VieNeu-TTS kể chuyện bí ẩn
Khác với vlog hài hước, **giọng kể chuyện ám ảnh phải chậm rãi, trầm lắng và có khoảng nghỉ thở**:
- **Tốc độ tối ưu**: **`2.8 – 3.3 tiếng/giây`** (tối đa `floor(T × 3.2)` tiếng cho nhịp dài `T` giây; tuyệt đối không vượt `3.5 tiếng/giây`).
- **Quy tắc đếm tiếng khi có chữ số**: Khuyến khích dùng con số ngắn gọn hút mắt trên VietSub (`38 người`, `năm 79`, `phòng 404`), nhưng khi kiểm tra tốc độ TTS **phải quy đổi chữ số sang số tiếng đọc thực tế**:
  - VD: `38` → *ba mươi tám* (`3 tiếng`); `79` → *bảy mươi chín* (`3 tiếng`); `404` → *bốn lẻ bốn* (`3 tiếng`).
  - Tránh nhét năm đủ 4 chữ số như `1979` (`7 tiếng đọc`) vào câu dài khiến TTS bị ép tốc độ.
- **Khoảng nghỉ giữa 2 dòng `subs[]`**: Tối thiểu **`0.25–0.30s`**.
- **Đệm cuối cảnh**: Dòng cuối kết thúc trước `duration - 0.3s`; riêng **Cảnh 5 (`9s`) bắt buộc `to <= 8.5s`**.

### C. Gợi ý cài đặt Tab 5 (Hậu kỳ & Lồng tiếng)
- Bật **Lồng tiếng AI (`VieNeu-TTS v3 Turbo`)**, chọn giọng **Nam trầm kể chuyện**, `speed = 0.95 – 1.0`, bật **`skip_sfx_captions = True`**.
- `sfx_duck_level = 0.45` (khi đọc thoại tiếng hiện trường nhỏ xuống tạo chiều sâu; đến nhịp `(KÉT... CẠCH!!)` VieNeu im lặng để âm thanh hiện trường H3 bật trọn 100%).
- Tùy chọn thêm **BGM Dark Ambient / Drone trầm** cực nhỏ (`0.10 – 0.15`) từ thư mục `bgm/` ở Tab 5.
- Ghép cứng **VietSub ở 1/3 dưới**, cỡ chữ `36–38`, tắt tên vật phẩm phía trên, fade-out = `0`.

---

## 5. MẪU CẤU TRÚC JSON CHUẨN (`schema_version: "1.0"`, `workflow: "ref2va"`)

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "dm_01_khach_san_morvane_thuy_si",
    "title": "Địa Điểm Ma Ám - Tập 01: Khách Sạn Cổ Morvane Trên Đỉnh Alps (Thụy Sĩ)",
    "aspect_ratio": "9:16",
    "style": "Raw first-person GoPro Hero 12 chest-mounted POV night-expedition urban exploration footage...",
    "non_diegetic_music": "None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."
  },
  "assets": {
    "POV_DM01_S01_GATE": {
      "type": "start_frame",
      "file": "POV_DM01_S01_GATE.png",
      "remove_bg": false,
      "gen_prompt": "Vertical 9:16 raw first-person GoPro chest-mount POV night expedition photograph..."
    }
  },
  "shots": [
    {
      "id": "DM01_SHOT_01",
      "title": "Cánh Cổng Đóng Băng Khách Sạn Morvane",
      "duration": 8,
      "workflow": "ref2va",
      "action_preset": "dialogue_fast",
      "refs": ["POV_DM01_S01_GATE"],
      "prompt": {
        "subjects": "<Subject 1> is the first-person GoPro chest-mount POV in <Picture 1>...",
        "summary": "[reference generation] An eight-second atmospheric night exploration GoPro POV hook...",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - ... from <Picture 1>; zero people, zero HUD, zero readable text.",
        "detail": "Vertical 9:16 raw GoPro Hero 12 chest-mount POV documentary cinematography... [Shot 1] First-person POV from <Picture 1>...",
        "sound": "Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro diegetic ambient soundscape and realistic foley SFX only..."
      },
      "subs": [
        { "from": 0.2, "to": 4.1, "vi": "Năm 79, 38 người biến mất sau một đêm." },
        { "from": 4.4, "to": 7.7, "vi": "Khách sạn Morvane bị niêm phong từ đêm đó." }
      ]
    }
  ]
}
```

---

## 6. 5 QUY TẮC VÀNG & DANH SÁCH ĐEN (BLACKLIST)

### 5 Quy tắc vàng
1. **Giữ mỏ neo bàn tay & chùm đèn pin xuyên suốt 5 cảnh**: Ánh sáng đèn pin dẫn mắt người xem vào đúng "chi tiết lệch nhịp".
2. **Sức mạnh của khoảng trống**: Khi đèn pin quét sang nơi vừa phát ra âm thanh, khung hình càng **trống rỗng tuyệt đối**, câu chuyện càng ám ảnh lâu.
3. **Mỗi tập là 1 không gian & 1 quốc gia riêng**: Thay đổi liên tục chất liệu (tuyết Alps, nhung đỏ Paris, bê tông ngầm Nhật, đá biển Scotland, sa mạc Namibia...) để kênh luôn mới mẻ.
4. **Cảnh 4 phải có 1 nhịp SFX thuần trong ngoặc** để VieNeu-TTS tự im lặng và nhường sân cho hiệu ứng âm thanh thật.
5. **Cảnh 5 kết thúc bằng "dư âm chưa có lời giải"**: Một cú twist 1 câu khiến người xem rùng mình nhớ mãi sau khi lướt qua.

### Danh sách đen (Tuyệt đối tránh)
- ❌ Không mở đầu 2 giây đầu bằng câu giới thiệu địa danh hiền lành hay lia đèn đứng im ngoài cổng suốt 3–4 giây.
- ❌ Không nhồi 2 chuyển động phức tạp cùng lúc trong 1 shot 10 giây (VD vừa ghế tự lắc vừa cửa tự đóng trong khung vừa whip-pan 360°) gây lỗi morphing AI.
- ❌ Không gãy mạch thời gian/đèn pin (nửa đêm ở Cảnh 1–4 mà đột ngột chuyển bình minh tắt đèn ở Cảnh 5 khi chưa có lý do twist lạc thời gian).
- ❌ Không chèn CTA công nghiệp kiểu *"Trả 500 triệu bạn dám vào không?"* hay *"Theo dõi kênh nhé!"* làm tụt không khí ma mị.
- ❌ Không dùng từ khóa ma quỷ / máu me / kinh dị rẻ tiền trong prompt (`blood`, `gore`, `corpse`, `skeleton`, `zombie`, `demon`, `monster`, `jumpscare`, `ghost`, `skull`, `rotting`) — kể cả ở dạng phủ định.
- ❌ Không dùng hiệu ứng HUD game, vạch pin giả, chữ chạy màn hình hay biển hiệu đọc được chữ (`zero HUD, zero readable text`).
- ❌ Không có cảnh người quay mặt lại nói chuyện hay giọng nói tiếng Anh/Việt do H3 tự sinh.
- ❌ Không viết `subs[]` nhanh gấp vượt `3.5 tiếng đọc thực tế/giây` hoặc nhồi 3 câu dài vào Cảnh 5.

---

## 7. CHECKLIST 9 ĐIỂM BẮT BUỘC TRƯỚC KHI XUẤT JSON MỚI

1. Kiểm tra `kich-ban/DIA_DIEM_MA_AM/DANH_SACH_DIA_DIEM_MA_AM_DA_DUNG.md` để **0% trùng địa điểm & cơ chế ám ảnh**.
2. Đủ **5 ảnh POV (`start_frame`, `remove_bg: false`)** và **5 cảnh `8-8-8-10-9s` (~43.54s < 45s)** (hoặc 4 cảnh `8-9-10-9s` ~37.0s), `workflow: "ref2va"`, `action_preset: "dialogue_fast"`.
3. **Hook 0–2s mạnh**: Cảnh 1 hành động mở cửa/bước vào ngay `0.0–2.5s` kèm âm thanh sắc nét `0.3–1.6s`; `subs[]` nhịp đầu ném thẳng con số/sự kiện gây sốc (cân nhắc cold-open SFX `0.5s` khi dựng hậu kỳ).
4. **Đồng bộ Hình ↔ Phụ đề (`Visual ↔ Sub Sync`)**: Mọi đạo cụ/chi tiết được kể trong `subs[]` (vali hành lý, bàn ăn, dấu chân một chiều...) bắt buộc xuất hiện rõ trong `gen_prompt` & `prompt.detail`.
5. **Anti-Morphing Cảnh 4 (Off-Screen Sound)**: Khóa khung ảnh gốc vào 1 chủ thể dị thường duy nhất; âm thanh biến cố thứ hai phát ngoài khung hình; chỉ xoay nhẹ 1 góc kiểm soát để xác nhận kết quả + có 1 nhịp đầu SFX thuần dạng `"(...!!)"` để VieNeu tự bỏ qua (`clean_caption_for_tts` trả về `""`).
6. **Liên tục Thời gian & Đèn pin (Continuity)**: Cảnh 5 giữ nguyên bối cảnh nửa đêm + thời tiết + đèn pin còn bật hơi rung (trừ trường hợp twist của tập là lạc mất thời gian — vẫn giữ đèn pin bật).
7. **0% thoại H3 & 0% ma quỷ/máu me**: Mọi prompt nhắc `<Picture 1>`, `prompt.sound` mở đầu bằng câu khóa cấm thoại, không ngoặc kép `"..."`, không từ khóa giọng nói, không từ khóa gore/monster.
8. **Định mức VieNeu-TTS (tính theo tiếng đọc thực tế)**: Mọi dòng `subs[]` giữ tốc độ **`<= 3.5 tiếng/giây`** (mục tiêu `2.8–3.3`), khoảng nghỉ `>= 0.25s`; **Cảnh 5 (`9s`) đúng 2 nhịp (Twist + In-Story Rewatch CTA, 0% câu tiền bạc/theo dõi công nghiệp), tổng `<= 25 tiếng đọc`, `to <= 8.5s`**.
9. `non_diegetic_music` tắt nhạc nền, UTF-8 hợp lệ, `h3_director.schema.validate_project` không lỗi cấu trúc / không cảnh báo.

---

## 8. MẪU LỆNH NHANH ĐỂ TẠO TẬP MỚI

> *"Hãy đọc kỹ `HUONG_DAN_TAO_JSON_DIA_DIEM_MA_AM.md` và `kich-ban/DIA_DIEM_MA_AM/DANH_SACH_DIA_DIEM_MA_AM_DA_DUNG.md`. Viết cho tôi Tập [số tập] khám phá [tên địa điểm / quốc gia / bối cảnh] theo đúng chuẩn 5 cảnh `8-8-8-10-9s`: hook sốc ngay 0–2s đầu, hành động mở ngay Cảnh 1, khớp 100% đạo cụ Hình ↔ Thoại, Cảnh 4 dùng âm thanh ngoài khung hình giảm tải AI chống morphing, Cảnh 5 giữ liền mạch nửa đêm & đèn pin bật + In-Story Rewatch CTA, 0% ma quỷ máu me, 0% thoại H3. Kiểm tra tốc độ đọc thực tế VieNeu-TTS trong `subs[]`, chạy `validate_project` không lỗi và cập nhật danh sách chống trùng lặp."*
