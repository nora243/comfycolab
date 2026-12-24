# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — MỘT NGÀY ĐI LÀM NGHỀ KHÔNG CÓ THẬT (POV GOPRO KHÔNG THOẠI + VIETSUB)

Tài liệu này là hướng dẫn thiết kế dòng video đột phá **GoPro POV "Một Ngày Đi Làm Nghề Không Có Thật"** cho khán giả Việt Nam trên **MiniMax H3 Director** theo chuẩn **KHÔNG LỜI THOẠI — 100% ÂM THANH MÔI TRƯỜNG + HIỆU ỨNG THỰC TẾ + PHỤ ĐỀ TIẾNG VIỆT DẪN CHUYỆN**:
- **Phong cách hình ảnh**: 100% **góc nhìn thứ nhất gắn ngực / trong mũ bảo hộ (First-Person GoPro / Helmet-Cam POV)**, ống kính góc rộng hơi cong tự nhiên, đôi bàn tay đeo găng làm việc thật xuất hiện ở tiền cảnh cầm đèn pin / thẻ từ / mỏ hàn / hộp đồ ăn — **TUYỆT ĐỐI KHÔNG hoạt hình 3D hay giao diện HUD game**.
- **Phong cách âm thanh (QUY TẮC CỐT LÕI — KHÔNG THOẠI 100%)**:
  - **TUYỆT ĐỐI KHÔNG CÓ LỜI THOẠI, KHÔNG GIỌNG ĐỌC THUYẾT MINH, KHÔNG TIẾNG NGƯỜI NÓI** trong toàn bộ video (`zero human speech, zero voiceover, zero narration, zero vocal sounds`).
  - Thay vào đó, tập trung tối đa vào **âm thanh môi trường nhập vai (ambient soundscape) + tiếng động cận cảnh tay chân/dụng cụ (first-person foley) + hiệu ứng cao trào (SFX)** theo từng mốc giây để tạo cảm giác chân thực như thước phim GoPro ngoài đời thật.
  - Toàn bộ câu chuyện, mức lương, nội quy ngầm và bình luận hài hước kiểu dân đi làm Việt Nam được truyền tải qua **phụ đề tiếng Việt (`subs[]`)** gắn cứng sắc nét ở hậu kỳ!
- **Nhịp kể chuyện BẮT BUỘC 4 hoặc 5 cảnh — tổng thời lượng thực tế luôn `< 45 giây/tập`** *(tuyệt đối KHÔNG tạo 6 cảnh trở lên để giữ nhịp gọn, tỷ lệ xem hết cao)*:
  - **Chuẩn 4 cảnh (`8-9-10-9s` hoặc `8-10-10-9s` → thực tế ~37.0–37.7s)** hoặc **Chuẩn 5 cảnh (`8-8-8-10-9s` hoặc `8-8-8-9-9s` → thực tế ~42.8–43.6s; lưu ý lưới frame H3 `9s ≈ 9.42s`, `10s ≈ 10.13s` nên không nâng nhiều cảnh 9–10s trong bản 5 cảnh để tránh vượt 45s)**:
  1. **Cảnh 1 (`8s` — Hook lương khủng + Check-in ca làm)**: Mở đầu thẳng vào thao tác quẹt thẻ / bấm nút vào ca + âm thanh mở cửa hiện trường; phụ đề tiếng Việt chốt ngay nghề kỳ lạ & mức lương gây tò mò (*"lương 120–500 triệu/tháng"*).
  2. **Cảnh 2 (`8–10s` — Nhiệm vụ thường ngày siêu dị + Nội quy ngầm)**: Đôi tay làm việc thật giữa bối cảnh ấn tượng, âm thanh môi trường sống động rõ nét; phụ đề hé lộ 1 câu "nội quy sinh tồn" khiến người xem căng thẳng tò mò.
     *(Nếu dùng bản **5 cảnh**, chèn thêm **Cảnh 3: Dấu hiệu bất thường / Biến cố manh nha (`8s`)** ngay trước cảnh sự cố cao trào — và giữ Cảnh 2 là `8s` để tổng thực tế luôn `< 45s`).*
  3. **Cảnh cao trào — Cảnh 3 (bản 4 cảnh) hoặc Cảnh 4 (bản 5 cảnh, `9–10s` — Sự cố bất ngờ giữa ca!)**: Khoảnh khắc kịch tính/thót tim nổ tung ngay trước ống kính kèm SFX cực mạnh (cú va đập, gió giật, chập điện, sóng đánh...), góc máy giật lùi theo phản xạ rồi lại bình tĩnh xử lý — phụ đề chốt câu phản ứng cực tỉnh kiểu dân đi làm Việt Nam.
  4. **Cảnh cuối — Cảnh 4 (bản 4 cảnh) hoặc Cảnh 5 (bản 5 cảnh, khuyến nghị `9s` hoặc `8s` — Tan ca an toàn + Câu hỏi kéo bình luận + CTA theo dõi kênh)**: Kết thúc ca làm trong không khí thư giãn đời thường; phụ đề **CHỈ CHIA ĐÚNG 2 NHỊP NGẮN GỌN** (tổng tối đa **22–26 tiếng**, kết thúc trước `duration - 0.5s`): `0.3–4.1s` gộp tan ca + câu hỏi mức lương → `4.5–8.2s` **CTA theo dõi kênh siêu ngắn gọn (9–11 tiếng)**. **TUYỆT ĐỐI KHÔNG nhét 3 câu dài** khiến TTS lồng tiếng phải tăng tốc và bị cắt hụt chữ cuối!

---

## 1. CẤU TRÚC JSON CHUẨN (`schema_version: "1.0"`, `workflow: "ref2va"`, KHÔNG THOẠI)

- Mỗi tập **CHỈ gồm 4 hoặc 5 ảnh keyframe POV riêng biệt** (`remove_bg: false`, `type: "start_frame"`) tương ứng đúng **4 hoặc 5 phân cảnh** tiến triển sao cho **tổng thời lượng thực tế luôn `< 45s`** (chuyển bối cảnh mượt mà, không bị lỗi morphing).
- Mỗi cảnh dùng `workflow: "ref2va"`, `action_preset: "dialogue_fast"` (6 bước siêu nhanh; hoặc `"default"` khi muốn render 20 bước kỹ hơn), `refs: ["POV_..._S0X"]`.
- **QUY TẮC SẮT KHÓA ÂM THANH KHÔNG THOẠI (`ZERO SPEECH / PURE AMBIENT & SFX`)**:
  1. **Cấm tuyệt đối mọi dấu hiệu lời thoại trong JSON**:
     - Trong `prompt.sound`: **KHÔNG ĐƯỢC CÓ bất kỳ câu thoại nào trong dấu ngoặc kép `\"...\"`**, **KHÔNG** ghi `narrates`, `speaks`, `voiceover`, `male/female voice`, `whispers`, `mutters`, `screams`, `human vocal`.
     - Trong `prompt.summary` và `prompt.detail`: chỉ mô tả **chuyển động góc máy GoPro, thao tác đôi tay/dụng cụ, ánh sáng và biến cố môi trường** — tuyệt đối không viết mô tả nhân vật đang nói/kể chuyện.
  2. **Khóa đầu chuỗi `prompt.sound` chống AI tự bịa giọng nói**:
     - Mọi shot phải mở đầu (hoặc chứa câu khóa rõ ràng) trong `prompt.sound`:
       `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro diegetic ambient soundscape and realistic foley SFX only.`
  3. **Thiết kế âm thanh 3 lớp sống động theo mốc giây (`0.0s → duration`)**:
     - Vì **không cần chừa không gian cho giọng đọc**, có thể khai thác hết cỡ độ chân thực của âm thanh hiện trường theo 3 lớp:
       - **Lớp 1 — Nền không gian (`Ambient Bed`)**: Tiếng đèn huỳnh quang rè khẽ, tiếng gió rít ở độ cao 5.000m, áp suất nước sâu ù trầm, tiếng máy phát điện ngầm, tiếng chim buổi sáng...
       - **Lớp 2 — Tiếng cận cảnh POV (`First-Person Foley`)**: Tiếng thẻ từ bíp, tiếng khóa xích lạch cạch, tiếng giày bước trên nền bê tông ướt, tiếng găng tay cọ vào tay cầm đèn pin, tiếng đá lộc cộc trong ly cà phê...
       - **Lớp 3 — Điểm nhấn kịch tính (`Impact SFX`, đặc biệt ở Cảnh 3)**: Cú đập kính `RẦM` rung cửa thép, còi báo động chớp đỏ, tiếng gầm trầm rung đáy biển, tiếng kính rạn nứt lách tách... ghi rõ mốc giây (`At 1.0s...`, `From 2.0s to 5.0s...`).
  4. **Không nhạc nền (`non_diegetic_music: None`)**:
     - Đặt: `"None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."`
  5. **Phụ đề tiếng Việt dẫn chuyện (`subs[]` — Storytelling Captions + Định mức chống quá tải TTS + CTA cuối video)**:
     - Mảng `subs[]` là nơi duy nhất chứa nội dung dẫn chuyện bằng tiếng Việt để ghép cứng phụ đề và lồng tiếng TTS (`VieNeu-TTS` / `Edge-TTS`) ở Tab 5 / Tab 6.
     - **ĐỊNH MỨC TỐC ĐỘ ĐỌC TTS BẮT BUỘC (Chống nói quá nhanh & cắt hụt thoại)**:
       - Giọng đọc TTS tiếng Việt nói tự nhiên ở tốc độ **3.0 – 3.5 tiếng/giây**. Nếu nhét quá nhiều chữ vào 1 khung giây (`to - from`), bộ đồng bộ `tts_dubbing.py` sẽ buộc phải ép tốc độ lên `1.25x` và **cắt cụt phần đuôi câu chưa kịp đọc**.
       - **Giới hạn số chữ mỗi dòng `subs[]`**: Mỗi nhịp dài `T` giây chỉ được viết tối đa **`floor(T × 3.3)` tiếng** (VD: nhịp `2.5s` → tối đa `8 tiếng`; nhịp `3.5s` → tối đa `11 tiếng`; nhịp `4.0s` → tối đa `13 tiếng`).
       - **Khoảng thở bắt buộc**: Giữa 2 dòng `subs[]` liên tiếp phải cách nhau tối thiểu **`0.25–0.35s`**; dòng cuối mỗi cảnh kết thúc trước `duration - 0.3s`, riêng **cảnh cuối video bắt buộc `to <= duration - 0.5s`** để chừa đệm an toàn không bao giờ bị cắt mất từ cuối.
       - Chú thích SFX thuần túy trong ngoặc như `(RẦM!! 💥)` được TTS tự bỏ qua nên không chiếm thời lượng đọc.
     - **QUY TẮC CHỐNG NHỒI THOẠI Ở CẢNH CUỐI (BẮT BUỘC ÁP DỤNG)**:
       - Đặt thời lượng cảnh cuối là **`9s`** (khuyến nghị, thời lượng thực ~9.42s) hoặc **`8s`** (chỉ khi viết cực súc tích).
       - **CHỈ CHIA ĐÚNG 2 NHỊP PHỤ ĐỀ** — **TUYỆT ĐỐI KHÔNG nhét 3 câu dài 45–50 từ như các tập cũ!** Tổng toàn bộ cảnh cuối **tối đa 22–26 tiếng** (với cảnh `9s`) hoặc **tối đa 20–22 tiếng** (với cảnh `8s`):
         - **Nhịp 1 (`0.3–4.1s`, tối đa 12–13 tiếng)**: Gộp gọn tan ca thư giãn + câu hỏi kéo bình luận về mức lương (VD: *"Xong ca làm ly cacao nóng — lương 150 triệu, anh em dám thử không?"* — 14 tiếng, hoặc *"Hết ca ăn bát phở nóng, lương 150 triệu bạn làm không?"* — 12 tiếng).
         - **Nhịp 2 (`4.5–8.2s` nếu cảnh `9s`, hoặc `4.4–7.4s` nếu cảnh `8s`, tối đa 9–11 tiếng)**: **CTA kêu gọi theo dõi kênh siêu ngắn gọn** (VD: *"Theo dõi kênh để xem thêm nhiều nghề lạ nhé!"* — 10 tiếng; **CẤM** viết câu CTA dài 15–18 tiếng như *"Bấm theo dõi kênh ngay để khám phá thêm nhiều công việc bất ngờ hơn nữa nhé!"*).

### Mẫu cấu trúc JSON chuẩn (Không thoại — Chỉ Ambient/SFX + VietSub)

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "nghe_04_lau_kinh_thap_5000m",
    "title": "Nghề Không Có Thật - Tập 04: Lau Kính Tòa Tháp 5.000m Xuyên Tầng Mây (Lương 400 Triệu)",
    "aspect_ratio": "9:16",
    "style": "Raw first-person GoPro Hero 12 chest-mounted POV documentary footage, wide-angle 16mm realistic action-cam perspective with natural handheld bob, real gloved hands and tools in foreground, strictly photorealistic live-action film grain (zero CGI game HUD, zero floating UI, zero readable text), pure immersive diegetic ambient environment audio and realistic foley SFX only, strictly zero human speech, zero voiceover, zero narration, no background music.",
    "non_diegetic_music": "None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music."
  },
  "assets": {
    "POV_N04_S01_CHECKIN": {
      "type": "start_frame",
      "file": "POV_N04_S01_CHECKIN.png",
      "remove_bg": false,
      "gen_prompt": "Vertical 9:16 raw first-person GoPro chest-mount POV documentary photograph..."
    }
  },
  "shots": [
    {
      "id": "N04_SHOT_01",
      "title": "Check-in Ca Làm Độ Cao 5.000m",
      "duration": 8,
      "workflow": "ref2va",
      "action_preset": "dialogue_fast",
      "refs": ["POV_N04_S01_CHECKIN"],
      "prompt": {
        "subjects": "<Subject 1> is the first-person GoPro chest-mount POV of the worker's gloved hands clipping the steel safety carabiner onto the gondola harness high above the cloud sea in <Picture 1>.",
        "summary": "[reference generation] An eight-second silent-character raw GoPro POV hook: the worker's gloved hands lock the heavy steel harness carabiner with a crisp metallic snap, press the gondola descent button, and look out over the dizzying sea of clouds 5,000 meters high with pure realistic environmental audio and zero speech.",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - exact gloved hands, steel safety carabiner, gondola railing, glass skyscraper facade, and vast sunlit cloud sea from <Picture 1>; zero HUD or text.",
        "detail": "Vertical 9:16 raw GoPro Hero 12 chest-mount POV documentary cinematography, realistic wide-angle handheld sway in high-altitude wind, no cuts.\n\n[Shot 1] First-person POV from <Picture 1>. From zero to three seconds, the gloved right hand snaps the heavy steel carabiner securely onto the safety cable and tugs twice to check tension. From three to eight seconds, the gloved thumb presses the gondola control button as the metal platform jerks slightly and begins gliding downward along the towering glass facade above an endless sunlit sea of clouds.",
        "sound": "Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro diegetic ambient soundscape and realistic foley SFX only. Throughout 0.0s to 8.0s, brisk high-altitude wind rushes past the GoPro microphone with faint creaking steel suspension cables. At 1.2s, a crisp heavy metallic carabiner snap clicks shut followed by gloved-fabric rustling. At 3.4s, a mechanical switch clacks and an electric winch motor whirs steadily as the metal gondola jolts lightly and descends."
      },
      "subs": [
        { "from": 0.4, "to": 3.8, "vi": "Một ngày đi lau kính tòa tháp cao 5.000m xuyên tầng mây," },
        { "from": 4.0, "to": 7.5, "vi": "lương 400 triệu/tháng — bước đầu tiên là nhớ móc dây an toàn!" }
      ]
    }
  ]
}
```

---

## 2. 5 QUY TẮC VÀNG ĐỂ VIDEO GOPRO POV KHÔNG THOẠI VẪN CỰC CUỐN & DỄ TRIỆU VIEW

1. **Giữ "mỏ neo bàn tay & dụng cụ" ở tiền cảnh**: Mọi ảnh gốc đều có đôi bàn tay đeo găng thật ở cạnh dưới khung hình đang cầm thẻ từ, đèn pin, mỏ hàn, cần gạt nước, vô lăng xe buggy, ly cà phê... để não người xem tin ngay lập tức đây là cảnh quay GoPro thật.
2. **Tương phản giữa bối cảnh điên rồ ↔ phụ đề tiếng Việt cực bình thản đời thường & phản ứng góc máy**: Bí quyết gây nghiện của dòng này là **sự im lặng chân thực đến nổi da gà của âm thanh hiện trường** kết hợp với **phụ đề tiếng Việt rất đời** (than gió lạnh, sợ khách đánh 1 sao, rụng tóc vì deadline, vì 400 triệu nên vẫn gạt kính tiếp) và động tác tay/góc quay giật mình rồi lại bình tĩnh làm tiếp.
3. **Không chữ, không logo, không giao diện HUD game** trong ảnh (`zero HUD, zero floating UI, zero readable text, zero logos`) — mọi chữ hiển thị chỉ dùng phụ đề tiếng Việt sắc nét từ hệ thống hậu kỳ (`subs[]`).
4. **Âm thanh 3 lớp & cú nổ SFX ở Cảnh cao trào (Cảnh 3 bản 4 cảnh / Cảnh 4 bản 5 cảnh)**: Vì không còn giọng thoại cản trở, hãy thiết kế âm thanh môi trường thật đã tai (tiếng gió rít, tiếng gạt nước rít trên kính, tiếng cửa sắt nặng, tiếng gầm siêu trầm dưới đáy biển, tiếng đập kính `RẦM!` đúng nhịp giây ở cảnh sự cố) để giữ chân người xem ngay cả khi chưa kịp đọc chữ.
5. **Tạo cảm giác series dài kỳ & kéo Follow qua phụ đề CTA chốt thoáng nhịp**: Cảnh cuối (khuyến nghị `9s`) luôn kết thúc bằng **2 nhịp phụ đề ngắn gọn** (tổng tối đa `22–26 tiếng`, kết thúc trước `duration - 0.5s`): nhịp 1 gộp tan ca nhẹ nhõm + câu hỏi mức lương kéo bình luận, nhịp 2 là **CTA siêu ngắn gọn (9–11 tiếng)** nhắc người xem theo dõi kênh — giọng đọc TTS sẽ thong thả, rõ trọn từng chữ mà vẫn giữ chuyển đổi Follow cực tốt.

---

## 3. KHO Ý TƯỞNG NGHỀ KHÔNG CÓ THẬT (CHO CÁC TẬP TIẾP THEO)

- **Tập 04**: *Một ngày làm nhân viên lau kính... tòa tháp cao 5.000m xuyên tầng mây (lương 400 triệu/tháng)*.
- **Tập 05**: *Một ngày làm bác sĩ thú y... khám răng cho khủng long T-Rex (lương 600 triệu/tháng)*.
- **Tập 06**: *Một ngày làm nhân viên trực đêm... trạm xăng nằm giữa sa mạc không có trên bản đồ*.
- **Tập 07**: *Một ngày làm thợ dọn phòng... khách sạn dưới đáy vực dung nham núi lửa*.
- **Tập 08**: *Một ngày làm người cho ăn... tại thủy cung nuôi sinh vật tiền sử Megalodon*.
- **Tập 09**: *Một ngày làm tài xế xe buýt tuyến cuối 00:00 chạy xuyên qua vùng sương mù thời gian*.

---

## 4. CÁCH CHẠY TRÊN MINIMAX H3 DIRECTOR & CHECKLIST XUẤT FILE

### Cách chạy
1. Mở file JSON trong `kich-ban/NGHE_KHONG_CO_THAT/` ở **Tab 1** (hoặc nạp nhiều tập vào **Tab 6 — Sản xuất hàng loạt**).
2. **Tab 2**: Sinh đủ 4 hoặc 5 ảnh GoPro POV → xem nhanh các tấm ảnh đã đủ chân thực, có bàn tay/dụng cụ ở tiền cảnh và không có chữ/HUD chưa.
3. **Tab 3**: Render cả 4 hoặc 5 cảnh (`ref2va` + `dialogue_fast`).
4. **Tab 5**: Bật **`Tự động ghép cứng VietSub vào video`** (chọn `1/3 dưới`, cỡ chữ `36–38`, tắt tên vật phẩm phía trên, để fade-out = `0`) → Ghép video hoàn chỉnh!

### Checklist 6 điểm bắt buộc trước khi xuất JSON mới
1. Kiểm tra `kich-ban/NGHE_KHONG_CO_THAT/DANH_SACH_NGHE_KHONG_CO_THAT_DA_DUNG.md` để **0% trùng nghề**.
2. **CHỈ dùng 4 hoặc 5 ảnh POV (`start_frame`, `remove_bg: false`) & 4 hoặc 5 cảnh** sao cho **tổng thời lượng thực tế `< 45s`**:
   - **Bản 4 cảnh**: `8-9-10-9s` (~37.0s) hoặc `8-10-10-9s` (~37.7s).
   - **Bản 5 cảnh**: `8-8-8-10-9s` (~43.6s) hoặc `8-8-8-9-9s` (~42.8s) *(không dùng `8-9-9-10-9s` vì sau snap frame sẽ lên ~46.4s > 45s)*.
   - Dùng `workflow: "ref2va"`, `action_preset: "dialogue_fast"`.
3. **0% thoại / 0% giọng đọc trong video gốc H3**: Không có dấu ngoặc kép thoại `\"...\"`, không có `voice`, `narrates`, `speaks`, `voiceover` trong `summary`, `detail`, `sound`.
4. `prompt.sound` có câu khóa cấm thoại (`Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music...`) và mô tả chi tiết **3 lớp âm thanh môi trường + foley + SFX theo mốc giây**.
5. `subs[]` viết hoàn toàn bằng **tiếng Việt tự nhiên, hài hước**, kiểm soát chặt tốc độ đọc TTS (**tối đa ~3.3 tiếng/giây**, khoảng nghỉ giữa 2 dòng `>= 0.25s`); riêng **Cảnh cuối (khuyến nghị `9s`) chỉ chia đúng 2 nhịp ngắn gọn, tổng tối đa 22–26 tiếng (CTA 9–11 tiếng) và `to <= duration - 0.5s`** để tuyệt đối không bị nói nhanh hay cắt hụt chữ cuối.
6. `non_diegetic_music` tắt nhạc nền, file JSON hợp lệ UTF-8 và chạy `validate_project` không lỗi.
