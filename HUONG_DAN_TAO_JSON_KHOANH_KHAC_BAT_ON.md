# Hướng Dẫn Tạo Kịch Bản JSON — Khoảnh Khắc Bất Ổn (Bản Thuần Viral 10s · 1 Cảnh Duy Nhất + Outro Tiếng Cười)

> **Tài liệu chuẩn hóa** cho series `KHOANH_KHAC_BAT_ON` chạy trên pipeline `VideoStudio` / `ComfyColab (H3 Director)`.
> **Mục tiêu:** Nhịp viral siêu gọn **1 cảnh `10s` duy nhất** (không Extend), kịch tính cao từ giây đầu đến giây cuối, 0% thừa thãi, 0% lỗi lùi lên dốc, **kết hợp Tab 5 Outro tiếng cười khán giả + tắt đen dần (`~11.5–12.5s` thành phẩm)**.

---

## 1. Cấu Trúc Chuẩn 10s Single-Shot (Nhanh · Kịch Tính · Dễ Loop)

| Mốc giây | Nhịp hành động trong `SHOT_01` (`10s`, Standalone) | Vai trò giữ chân |
|---|---|---|
| `0.0s–2.5s` | Khoảnh khắc bình yên / đáng yêu ban đầu (con nhỏ trượt vào tay đón ở Mùa 1, hoặc chăm sóc/cho ăn/tạo dáng rất chill ở Mùa 2) cùng người mặc đồ tương phản | Hook đáng yêu / bình yên ngay 2 giây đầu |
| `2.5s–4.2s` | Tín hiệu bất ổn bắt đầu xuất hiện (bố/mẹ lao xuống đỉnh dốc, thú rùng mình, mèo thu người, đàn chim/vịt lao tới, hải âu sà xuống…) | Kéo kịch tính tức thì |
| `4.2s–6.8s` | Cao trào slapstick bùng nổ an toàn (sóng bùn/nước/tuyết, bão bọt xà phòng, nổ mây bột mì, vòi nước Beluga, bão lá vàng, đậu kín đầu, cướp kem/mũ rơm…) | Điểm bùng nổ hài hước giữ chân |
| `6.8s–10.0s` | Gương mặt bất lực quay nhìn camera chớp mắt chậm bên cạnh thú cưng/động vật vẫn cực kỳ vui vẻ | Điểm dừng hoàn hảo cho **tắt đen dần + tiếng cười khán giả** |

**Tại sao rút về 10s bỏ Extend?**
- **Loại bỏ 100%** tình trạng AI tự bịa hành động thừa hoặc lùi ngược lên dốc khi kéo dài 20s.
- **Tốc độ tạo video nhanh gấp đôi** (chỉ 1 clip `10s` / tập trên VideoStudio).
- **Tỷ lệ xem hết & tua lại cao hơn hẳn**, khớp hoàn hảo với hiệu ứng **Outro SFX + Fade-to-Black** trên Tab 5.

---

## 2. Quy Tắc An Toàn AI, Chống Chia Khung & Chống Phi Lý

1. **Chống chia khung hình (Anti-Split-Screen):**
   - **CẤM** các từ khóa ghép ô (`3-tier`, `three-tier`, `multi-panel`, `three-panel`, `triptych`, `split-screen`, `collage`) và tránh mô tả máng trượt cong dài (`long ... curving`).
   - **BẮT BUỘC** dùng **`Single continuous unbroken wide-angle shot (no split-screen, no collage, no panels)`** với con dốc thẳng thấy liền từ đỉnh xuống đáy.
2. **Khóa hướng người & ánh mắt (Chống nhìn camera & giữ bố cục rõ ràng):**
   - Với Mùa 1 (Tập 01–10 trượt dốc): người chăm sóc đứng/quỳ ở **mép dưới bên phải hoặc trái ở góc nghiêng 3/4 quay NGƯỢC LÊN DỐC**, 2 tay vươn về phía chân dốc, **mắt khóa chặt vào con vật nhỏ (`NOT looking at camera` / `never looking at camera`)** suốt `0.0s–6.8s`, mô tả rõ thú con trượt **`one continuous visible path`** thẳng dọc mặt dốc vào tay đón và né thêm ra cùng mép ngoài.
   - Với Mùa 2 (Tập 11–20 tình huống đa dạng không trượt dốc): người chơi/người chăm sóc đứng/ngồi/quỳ ở **góc nghiêng 3/4 hướng về tâm hành động** (bồn tắm, âu bột, cành thông, hồ bơi Beluga, sân quê, cầu gỗ, cầu cảng, đống lá, đài phun nước, lan can gỗ), **mắt khóa chặt vào vật thể/con vật (`NOT looking at camera` / `never looking at camera`)** suốt `0.0s–6.8s`.
   - **Chỉ sau khi dính cú chốt bất ổn (`6.8s–10.0s`)** nhân vật mới **`turn toward the camera`** chớp mắt bất lực (khớp hoàn hảo lúc tắt đen dần + tiếng cười khán giả).
3. **An toàn & Tách làn (0 chấn thương, 0 glitch dính người–thú):**
   - Cấm `crush`, `crushes`, `crushing`, `trample`, `tramples`, `slams into him`, `hits him`, `strikes him`, `violent`, `violently`, `injury`, `blood`, `gore`, `danger`.
   - Người chăm sóc **luôn dạt sang bên an toàn**; thú lớn rơi vào vùng trống **ngay bên cạnh** tạo sóng tạt hài hước.
3. **Trang phục sáng màu tương phản:** áo thun trắng, phao đỏ, polo vàng nhạt, sơ mi trắng, rashguard cam, áo vàng neon… để hiệu ứng trước/sau rõ nhất.
4. **Chống chi tiết phi lý:**
   - Cấm từ khóa đồng hồ (`clock`, `watch`, `watching`, `alarm`, `pendulum`, `timepiece`, `đồng hồ`).
   - Cấm `smartphone flashlight`, `phone light`, `sneaker laces`, `shoelaces`, không mâu thuẫn đèn pin giữa trời sáng.
   - Không HUD, UI, chữ nổi, logo, watermark.

---

## 3. Danh Sách 20 Tập (`kich-ban/KHOANH_KHAC_BAT_ON/` · 10s/tập)

### Mùa 1 (Tập 01–10): Dốc Trượt & Sóng Bất Ổn

| Tập | File JSON | Cặp động vật | Bối cảnh & trang phục | Cú chốt slapstick (`4.2–6.8s`) |
|---:|---|---|---|---|
| 01 | `kkbo_01_voi_con_voi_me_truot_doc_bun.json` | Voi con & Voi mẹ | Dốc bùn đỏ rừng · áo thun trắng | Sóng bùn đỏ cam ướt từ đầu tới chân |
| 02 | `kkbo_02_gau_truc_con_gau_truc_me_lan_doc_tuyet.json` | Gấu trúc con & Gấu trúc mẹ | Dốc tuyết rừng trúc · áo phao đỏ | Quả cầu tuyết tung trắng xóa áo đỏ |
| 03 | `kkbo_03_ha_ma_con_ha_ma_me_nhay_ho_nuoc.json` | Hà mã con & Hà mã mẹ | Máng đá hồ cạn · polo vàng nhạt | Bom nước hất ướt sũng toàn thân |
| 04 | `kkbo_04_nghe_con_trau_me_lao_muong_que_vn.json` | Nghé con & Trâu mẹ | Bờ mương làng quê VN · sơ mi trắng | Sóng nước bùn đồng ruộng bắn kín áo |
| 05 | `kkbo_05_su_tu_bien_con_su_tu_bien_bo_truot_mang_nuoc.json` | Sư tử biển con & Bố | Máng trượt thẳng xanh ngọc · rashguard cam | Cột bọt biển bắn cao quá đầu |
| 06 | `kkbo_06_gau_nau_con_gau_me_truot_bo_bun_rung.json` | Gấu nâu con & Gấu mẹ | Bờ bùn rêu ven suối · sơ mi xám + mũ | Mưa bùn đen nhuộm từ ủng lên mũ |
| 07 | `kkbo_07_te_giac_con_te_giac_me_phi_ho_bun_thao_nguyen.json` | Tê giác con & Tê giác mẹ | Hố đất sét xám thảo nguyên · mũ trắng | Sóng đất sét phủ kín mũ trắng |
| 08 | `kkbo_08_heo_rung_con_heo_me_truot_doc_co_uot.json` | Heo rừng con & Heo mẹ | Dốc cỏ ướt sau mưa · áo xanh nhạt | Nước mưa + vụn cỏ bắn đầy mặt |
| 09 | `kkbo_09_hai_ma_con_hai_ma_bo_truot_doc_bang_tuyet.json` | Hải mã con & Hải mã bố | Dốc băng tuyết · parka vàng neon | Sóng nước băng ướt sũng áo vàng |
| 10 | `kkbo_10_gau_bac_cuc_con_gau_me_truot_mang_tuyet_ho_nuoc.json` | Gấu Bắc Cực con & Gấu mẹ | Dốc tuyết hồ băng · áo xanh navy | Sóng tuyết tan lấp lánh ướt toàn thân |

### Mùa 2 (Tập 11–20): Đa Dạng Tình Huống Bất Ổn (Không Trượt Dốc)

| Tập | File JSON | Động vật | Bối cảnh & trang phục | Cú chốt slapstick (`4.2–6.8s`) |
|---:|---|---|---|---|
| 11 | `kkbo_11_cho_golden_tam_sach_ru_long_bot_xa_phong.json` | Chó Golden | Bồn tắm sân vườn gỗ · áo thun đen + tạp dề jean | Rũ lông 360° tung bão bọt xà phòng phủ kín đầu & áo |
| 12 | `kkbo_12_meo_muop_cam_nhay_vao_au_bot_mi_lam_banh.json` | Mèo mướp cam | Đảo bếp làm bánh · áo bếp xanh navy | Nhảy thẳng vào âu bột mì nổ mây trắng xóa người |
| 13 | `kkbo_13_soc_con_rung_canh_thong_tuyet_roi_trung_nguoi.json` | Sóc đỏ | Đường rừng thông tuyết · áo len đỏ + mũ len | Bật cành thông làm cả đống tuyết rơi ụp kín đầu |
| 14 | `kkbo_14_ca_voi_trang_beluga_phun_voi_nuoc_bat_ngo.json` | Cá voi trắng Beluga | Hồ bơi ngoài trời · polo vàng nhạt | Vờ cười hiền rồi phun vòi nước biển ướt sũng mặt |
| 15 | `kkbo_15_dan_vit_trang_lao_vung_bun_san_que_vn.json` | Vịt con & đàn vịt trắng | Sân gạch làng quê VN · sơ mi trắng | Cả đàn vịt vỗ cánh lao qua vũng bùn bắn áo chấm bi nâu |
| 16 | `kkbo_16_ca_koi_khong_lo_dap_duoi_ho_sen.json` | Cá Koi vàng khổng lồ | Cầu gỗ hồ sen ngọc · áo pastel hồng | Quẫy đuôi tạt sóng nước + hất lá sen dán lên trán |
| 17 | `kkbo_17_chim_hai_au_cuop_kem_oc_que_cau_cang.json` | Chim hải Âu | Cầu cảng gỗ biển · sơ mi xanh trời | Sà cánh giật gọn viên kem dâu, để lại chấm kem mũi |
| 18 | `kkbo_18_ngua_lun_lao_vao_dong_la_vang_mua_thu.json` | Ngựa lùn Shetland | Công viên mùa thu · gile xanh lá + sơ mi trắng | Phóng vào núi lá vừa cào tung bão lá vàng kín người |
| 19 | `kkbo_19_dan_bo_cau_dau_kin_dau_quang_truong.json` | Đàn bồ câu | Quảng trường đài phun nước · hoodie đỏ san hô | Cả đàn sà xuống đậu kín vai, tay và đội trên đỉnh đầu |
| 20 | `kkbo_20_huou_cao_co_trom_mu_rom_do_ro_ca_rot.json` | Hai hươu cao cổ | Đài gỗ cho ăn thảo nguyên · sơ mi xanh mint + mũ rơm | Con thấp đánh lạc hướng, con cao nhấc bổng mũ rơm + đổ rổ cà rốt |

---

## 4. Quy Trình Xuất Video Nhanh (VideoStudio → Tab 5 + Outro Tiếng Cười)

1. **Tạo clip 10s trên VideoStudio:**
   - Chọn kịch bản trong `kich-ban/KHOANH_KHAC_BAT_ON/`.
   - **Không cần bật Extend** (chỉ 1 cảnh `KKBOXX_SHOT_01` standalone).
   - Nếu chạy lại tập đã có file cũ, **xóa/di chuyển** `KKBOXX_SHOT_01.mp4` (và `KKBOXX_SHOT_02.mp4` cũ nếu có) trong `outputs/kkbo_*/`.
2. **Hậu kỳ Tab 5 (`ComfyColab H3 Director`):**
   - **TẮT** `Tự động đọc thoại từ VietSub/.SRT (TTS)` để giữ **100%** âm thanh gốc / SFX / tiếng động vật.
   - **Ghép cứng VietSub:** Tắt nếu đăng bản quốc tế sạch chữ; bật (vẫn tắt TTS) nếu muốn phụ đề hài tiếng Việt.
   - **😂 Hiệu ứng kết video & Tắt đen dần (Outro SFX):**
     - **BẬT** `Bật tiếng cười / SFX kết & tắt đen dần cuối video`
     - **BẬT** `Nối đen khớp hết audio`
     - Chọn **`🎲 Ngẫu nhiên toàn bộ kho`** (hoặc riêng `01_cuoi_o_truong_quay_lon.wav` / `07_ba_dum_tss_va_cuoi_o.wav` / `08_ken_buon_wah_wah_va_cuoi_o.wav`).
     - **`Âm lượng (%)`:** `90%` · **`Tắt đen dần (s)`:** `1.8s` → thành phẩm dài gọn **`~11.5–12.5s`**, siêu mượt và cười thả ga!

---

## 5. Checklist 11 Điểm Kiểm Duyệt

- [ ] 1. Đúng **1 asset `LOC_A_BASE`** + **1 cảnh `SHOT_01` (`duration: 10`, không `extend_from_prev`)**, tỉ lệ `9:16`.
- [ ] 2. `LOC_A_BASE` có `Single continuous unbroken wide shot (no split-screen, no collage)` + khóa góc nghiêng `3/4 side profile` (`NOT looking at camera`); không có từ khóa chia khung.
- [ ] 3. `SHOT_01` có `never looking at camera` (Mùa 1 thêm `one continuous visible path`), và chỉ `turn toward the camera` ở nhịp cuối `6.8s–10.0s`.
- [ ] 4. Location Bible (`loc_a_anchor`) khớp nguyên văn ở `LOC_A_BASE`, `retention`, và `detail`.
- [ ] 5. Đủ 4 nhịp `0.0–2.5s` / `2.5–4.2s` / `4.2–6.8s` / `6.8–10.0s` kết ở biểu cảm bất lực chờ Outro.
- [ ] 6. Tách làn an toàn, 0 từ khóa va chạm/đè/chấn thương.
- [ ] 7. Không có từ khóa đồng hồ (`clock`, `watch`, `watching`, `alarm`, `pendulum`, `timepiece`, `đồng hồ`).
- [ ] 8. Không có `smartphone flashlight`, `phone light`, `sneaker laces`, hay mâu thuẫn đèn pin giữa trời sáng.
- [ ] 9. Đúng `SOUND_LOCK`, có `<Picture 1>` trong `subjects`/`retention`/`detail`, zero dấu `"`, zero từ kích hoạt giọng nói.
- [ ] 10. `subs[]` đủ 3 câu `vi` + `en`, không chồng lấn, **0 chữ số** trong `vi`; beat 2 là SFX thuần `(...)` duy nhất mỗi tập.
- [ ] 11. Prompt VideoStudio **`<= 2.200` ký tự**, đủ `Audio & SFX:`, `validate_project()` và Node parser đạt **0 lỗi**.
