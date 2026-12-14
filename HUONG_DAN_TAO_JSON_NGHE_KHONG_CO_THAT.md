# HƯỚNG DẪN TẠO KỊCH BẢN JSON CHUẨN — MỘT NGÀY ĐI LÀM NGHỀ KHÔNG CÓ THẬT (POV GOPRO VLOG)

Tài liệu này là hướng dẫn thiết kế dòng video đột phá **Vlog GoPro POV "Một Ngày Đi Làm Nghề Không Có Thật"** cho khán giả Việt Nam trên **MiniMax H3 Director**:
- **Phong cách hình ảnh**: 100% **góc nhìn thứ nhất gắn ngực / trong mũ bảo hộ (First-Person GoPro / Helmet-Cam POV)**, ống kính góc rộng hơi cong tự nhiên, đôi bàn tay đeo găng làm việc thật xuất hiện ở tiền cảnh cầm đèn pin / thẻ từ / mỏ hàn / hộp đồ ăn — **TUYỆT ĐỐI KHÔNG hoạt hình 3D hay giao diện HUD game**.
- **Nhịp kể chuyện 4 cảnh cực cuốn (~35–38 giây/tập)**:
  1. **Cảnh 1 (`8s` — Hook lương khủng + Check-in ca làm)**: Mở đầu thẳng vào công việc kỳ lạ + mức lương gây tò mò (*"lương 200–500 triệu/tháng"*).
  2. **Cảnh 2 (`9–10s` — Nhiệm vụ thường ngày siêu dị + Nội quy ngầm)**: Làm việc tay chân thật giữa bối cảnh không tưởng kèm 1 câu "nội quy sinh tồn" khiến người xem căng thẳng tò mò.
  3. **Cảnh 3 (`10s` — Sự cố bất ngờ giữa ca!)**: Khoảnh khắc kịch tính/thót tim xảy ra ngay trước ống kính (bóng tay đập rầm vào cửa kính mờ, mắt thủy quái khổng lồ mở ra dưới đáy biển, mưa thiên thạch rơi sát đầu...) nhưng nhân vật phản ứng bằng giọng bình thản/hài hước kiểu dân đi làm Việt Nam.
  4. **Cảnh 4 (`8s` — Tan ca an toàn + Câu hỏi kéo bình luận)**: Kết thúc ca làm, bước ra ánh sáng / hoàn thành đơn, chốt bằng câu hỏi tự nhiên kích thích tranh luận (*"Lương X trăm triệu nhưng hơi rụng tóc, anh em có dám ứng tuyển không?"*).

---

## 1. CẤU TRÚC JSON CHUẨN (`schema_version: "1.0"`, `workflow: "ref2va"`, `dialogue_fast`)

- Mỗi tập gồm **4 ảnh keyframe POV riêng biệt** (`remove_bg: false`, `type: "start_frame"`) tương ứng 4 phân cảnh tiến triển (Check-in → Làm việc → Sự cố → Tan ca) để chuyển bối cảnh mượt mà, không bị lỗi morphing.
- Mỗi cảnh dùng `workflow: "ref2va"`, `action_preset: "dialogue_fast"` (6 bước siêu nhanh), `refs: ["POV_..._S0X"]`.
- **Voiceover tiếng Việt sạch tuyệt đối (CHỐNG NÓI TIẾNG LẠ 100%)**:
  - **Chỉ 1 người dẫn duy nhất / 1 shot**, khóa 1 Voice Profile cố định suốt cả tập (`clear, natural, casual young Northern/Southern Vietnamese male voice (26yo)`).
  - **Tốc độ nói chậm vừa chuẩn `2.4 – 3.0 từ/giây`** (`8s` tối đa **16–19 từ**, `9s` tối đa **18–21 từ**, `10s` tối đa **20–22 từ**), luôn chừa khoảng thở **`from >= 0.6s`** và **`to <= duration - 0.6s`**, ngắt hơi bằng dấu phẩy/chấm mỗi 5–8 từ.
  - **Clean Vocal Space — CẤM hiệu ứng làm méo/nghẹt giọng**: Tuyệt đối **KHÔNG** viết `muffled`, `dive-helmet comms filter`, `radio filter`, `distorted`, hay tiếng ồn lớn đè trùng lên giọng nói — tiếng méo/bọt khí dày sẽ làm hỏng thanh điệu tiếng Việt khiến H3 đọc sang tiếng lạ! Giữ nền âm môi trường rất êm nhẹ khi đang nói, chỉ cho SFX mạnh (đập kính `RẦM`, tiếng gầm đáy biển, thiên thạch nổ) vang lên **trước khi bắt đầu thoại (`0.0s–1.8s`)** hoặc **sau khi thoại kết thúc hoàn toàn**.
  - **100% thuần Việt** trong câu thoại (viết số bằng chữ tiếng Việt, tránh từ ngoại lai/phiên âm như `"mi-li"`, `"game"`, `"HUD"`, hay chữ tượng thanh dài `"ÙUUUUÙÙ"` trong `prompt.sound`).
- **Không nhạc nền (`non_diegetic_music: None`)**: Giữ độ trong trẻo tối đa cho giọng nói tiếng Việt và cảm giác vlog hiện trường thật 100%.
- **VietSub gắn cứng (`subs[]`)**: Đồng bộ từng câu thoại tiếng Việt, tự động burn vào video ở Tab 5 / Tab 6.

---

## 2. 5 QUY TẮC VÀNG ĐỂ VIDEO GOPRO POV CHÂN THỰC & DỄ TRIỆU VIEW

1. **Giữ "mỏ neo bàn tay & dụng cụ" ở tiền cảnh**: Mọi ảnh gốc đều có đôi bàn tay đeo găng thật ở cạnh dưới khung hình đang cầm thẻ từ, đèn pin, mỏ hàn, vô lăng xe buggy, ly cà phê... để não người xem tin ngay lập tức đây là cảnh quay GoPro thật.
2. **Tương phản giữa bối cảnh điên rồ ↔ giọng kể cực bình thản đời thường**: Bí quyết gây nghiện của dòng này là **giọng nói rất Việt Nam, rất đời** (than kẹt xe, cá mập cắn cáp, sợ khách đánh 1 sao, rụng tóc vì deadline) đặt giữa bối cảnh cực kỳ choáng ngợp.
3. **Không chữ, không logo, không giao diện HUD game** trong ảnh (`zero HUD, zero floating UI, zero readable text, zero logos`) — mọi chữ hiển thị chỉ dùng VietSub sắc nét từ hệ thống hậu kỳ.
4. **Âm thanh tạo cao trào ở Cảnh 3**: Cảnh 3 luôn có 1 âm thanh gây giật mình/nổi da gà đúng nhịp (`"RẦM!"` đập kính thép, tiếng gầm siêu trầm dưới đáy đại dương, tiếng thiên thạch rít xé qua mặt đất) khiến người xem không thể lướt qua.
5. **Tạo cảm giác series dài kỳ**: Mỗi tập kết thúc bằng lời rủ ứng tuyển hoặc hỏi tập sau muốn xem nghề gì — cực dễ gom người theo dõi thật.

---

## 3. KHO Ý TƯỞNG NGHỀ KHÔNG CÓ THẬT (CHO CÁC TẬP TIẾP THEO)

- **Tập 04**: *Một ngày làm nhân viên lau kính... tòa tháp cao 5.000m xuyên tầng mây (lương 400 triệu/tháng)*.
- **Tập 05**: *Một ngày làm bác sĩ thú y... khám răng cho khủng long T-Rex (lương 600 triệu/tháng)*.
- **Tập 06**: *Một ngày làm nhân viên trực đêm... trạm xăng nằm giữa sa mạc không có trên bản đồ*.
- **Tập 07**: *Một ngày làm thợ dọn phòng... khách sạn dưới đáy vực dung nham núi lửa*.
- **Tập 08**: *Một ngày làm người cho ăn... tại thủy cung nuôi sinh vật tiền sử Megalodon*.
- **Tập 09**: *Một ngày làm tài xế xe buýt tuyến cuối 00:00 chạy xuyên qua vùng sương mù thời gian*.

---

## 4. CÁCH CHẠY TRÊN MINIMAX H3 DIRECTOR

1. Mở file JSON trong `kich-ban/NGHE_KHONG_CO_THAT/` ở **Tab 1** (hoặc nạp cả 3 tập vào **Tab 6 — Sản xuất hàng loạt**).
2. **Tab 2**: Sinh 4 ảnh GoPro POV → xem nhanh 4 tấm ảnh đã đủ chân thực & ấn tượng chưa.
3. **Tab 3**: Render cả 4 cảnh (`ref2va` + `dialogue_fast`).
4. **Tab 5**: Bật **`Tự động ghép cứng VietSub vào video`** (chọn `1/3 dưới`, cỡ chữ `36–38`, tắt tên vật phẩm phía trên, để fade-out = `0`) → Ghép video hoàn chỉnh!
