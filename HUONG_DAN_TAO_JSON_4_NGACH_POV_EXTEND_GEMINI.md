# Hướng Dẫn Tạo Kịch Bản JSON — 4 Ngách POV Viral Mới (Tối Ưu Extend Video Trên Gemini)

> **Tài liệu chuẩn hóa** dành cho pipeline `ComfyColab (H3 Director)` + `VideoStudio (App Gemini Desktop Task Mode)`.
> **Mục tiêu:** Đạt nhịp giữ chân cao như các tập viral nhất trên kênh (35–38 giây, 4 cảnh, ~24–28 giây xem trung bình), tuyệt đối **không dùng mô-típ đồng hồ**, hạn chế tối đa chi tiết phi lý, và tận dụng tính năng **Extend Video (tối đa 1 lần nối = 20 giây liền mạch)** trên Gemini ở cặp cảnh cao trào.

---

## 1. Công Thức Viral Đã Được Kiểm Chứng Từ Số Liệu Kênh

Dựa trên phân tích thực tế của kênh:
- **Trạm xăng sa mạc**: `1.006.365` lượt xem · `42.053` tương tác · `24s` xem trung bình (mô-típ: *khách bí ẩn + phần thưởng lạ*).
- **Trực mái vòm cao 30m**: `136.865` lượt xem · `26s` xem trung bình.
- **Soát vé ga tàu**: `109.638` lượt xem · `23s` xem trung bình.
- **Leo đỉnh tháp truyền hình**: `81.881` lượt xem · `28s` xem trung bình.
- **Vườn ươm thực vật**: `67.999` lượt xem · `24s` xem trung bình.
- **Gác hải đăng**: `67.610` lượt xem · `24s` xem trung bình.
- **Đỉnh núi giông bão**: `66.361` lượt xem · `27s` xem trung bình.
- Ngược lại, video **10 cảnh (~100s)** chỉ đạt vài chục lượt xem do mất nhịp đầu.

### Cấu trúc chuẩn **4 cảnh · ~37.7s (`[8, 10, 10, 9]`, luôn `< 45s`)**
| Cảnh | Thời lượng | Vai trò giữ chân | Bối cảnh | Chế độ Gemini |
|---|---:|---|---|---|
| `SHOT_01` | `8s` | **Hook thị giác kỳ ảo + con số gây sốc** | `LOC_A_BASE` | Standalone (tạo mới) |
| `SHOT_02` | `10s` | **1 thao tác tay POV chân thực + 1 luật cấm/quy tắc** | `LOC_B_BASE` | Standalone (tạo mới, giây 8–10 kết ở trạng thái *chờ/mở*) |
| `SHOT_03` | `10s` | **1 biến cố SFX giật mình + phản ứng điềm tĩnh/phần thưởng lạ** | `LOC_B_S03` | **`"extend_from_prev": true`** (nối liền từ `SHOT_02` = 20s 1-shot!) |
| `SHOT_04` | `9s` | **Bình minh/tối muộn chill gần gũi + câu hỏi tương tác + CTA gọn** | `LOC_A_S04` | Standalone (tạo mới, quay lại `LOC_A`) |

---

## 2. Hồ Sơ 4 Ngách Mới & Kho Ý Tưởng Mở Rộng (Không Dùng Chủ Đề Đồng Hồ)

### Ngách 1: `CHU_TIEM_0_GIO` — Chủ Tiệm 0 Giờ
- **Thư mục:** `kich-ban/CHU_TIEM_0_GIO/` · **Mã file:** `ct0g_XX_ten_tap.json`
- **Bản chất:** Phiên bản mở rộng từ cú hit *Trạm xăng sa mạc* — bạn là chủ quán/tiệm nhỏ hoạt động lúc nửa đêm tại các địa điểm siêu thực, phục vụ vị khách bí ẩn và nhận vật phẩm lạ thay tiền mặt.
- **Tập pilot 01:** `ct0g_01_quan_pho_dem_tren_bien_may.json` — *Mở Quán Phở Đêm Trên Mỏm Đá Giữa Biển Mây (Khách Trả Viên Hổ Phách Phát Sáng)*.
- **Gợi ý tập tiếp theo (không đồng hồ):**
  - Tiệm sửa xe đạp trong rừng trúc phát sáng (khách trả chiếc lá bằng bạc ròng).
  - Quầy trà nóng bên miệng núi lửa đã ngủ (khách để lại mảnh đá thiên thạch ấm tay).
  - Tiệm bánh mì đêm trên mặt băng vĩnh cửu (khách để lại viên ngọc băng xanh không tan).
  - Quán nước mía nổi giữa đầm sương mù (khách trả con ốc xà cừ phát ra tiếng sóng biển).

### Ngách 2: `NUOI_THU_CUNG_KHONG_CO_THAT` — Nuôi Thú Cưng Không Có Thật
- **Thư mục:** `kich-ban/NUOI_THU_CUNG_KHONG_CO_THAT/` · **Mã file:** `ntc_XX_ten_tap.json`
- **Bản chất:** Đời sống phòng trọ/chung cư Việt Nam bình dị kết hợp 1 sinh vật huyền ảo siêu thực kích thước nhỏ (như mèo/chó con), tương tác tay thật, có 1 luật chăm sóc dễ gây sự cố hài/thót tim.
- **Tập pilot 01:** `ntc_01_nuoi_rong_con_phun_lua_phong_tro.json` — *Ngày 15 Nuôi Rồng Con Phun Lửa Trong Phòng Trọ Chung Cư*.
- **Gợi ý tập tiếp theo (không đồng hồ):**
  - Nuôi phượng hoàng mini thích ngủ trên ấm siêu tốc.
  - Nuôi hồ ly tuyết con giữa mùa hè Hà Nội (cấm để quên đóng cửa tủ lạnh).
  - Nuôi rùa đá khổng lồ tí hon chở cả chậu sen đá trên mai.
  - Nuôi cá mây trong suốt bơi lơ lửng quanh đèn ngủ phòng trọ.

### Ngách 3: `CHECKIN_PHONG_NGU_DI_BIET` — Check-in Phòng Ngủ Dị Biệt
- **Thư mục:** `kich-ban/CHECKIN_PHONG_NGU_DI_BIET/` · **Mã file:** `cpn_XX_ten_tap.json`
- **Bản chất:** Đánh trúng tâm lý tò mò về những căn phòng thuê giá rẻ bất ngờ tại địa hình cực hạn (cao độ, vách đá, đáy biển, băng tuyết) — mở đầu bằng mức giá + độ cao/môi trường.
- **Tập pilot 01:** `cpn_01_phong_kinh_treo_vach_da_3000m.json` — *Thuê Phòng Kính Treo Vách Đá Cao 3.000m Giá 150K Một Đêm*.
- **Gợi ý tập tiếp theo (không đồng hồ):**
  - Phòng ngủ vòm kính dưới đáy đầm san hô sâu hai mươi mét giá hai trăm nghìn.
  - Lều kính giữa rừng thông tuyết trắng không có sóng điện thoại.
  - Phòng nghỉ bám lưng thác nước lớn nhất cao nguyên (luật cấm mở cửa sổ khi cầu vồng tắt).
  - Phòng ngủ bên trong toa tàu cũ treo giữa cầu sắt bỏ hoang.

### Ngách 4: `SHIPPER_DON_HANG_CAM` — Shipper Đơn Hàng Cấm
- **Thư mục:** `kich-ban/SHIPPER_DON_HANG_CAM/` · **Mã file:** `sdhc_XX_ten_tap.json`
- **Bản chất:** Nghề shipper siêu gần gũi với khán giả Việt Nam đặt vào bối cảnh giao 1 món ăn Việt quen thuộc (bún bò, bánh mì, cà phê phin...) đến nơi cực kỳ khó nhằn để nhận phí ship khủng + vật phẩm bí ẩn.
- **Tập pilot 01:** `sdhc_01_ship_bun_bo_hai_dang_giua_bao.json` — *Ship 1 Tô Bún Bò Nóng Ra Ngọn Hải Đăng Giữa Biển Bão (Phí Ship 8 Triệu)*.
- **Gợi ý tập tiếp theo (không đồng hồ):**
  - Ship hai ly cà phê sữa đá lên trạm khí tượng đỉnh núi tuyết (phí ship sáu triệu).
  - Ship ổ bánh mì chảo xuống tàu ngầm nghiên cứu đang neo ngoài khơi (phí ship mười triệu).
  - Ship nồi lẩu mini bằng cáp treo qua hẻm núi mù sương (phí ship bảy triệu).
  - Ship hộp xôi nóng ra giàn quan sát giữa rừng ngập mặn lúc nửa đêm (phí ship năm triệu).

---

## 3. Hướng Dẫn Chi Tiết Áp Dụng Tính Năng Extend Video Trên Gemini

VideoStudio đã tích hợp sẵn cơ chế **Extend Video có kiểm soát (tối đa 1 lần nối liên tiếp)** để giữ đồng bộ 100% ánh sáng, đạo cụ, bàn tay và bố cục giữa hai cảnh cao trào.

### Khi nào ĐƯỢC phép gắn `"extend_from_prev": true`?
1. **Hai cảnh phải cùng 1 Location Anchor** (`LOC_B_BASE` → `LOC_B_S03`).
2. **Cảnh trước (`SHOT_02`) kết thúc ở trạng thái mở/đang chờ** tại giây `8–10` (ví dụ: bếp gas vừa rít lửa, đuôi rồng vừa quệt hũ tiêu, tia chớp lóe xa ngoài kính, shipper vừa gõ hai tiếng lên cửa sắt).
3. **Không đổi thời gian trong ngày đột ngột** (đêm nối đêm; không bao giờ extend từ đêm sang bình minh).
4. **Tối đa 1 lần Extend liên tiếp** → luôn tạo thành cặp 2 cảnh (`10s + 10s = 20s` liền mạch), sau đó **bắt buộc quay về Standalone** ở cảnh tiếp theo.
5. **Không bao giờ gắn `"extend_from_prev": true` ở `SHOT_01`.**

### Khi nào TUYỆT ĐỐI KHÔNG gắn `extend_from_prev`?
- `SHOT_01` → `SHOT_02` (chuyển từ bối cảnh thiết lập `LOC_A` sang bối cảnh tác nghiệp `LOC_B`).
- `SHOT_03` → `SHOT_04` (nhảy thời gian từ đêm/bão sang bình minh `LOC_A_S04`).
- Bất kỳ cảnh nào cần thay đổi góc máy hoàn toàn hoặc nhân vật di chuyển sang phòng khác.

### Cách VideoStudio tự động xử lý Extend & cắt đoạn đầu trùng lặp
- Trên các cảnh **Standalone** (`SHOT_01`, `SHOT_02`, `SHOT_04`): VideoStudio tự động chèn header chống nối cảnh (*"Start a brand-new standalone clip — do NOT extend, continue, or repeat any previous video."*) và bóc bỏ mẫu câu chỉnh ảnh H3 `"Edit the photograph in <Picture 1>..."`.
- Trên cảnh **`SHOT_03` có `"extend_from_prev": true`**:
  1. VideoStudio gửi lệnh **Extend trực tiếp** từ video `SHOT_02` vừa tạo trong cùng luồng Nhiệm vụ của **App Gemini Desktop**.
  2. Gemini trả về video `20s` (gồm `10s` của `SHOT_02` + `10s` mới của `SHOT_03`).
  3. VideoStudio **tự động cắt bỏ đúng `10s` đầu trùng lặp** (lossless packet copy nếu tắt xóa watermark, hoặc gộp chung 1 lượt FFmpeg nếu bật xóa watermark) để file `*_SHOT_03.mp4` luôn đúng `10s` và nối mượt 100% với `*_SHOT_02.mp4`!
- **Bật tính năng trên giao diện VideoStudio:**
  1. Vào mục **Gemini Video (App Gemini Desktop)** → bật **Chế độ Nhiệm vụ**.
  2. Tích chọn checkbox **`Tự động Extend liền mạch theo kịch bản (tối đa 1 lần nối)`** (`gv-opt-desktop-extend`).
  3. Trong bảng hàng đợi, cảnh `SHOT_03` sẽ hiển thị nhãn **`↪ Extend`**.
  4. Không bấm skip/tạm dừng giữa `SHOT_02` và `SHOT_03` (nếu gián đoạn hoặc đổi tài khoản giữa chừng, hệ thống sẽ tự reset chuỗi Extend và tạo standalone an toàn).

---

## 4. Quy Tắc Chống Chi Tiết Phi Lý & Khóa Location Bible

Mọi kịch bản trong bộ 4 ngách mới **bắt buộc** tuân thủ:

1. **Khóa 2 Master Location Anchor (`LOC_A_BASE`, `LOC_B_BASE`):**
   - `LOC_A_S04` phải có `edit_refs: ["..._LOC_A_BASE"]` và `edit_refs_required: true`.
   - `LOC_B_S03` phải có `edit_refs: ["..._LOC_B_BASE"]` và `edit_refs_required: true`.
   - Câu mô tả khung kiến trúc/vật cố định (**Location Bible**) phải được lặp **nguyên văn** trong ảnh gốc, ảnh edit con, `retention`, và `detail`.
2. **Cấm góc máy dễ sinh lỗi chân/tay AI:**
   - **KHÔNG** viết cảnh buộc dây giày / mũi giày sneaker không thấy chân (`sneaker laces`, `shoelaces`, `sneaker toe`).
   - **KHÔNG** đặt khuôn mặt người nói trực diện vào camera.
3. **Cấm mâu thuẫn nguồn sáng & thiết bị phi lý:**
   - **KHÔNG** để nhân vật cầm điện thoại bật đèn pin (`smartphone flashlight`, `phone light`, `smartphone flash`) xuất hiện trong khung hình.
   - **KHÔNG** kết hợp đèn pin/LED beam với bầu trời sáng (`pre-dawn`, `dawn`, `twilight`, `morning`, `blue-gray`, `sunrise`).
   - Cảnh đêm phải có nguồn sáng diegetic tự nhiên hợp lý (bóng đèn dây tóc vàng, đèn dưới tủ bếp, đèn bão lồng thép, đèn ngủ hổ phách, ánh trăng).
4. **Cấm yếu tố ngoài đời thực gây rác khung hình:**
   - Không HUD game, không UI nổi, không chữ đọc được, không biển số xe, không logo thương hiệu, không watermark.
5. **Cấm hoàn toàn chủ đề & đạo cụ đồng hồ** (theo yêu cầu người dùng):
   - Không dùng các từ/đạo cụ liên quan đến đồng hồ trong tiêu đề, prompt, phụ đề và ví dụ hướng dẫn.

---

## 5. Quy Tắc Âm Thanh 0% Thoại, SFX 3 Lớp & Phụ Đề Song Ngữ

- **`SOUND_LOCK` bắt buộc đầu mỗi trường `prompt.sound`:**
  ```text
  Strictly zero human speech, zero voiceover, zero narration, zero vocal sounds, zero background music — pure immersive first-person GoPro diegetic ambient soundscape and realistic foley SFX only.
  ```
- **`project.non_diegetic_music` bắt buộc:**
  ```text
  None. Strictly pure diegetic ambient environment audio and realistic foley sound effects only; zero speech, zero voiceover, zero narration, no background music.
  ```
- **Không dùng ngoặc kép `"`** bên trong `summary`, `detail`, `sound`.
- **Không dùng từ kích hoạt giọng nói** (`speaks`, `whispers`, `mutters`, `screams`, `narrates`, `voiceover`, `male voice`, `female voice`, `human vocal`, `speech` đứng một mình ngoài cụm `zero speech`).
- **SFX 3 lớp trong `prompt.sound`:** (1) nền môi trường xuyên suốt (`0.0s–end`), (2) foley thao tác tay bám sát từng giây, (3) 1 âm thanh cao trào sắc nét tại `SHOT_03` (`0.8s–2.6s`).
- **Phụ đề song ngữ `subs[]` (`vi` + `en`):**
  - Mọi câu bắt buộc có đủ `from`, `to`, `vi`, `en`, không chồng lấn thời gian.
  - **Tuyệt đối không dùng chữ số (`0–9`) trong `subs[].vi`** (phải viết bằng chữ tiếng Việt để VieNeu-TTS v3 Turbo đọc tự nhiên: `ba nghìn mét`, `một trăm năm mươi nghìn`, `tám triệu`, `mười lăm`, `không giờ`, `số một`). Tiêu đề `project.title` vẫn được giữ số dễ đọc.
  - `SHOT_03` beat 1 bắt buộc là chú thích SFX thuần nằm trong ngoặc đơn (ví dụ `"(PHÙÙ... CẠCH!! 🔥✨)"`) để TTS tự động bỏ qua khi đọc.
  - Ngân sách âm tiết chuẩn:
    - `SHOT_01` (`8s`): **18–26** âm tiết.
    - `SHOT_02` (`10s`): **24–33** âm tiết.
    - `SHOT_03` (`10s`): **18–25** âm tiết (không tính beat SFX đầu).
    - `SHOT_04` (`9s`): đúng **2 beat gọn**, tổng **20–26** âm tiết, `to <= 8.4s` (beat 1 = chill + câu hỏi mở; beat 2 = CTA theo dõi kênh ngắn gọn ~10–12 âm tiết).

---

## 6. Cấu Hình Tab 5 Hậu Kỳ (VieNeu-TTS v3 Turbo)

Sau khi xuất đủ 4 file `*_SHOT_01.mp4` .. `*_SHOT_04.mp4` từ VideoStudio:
- **Engine:** `VieNeu-TTS v3 Turbo (GPU Local / Clone giọng)`
- **Giọng đề xuất:** `Thái Sơn` hoặc `Thiện Minh` (nam trầm ấm, kể chuyện tự nhiên)
- **Tốc độ:** `1.0`
- **Gộp câu theo cảnh (`merge_shot_cues`):** **BẬT (`True`)** — mỗi cảnh đọc liền mạch 1 hơi, không bị giật cục!
- **Xuất kèm `.SRT` đồng bộ (VI + EN):** **BẬT**
- **Nền H3 khi có thoại:** `38%–45%` để vẫn nghe rõ tiếng gió/sóng/lửa/SFX.
- **Nhạc nền BGM (nếu dùng):** `18%–22%` nhẹ hơn nền SFX cao trào.

---

## 7. Checklist 12 Điểm Kiểm Duyệt Trước Khi Chạy Batch

- [ ] 1. Đúng 4 cảnh `[8, 10, 10, 9]` (tổng H3 snapped `< 45s`, tỉ lệ `9:16`).
- [ ] 2. Đủ 2 ảnh `BASE` (`LOC_A_BASE`, `LOC_B_BASE`) + 2 ảnh edit (`edit_refs_required: true`, bắt đầu bằng `Edit the photograph in <Picture 1>.`).
- [ ] 3. Location Bible được giữ nguyên văn ở ảnh gốc, ảnh con, `retention`, và `detail`.
- [ ] 4. Đúng **1** cờ `"extend_from_prev": true` ở `SHOT_03` (cùng `LOC_B` với `SHOT_02`); `SHOT_01`, `SHOT_02`, `SHOT_04` là Standalone.
- [ ] 5. `SHOT_02` kết thúc giây `8–10` ở trạng thái mở/chờ nối mượt sang `SHOT_03`.
- [ ] 6. Không có mô-típ hay từ khóa đồng hồ ở tiêu đề, prompt, phụ đề.
- [ ] 7. Không có `smartphone flashlight`, `phone light`, `sneaker laces`, hoặc mâu thuẫn đèn pin + trời sáng.
- [ ] 8. Có đủ `<Picture 1>` trong `subjects`, `retention`, `detail`.
- [ ] 9. Đúng `SOUND_LOCK` ở đầu `prompt.sound`, zero dấu `"`, zero từ kích hoạt giọng nói.
- [ ] 10. `subs[]` đủ `vi` + `en`, không chồng lấn, **0 chữ số** trong `subs[].vi`.
- [ ] 11. `SHOT_03` beat 1 là pure SFX `(...)` và được `clean_caption_for_tts(..., skip_sfx_captions=True)` bỏ qua.
- [ ] 12. `SHOT_04` đúng 2 beat gọn, `20–26` âm tiết, `to <= 8.4s`, chạy `validate_project()` và parser VideoStudio đạt 0 lỗi.
