# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — GIẢ THUYẾT SIÊU THỰC "ĐIỀU GÌ XẢY RA NẾU...?" (WHAT-IF LIVE-ACTION + VIENEU TTS)

Tài liệu này là hướng dẫn thiết kế dòng video khoa học giả tưởng siêu thực **Điều Gì Xảy Ra Nếu...? (What-If Live-Action Documentary)** tối ưu cho **MiniMax H3 Director + lồng tiếng hậu kỳ VieNeu-TTS v3 Turbo**:
- **Triết lý hình ảnh (100% ĐIỆN ẢNH TÀI LIỆU / FLYCAM / POV KHÔNG CẢNH NGƯỜI NÓI)**:
  - Toàn bộ khung hình là góc quay góc rộng thành phố Việt Nam/thế giới, flycam đại dương, góc nhìn ban công, đường phố hoặc quỹ đạo Trái Đất — **TUYỆT ĐỐI KHÔNG quay cận mặt người nói chuyện** (0% lỗi lệch khẩu hình khi lồng giọng VieNeu!).
  - Sử dụng hình ảnh siêu thực giàu hiệu ứng vật lý mà MiniMax H3 render đẹp nhất: ô tô và nước sông lơ lửng giữa trời, đáy đại dương lộ thiên rặng núi ngầm, bầu trời 12 giờ trưa sập tối đóng băng trong tuyết...
  - Không HUD, không chữ số đọc được trên màn hình (`zero HUD, zero floating UI, zero readable text`).
- **Triết lý âm thanh (KHÓA CỨNG 0% THOẠI Ở H3 → NHƯỜNG SÂN CHO VIENEU TTS)**:
  - MiniMax H3 chỉ tạo **âm thanh thiên nhiên / đô thị / thảm họa vật lý siêu thực 3 lớp** (`Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music`).
  - Giọng thuyết minh khoa học cuốn hút chạy hoàn toàn bằng **VieNeu-TTS v3 Turbo** từ mảng `subs[]`, giữ tốc độ nói tự nhiên **3.0–3.8 từ/giây**, dành riêng mốc `"(SFX!! ...)"` ở đầu Cảnh 3 để nổ hiệu ứng âm thanh thảm họa ở 100% âm lượng!

---

## 1. CẤU TRÚC NHỊP KỂ CHUYỆN 4 MỐC THỜI GIAN (~35–38 GIÂY/TẬP)

1. **Cảnh 1 (`8s` — Hook câu hỏi gây sốc + Mốc 1: Biến cố bắt đầu)**:
   - Mở đầu ngay bằng câu hỏi *"Điều gì xảy ra nếu...?"* kết hợp cảnh tượng bất thường lập tức xảy ra giữa đời thực quen thuộc (giữa 12 giờ trưa nắng, giữa bãi biển, giữa đường phố đông xe...).
2. **Cảnh 2 (`9–10s` — Mốc 2: Quy mô leo thang choáng ngợp)**:
   - Đẩy góc máy lên rộng / flycam cho thấy hậu quả khoa học kinh ngạc ở quy mô thành phố hoặc hành tinh (nước sông bay lên trời, rãnh Mariana lộ đáy, cả thành phố phủ sương muối giữa ban ngày...).
3. **Cảnh 3 (`10s` — Mốc 3: Cao trào vật lý bùng nổ!)**:
   - Đúng `0.6s–2.4s`: Chèn caption SFX dạng `"(ẦM!! RẦM!! 🌍💥)"` để VieNeu tự bỏ qua (`skip_sfx_captions: True`), nhường 100% âm lượng cho cú nổ thảm họa (trọng lực bật lại kéo mọi thứ rơi ầm, siêu bão hơi nước sét tím, mặt sông đóng băng nứt toác...).
   - `2.7s–9.6s`: VieNeu giải thích ngắn gọn cực cuốn hậu quả khoa học ngay lúc cao trào diễn ra.
4. **Cảnh 4 (`8s` — Mốc 4: Kết cục bất ngờ + Câu hỏi kéo tranh luận + CTA theo dõi kênh)**:
   - Chia **3 nhịp gọn** tối ưu VieNeu:
     - Nhịp 1 (`0.3–2.8s`): Kết cục sau biến cố / sự thật khoa học chốt hạ.
     - Nhịp 2 (`3.0–5.4s`): Câu hỏi giả định kích thích tranh luận cực mạnh (*"Có 10 giây báo trước, bạn sẽ bám vào đâu?"*).
     - Nhịp 3 (`5.6–7.9s`): **CTA kêu gọi theo dõi kênh** (*"Theo dõi kênh ngay để khám phá thêm nhiều giả thuyết bất ngờ nhé!"*).

---

## 2. CHECKLIST 6 ĐIỂM BẮT BUỘC TRƯỚC KHI XUẤT JSON

1. Kiểm tra `kich-ban/GIA_THUYET_WHAT_IF/DANH_SACH_WHAT_IF_DA_DUNG.md` để **0% trùng giả thuyết**.
2. Đủ **4 ảnh điện ảnh (`start_frame`, `remove_bg: false`)** và **4 cảnh (`8-9-10-8s` hoặc `8-10-10-8s`)**, `workflow: "ref2va"`, `action_preset: "dialogue_fast"`, **0% cảnh mặt người nói**.
3. **0% thoại ở H3**: Đầu `prompt.sound` bắt buộc có chuỗi khóa `Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music...`; không dấu ngoặc kép thoại trong `summary`, `detail`, `sound`.
4. **Chuẩn VieNeu TTS trong `subs[]`**: Giữ tốc độ đọc **≤ 4.0 từ/giây**, viết tiếng Việt tự nhiên rõ số/đơn vị, Cảnh 3 có 1 nhịp đầu thuần SFX dạng `"(...!!)"`.
5. **Cảnh 4 (`8s`) đủ 3 nhịp** (`0.3–2.8s` kết cục → `3.0–5.4s` câu hỏi kéo bình luận → `5.6–7.9s` CTA theo dõi kênh).
6. Chạy `h3_director.schema.validate_project` không lỗi và đặt `non_diegetic_music: None` (chọn nhạc nền khoa học kịch tính ở Tab 5).
