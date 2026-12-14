# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — LASER TẨY RỈ SÉT ASMR (MINIMAX H3 DIRECTOR)

Tài liệu này là **hướng dẫn chuẩn duy nhất** để bạn (hoặc gửi cho AI khác) tạo file kịch bản JSON cho dòng video **ASMR Laser Tẩy Rỉ Sét / Phục Chế Bề Mặt** theo **Mô hình A**:
- **1 clip (ngẫu nhiên 7–13 giây/vật thể) = tẩy sạch hoàn toàn 1 vật thể** từ 100% rỉ sét/xỉn mốc/bám cặn sang 100% sáng bóng như mới.
- Chỉ cần nạp file JSON vào **MiniMax H3 Director**, hệ thống tự nhận diện `"template": "laser_cleaning"` và tự động chạy toàn bộ dây chuyền:
  1. Tạo ảnh `FIRST` (vật thể bị rỉ sét/oxy hóa/bám bẩn) — **hoặc dùng ảnh thật bạn tự chụp** (`source: "local"`).
  2. (Tùy chọn 1-click) Tạo ảnh `LAST` (chính vật thể đó đã được tẩy sạch 100% bằng Qwen Image Edit dựa trên ảnh `FIRST`, giữ nguyên 100% góc máy, vị trí, hình dáng).
  3. Chạy MiniMax H3 tạo video ASMR tia laser quét từ trên xuống dưới kèm tia lửa vi điểm, khói mỏng và âm thanh xung laser `bzzzz-zzzz` chân thực.
  4. (Tùy chọn) Ghép 15 cảnh thành 1 video tổng hợp dài ~2.5 phút kèm **tiêu đề tên vật phẩm ở phía trên video** (tự động lược tiền tố `"Tẩy Rỉ Sét "`, ví dụ hiển thị gọn: `Đồng Xu Vàng Cổ Đại`).

---

## 1. TẠI SAO LASER TẨY RỈ SÉT CỰC KỲ ÍT LỖI TRÊN MINIMAX H3?

Khác với dạng cắt đôi vật thể (vật bị chia tách và dễ lỗi hình học/xoay 90°), **Laser Tẩy Rỉ Sét** tận dụng đúng điểm mạnh nhất của AI Video:
- **Vật thể đứng yên 100% tại chỗ** từ giây đầu đến giây cuối — không xoay, không trượt, không biến dạng khung xương.
- **Không có bàn tay người và không có súng cầm tay trong khung hình** — chỉ có **1 đường tia laser quét ngang mảnh, chói trắng-xanh lam (horizontal white-cyan raster scan line)** chiếu từ ngoài khung hình phía trên quét đều từ đỉnh xuống đáy.
- **Chạy mượt ở cả 2 chế độ**:
  - **Mặc định Chỉ dùng Ảnh đầu (`use_last_frame: false`)**: Nhanh, tiết kiệm 50% bước tạo ảnh, vật lý tự nhiên.
  - **Chế độ Ảnh đầu + Ảnh cuối (`use_last_frame: true`)**: Vì vật thể đứng yên 100%, ghép First → Last trên dòng Laser **cực kỳ chuẩn xác**, đảm bảo giây cuối sạch bóng 100% đúng ý đồ mà hầu như không bao giờ bị lỗi phi vật lý! Bạn có thể bật/tắt 1 click trong Tab 3 hoặc Tab 6 bất cứ lúc nào.

---

## 2. CẤU TRÚC JSON CHUẨN (`"template": "laser_cleaning"`)

Hệ thống nhận diện tự động khi root JSON có `"template": "laser_cleaning"` và danh sách `"items"`.

```json
{
  "template": "laser_cleaning",
  "project": {
    "id": "laser_tay_ri_set_01",
    "title": "Laser Tẩy Rỉ Sét ASMR - Tập 01 (15 Vật Thể Cổ & Cơ Khí)",
    "aspect_ratio": "9:16",
    "default_preset": "asmr_fast",
    "duration_range": [7, 13],
    "use_last_frame": false,
    "show_item_title": true,
    "style": "Hyper-realistic macro industrial laser rust-cleaning ASMR footage, locked static tripod camera, stationary corroded object on dark workshop workbench, razor-thin horizontal white-cyan raster laser beam sweeping top to bottom, pinpoint vaporization sparks and pale rising smoke wisps, close-mic pulsed laser buzz audio only, zero hands, zero handheld gun in frame, no music.",
    "non_diegetic_music": "N/A"
  },
  "items": [
    {
      "id": "CLEAN_01",
      "title": "Tẩy Rỉ Sét Đồng Xu Vàng Cổ Đại",
      "duration": 9,
      "quality_preset": "asmr_fast",
      "cleaning_spec": {
        "object_name": "antique embossed gold coin",
        "contamination": "thick green verdigris patina, dark soil crust, and mottled tarnish",
        "clean_surface": "gleaming lustrous brushed antique gold with razor-sharp raised relief engravings",
        "laser_beam": "razor-thin horizontal pulsating bright white-cyan industrial cleaning laser scan line",
        "physics": "micro pinpoint golden-white sparks dancing along the horizontal scan line and thin pale wisps of vaporized oxide smoke drifting upward"
      },
      "first_frame": {
        "source": "auto",
        "file": "LASER_01_DONG_XU_CO_FIRST.png",
        "gen_prompt": "..."
      },
      "last_frame": {
        "source": "auto",
        "file": "LASER_01_DONG_XU_CO_LAST.png",
        "edit_prompt": "..."
      },
      "video_prompt": {
        "motion": "[Shot 1] ...",
        "sound": "...",
        "music": "N/A"
      }
    }
  ]
}
```

### Ý nghĩa các trường trong `project`
| Trường | Bắt buộc | Mặc định | Ghi chú |
|---|---|---|---|
| `id` | Có | Tên file | Chữ thường, số, gạch dưới (VD: `laser_tay_ri_set_01`). |
| `title` | Có | `id` | Tên dự án hiển thị trên GUI. |
| `aspect_ratio` | Khuyến nghị | `"9:16"` | `"9:16"` cho Shorts/TikTok/Reels, `"16:9"` cho YouTube ngang. |
| `default_preset` | Khuyến nghị | `"asmr_fast"` | `"asmr_fast"` (6 bước, nhanh & nét), hoặc `"asmr_realistic"` (chi tiết hơn). |
| `duration_range` | Khuyến nghị | `[7, 13]` | Dải thời lượng ngẫu nhiên (giây) cho từng cảnh. Dùng `[7, 13]` cho Laser để mỗi món đủ thời gian quét sạch từ đỉnh xuống đáy mà tổng thời lượng video không cố định (tránh bị đánh spam). |
| `use_last_frame` | Tùy chọn | `false` | `false` = chỉ dùng First Frame (nhanh); `true` = bật First+Last Frame cho toàn tập (rất hợp với Laser khi muốn khóa 100% bề mặt sạch ở giây cuối). Có thể ghi đè riêng từng món trong `items[]` bằng `"use_last_frame": true/false`. |
| `show_item_title` | Tùy chọn | `false` | `true` = khi ghép video ở Tab 5/Tab 6 sẽ tự in tên vật phẩm ở phía trên màn hình (tự động cắt tiền tố `"Tẩy Rỉ Sét "`, `"Bắn Laser "`...). |
| `non_diegetic_music` | Khuyến nghị | `"N/A"` | Luôn đặt `"N/A"` để giữ âm thanh ASMR nguyên bản 100%. |

### Tùy chọn nguồn ảnh `first_frame.source`
- **`"auto"`**: AI (Qwen Image) tự sinh ảnh vật thể bị rỉ sét từ `gen_prompt`.
- **`"local"`**: Dùng **ảnh thật bạn tự chụp** đặt vào thư mục `assets/<project.id>/<file>` (hoặc đường dẫn tuyệt đối). Có thể đặt `"crop_to_aspect": true` để tự crop đúng tỉ lệ `9:16`.

---

## 3. BẢNG QUY ĐỔI THỜI LƯỢNG CHUẨN MINIMAX H3 (`7–13s`) & NHỊP 4 MỐC THỜI GIAN

MiniMax H3 luôn căn số khung hình theo lưới `17k + 5` ở `24fps`. Để tia laser quét hết 100% bề mặt vật thể vừa khít giây cuối (không quét lửng lơ), **MỖI VẬT THỂ BẮT BUỘC PHẢI CHỌN THỜI LƯỢNG NGẪU NHIÊN TRONG DẢI `7–13` GIÂY** (2 cảnh liền kề không dùng cùng thời lượng, và 1 tập 15 món phủ đủ tất cả 7 mức `7, 8, 9, 10, 11, 12, 13`), sau đó chia `motion` và `sound` theo đúng 4 nhịp chuẩn dưới đây:

| `duration` (JSON) | Khung hình H3 | Thời lượng thực (`actual_sec`) | Nhịp 1: Khóa tia đỉnh (`0.00s → T1`) | Nhịp 2: Quét nửa trên (`T1 → T2`) | Nhịp 3: Quét nửa dưới tới sạch 100% (`T2 → T3`) | Nhịp 4: Tắt tia, tan khói, khoe bề mặt (`T3 → End`) |
|---:|---:|---:|---|---|---|---|
| **7** | `175f` | `7.29s` | `0.00s → 0.90s` | `0.90s → 3.80s` | `3.80s → 6.30s` | `6.30s → 7.29s` |
| **8** | `192f` | `8.00s` | `0.00s → 1.00s` | `1.00s → 4.15s` | `4.15s → 6.90s` | `6.90s → 8.00s` |
| **9** | `226f` | `9.42s` | `0.00s → 1.15s` | `1.15s → 4.90s` | `4.90s → 8.10s` | `8.10s → 9.42s` |
| **10** | `243f` | `10.12s` | `0.00s → 1.20s` | `1.20s → 5.25s` | `5.25s → 8.70s` | `8.70s → 10.12s` |
| **11** | `277f` | `11.54s` | `0.00s → 1.40s` | `1.40s → 6.00s` | `6.00s → 9.95s` | `9.95s → 11.54s` |
| **12** | `294f` | `12.25s` | `0.00s → 1.45s` | `1.45s → 6.35s` | `6.35s → 10.55s` | `10.55s → 12.25s` |
| **13** | `328f` | `13.67s` | `0.00s → 1.65s` | `1.65s → 7.10s` | `7.10s → 11.75s` | `11.75s → 13.67s` |

> **Mẹo hay**: Hệ thống MiniMax H3 Director cũng tự động co giãn lại mốc giây nếu bạn bấm nút `🎲 Random` trong GUI, nhưng viết sẵn mốc giây chuẩn theo bảng trên ngay trong JSON sẽ giúp prompt khớp hoàn hảo ngay từ đầu.

---

## 4. 5 NHÓM BỀ MẶT & CẶN BẨN "ĐÃ MẮT NHẤT" (NÊN XEN KẼ TRONG MỖI TẬP 15 MÓN)

Để người xem không bị nhàm chán, mỗi tập 15 món nên xen kẽ đều 5 nhóm tương phản màu sắc trước/sau dưới đây:

1. **Nhóm 1 — Thép & Gang rỉ nặng (`Orange-Brown Rust → Gleaming Silver Steel`)**
   - Ví dụ: lưỡi rìu rèn cổ, chảo gang đúc, dao bếp thép carbon, xích công nghiệp, mỏ lết cổ, đe sắt mini...
   - Tương phản: lớp rỉ nâu cam sần sùi bốc hơi lộ ra thép bạc sáng láng hoặc vân Damascus/rèn búa.
   - Hiệu ứng: tia lửa cam-trắng dày đặc, tiếng laser giòn gắt `bzzzz-tssss`.
2. **Nhóm 2 — Đồng thau / Đồng đỏ / Vàng cổ oxy hóa (`Green Verdigris / Black Patina → Warm Gold/Bronze/Copper`)**
   - Ví dụ: đồng xu cổ, bánh răng đồng hồ cơ, ổ khóa đồng cổ, la bàn hàng hải, chuông đồng chạm khắc, huy chương cổ...
   - Tương phản: gỉ xanh lục/đen xỉn bật ra màu vàng đồng ấm lấp lánh, hiện rõ từng nét chạm khắc chìm.
   - Hiệu ứng: tia lửa trắng-vàng tinh tế, khói xanh xám nhạt, tiếng laser cao và trong `zzzz-eeee`.
3. **Nhóm 3 — Sơn bong tróc & Muội than cơ khí (`Peeling Paint / Black Soot / Brake Dust → Bright Machined Alloy`)**
   - Ví dụ: cờ-lê phủ sơn cũ, mâm xe ô tô bám bụi phanh, đĩa phanh rỉ cam, pít-tông bám muội than, lốc máy hợp kim...
   - Tương phản: lớp sơn tróc/muội đen sì bị thổi bay sạch bong lộ nhôm phay CNC sáng gương.
   - Hiệu ứng: nhiều làn khói trắng xám mỏng bay thẳng lên, âm thanh rít râm ran đặc trưng khi bóc sơn/muội.
4. **Nhóm 4 — Đá cẩm thạch / Phù điêu / Gốm cổ phủ rêu đen (`Black Soot & Moss → Bright Carved Stone`)**
   - Ví dụ: phù điêu đá cẩm thạch cổ, tượng đá mini, gạch hoa cổ điển, bia khắc hoa văn...
   - Tương phản: lớp rêu đen ẩm mốc bám trong hốc sâu biến mất, lộ mặt đá trắng kem/vân mây tinh khiết.
   - Hiệu ứng: tia lửa nhẹ ánh xanh trắng, âm thanh nổ lách tách nhẹ hơn kim loại (`tick-zzzz`).
5. **Nhóm 5 — Bạc cổ & Trang sức xỉn đen sunfua (`Black Sulfide Tarnish → Mirror Sterling Silver`)**
   - Ví dụ: mặt dây chuyền bạc khắc rồng, nhẫn bạc cổ, thìa bạc chạm hoa văn, hộp thuốc lá bạc cổ...
   - Tương phản: đen xỉn như than biến thành ánh bạc gương lấp lánh rực rỡ ngay sau đường quét laser.
   - Hiệu ứng: đường tia laser phản chiếu ánh sáng cực đẹp trên bề mặt bạc mới lộ, âm thanh mịn, cao vút.

---

## 5. QUY TẮC VIẾT PROMPT CHUẨN (BẮT BUỘC TUÂN THỦ)

### A. Quy tắc viết `first_frame.gen_prompt` (Tiếng Anh)
- **Góc máy khóa cứng**: Luôn dùng `Overhead 90-degree flat-lay macro photograph` hoặc `Locked-off 45-degree high-angle studio macro photograph` để vật thể nằm vững chắc trên bàn, không bao giờ lơ lửng.
- **Bối cảnh tối giản công nghiệp**: Đặt vật thể đơn lẻ ở chính giữa khung hình dọc `9:16` trên bàn thép tối màu (`dark matte brushed steel workbench`), bàn gỗ sẫm màu (`dark weathered workshop wooden bench`), hoặc tấm đá phiến đen (`dark matte slate slab`) để **tia laser trắng-xanh và tia lửa nổi bật tối đa**.
- **Độ rỉ sét rõ rệt nhưng vẫn lộ hình khối**: Phủ 95–100% bề mặt bằng lớp rỉ cam sần, gỉ xanh verdigris, sơn bong hoặc muội than dày — nhưng vẫn thấy rõ đường viền và các chi tiết chạm khắc nổi để khi quét laser sự biến đổi trở nên cực kỳ thỏa mãn.
- **KHÔNG có chữ/logo thương hiệu thật**, **KHÔNG có tay người**, **KHÔNG có súng laser/dụng cụ** trong ảnh đầu, **KHÔNG có tia laser** trong ảnh đầu (`untouched corroded state, zero laser beam, zero hands, zero tools, no text, no watermarks`).

### B. Quy tắc viết `last_frame.edit_prompt` (Tiếng Anh — cho Qwen Image Edit)
- Bắt đầu bằng: `Edit the exact photograph in <Picture 1>.`
- **Khóa cứng 100% hình học & bối cảnh**:
  `Keep the exact camera angle, lens perspective, object position, silhouette, proportions, surface engraving geometry, workbench texture, background, and workshop lighting from <Picture 1> 100% locked and motionless—STRICTLY NO rotation, NO shifting, NO resizing, NO hands, NO laser beam, and NO tools in frame.`
- **Loại bỏ 100% rỉ sét/bẩn**: Mô tả chính xác lớp cặn bị xóa sạch hoàn toàn và chất liệu sáng bóng thật lộ ra (satin brushed steel, gleaming antique gold, mirror sterling silver, clean carved marble...) kèm vết xước vi mô tự nhiên của kim loại thật (`subtle realistic microscopic grain and authentic metal luster`) để không bị giả nhựa 3D.

### C. Quy tắc viết `video_prompt.motion` (Tiếng Anh)
- Bắt đầu bằng `[Shot 1]`.
- Ghi rõ câu cầu nối tiêu chuẩn (hệ thống tự động chuyển đổi câu này cho mượt dù chạy 1 ảnh First Frame hay 2 ảnh First+Last):
  `Hyper-realistic close-up macro industrial laser-cleaning ASMR live-action video transitioning smoothly from Picture 1 at 0.00s to Picture 2 at the final frame, filmed on a locked-off static tripod camera with crisp workshop lighting, zero human hands and zero handheld laser gun in frame, no cuts.`
- Chia **đúng 4 đoạn thời gian** theo Bảng Mục 3:
  1. `From 0.00s to T1`: Vật thể rỉ sét nằm bất động hoàn toàn đúng như `Picture 1`, tia laser quét ngang mảnh màu trắng-xanh lam từ ngoài khung hình phía trên khóa thẳng vào mép đỉnh trên cùng.
  2. `From T1 to T2`: Đường tia laser ngang rực sáng quét đều đặn từ trên xuống dưới qua nửa trên vật thể đang đứng yên 100%, bắn ra hàng loạt tia lửa li ti cam-trắng và sợi khói trắng nhạt bay lên, tạo ranh giới phân tách sắc như dao giữa phần trên đã sáng bóng hoàn toàn và phần dưới còn rỉ sét.
  3. `From T2 to T3`: Tia laser tiếp tục quét ổn định qua toàn bộ nửa dưới vật thể, hóa hơi nốt các mảng rỉ/cặn cuối cùng trong các khe rãnh chạm khắc cho đến khi 100% bề mặt vật thể sáng bóng không tì vết.
  4. `From T3 to End`: Tia laser tắt gọn ở mép đáy, vài làn khói mỏng cuối cùng tan dần lên trên, để lộ trọn vẹn vật thể đã phục chế sáng bóng nằm bất động đúng ánh sáng và bố cục của `Picture 2`.

### D. Quy tắc viết `video_prompt.sound` (Tiếng Anh)
- Chỉ dùng **âm thanh cận cảnh công nghiệp thực tế (pure close-mic diegetic industrial laser ASMR)**, tuyệt đối **không nhạc nền, không giọng nói**.
- Đồng bộ đúng 4 mốc thời gian:
  - `0.00s–T1`: tiếng nền xưởng yên tĩnh + tiếng kích xung điện cao tần khởi động sắc gọn (`faint silent workshop room tone, then crisp high-frequency electrical ignition snap as the laser locks on`).
  - `T1–T2` & `T2–T3`: tiếng xung laser công nghiệp rít cao tần đặc trưng (`intense rhythmic high-pitched pulsed industrial laser cleaning buzz, rapid metallic bzzzz-zzzz-tssss vaporization crackle synced precisely with each bright horizontal scan pass and micro-spark bursts, subtle tonal pitch shift as the beam crosses engraved grooves`).
  - `T3–End`: tiếng laser ngắt gọn tức thì (`clean abrupt laser shutoff click`), dư âm không khí tĩnh lặng và tiếng tản nhiệt siêu khẽ (`quiet ambient room air as final wisps of smoke fade`).
- Luôn kết thúc bằng: `Pure close-mic ASMR audio only; zero music, zero voices.`

---

## 6. DANH SÁCH ĐEN (BLACKLIST — TUYỆT ĐỐI TRÁNH)

- ❌ Tuyệt đối KHÔNG đưa **bàn tay người, găng tay, súng laser cầm tay, đầu máy cồng kềnh** vào trong khung hình (rất dễ gây biến dạng ngón tay/vòi máy).
- ❌ Tuyệt đối KHÔNG để vật thể **xoay, lật, rung lắc, dịch chuyển** trong lúc bắn laser.
- ❌ Tuyệt đối KHÔNG chọn vật liệu dễ cháy/mềm vô lý với laser công nghiệp (vải, giấy, thực phẩm, nhựa mỏng dễ chảy nát).
- ❌ Tuyệt đối KHÔNG viết logo thương hiệu thật hay chữ đọc được trên vật thể (tránh lỗi chữ méo AI).
- ❌ Tuyệt đối KHÔNG cho nhạc nền, lời dẫn, phụ đề nướng sẵn trong video gốc (phụ đề tên món đã có hệ thống Tab 5/Tab 6 render sạch sắc nét bằng `show_item_title: true`).
- ❌ Tuyệt đối KHÔNG dùng 1 thời lượng cố định cho cả 15 món — luôn đa dạng `7–13s` và không lặp 2 món liên tiếp cùng thời lượng.

---

## 7. VÍ DỤ JSON HOÀN CHỈNH (2 VẬT THỂ: 1 ẢNH THẬT `local` + 1 AI TỰ TẠO `auto`)

```json
{
  "template": "laser_cleaning",
  "project": {
    "id": "laser_demo_2_items",
    "title": "Laser Tẩy Rỉ Sét ASMR - Demo Local & Auto",
    "aspect_ratio": "9:16",
    "default_preset": "asmr_fast",
    "duration_range": [7, 13],
    "use_last_frame": false,
    "show_item_title": true,
    "style": "Hyper-realistic macro industrial laser rust-cleaning ASMR footage, locked static tripod camera, stationary corroded object on dark workshop workbench, razor-thin horizontal white-cyan raster laser beam sweeping top to bottom, pinpoint vaporization sparks and pale rising smoke wisps, close-mic pulsed laser buzz audio only, zero hands, zero handheld gun in frame, no music.",
    "non_diegetic_music": "N/A"
  },
  "items": [
    {
      "id": "CLEAN_01",
      "title": "Tẩy Rỉ Sét Cờ-Lê Thép Cổ (Ảnh Thật)",
      "duration": 9,
      "quality_preset": "asmr_fast",
      "cleaning_spec": {
        "object_name": "heavy forged steel open-end wrench",
        "contamination": "thick flaking orange-brown rust crust and dark oil grime",
        "clean_surface": "gleaming bare satin-silver forged steel with crisp machined jaw edges"
      },
      "first_frame": {
        "source": "local",
        "file": "my_rusty_wrench_photo.jpg",
        "crop_to_aspect": true
      },
      "last_frame": {
        "source": "auto",
        "file": "LASER_DEMO_01_WRENCH_LAST.png"
      },
      "video_prompt": {
        "sound": "0.00s-1.15s: quiet workshop ambient room tone followed by a sharp high-frequency laser ignition snap. 1.15s-4.90s: intense crisp pulsed industrial laser cleaning buzz (rapid metallic bzzzz-zzzz-tssss) with lively micro-spark crackles as thick orange rust vaporizes off the upper steel jaw. 4.90s-8.10s: continuous sweeping high-pitched laser vaporization hum pitching slightly across the recessed handle shaft down to the lower jaw. 8.10s-9.42s: clean abrupt laser shutoff click and calm workshop silence as thin smoke wisps vanish. Pure close-mic ASMR audio only; zero music, zero voices.",
        "music": "N/A"
      }
    },
    {
      "id": "CLEAN_02",
      "title": "Tẩy Rỉ Sét Đồng Xu Vàng Cổ Đại",
      "duration": 11,
      "quality_preset": "asmr_fast",
      "cleaning_spec": {
        "object_name": "antique embossed circular gold medallion coin",
        "contamination": "thick chalky green verdigris patina, dark soil crust, and mottled oxidation",
        "clean_surface": "gleaming lustrous brushed antique gold revealing razor-sharp raised sun-and-laurel relief motifs"
      },
      "first_frame": {
        "source": "auto",
        "file": "LASER_DEMO_02_GOLD_COIN_FIRST.png",
        "gen_prompt": "Overhead 90-degree flat-lay macro photograph in vertical 9:16 framing of a single thick circular antique embossed gold medallion coin resting dead-center on a dark matte brushed charcoal-steel workbench. The entire coin surface is heavily encrusted in thick chalky green verdigris patina, dark mineralized dirt, and black oxidation obscuring its raised sun-and-laurel relief carvings (strictly no readable letters or numbers). Soft directional cool industrial overhead workshop lighting casting tight realistic contact shadow beneath the rim. Crisp macro focus, real-life workshop restoration photography, untouched corroded state, zero laser beam, zero hands, zero tools, no text, no watermarks."
      },
      "last_frame": {
        "source": "auto",
        "file": "LASER_DEMO_02_GOLD_COIN_LAST.png",
        "edit_prompt": "Edit the exact photograph in <Picture 1>. Keep the exact overhead 90-degree camera angle, lens perspective, coin position, circular silhouette, thickness, raised sun-and-laurel engraving geometry, dark matte steel workbench texture, background, and workshop lighting from <Picture 1> 100% locked and motionless—STRICTLY NO rotation, NO shifting, NO resizing, NO hands, NO laser beam, and NO tools in frame. Remove 100 percent of the green verdigris patina, dark dirt crust, and black oxidation across the entire visible coin surface so it is completely laser-cleaned down to gleaming lustrous brushed antique gold with razor-sharp raised relief highlights and realistic micro-metallic grain. Photorealistic restoration photograph, no text, no watermarks."
      },
      "video_prompt": {
        "motion": "[Shot 1] Hyper-realistic close-up overhead macro industrial laser-cleaning ASMR live-action video transitioning smoothly from Picture 1 at 0.00s to Picture 2 at the final frame, filmed on a locked-off static tripod camera with crisp industrial overhead lighting, zero human hands and zero handheld laser gun in frame, no cuts. From 0.00s to 1.40s, the heavily verdigris-encrusted antique gold coin rests completely motionless on the dark steel bench exactly as in Picture 1 while a razor-thin horizontal pulsating bright white-cyan industrial cleaning laser scan line enters from above out of frame and locks cleanly onto the top rim. From 1.40s to 6.00s, the intense narrow horizontal laser line sweeps smoothly and steadily downward pass by pass across the upper half of the completely stationary coin, emitting pinpoint golden-white vaporization micro-sparks and thin pale smoke wisps rising straight upward, creating a razor-sharp boundary where chalky green corrosion vanishes instantly to reveal gleaming brushed antique gold relief. From 6.00s to 9.95s, the horizontal laser line continues sweeping steadily down across the remaining lower half, clearing every recessed groove of the relief carving until 100 percent of the coin gleams spotless gold. From 9.95s to 11.54s, the laser beam switches off cleanly past the bottom rim while the last faint pale smoke wisps dissipate upward, revealing the completely spotless gleaming gold coin resting motionless in the exact lighting, proportions, and composition of Picture 2.",
        "sound": "0.00s-1.40s: quiet workshop ambient room tone followed by a sharp high-frequency pulsed laser ignition snap. 1.40s-6.00s: crystalline high-pitched pulsed industrial laser cleaning buzz (tight metallic zzzz-eeee-tssss) with delicate micro-spark crackles and subtle harmonic pitch ripples as the horizontal beam sweeps across raised coin reliefs. 6.00s-9.95s: steady crisp high-frequency laser vaporization hum clearing the lower half grooves with sparkling oxidation pops. 9.95s-11.54s: clean abrupt laser shutoff click and calm workshop silence as final thin smoke fades. Pure close-mic ASMR audio only; zero music, zero voices.",
        "music": "N/A"
      }
    }
  ]
}
```

> **Lưu ý**: Ở ví dụ `CLEAN_01` (`source: "local"`), nếu bạn để trống `last_frame.edit_prompt` và `video_prompt.motion`, engine của **MiniMax H3 Director** sẽ **tự động tổng hợp prompt chuẩn laser** từ `cleaning_spec`! Còn với file sản xuất hàng loạt (15 món), viết đầy đủ `gen_prompt`, `edit_prompt`, `motion`, `sound` sẽ cho chất lượng cao nhất và đồng nhất nhất.

---

## 8. CÁCH CHẠY TRÊN MINIMAX H3 DIRECTOR

1. Mở MiniMax H3 Director → **Tab 1 (Nhập kịch bản)**: chọn file `laser_tay_ri_set_XX.json`.
   - Hệ thống tự nhận diện `[Laser Tẩy Rỉ Sét]`, nạp đủ 15 cảnh, giữ đúng `duration_range: [7, 13]` và `show_item_title: true`.
2. **Nếu chạy 1-click hàng loạt nhiều tập**: Mở **Tab 6 (Sản xuất hàng loạt)**:
   - Chọn các file JSON trong `kich-ban/LASER/TAY_RI_SET/`.
   - Bật/tắt tùy chọn:
     - `Bật dùng Ảnh cuối (Last Frame)` — **Khuyến nghị thử cả 2**: tắt để chạy siêu nhanh (chỉ First Frame), hoặc bật để khóa độ sạch 100% ở giây cuối cực chuẩn trên dòng Laser.
     - `Hiển thị tên vật phẩm ở phía trên video` — tự động in tiêu đề gọn (ví dụ: `Đồng Xu Vàng Cổ Đại`).
   - Bấm **Chạy hàng loạt**.
3. **Nếu chạy từng tập thủ công**:
   - **Tab 2 (Ảnh tham chiếu)**: Bấm sinh ảnh `FIRST` (và ảnh `LAST` nếu bạn bật Last Frame).
   - **Tab 3 (Tạo video H3)**: Chỉnh riêng từng món nếu muốn (bật/tắt Last Frame cho riêng món đó, đổi thời lượng, đổi preset `asmr_fast` / `asmr_realistic`) → Bấm chạy.
   - **Tab 5 (Hậu kỳ & Ghép video)**: Bật checkbox **Hiển thị tên vật phẩm ở phía trên video** → Xem trước ảnh mẫu → Ghép thành 1 video hoàn chỉnh.

---

## 9. CHECKLIST 10 ĐIỂM TRƯỚC KHI XUẤT FILE JSON MỚI

1. `"template": "laser_cleaning"` có ở cấp gốc JSON.
2. Đọc file chống trùng `kich-ban/LASER/TAY_RI_SET/DANH_SACH_LASER_TAY_RI_SET_DA_DUNG.md` để **0% vật thể trùng** các tập trước.
3. Đủ **15 vật thể**, ID đánh chuẩn `CLEAN_01` → `CLEAN_15`, tên file ảnh duy nhất `LASER_XX_..._FIRST.png` và `LASER_XX_..._LAST.png`.
4. Xen kẽ đủ **5 nhóm bề mặt** (Thép/Gang, Đồng/Vàng, Sơn/Cơ khí, Đá/Gốm cổ, Bạc/Trang sức) để màu sắc biến đổi phong phú.
5. `project.duration_range` là `[7, 13]`, `duration` của 15 món phủ đủ cả 7 mức `7..13` và **không có 2 món liền kề cùng thời lượng**.
6. Mốc giây trong `video_prompt.motion` và `video_prompt.sound` khớp chính xác Bảng Mục 3 theo đúng `duration` của từng món.
7. `first_frame.gen_prompt` có nền tối công nghiệp, vật thể đứng yên chính giữa, **không có tia laser, không tay người, không dụng cụ, không chữ/logo**.
8. `last_frame.edit_prompt` bắt đầu bằng `Edit the exact photograph in <Picture 1>.` và khóa cứng 100% góc máy, vị trí, hình dáng, chỉ xóa 100% rỉ sét/cặn bẩn.
9. `video_prompt.motion` bắt đầu bằng `[Shot 1]`, mô tả rõ tia laser ngang mảnh trắng-xanh quét top-to-bottom, vật thể bất động 100%, không tay người/không súng cầm tay.
10. `video_prompt.sound` chỉ dùng âm thanh xung laser cận cảnh + tia lửa, `music: "N/A"`, và JSON hợp lệ UTF-8 không lỗi cú pháp.

---

## 10. 3 MẪU LỆNH NHANH ĐỂ NHỜ AI VIẾT TẬP MỚI

### Mẫu A — Tạo tập mới 15 món (AI tự tạo toàn bộ ảnh `source: "auto"`)
> *"Hãy đọc kỹ `HUONG_DAN_TAO_JSON_LASER_TAY_RI_SET.md` và danh sách chống trùng `kich-ban/LASER/TAY_RI_SET/DANH_SACH_LASER_TAY_RI_SET_DA_DUNG.md`. Viết cho tôi file JSON Tập [số tập] gồm 15 vật thể hoàn toàn mới không trùng lặp, xen kẽ đủ 5 nhóm bề mặt (thép/gang, đồng/vàng, cơ khí/sơn bong, đá/tượng cổ, bạc cổ). Tất cả dùng `"source": "auto"`, `"default_preset": "asmr_fast"`, `"duration_range": [7, 13]` (phủ đủ 7–13s, không lặp 2 món liên tiếp), `"show_item_title": true`, mốc giây khớp chuẩn bảng MiniMax H3, và cập nhật danh sách chống trùng."*

### Mẫu B — Tạo tập từ danh sách ảnh bạn tự chụp (`source: "local"`)
> *"Hãy đọc `HUONG_DAN_TAO_JSON_LASER_TAY_RI_SET.md`. Tôi có 5 ảnh vật thể rỉ sét tự chụp: [liệt kê tên file + mô tả món]. Hãy tạo file JSON chuẩn `"template": "laser_cleaning"` với `first_frame.source = "local"`, `last_frame.source = "auto"`, `duration_range: [7, 13]`, viết đầy đủ `edit_prompt`, `motion` và `sound` đồng bộ từng món."*

### Mẫu C — Tạo tập chuyên đề riêng (ví dụ: 15 món Cổ Vật / 15 món Phụ Tùng Xe / 15 món Công Cụ Xưởng)
> *"Hãy đọc `HUONG_DAN_TAO_JSON_LASER_TAY_RI_SET.md` và danh sách chống trùng. Tạo tập JSON 15 vật thể chuyên đề [Cổ vật / Phụ tùng ô tô-xe máy / Công cụ cơ khí xưa] không trùng món đã dùng, `duration_range: [7, 13]`, `default_preset: "asmr_fast"`, `show_item_title: true`, và cập nhật bảng chống trùng."*
