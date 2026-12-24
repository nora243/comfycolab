# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — NỘI QUY SINH TỒN ĐỜI THƯỜNG (CREEPY RULES POV + VIENEU TTS)

Tài liệu này là hướng dẫn thiết kế dòng video tương tác cao **Nội Quy Sinh Tồn Đời Thường (Creepy Rules POV)** tối ưu cho **MiniMax H3 Director + lồng tiếng hậu kỳ VieNeu-TTS v3 Turbo**:
- **Triết lý hình ảnh (0% CẢNH NGƯỜI NÓI — 0% LỆCH KHẨU HÌNH)**:
  - 100% **góc nhìn thứ nhất (GoPro / Smartphone POV)**, góc nhìn hành lang, cánh cửa, gương mờ, rèm cửa sổ, vật thể đời thường Việt Nam — **TUYỆT ĐỐI KHÔNG quay cận mặt người đang nói chuyện**.
  - Mỏ neo sự thật ở tiền cảnh: đôi bàn tay người Việt bình thường đang tra chìa khóa, bấm nút thang máy, kéo rèm, rút dây điện thoại, cầm ly cà phê sáng...
  - Không chữ/số đọc được trên tờ giấy, biển báo, màn hình (`zero readable text, zero HUD, zero logos`).
- **Triết lý âm thanh (KHÓA CỨNG 0% THOẠI Ở H3 → NHƯỜNG SÂN CHO VIENEU TTS)**:
  - MiniMax H3 **TUYỆT ĐỐI KHÔNG sinh lời thoại hay giọng nói** (`Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music`), chỉ sinh **âm thanh hiện trường rợn người + tiếng động cận cảnh (foley) + cú nổ SFX Cảnh 3**.
  - Toàn bộ lời kể chuyện rùng rợn / kịch tính đặt trong `subs[]` để **Tab 5 (VieNeu-TTS v3 Turbo)** tự động đọc khớp dòng thời gian và ghép cứng VietSub!
  - **Định mức tối ưu cho VieNeu-TTS (`max_fit_speed <= 1.25`)**: Mỗi nhịp `subs[]` giữ tốc độ tự nhiên **3.0–3.8 từ/giây** (VD nhịp `3.5s` ≈ `10–13 từ`; nhịp `2.4s` ≈ `8–9 từ`). Riêng khoảnh khắc nổ SFX Cảnh 3 dùng đúng dạng `"(CỐC CỐC!! 🚪❄️)"` để VieNeu tự bỏ qua (`skip_sfx_captions: True`), nhường 100% âm lượng cho tiếng động thật của H3!

---

## 1. CẤU TRÚC NHỊP KỂ CHUYỆN 4 CẢNH (~35–38 GIÂY/TẬP)

1. **Cảnh 1 (`8s` — Hook bối cảnh đời thường cực quen + Phát hiện tờ nội quy)**:
   - Mở đầu bằng bối cảnh người Việt nào cũng từng trải (thuê trọ giá rẻ trung tâm, đi thang máy 2h sáng, nhận phòng khách sạn tầng 13...) + thao tác tay mở cửa/quẹt thẻ/bấm nút.
   - VieNeu chốt ngay hook tò mò (*"Thuê phòng trọ trung tâm 900 nghìn, nhưng chủ nhà để lại 4 nội quy kỳ lạ..."*).
2. **Cảnh 2 (`9–10s` — Điều 1 & Điều 2 — Dựng bầu không khí rợn gáy)**:
   - Hình ảnh kiểm tra phòng/hành lang, ánh đèn vàng nhấp nháy, cửa kính phản chiếu tối, tiếng môi trường rợn nhẹ.
   - VieNeu đọc lần lượt **Điều 1** và **Điều 2** rõ ràng, lạnh sống lưng.
3. **Cảnh 3 (`10s` — Biến cố nổ tung + Điều 3 & Điều 4 sinh tử!)**:
   - Đúng `0.8s–2.4s`: Chèn caption SFX dạng `"(CỐC CỐC!! 🚪❄️)"` để VieNeu im lặng nhường cú nổ SFX cực mạnh (tiếng gõ cửa, thang máy dừng tầng tối, chuông điện thoại bàn réo giữa đêm...).
   - `2.6s–9.6s`: Đôi tay POV phản ứng gấp gáp làm đúng theo **Điều 3 & Điều 4** để sống sót qua khoảnh khắc thót tim.
4. **Cảnh 4 (`8s` — Sáng hôm sau bình an + Câu hỏi kéo bình luận + CTA theo dõi kênh)**:
   - Chia **3 nhịp gọn** tối ưu VieNeu:
     - Nhịp 1 (`0.3–2.8s`): Ánh sáng ban ngày / bước ra an toàn + cảm giác nhẹ nhõm.
     - Nhịp 2 (`3.0–5.4s`): Câu hỏi tranh luận cực gắt kéo bình luận (*"Giá 900 nghìn mà gặp Điều 4, bạn dám ở không?"*).
     - Nhịp 3 (`5.6–7.9s`): **CTA kêu gọi theo dõi kênh** (*"Theo dõi kênh ngay để xem thêm nhiều nội quy bất ngờ nhé!"*).

---

## 2. CHECKLIST 6 ĐIỂM BẮT BUỘC TRƯỚC KHI XUẤT JSON

1. Kiểm tra `kich-ban/NOI_QUY_SINH_TON/DANH_SACH_NOI_QUY_DA_DUNG.md` để **0% trùng bối cảnh**.
2. Đủ **4 ảnh POV (`start_frame`, `remove_bg: false`)** và **4 cảnh (`8-9-10-8s` hoặc `8-10-10-8s`)**, `workflow: "ref2va"`, `action_preset: "dialogue_fast"`, **0% cảnh mặt người nói**.
3. **0% thoại ở H3**: Không có dấu ngoặc kép thoại `"..."`, không có từ khóa giọng nói trong `summary`, `detail`, `sound`; đầu `prompt.sound` có câu khóa `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music...`.
4. **Chuẩn VieNeu TTS trong `subs[]`**:
   - Văn phong tiếng Việt nói tự nhiên, tránh viết tắt khó đọc (viết `900 nghìn`, `2 giờ sáng`, `tầng 13`).
   - Tốc độ trung bình **≤ 4.0 từ/giây** mỗi nhịp phụ đề để VieNeu đọc mượt không bị tua gấp.
   - Cảnh 3 có 1 nhịp đầu thuần SFX dạng `"(...!!)"` để VieNeu tự động bỏ qua, không đọc thành tiếng.
5. **Cảnh 4 (`8s`) có đủ 3 nhịp** (`0.3–2.8s` kết thúc an toàn → `3.0–5.4s` câu hỏi kéo bình luận → `5.6–7.9s` CTA theo dõi kênh).
6. Chạy `h3_director.schema.validate_project` không lỗi và tắt `non_diegetic_music` (nhạc nền rùng rợn nhẹ thêm bằng thư viện BGM ở Tab 5).

---

## 3. GỢI Ý CÀI ĐẶT TAB 5 KHI DÙNG VIENEU TTS
- Bật **Lồng tiếng AI (VieNeu-TTS v3 Turbo)**, chọn giọng Nam trầm hoặc Nữ kể chuyện, tốc độ `1.0`, `skip_sfx_captions = Bật`.
- `sfx_duck_level = 0.45` (khi VieNeu đọc, tiếng môi trường tự nhỏ xuống; đến mốc `(CỐC CỐC!!)` VieNeu im nên tiếng gõ cửa bật 100%!).
- Ghép cứng VietSub ở **1/3 dưới**, cỡ chữ `36–38`, fade-out = `0`.
