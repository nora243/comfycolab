# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — VIDEO CHỌN LỰA SIÊU THỰC ĐA CHỦ ĐỀ (MINIMAX H3 DIRECTOR)

Tài liệu này là **hướng dẫn chuẩn duy nhất** để bạn (hoặc gửi cho AI khác) thiết kế kịch bản JSON cho dòng video **Chọn Lựa Siêu Thực ("Bạn Chọn Cái Nào?" — Choice Showcase)** trên **MiniMax H3 Director** — **không giới hạn ở chọn căn phòng**, mà mở rộng ra mọi chủ đề giàu cảm xúc & kích thích tương tác bình luận cao nhất (ẩm thực đỉnh cao, phương tiện du hành, suối nước nóng/hồ bơi vô cực, nơi trú ẩn sinh tồn, góc làm việc/quán cà phê mơ ước, khung cảnh bình minh...).

---

## 1. TỔNG QUAN CƠ CHẾ `"template": "choice_showcase"`

- **Số lựa chọn mỗi tập**: **5 hoặc 6 lựa chọn** (nên xen kẽ 5 lựa chọn và 6 lựa chọn giữa các tập).
- **Thời lượng mỗi lựa chọn**: **Ngẫu nhiên trong dải `8–12 giây`** (`"duration_range": [8, 12]`), 2 lựa chọn liền kề không trùng thời lượng → tổng video dao động tự nhiên **~48–66 giây** (đúng khung vàng Shorts / TikTok / Reels, không bao giờ bị cố định một mốc thời gian).
- **Thuần I2V 1 ảnh đầu (`FIRST` frame)**:
  - Mỗi lựa chọn chỉ cần **1 ảnh gốc siêu thực 9:16** (`PICK_01_FIRST.png` → `PICK_06_FIRST.png`) do AI tự tạo (`"source": "auto"`) hoặc ảnh thật bạn chụp (`"source": "local"`).
  - **Không cần ảnh cuối (`LAST`)** → chạy nhanh gấp đôi và **0% lỗi morphing/biến dạng phi vật lý**, toàn bộ sức mạnh MiniMax H3 tập trung vào độ chân thực ánh sáng, chuyển động camera điện ảnh mượt mà và các chi tiết sống động (mưa rơi, tuyết bay, lửa bập bùng, hơi nước nóng bốc lên, sóng biển lăn tăn, cực quang chuyển động...).
- **Nhạc nền phù hợp từng lựa chọn & tự nhỏ dần cuối clip (`video_prompt.music` + `audio_fade_out_sec`)**:
  - Mỗi lựa chọn có một bản **nhạc nền không lời (instrumental)** khớp đúng không khí cảnh đó (VD: guitar/koto ấm áp cho bò Wagyu Nhật, đàn tranh/cello mùa đông cho lẩu Tứ Xuyên giữa tuyết, piano/ambient huyền ảo cho cực quang Bắc Cực...), đặt ở mức âm lượng dịu để tôn âm thanh môi trường thực tế.
  - **Kép 2 lớp fade-out cực mượt**: (1) Trong `video_prompt.music`, prompt yêu cầu MiniMax H3 tự kéo nhỏ dần (`smooth fade-out / decrescendo`) trong **1.5–2.0 giây cuối**; (2) Khi ghép video ở Tab 5/Tab 6, hệ thống **tự động áp dụng bộ lọc âm thanh raised-cosine fade-out (`audio_fade_out_sec: 1.8`)** ở cuối mỗi clip (kèm fade-in nhẹ `0.35s` đầu clip) để nhạc nền chắc chắn nhỏ dần êm ái trước khi chuyển sang lựa chọn kế tiếp, tuyệt đối không bị cắt cụt hay tiếng "tách".
- **Tiêu đề chọn lựa tự động phía trên video (`choice_hook` + `show_item_title: true`)**:
  - Khi ghép video ở Tab 5 hoặc chạy hàng loạt Tab 6, hệ thống tự động in 2 dòng sắc nét ở phía trên màn hình:
    - **Dòng 1 (`choice_hook`)**: Câu hỏi kích thích bình luận (VD: `Bạn chọn ngủ ở đâu đêm nay?`, `Bạn chọn bữa ăn nào?`, `Bạn chọn phương tiện nào đi vòng quanh thế giới?`).
    - **Dòng 2 (`items[].title`)**: Số thứ tự & tên lựa chọn (VD: `1. Phòng Ngủ Kính Dưới Đáy Đại Dương`).

---

## 2. NGUYÊN TẮC CHỌN Ý TƯỞNG HÚT KHÁN GIẢ VIỆT NAM (MỚI LẠ × GẦN GŨI)

> **Quy tắc vàng cho mọi tập mới**: Tránh các ý tưởng quá đời thường, nhạt hoặc đã quá quen thuộc (như bữa sáng thông thường, quán cà phê bình thường, nhà vườn cơ bản). Thay vào đó, hãy dùng **công thức Gần gũi (Việt Nam) × Độc lạ / Siêu thực / Kịch tính** để dừng lướt trong 0.5 giây và khiến khán giả Việt tranh luận mạnh trong bình luận:

| STT | Hệ chủ đề dễ viral | Ví dụ câu hỏi `choice_hook` | Điểm ăn tiền thị giác & kích thích bình luận |
|---:|---|---|---|
| **1** | **Cánh cửa thần kỳ / Xuyên không Việt Nam** | `Bạn chọn bước qua cánh cửa nào?` | Từ phòng ngủ Việt Nam quen thuộc mở thẳng ra đáy Vịnh Hạ Long thủy tinh, Sài Gòn 2099 đêm mưa, Hang Sơn Đoòng đom đóm, Cố đô Huế dưới trăng... |
| **2** | **Sinh vật cực hiếm nuôi ngay trong nhà Việt** | `Chọn 1 sinh vật cực hiếm nuôi trong nhà?` | Tương phản cực hút mắt: rồng vàng mini đậu trên tách trà gốm Bát Tràng, gấu trúc đỏ ôm quả măng cụt trên sân gạch, hổ trắng ngủ trên sập gỗ... |
| **3** | **Thử thách ở 1 mình 7 ngày nhận 1 tỷ** | `Ở 1 mình 7 ngày nhận 1 tỷ — chọn nơi nào?` | Vừa đẹp mãn nhãn vừa hơi rợn/kích thích tranh luận: phòng kính treo giữa Hang Sơn Đoòng, đỉnh hải đăng giữa biển bão đêm, phòng ngủ dưới đáy hồ bơi trong suốt... |
| **4** | **Siêu năng lực / Báu vật / Căn phòng bí mật** | `Chỉ được chọn 1 báu vật / căn phòng bí mật?` | Mở cánh cửa ẩn dưới gầm cầu thang, viên ngọc thời tiết, khoang tàu ngầm riêng dưới biển... |
| **5** | **Không gian giải trí / Nơi trú ẩn cực phẩm** | `Nếu tận thế, bạn chọn trú ẩn ở đâu?` / `Bạn chọn căn phòng giải trí nào?` | Hầm ngầm vườn thủy canh, phòng tường bể cá thủy sinh khổng lồ, sân thượng chiếu phim bên bể bơi... |
| **6** | **Phương tiện du hành & Kỳ quan thiên nhiên** | `Bạn chọn phương tiện nào đi 1 tháng?` / `Bạn chọn mở rèm đón bình minh ở đâu?` | Góc nhìn POV nhập vai bước vào khung cảnh hùng vĩ hiếm thấy ngoài đời thật. |
| **7** | **Ẩm thực cực phẩm & Bữa tiệc xa hoa hiếm thấy** | `Bạn chọn bữa tối nào đêm nay?` / `Bạn chọn món tráng miệng nào?` | Tận dụng cảnh quay cận cảnh siêu thực kích thích vị giác (khói nóng, phô mai/sô-cô-la chảy, than hoa rực hồng). |

---

## 3. BẢNG QUY ĐỔI THỜI LƯỢNG CHUẨN MINIMAX H3 (`8–12s`) & 3 NHỊP ĐIỆN ẢNH

MiniMax H3 căn khung hình theo lưới `17k + 5` ở `24fps`. Mỗi tập 5–6 lựa chọn **bắt buộc dùng thời lượng ngẫu nhiên trong dải `8–12s`**, 2 cảnh liền kề **không cùng thời lượng**, và chia `video_prompt.motion` + `video_prompt.sound` theo đúng 3 nhịp mượt mà dưới đây:

| `duration` (JSON) | Khung hình H3 | Thời lượng thực (`actual_sec`) | Nhịp 1: Mở cảnh (`0.00s → T1`) | Nhịp 2: Đẩy máy sâu (`T1 → T2`) | Nhịp 3: Kết cảnh (`T2 → End`) | Mốc nhỏ dần nhạc nền (`Fade-out`) |
|---:|---:|---:|---|---|---|---|
| **8** | `192f` | `8.00s` | `0.00s → 2.70s` | `2.70s → 5.75s` | `5.75s → 8.00s` | `6.40s → 8.00s` (`1.6s`) |
| **9** | `226f` | `9.42s` | `0.00s → 3.20s` | `3.20s → 6.80s` | `6.80s → 9.42s` | `7.70s → 9.42s` (`1.7s`) |
| **10** | `243f` | `10.12s` | `0.00s → 3.45s` | `3.45s → 7.30s` | `7.30s → 10.12s` | `8.30s → 10.12s` (`1.8s`) |
| **11** | `277f` | `11.54s` | `0.00s → 3.90s` | `3.90s → 8.30s` | `8.30s → 11.54s` | `9.60s → 11.54s` (`1.9s`) |
| **12** | `294f` | `12.25s` | `0.00s → 4.15s` | `4.15s → 8.80s` | `8.80s → 12.25s` | `10.25s → 12.25s` (`2.0s`) |

---

## 4. CẤU TRÚC JSON CHUẨN (`"template": "choice_showcase"`)

```json
{
  "template": "choice_showcase",
  "project": {
    "id": "chon_lua_01_noi_o_trong_mo",
    "title": "Video Chọn Lựa - Tập 01: Bạn Chọn Sống Ở Đâu 1 Năm? (6 Lựa Chọn)",
    "choice_hook": "Bạn chọn sống ở đâu suốt 1 năm?",
    "aspect_ratio": "9:16",
    "default_preset": "asmr_fast",
    "duration_range": [8, 12],
    "show_item_title": true,
    "audio_fade_out_sec": 1.8,
    "audio_fade_in_sec": 0.35,
    "style": "Ultra-photorealistic cinematic 8K live-action showcase video, filmed on ARRI Alexa LF 24mm lens, authentic architectural and real-world materials, dramatic warm-versus-cool lighting contrast, slow hypnotic steady camera glide, rich living environmental micro-motion, immersive binaural ambient soundscape paired with tailored soft instrumental music that fades out smoothly at the end of each clip, zero people blocking frame, zero on-screen text.",
    "non_diegetic_music": "Tailored soft instrumental background music matching each scene mood at gentle volume (no lyrics), fading in softly at 0.00s and fading out smoothly during the final 1.8 seconds."
  },
  "items": [
    {
      "id": "PICK_01",
      "title": "1. Phòng Ngủ Kính Dưới Đáy Đại Dương",
      "duration": 10,
      "quality_preset": "asmr_fast",
      "choice_spec": {
        "scene_name": "underwater curved glass-dome luxury bedroom suite",
        "setting": "deep turquoise tropical coral reef seabed with schools of glowing reef fish",
        "camera_move": "ultra-smooth slow steady forward dolly-in glide toward the curved acrylic ocean dome",
        "living_details": "caustic water-light ripples dancing across linen bedding, tropical fish and a graceful manta ray gliding slowly past the glass overhead",
        "lighting_mood": "warm amber bedside lamps contrasting with luminous deep turquoise underwater sunlight beams",
        "music_mood": "ethereal underwater ambient harp, warm crystalline pads, and gentle slow piano echoes"
      },
      "first_frame": {
        "source": "auto",
        "file": "PICK_01_PHONG_NGU_DAY_BIEN_FIRST.png",
        "gen_prompt": "..."
      },
      "video_prompt": {
        "motion": "[Shot 1] ...",
        "sound": "...",
        "music": "Soft ethereal underwater ambient music with shimmering warm pads, delicate harp arpeggios, and gentle reverberant piano notes at low supportive volume (no vocals, no lyrics); fades in gently from 0.00s, flows dreamlike beneath the muted ocean hush, and fades out smoothly in a gentle decrescendo from 8.30s to quiet silence by 10.12s to prepare a seamless transition to the next choice."
      }
    }
  ]
}
```

### Ý nghĩa các trường quan trọng trong `project`
| Trường | Bắt buộc | Mặc định | Ghi chú |
|---|---|---|---|
| `template` (root) | Có | — | Đặt `"choice_showcase"` để hệ thống tự nhận diện luồng Chọn Lựa 1 ảnh đầu. |
| `project.choice_hook` | Khuyến nghị | `""` | Câu hỏi chọn lựa hiển thị ở dòng 1 phía trên video (VD: `"Bạn chọn bữa tối nào đêm nay?"`). |
| `project.show_item_title` | Khuyến nghị | `true` | Mặc định `true` với `choice_showcase`, tự ghép `choice_hook` + `items[].title` làm tiêu đề phía trên video khi xuất. |
| `project.audio_fade_out_sec` | Khuyến nghị | `1.8` | Thời lượng làm nhỏ dần âm thanh/nhạc nền mượt mà (S-curve) ở cuối mỗi clip khi ghép video ở Tab 5 & Tab 6 (`0` = tắt). |
| `project.audio_fade_in_sec` | Tùy chọn | `0.35` | Thời lượng vào nhạc êm ở đầu mỗi clip (chống tiếng tách khi chuyển cảnh). |
| `project.duration_range` | Khuyến nghị | `[8, 12]` | Dải thời lượng ngẫu nhiên 8–12 giây cho từng lựa chọn. |
| `project.default_preset` | Khuyến nghị | `"asmr_fast"` | `"asmr_fast"` (6 bước nhanh & mượt) hoặc `"asmr_realistic"` (20 bước nếu muốn chi tiết siêu cao). |
| `items[]` | Có | — | **5 hoặc 6 lựa chọn**, đánh mã `PICK_01` → `PICK_05` hoặc `PICK_06`. Tên `title` luôn có số thứ tự `1. ...` → `6. ...`. |

---

## 5. BÍ QUYẾT VIẾT PROMPT ĐẸP, CHÂN THỰC & TẠO "WOW FACTOR" TRONG 0.5 GIÂY

### A. Quy tắc viết `first_frame.gen_prompt` (Tiếng Anh)
1. **Góc máy nhập vai POV 9:16 dọc**:
   - Dùng `Ultra-photorealistic vertical 9:16 editorial architectural/culinary/travel photograph, shot on Hasselblad X2D / Sony A7R V 24mm wide-angle lens, f/2.8, eye-level immersive first-person POV`.
   - Khung hình dọc phải tận dụng chiều cao cực tốt (vòm kính cao, bầu trời cực quang phía trên, làn khói bay cao, thác nước đổ dọc, vách đá dựng đứng...).
2. **Bố cục 3 lớp có chiều sâu thật**:
   - **Tiền cảnh (Foreground)**: chi tiết cận chạm được (mép chăn len dệt tay, mặt bàn gỗ sồi ướt nước, vô lăng da khâu tay, mép bồn đá tuyết phủ, đũa tre/bát gốm...).
   - **Trung cảnh (Hero Centerpiece)**: nhân vật chính của lựa chọn (chiếc giường ấm, nồi lẩu sôi, chảo bò Wagyu cháy cạnh, khoang tàu kính, hồ bơi vô cực...).
   - **Hậu cảnh hùng vĩ (Dramatic Vista)**: cảnh sắc gây choáng ngợp phía sau (bão tuyết rực cực quang, rạn san hô dưới biển, hẻm núi băng Iceland, thác nước rừng nhiệt đới, hoàng hôn Tokyo...).
3. **Tương phản ánh sáng Ấm ↔ Lạnh chuẩn điện ảnh**:
   - Kết hợp nguồn sáng ấm thật (`warm crackling fireplace glow`, `soft 2700K amber table lamps`, `glowing binchotan charcoal embers`) với không gian lạnh/sâu bên ngoài (`deep twilight cobalt snow`, `bioluminescent ocean cyan`, `moody rainy slate-blue mist`).
4. **Chi tiết vật liệu đời thực (anti-CGI)**:
   - Mô tả các khuyết điểm đẹp mắt của đời thật: `micro-condensation droplets on cold glass`, `natural wood knots and grain`, `real cloth wrinkles`, `glistening fat marbling and sear crust`, `wet reflective dark basalt stone`, `subtle authentic optical lens depth and natural film grain`.
   - **TUYỆT ĐỐI KHÔNG** dùng từ khóa 3D/CGI/Unreal Engine/illustration/cartoon/fantasy painting.
5. **Chừa khoảng thoáng phía trên cùng (Top Safe Area)**:
   - Không đặt chi tiết quan trọng nhất sát mép đỉnh trên cùng để khi bật tiêu đề 2 dòng phía trên (`choice_hook` + `1. Tên lựa chọn`), chữ nổi bật mà không che chủ thể chính.
6. **Cấm chữ, cấm logo, cấm người chắn mặt**:
   - Kết thúc luôn có: `zero people in frame, no readable text, no logos, no UI, no watermarks`.

### B. Quy tắc viết `video_prompt.motion` (Tiếng Anh)
- Bắt đầu bằng `[Shot 1] Ultra-photorealistic cinematic live-action showcase video starting seamlessly from Picture 1 at 0.00s, filmed on an ARRI Alexa LF cinema camera with smooth motorized gimbal stabilization, single continuous unbroken take, no cuts, no morphing, zero people, zero on-screen text.`
- **1 động tác camera duy nhất siêu êm**:
  - `ultra-smooth slow steady forward dolly-in` (tiến chậm nhập vai vào khung cảnh), hoặc
  - `gentle hypnotic slow lateral parallax glide` (lướt ngang nhẹ tạo chiều sâu 3D), hoặc
  - `slow graceful upward tilt revealing towering sky/canopy` (nghiêng máy lên khoe chiều cao).
- **2–4 chuyển động sống động tự nhiên liên tục**:
  - Mưa rơi trượt vệt trên kính, bông tuyết rơi nhẹ trong ánh đèn, hơi nước nóng cuộn lên chậm rãi, ánh lửa lò sưởi nhấp nháy hắt lên gỗ, mặt nước lăn tăn phản sáng, cá bơi chậm rãi, rèm vải khẽ bay, dầu sôi lăn tăn trên chảo gang...
- Chia **đúng 3 mốc thời gian** khớp Bảng Mục 3 theo `duration` của từng lựa chọn (`0.00s → T1 → T2 → End`).

### C. Quy tắc viết `video_prompt.sound` & `video_prompt.music` (Tiếng Anh)
1. **`video_prompt.sound` (Âm thanh môi trường thực tế)**:
   - Mô tả **âm thanh không gian sống động cận cảnh (immersive close-mic diegetic ambient soundscape)** đồng bộ 3 nhịp, không giọng nói:
     - VD phòng ngủ bão tuyết: tiếng gió rít trầm ấm bên ngoài kính dày + tiếng củi cháy lách tách trong lò sưởi.
     - VD ẩm thực: tiếng thịt bò Wagyu áp chảo xèo xèo giòn rụm + tiếng nước lẩu sôi lăn tăn béo ngậy.
     - VD tàu hỏa/xe camper: tiếng nhịp bánh tàu lăn đều êm ái + tiếng mưa gõ lộp bộp trên nóc kính.
   - Kết thúc bằng: `Immersive photorealistic ambient soundscape layered naturally with gentle background music; zero voices.`
2. **`video_prompt.music` (Nhạc nền không lời phù hợp từng lựa chọn & nhỏ dần ở cuối clip)**:
   - **Mỗi lựa chọn có 1 phong cách nhạc cụ không lời (no vocals, no lyrics)** phù hợp đúng bản sắc văn hóa & cảm xúc cảnh đó, giữ ở mức âm lượng dịu nhẹ (`low supportive ambient volume`) để không lấn át tiếng xèo xèo / mưa rơi / sóng biển:
     - *Nhật Bản / Omakase / Onsen*: `delicate koto harmonics, warm lo-fi jazz acoustic guitar, or serene shakuhachi flute & felt piano`
     - *Trung Hoa / Lẩu đêm tuyết*: `cozy winter guzheng plucking and warm resonant cello strings`
     - *Ý / Địa Trung Hải / Hoàng hôn biển*: `warm nylon-string Mediterranean acoustic guitar, gentle mandolin or sunset Rhodes chords`
     - *Bắc Âu / Cực quang / Tàu Alps / Trực thăng Na Uy*: `expansive cinematic Nordic piano, lush warm atmospheric cello & shimmering strings`
     - *Việt Nam / Phở sáng sớm*: `gentle warm acoustic fingerstyle guitar with soft nostalgic bamboo flute harmonics`
     - *Sa mạc / Hang động phát sáng*: `dreamy ethereal ambient harp, warm desert oud resonance, and slow atmospheric pads`
   - **BẮT BUỘC ghi rõ mốc nhỏ dần ở cuối clip** theo Bảng Mục 3:
     `fades in gently from 0.00s, plays warmly underneath the ambient soundscape, and fades out smoothly in a gentle decrescendo from <T_fade>s down to quiet silence by <End>s to prepare a seamless transition to the next choice.`

---

## 6. DANH SÁCH ĐEN (BLACKLIST — TUYỆT ĐỐI TRÁNH)

- ❌ Tuyệt đối KHÔNG viết prompt mang phong cách `3D render, Unreal Engine, octane, CGI, anime, fantasy painting` (làm ảnh bị giả nhựa, mất độ chân thực).
- ❌ Tuyệt đối KHÔNG đưa gương mặt người/tay người gần ống kính (dễ lỗi giải phẫu và phá vỡ cảm giác nhập vai POV).
- ❌ Tuyệt đối KHÔNG yêu cầu chuyển cảnh cắt ghép (`cut to`, `fade to`, `transition to another room`) trong cùng 1 lựa chọn — mỗi lựa chọn là 1 cú máy liền mạch duy nhất.
- ❌ Tuyệt đối KHÔNG để chữ, số thứ tự `1, 2, 3`, logo thương hiệu hay đồng hồ chữ số nằm trong `gen_prompt` / `motion` (tiêu đề & số thứ tự đã có hệ thống Tab 5/Tab 6 render sạch sắc nét).
- ❌ Tuyệt đối KHÔNG dùng thời lượng giống nhau cho toàn bộ 5–6 lựa chọn — luôn random `8–12s` và không lặp 2 cảnh liền kề.
- ❌ Tuyệt đối KHÔNG chỉ lặp đi lặp lại chủ đề "căn phòng" — luôn xen kẽ nhiều chủ đề (nơi ở, ẩm thực, phương tiện, hồ bơi/onsen, góc làm việc/quán cà phê, khung cảnh bình minh...).

---

## 7. VÍ DỤ JSON HOÀN CHỈNH (2 LỰA CHỌN: 1 ẢNH THẬT `local` + 1 AI TỰ TẠO `auto`)

```json
{
  "template": "choice_showcase",
  "project": {
    "id": "chon_lua_demo_2_picks",
    "title": "Video Chọn Lựa - Demo Local & Auto",
    "choice_hook": "Bạn chọn ngồi uống cà phê ở đâu sáng nay?",
    "aspect_ratio": "9:16",
    "default_preset": "asmr_fast",
    "duration_range": [8, 12],
    "show_item_title": true,
    "audio_fade_out_sec": 1.8,
    "audio_fade_in_sec": 0.35
  },
  "items": [
    {
      "id": "PICK_01",
      "title": "1. Quán Cà Phê Ven Biển (Ảnh Thật)",
      "duration": 9,
      "quality_preset": "asmr_fast",
      "choice_spec": {
        "scene_name": "sunlit coastal terrace espresso table overlooking turquoise sea",
        "setting": "cliffside stone balcony with ocean breeze and warm morning sun",
        "camera_move": "ultra-smooth slow steady forward dolly-in toward the steaming espresso cup and ocean horizon",
        "living_details": "delicate steam curling upward from the ceramic coffee cup, gentle sparkling waves rolling below, linen tablecloth fluttering softly",
        "lighting_mood": "crisp golden-hour Mediterranean morning sunlight with natural lens warmth",
        "music_mood": "breezy sunlit Mediterranean nylon-string acoustic guitar and warm morning jazz chords"
      },
      "first_frame": {
        "source": "local",
        "file": "my_coastal_cafe_photo.jpg",
        "crop_to_aspect": true
      },
      "video_prompt": {
        "sound": "0.00s-3.20s: soft rhythmic ocean waves rolling against distant coastal cliffs with a gentle warm morning sea breeze. 3.20s-6.80s: delicate ambient coastal air, faint distant seabird calls, and crisp calm balcony serenity. 6.80s-9.42s: peaceful steady surf hush fading gently into sunlit stillness. Immersive photorealistic ambient soundscape layered naturally with gentle background music; zero voices."
      }
    },
    {
      "id": "PICK_02",
      "title": "2. Nhà Kính Rừng Thông Mưa Rơi",
      "duration": 11,
      "quality_preset": "asmr_fast",
      "first_frame": {
        "source": "auto",
        "file": "PICK_DEMO_02_NHA_KINH_MUA_FIRST.png",
        "gen_prompt": "Ultra-photorealistic vertical 9:16 architectural editorial photograph, shot on Hasselblad X2D 24mm lens f/2.8, eye-level first-person POV inside a cozy vintage black-iron glass conservatory cafe tucked deep inside a misty evergreen pine forest during steady rainfall. Foreground: a rustic dark walnut wooden table with a steaming handmade stoneware latte mug, open linen-bound book (blank pages, no text), and glowing warm amber brass lamp. Midground and towering glass ceiling: rain streaks and glistening droplets covering tall glass panes framing lush wet dark-green ferns and towering fog-shrouded pine trees outside. Rich warm tungsten interior glow contrasting against moody cool slate-blue rainy forest light, authentic wet reflections and natural film grain, ample clean misty upper sky area, zero people in frame, no readable text, no logos, no watermarks."
      },
      "video_prompt": {
        "motion": "[Shot 1] Ultra-photorealistic cinematic live-action showcase video starting seamlessly from Picture 1 at 0.00s, filmed on an ARRI Alexa LF cinema camera with smooth motorized gimbal stabilization, single continuous unbroken take, no cuts, no morphing, zero people, zero on-screen text. From 0.00s to 3.90s, the camera glides in an ultra-smooth slow steady forward dolly-in past the rustic walnut table as delicate curls of warm steam rise lazily from the stoneware latte mug and steady raindrops trickle down the towering black-iron glass roof panes. From 3.90s to 8.30s, the gentle continuous forward glide deepens parallax between the glowing amber brass lamp, wet emerald ferns, and mist drifting silently between tall rain-soaked pine trunks beyond the glass. From 8.30s to 11.54s, the camera settles smoothly into an enveloping cozy hero view of the rain-washed glass conservatory as raindrops continue tapping steadily across the glass panes to the final frame.",
        "sound": "0.00s-3.90s: soothing close-mic stereo rainfall pattering steadily onto glass conservatory roof panels with deep cozy indoor acoustic warmth. 3.90s-8.30s: rich layered rain showers sliding down window glass mixed with soft distant pine-forest wind rustling through wet needles. 8.30s-11.54s: steady hypnotic rainfall hush and tranquil cozy cafe ambience holding cleanly to the end. Immersive photorealistic ambient soundscape layered naturally with gentle background music; zero voices.",
        "music": "Cozy rainy-day soft felt piano and warm muffled Rhodes electric piano chords at low intimate volume (no vocals, no lyrics); fades in gently from 0.00s, blends warmly beneath the glass rainfall, and fades out smoothly in a gentle decrescendo from 9.60s down to quiet silence by 11.54s to prepare a seamless transition to the next choice."
      }
    }
  ]
}
```

> **Lưu ý**: Nếu dùng ảnh thật (`source: "local"`) như `PICK_01` và bỏ trống `video_prompt.motion`, engine của **MiniMax H3 Director** sẽ tự động tổng hợp prompt chuyển động điện ảnh chuẩn 3 nhịp từ `choice_spec`!

---

## 8. CÁCH CHẠY TRÊN MINIMAX H3 DIRECTOR

1. Mở MiniMax H3 Director → **Tab 1 (Nhập kịch bản)**: chọn file JSON trong `kich-ban/CHON_LUA/`.
   - Hệ thống tự nhận diện `[Video Chọn Lựa]`, tự bật sẵn **`Hiển thị tiêu đề phía trên video`** (`show_item_title: true`), nạp đúng 5–6 ảnh `FIRST` và 5–6 cảnh I2V (`8–12s`).
2. **Chạy 1-click nhiều tập ở Tab 6 (Sản xuất hàng loạt)**:
   - Chọn các file JSON trong `kich-ban/CHON_LUA/`.
   - Tích **Ghép video hoàn chỉnh** (hệ thống tự đọc `show_item_title: true` và `choice_hook` từ JSON để in 2 dòng tiêu đề chọn lựa siêu nét ở phía trên từng tập!).
   - Bấm **Chạy hàng loạt**.
3. **Chạy từng tập thủ công**:
   - **Tab 2 (Ảnh tham chiếu)**: Sinh 5–6 ảnh gốc `FIRST` siêu thực.
   - **Tab 3 (Tạo video H3)**: Kiểm tra từng cảnh, có thể đổi preset sang `asmr_realistic` (20 bước) nếu muốn độ chân thực tối đa → Bấm **Chạy tất cả**.
   - **Tab 5 (Hậu kỳ & Ghép video)**: Xem trước khung hình kèm 2 dòng tiêu đề phía trên (`choice_hook` + `1. Tên lựa chọn`), chỉnh cỡ chữ/màu nếu thích → Bấm **Ghép video hoàn chỉnh**.

---

## 9. CHECKLIST 10 ĐIỂM TRƯỚC KHI XUẤT FILE JSON MỚI

1. `"template": "choice_showcase"` ở cấp gốc JSON, có `"choice_hook"` ngắn gọn hấp dẫn và `"show_item_title": true`.
2. Đọc file chống trùng `kich-ban/CHON_LUA/DANH_SACH_CHON_LUA_DA_DUNG.md` để **0% trùng lặp** ý tưởng & tên file.
3. Mỗi tập gồm **5 hoặc 6 lựa chọn** (`PICK_01` → `PICK_05` hoặc `PICK_06`), `title` đánh số `1. ...` → `6. ...`.
4. `project.duration_range` là `[8, 12]`, thời lượng các cảnh trong tập ngẫu nhiên từ `8` đến `12`, **không lặp 2 cảnh liền kề**, phủ ít nhất 4–5 mức khác nhau.
5. Mốc giây 3 nhịp trong `video_prompt.motion` và `video_prompt.sound` khớp chính xác Bảng Mục 3 theo `duration` của từng lựa chọn.
6. Chỉ dùng `first_frame` (không tạo `last_frame` thừa), tên file ảnh duy nhất theo quy ước `CHON_TXX_0Y_..._FIRST.png`.
7. `first_frame.gen_prompt` tả cực kỹ máy ảnh thật, ánh sáng tương phản ấm-lạnh, bố cục 3 lớp, chất liệu đời thật, chừa vùng thoáng phía trên cho tiêu đề, không CGI/3D, không người, không chữ/logo.
8. `video_prompt.motion` bắt đầu bằng `[Shot 1]`, 1 cú máy liền mạch siêu êm + 2–4 chuyển động sống động tự nhiên, không cắt cảnh, không morphing.
9. `video_prompt.sound` dùng âm thanh không gian chân thực cận cảnh đồng bộ 3 nhịp (không giọng nói), kết hợp `video_prompt.music` mô tả **nhạc nền không lời khớp đúng không khí cảnh và có mốc nhỏ dần (`fade-out`) ở 1.5–2.0 giây cuối**, cùng `"audio_fade_out_sec": 1.8` trong `project`.
10. JSON hợp lệ UTF-8, mở trực tiếp bằng MiniMax H3 Director không lỗi, không cảnh báo.

---

## 10. 3 MẪU LỆNH NHANH ĐỂ NHỜ AI VIẾT TẬP MỚI

### Mẫu A — Tạo tập mới theo chủ đề bất kỳ (5 hoặc 6 lựa chọn)
> *"Hãy đọc kỹ `HUONG_DAN_TAO_JSON_CHON_LUA.md` và danh sách chống trùng `kich-ban/CHON_LUA/DANH_SACH_CHON_LUA_DA_DUNG.md`. Viết cho tôi Tập [số tập] chủ đề [Ẩm thực / Phương tiện du hành / Hồ bơi & Suối nước nóng / Góc làm việc & Quán cà phê / Nơi trú ẩn sinh tồn / Khung cảnh sáng thức dậy], gồm [5 hoặc 6] lựa chọn siêu thực, ấn tượng mạnh, thời lượng random `8–12s` không trùng 2 cảnh liền kề, có `choice_hook` hấp dẫn, `show_item_title: true`, và cập nhật bảng chống trùng."*

### Mẫu B — Tạo loạt 3 tập thuộc 3 chủ đề khác hẳn nhau
> *"Hãy đọc `HUONG_DAN_TAO_JSON_CHON_LUA.md` và `DANH_SACH_CHON_LUA_DA_DUNG.md`. Viết tiếp 3 tập Video Chọn Lựa thuộc 3 chủ đề hoàn toàn khác nhau (xen kẽ 5 và 6 lựa chọn/tập, thời lượng random `8–12s`/lựa chọn), hình ảnh cực đẹp và chân thực như phim điện ảnh, không trùng bất kỳ lựa chọn nào đã dùng, rồi cập nhật bảng chống trùng."*

### Mẫu C — Tạo tập từ ảnh thật bạn tự chọn (`source: "local"`)
> *"Hãy đọc `HUONG_DAN_TAO_JSON_CHON_LUA.md`. Tôi có 5 ảnh chụp thật siêu đẹp: [liệt kê tên file + tên địa điểm/món ăn]. Hãy tạo file JSON `"template": "choice_showcase"` với `first_frame.source = "local"`, `duration_range: [8, 12]`, `choice_hook` cuốn hút và viết `video_prompt.motion` + `sound` chân thực cho từng ảnh."*
