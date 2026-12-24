# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — NHẬT KÝ NỘI TÂM THÚ CƯNG & ĐỒ VẬT VIỆT NAM (INNER MONOLOGUE + VIENEU TTS)

Tài liệu này là hướng dẫn thiết kế dòng video hài hước dễ chia sẻ **Nhật Ký Nội Tâm Thú Cưng & Đồ Vật Đời Thường Việt Nam (Inner Monologue Documentary)** tối ưu cho **MiniMax H3 Director + lồng tiếng hậu kỳ VieNeu-TTS v3 Turbo**:
- **Điểm đột phá so với Phỏng Vấn Đồ Vật cũ (0% MẤP MÁY MIỆNG — 100% CHÂN THỰC)**:
  - **TUYỆT ĐỐI KHÔNG ghép mắt/miệng hoạt hình lên đồ vật, KHÔNG để động vật mở miệng nói chuyện!**
  - Nhân vật (chú mèo mướp ta, chiếc xe máy số cũ, nồi cơm điện phòng trọ...) giữ **100% ngoại hình & hành vi đời thật Việt Nam** (`100% real-life authentic Vietnamese documentary footage, zero cartoon eyes, zero talking mouth, zero CGI`).
  - Toàn bộ sức hấp dẫn đến từ **giọng đọc nội tâm (suy nghĩ trong đầu)** cực xéo xắt, cà khịa, đúng tâm lý dân Việt Nam do **VieNeu-TTS v3 Turbo** lồng ở hậu kỳ — khớp từng ánh mắt lườm của mèo, tiếng đề xe máy khục khặc, hay nắp nồi cơm điện sôi trào!
  - Vì **không hề có miệng nói**, video nhìn như clip đời thật quay bằng điện thoại và **100% không bao giờ bị lỗi lệch khẩu hình** khi dùng VieNeu!
- **Triết lý âm thanh (KHÓA CỨNG 0% THOẠI Ở H3 → NHƯỜNG SÂN CHO VIENEU TTS)**:
  - MiniMax H3 chỉ tạo **âm thanh thật 100% của thú cưng / đồ vật & môi trường Việt Nam** (`Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music` — VD: tiếng bát inox trống, tiếng chân mèo, tiếng đề xe máy nổ pô, tiếng nồi cơm sôi bọt `xèo` và nút bật `tách`!).
  - Lời độc thoại nội tâm đặt hoàn toàn trong `subs[]` để **VieNeu-TTS v3 Turbo** đọc mượt ở tốc độ **3.0–3.8 từ/giây**, dành riêng mốc `"(SFX!! ...)"` ở đầu Cảnh 3 để tiếng động vật lý thật nổ rõ 100%!

---

## 1. CẤU TRÚC NHỊP KỂ CHUYỆN 4 CẢNH (~35–36 GIÂY/TẬP)

1. **Cảnh 1 (`8s` — Hook cảnh ngộ éo le đời thường)**:
   - Cận cảnh chân thực nhân vật (mèo mướp ngồi nhìn bát trống lúc chiều tà, xe máy số cũ đậu sân nắng, nồi cơm điện cuối tháng bật nút đỏ) + câu nội tâm than thở đánh trúng nỗi lòng người Việt.
2. **Cảnh 2 (`9s` — Diễn biến hài hước / "Bóc phốt" chủ nhân)**:
   - Hành động đời thật cực duyên (mèo thò chân khều ly nước sát mép bàn, xe máy gồng mình chở nặng leo dốc, mở nắp nồi cơm toàn mì tôm với trứng) + lời nội tâm cà khịa mặn mòi.
3. **Cảnh 3 (`10s` — Cao trào "lật mặt" / sự cố cười ra nước mắt!)**:
   - Đúng `0.6s–2.4s`: Chèn caption SFX dạng `"(CẠCH!! ...)"` / `"(XÈO!! TÁCH!!)"` để VieNeu tự bỏ qua (`skip_sfx_captions: True`), cho tiếng động thật nổ rõ 100%.
   - `2.7s–9.6s`: Phản ứng hài hước đỉnh điểm (mèo phi ra nằm lăn kềnh giả vờ đói lả, xe máy phụt khói vượt dốc ngoạn mục, chủ lấy đũa kẹp giấy chặn nút nồi cơm điện).
4. **Cảnh 4 (`8s` — Cái kết dễ thương + Câu hỏi kéo bình luận đồng cảm + CTA theo dõi kênh)**:
   - Chia **3 nhịp gọn** tối ưu VieNeu:
     - Nhịp 1 (`0.3–2.8s`): Cảnh thư giãn bình yên (mèo nhai hạt rộp rộp, xe nghỉ dưới bóng cây, tô mì trứng nóng bốc khói).
     - Nhịp 2 (`3.0–5.4s`): Câu hỏi chạm đúng trải nghiệm thật để khán giả ùa vào bình luận kể chuyện nhà mình!
     - Nhịp 3 (`5.6–7.9s`): **CTA kêu gọi theo dõi kênh** (*"Theo dõi kênh để nghe thêm nhiều nhật ký nội tâm hài hước nhé!"*).

---

## 2. CHECKLIST 6 ĐIỂM BẮT BUỘC TRƯỚC KHI XUẤT JSON

1. Kiểm tra `kich-ban/NOI_TAM_DO_VAT_THU_CUNG/DANH_SACH_NOI_TAM_DA_DUNG.md` để **0% trùng nhân vật/chủ đề**.
2. Đủ **4 ảnh thật 100% (`start_frame`, `remove_bg: false`)** và **4 cảnh (`8-9-10-8s`)**, `workflow: "ref2va"`, `action_preset: "dialogue_fast"`, **TUYỆT ĐỐI KHÔNG ghép mắt/miệng lên đồ vật và KHÔNG có cảnh người/vật mở miệng nói**.
3. **0% thoại ở H3**: Đầu `prompt.sound` có chuỗi khóa `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music...`; chỉ giữ tiếng động vật lý thật (không để mèo kêu như giọng người, chỉ tiếng chân/nhai hạt/chìa khóa/máy nổ/nồi sôi).
4. **Chuẩn VieNeu TTS trong `subs[]`**: Tốc độ đọc **≤ 4.0 từ/giây**, văn phong hài hước tự nhiên chuẩn tiếng Việt nói, Cảnh 3 có 1 nhịp thuần SFX dạng `"(...!!)"`.
5. **Cảnh 4 (`8s`) đủ 3 nhịp** (`0.3–2.8s` cái kết dễ thương → `3.0–5.4s` câu hỏi đồng cảm kéo bình luận → `5.6–7.9s` CTA theo dõi kênh).
6. Chạy `h3_director.schema.validate_project` không lỗi và đặt `non_diegetic_music: None` (thêm nhạc nền vui nhộn nhẹ ở Tab 5).
