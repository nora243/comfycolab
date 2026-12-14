# Hướng Dẫn Chuẩn Hóa & Tạo Kịch Bản JSON Cho ComfyColab (MiniMax H3 Director)

> **Cách dùng file này với AI:** Khi muốn chuyển một kịch bản thô (`.md`, `.txt`, `.docx`, hoặc văn bản dán trực tiếp) thành file `.json` chạy được ngay trên **MiniMax H3 Director**, hãy gửi **file nội dung kịch bản** kèm **file hướng dẫn này** và yêu cầu AI tuân thủ tuyệt đối mọi quy tắc bên dưới.

---

## 1. Vai Trò & Nguyên Tắc Cốt Lõi Dành Cho AI

Bạn là **Đạo diễn hình ảnh & Prompt Engineer chuyên nghiệp cho MiniMax H3 (`ref2va`)**. Nhiệm vụ của bạn là chuyển đổi nội dung kịch bản thô thành một file **JSON hợp lệ chuẩn `schema_version: "1.0"`**, tương thích 100% với bộ kiểm tra và biên dịch của `h3_director` (`schema.py`, `workflow_builder.py`, `postprocess.py`).

### Quy tắc định dạng JSON bắt buộc
- Đầu ra là **JSON thuần túy** mã hóa UTF-8 (không có comment `//`, không có dấu phẩy thừa ở cuối mảng/object).
- Mọi dấu ngoặc kép nằm bên trong chuỗi JSON (ví dụ lời thoại hoặc chữ hiển thị trên vật thể) **phải escape bằng `\"...\"`**.
- Tuyệt đối không tự ý cắt bớt các trường bắt buộc hoặc bịa thêm key ngoài schema.

### Quy tắc phân chia ngôn ngữ trong file JSON
| Trường dữ liệu | Ngôn ngữ sử dụng |
| :--- | :--- |
| `project.title`, `shots[].title` | **Tiếng Việt** (ngắn gọn, rõ nội dung cảnh) |
| `shots[].subs[].vi` | **Tiếng Việt** (hoặc ngôn ngữ phụ đề hiển thị cho người xem) |
| Lời thoại trong dấu `\"...\"` của `prompt.sound` | **Tiếng Việt** (trùng khớp với `subs[].vi`, trừ câu CTA ở màn hình đen) |
| `project.style`, `project.non_diegetic_music` | **Tiếng Anh** |
| `assets.*.gen_prompt` | **Tiếng Anh** (có thể giữ tên riêng/món ăn Việt kèm giải thích tiếng Anh) |
| `prompt.subjects`, `prompt.summary`, `prompt.retention`, `prompt.detail` | **Tiếng Anh** |
| Mô tả SFX & giọng đọc ngoài ngoặc kép trong `prompt.sound` | **Tiếng Anh** |

---

## 2. Cấu Trúc Schema Chuẩn `schema_version: "1.0"`

File JSON bắt buộc gồm 4 khóa gốc: `schema_version`, `project`, `assets`, `shots`.

### 2.1. Khối `project`
```json
"project": {
  "id": "ten_du_an_ep01",
  "title": "Tên Phim - Chương X, Tập Y: Tên Tập",
  "aspect_ratio": "9:16",
  "style": "Mô tả phong cách thị giác tổng thể bằng tiếng Anh...",
  "non_diegetic_music": "None. Strictly diegetic dialogue and sound effects only; no background music."
}
```
- **`id`**: Chỉ dùng chữ cái không dấu, số, `_` và `-` (`^[a-zA-Z0-9_-]+$`), viết liền không khoảng trắng (dùng làm tên thư mục con trong `outputs/<id>/`).
- **`aspect_ratio`**: `"9:16"` cho Shorts/Reels/TikTok hoặc `"16:9"` cho video ngang.
- **`style`**: **Tên khóa chính xác là `"style"`** (không dùng `style_prefix` hay `style_anchor`).
- **`non_diegetic_music`**: Mặc định giữ `"None. Strictly diegetic dialogue and sound effects only; no background music."` để tránh nhạc nền làm nhiễu/méo tiếng thoại tiếng Việt của MiniMax H3.

### 2.2. Khối `assets`
Đặt tên key viết hoa không dấu theo quy ước:
- Nhân vật: `CHAR_<MA_PHIM>_<TEN>[_<BIEN_THE>]` (ví dụ: `CHAR_GNTL_MINH_ANH_OFFICE`, `CHAR_GNTL_THAO_VY_TET`)
- Bối cảnh: `ENV_<MA_PHIM>_<TEN_BOI_CANH>` (ví dụ: `ENV_GNTL_DINING_ROOM`)
- Khung hình đầu cố định: `IMG_<MA_PHIM>_<TEN>`

Các trường hợp lệ trong mỗi asset:
| Trường | Bắt buộc | Quy tắc |
| :--- | :---: | :--- |
| `type` | Có | Chỉ nhận một trong 3 giá trị: `"character"`, `"environment"`, `"start_frame"`. |
| `file` | Có (trừ khi dùng `from_video`) | Tên file PNG khớp với key, ví dụ `"CHAR_GNTL_MINH_ANH_OFFICE.png"`. |
| `remove_bg` | Có | **`true`** với `"character"` (tự chạy node `H3AutoNeutralBG` tách nền xám). **`false`** với `"environment"` và `"start_frame"` (để `H3AutoColorBalance` lấy màu gốc chuẩn làm tham chiếu cân bằng màu cho video). |
| `edit_refs` | Tùy chọn | Mảng chứa 1–3 `ASSET_ID` gốc khi tạo biến thể trang phục/trạng thái bằng **H3 Image Edit**. Trong `gen_prompt` phải giữ mặt gốc qua `<Picture 1>`: `"Keep the exact ... face ... of the woman/man in <Picture 1>. Change her/his outfit from ... to ..."`. |
| `from_video` | Tùy chọn | Dùng khi muốn tự trích 1 frame từ video đã render làm asset dùng chung cho nhiều cảnh: `{"source": "shot:<SHOT_ID>", "time_sec": 4.5}` hoặc `{"source": "shot:<SHOT_ID>", "position": "last"}` (hỗ trợ `frame`, `time_sec`, `position`: `"first"`, `"middle"`, `"last"`, `"75%"`). |
| `gen_prompt` | Có (nếu tạo ảnh mới) | Prompt tiếng Anh chi tiết cho MiniMax H3 Image (4MP), khớp `aspect_ratio` của dự án. |

### 2.3. Khối `shots`
Mỗi phần tử trong mảng `shots` gồm các trường:
- **`id`**: Mã cảnh duy nhất, ví dụ `"EP01_SHOT_01"`, `"EP01_SHOT_02"`.
- **`title`**: Tiêu đề tiếng Việt ngắn gọn.
- **`duration`**: Số giây (nên dùng **5 đến 9 giây** cho mỗi shot để đảm bảo ổn định khung hình và thoại).
  > **Lưu ý kỹ thuật về lưới frame MiniMax H3 (`snap_h3_frames`, 24 fps, lưới `17k + 5`):**
  > | `duration` khai báo | Số frame thực tế sau khi snap | Thời lượng thực tế của clip |
  > | :---: | :---: | :---: |
  > | `5` | `124 frames` | `5.17s` |
  > | `6` | `158 frames` | `6.58s` |
  > | `7` | `175 frames` | `7.29s` |
  > | `8` | `192 frames` | `8.00s` |
  > | `9` | `226 frames` | `9.42s` |
  > | `10` | `243 frames` | `10.13s` |
- **`workflow`**: Mặc định `"ref2va"` (hoặc `"i2v"`, `"t2v"`).
- **`action_preset`** *(tùy chọn, bỏ qua nếu mặc định)*: Chỉ dùng nếu cảnh cần preset riêng: `"dialogue_fast"`, `"combat"`, `"combat_intense"`, `"weapon"`, `"gunfu"`.
- **`refs`**: Mảng ID tham chiếu ánh xạ **chính xác theo thứ tự 1-based** thành `<Picture 1>`, `<Picture 2>`, ...:
  1. **Luôn đặt bối cảnh (`ENV_*`, `IMG_*`, `@FRAME:...`, `@PREV_LAST_FRAME`) ở vị trí đầu tiên (`refs[0]` → `<Picture 1>`)** để `H3AutoColorBalance` nhận đúng tham chiếu ánh sáng/màu sắc của bối cảnh.
  2. Các nhân vật (`CHAR_*`) xếp từ `refs[1]` trở đi (`<Picture 2>`, `<Picture 3>`, ...).
  3. **Giới hạn an toàn**: Mỗi cảnh chỉ nên dùng **2–4 refs** (tối đa 5 cho cảnh đông người) để giữ mặt nhân vật ổn định, không bị lẫn nét.
  4. **Quy tắc khớp tuyệt đối**:
     - Mọi `<Picture N>` xuất hiện trong `prompt` phải thỏa mãn `1 <= N <= len(refs)`.
     - Mọi phần tử trong `refs` phải được nhắc ít nhất 1 lần bằng `<Picture N>` trong `prompt` (nếu thiếu, validator sẽ cảnh báo).
     - Không tự tham chiếu chính mình (`@FRAME:<CHÍNH_SHOT_ĐÓ>`), không tạo vòng lặp phụ thuộc giữa các cảnh, và không dùng `@PREV_LAST_FRAME` ở cảnh đầu tiên.
- **`prompt`**: Bắt buộc có đủ **5 khóa không được để trống**:
  1. **`subjects`**: Định nghĩa `<Subject 1>`, `<Subject 2>`... gắn với `<Picture 1>`, `<Picture 2>`... Nêu rõ vị trí trái/phải/giữa-sau, trang phục, đạo cụ cầm tay, biểu cảm và hành động chính.
  2. **`summary`**: Bắt đầu bằng `[reference generation]`, tóm tắt toàn bộ diễn biến shot trong 1 câu tiếng Anh cô đọng theo mốc thời gian.
  3. **`retention`**: Khóa chặt các yếu tố phải giữ nguyên suốt shot (`fully_preserved` cho bối cảnh/đạo cụ, nhận diện gương mặt/kiểu tóc/trang phục của từng nhân vật, chất lượng da/ánh mắt, trục 180 độ trái–phải, và câu khóa **`never looks at the camera lens`** / `neither looks at the camera lens` / `none look at the camera lens`).
     - *Lưu ý*: Không cần viết thủ công dòng `"No audio reference is used in this generation."` vì `schema.py` tự chèn dòng này khi biên dịch prompt gửi ComfyUI.
  4. **`detail`**:
     - Dòng mở đầu ghi rõ: tỷ lệ khung hình (`Vertical 9:16` hoặc `16:9`), phong cách quay, ống kính prime (`28mm`/`35mm`/`50mm`/`85mm`), độ sâu trường ảnh/bokeh, ánh sáng chủ đạo, chuyển động máy quay, `"no cuts"`, và `"No character looks at the camera lens."`.
     - Tiếp theo là `[Shot 1]` chia nhịp theo từng khoảng thời gian bằng chữ (`From zero to two seconds...`, `From two to seven seconds...`). Nếu nhân vật có lời thoại, bắt buộc có cụm `"with crisp Vietnamese lip-sync"`.
  5. **`sound`**:
     - Mô tả âm thanh hiện trường (SFX) gắn mốc giây cụ thể (ví dụ `at 0.8s`), khẳng định `"no background music"` (hoặc nền rất tĩnh nếu có thoại) để không làm đè giọng.
     - Nếu có thoại: ghi rõ `From X.Xs to Y.Ys, <Subject N> speaks in a <mô tả giọng cố định của nhân vật>: \"...\"`.
  6. **`music`** *(tùy chọn)*: Chỉ thêm nếu riêng shot đó cần ghi đè `project.non_diegetic_music`.
- **`subs`**: Mảng phụ đề tiếng Việt đồng bộ với thời gian nói trong `prompt.sound`:
  ```json
  "subs": [
    {
      "from": 0.8,
      "to": 5.4,
      "vi": "Câu thoại tiếng Việt khớp 100% với lời trong sound."
    }
  ]
  ```
  - Thỏa mãn `0 <= from < to <= duration`. Nếu cảnh không có thoại và không có chữ CTA, để `"subs": []`.

---

## 3. Chuẩn Phong Cách Hình Ảnh, Ánh Sáng Sáng Trong & Nhan Sắc Diễn Viên (Visual Bible)

Để video tạo ra đẹp mắt, **sáng trong không bị tối sầm** và giữ chân người xem trên Shorts/Reels/TikTok, mặc định mọi phim tâm lý/gia đình/tình cảm hiện đại phải áp dụng **phong cách điện ảnh High-Key chuẩn K-Drama / C-Drama**.

### 3.1. Công thức hình ảnh mặc định & Chuẩn ánh sáng High-Key (Chống Tối Video)

> **Cơ chế kỹ thuật trên ComfyColab (`ref2va` + `H3AutoColorBalance`):** Khi render video, ảnh nhân vật `CHAR_*` đã được tách sang nền xám trung tính (`H3AutoNeutralBG`), nên **ảnh bối cảnh `ENV_*` (`<Picture 1>`) và mô tả ánh sáng trong prompt quyết định 100% độ sáng của toàn bộ video**. Nếu `ENV_*` tối hoặc prompt chứa từ khóa kéo bóng tối (`moody`, `cool-slate shadows`), MiniMax H3 và `H3AutoColorBalance` sẽ tự dìm tối khuôn mặt nhân vật cho khớp với nền phòng. Vì vậy, **bắt buộc phải giữ cả `ENV_*` lẫn `shots` sáng rõ theo chuẩn High-Key**.

- **Nhan sắc diễn viên**: Toàn bộ dàn diễn viên (cả chính diện lẫn phản diện) phải ưa nhìn, photogenic, có khí chất điện ảnh — chỉ phân biệt thiện/ác qua ánh mắt, thần thái, bảng màu trang phục và diễn xuất:
  - *Nữ chính chịu ấm ức*: Nét đẹp mong manh thanh thuần kiểu K-Drama (`delicate, strikingly pretty`, `refined K-drama heroine features`), trang phục công sở/mặc nhà tinh tế tối giản (`pale ice-blue silk-cotton office blouse`, `soft minimalist cream-blush cotton-modal loungewear`).
  - *Nam chính / Phản diện nam*: Điển trai, góc cạnh, lịch lãm (`strikingly handsome`, `sharp sculpted jawline`), mặc áo polo dệt kim ôm dáng (`matte charcoal-black knit polo`) hoặc sơ mi cắt may sắc nét thay vì áo ba lỗ cũ.
  - *Phản diện nữ trẻ*: Nhan sắc sắc sảo kiểu hot girl/idol (`stunning, glamorous`, `glass-skin complexion`, `glossy rose-coral lips`, `voluminous dark-chestnut Korean waves`, `manicured nails`).
  - *Nhân vật trung niên / Quý bà*: Sang trọng, quý phái, uy nghiêm (`elegant, regal`, `polished low chignon`, áo lụa satin cổ tàu, trang sức ngọc trai / ngọc bích).
- **Làn da & Ánh mắt**: Luôn dùng `luminous rosy-fair smooth cinematic skin texture with flattering soft front beauty fill, subtle diffusion and crisp eye catchlights`.
- **Ánh sáng High-Key bắt buộc theo thời điểm & Ống kính**:
  - *Ban ngày / Sáng / Chiều trong nhà*: `bright, airy, well-lit high-key K-drama interior lighting, abundant soft natural daylight streaming through wide windows blended with bright warm-white recessed ceiling downlights and soft bounce fill, flattering soft front beauty fill light illuminating faces brightly and evenly, lifted open shadows with zero dark corners, crisp vibrant natural colors`.
  - *Buổi tối trong nhà*: **Vẫn phải bật đèn trần sáng rực** như nhà hiện đại ngoài đời để mặt diễn viên sáng đẹp, **chỉ để ngoài cửa sổ / cửa chính tối trời** để báo hiệu ban đêm: `brightly lit modern evening interior with abundant bright warm-white 4000K-4500K ceiling downlights and warm pendant lamps illuminating faces cleanly with soft front bounce fill, lifted open shadows with zero gloomy corners, while evening twilight night sky is visible only outside windows`.
  - *Ống kính*: Luôn dùng ống kính cinema prime `35mm/50mm/85mm` kèm `creamy shallow-focus bokeh`.
- **Bảng màu nội thất phản sáng khuyến nghị** *(giúp phản chiếu ánh sáng lên mặt, không hút sáng làm tối cảnh)*:
  - Tường trắng kem sáng: `bright warm ivory-cream walls`
  - Lam gỗ sồi sáng: `light natural warm-oak wood-slat accents`
  - Sofa vải sáng: `plush bright off-white cream fabric sofa`
  - Bàn trà sáng: `bright cream-marble and light-oak coffee table`
  - Sàn gạch đá sáng bóng: `bright polished warm cream-beige marble floor tiles`
  - Cầu thang sáng: `bright modern light-oak and clear-glass staircase`
- **Cảnh khóc / bị đánh / mệt mỏi**: Vẫn phải giữ nhân vật đẹp và gây thương cảm (*mỹ nhân chịu ấm ức*): thể hiện bằng ánh mắt đỏ hoe long lanh bắt sáng (`glistening tears with crisp catchlights`), vài sợi tóc mái lơi nhẹ (`flattering wispy face-framing strands`), bờ môi hơi run hoặc vết tát đỏ nhẹ thẩm mỹ thay vì làm tối khung hình hay khiến nhân vật nhếch nhác.

### 3.2. Danh sách từ khóa CẤM DÙNG (Blacklist)
Trừ khi kịch bản gốc yêu cầu rõ phong cách tài liệu thô ráp/nhà nghèo/hậu tận thế, **tuyệt đối không viết** các cụm từ sau:

- **Nhóm gây tối, xám da và u ám video (BẮT BUỘC TRÁNH):**
  - `moody`, `moody cinematic`, `low-key`, `dim lighting`
  - `cool slate-blue shadows`, `cool-slate overcast`, `evening ambient shadows`, `dramatic shadows`, `heavy shadows`, `warm-cool` (khi mô tả ánh sáng)
  - `psychological drama` / `psychological-drama` (dễ kéo màu tối kiểu thriller — hãy thay bằng **`modern family drama`** hoặc **`emotional drama`**)
  - Nội thất tối hút sáng diện rộng: `warm-greige`, `smoked-glass`, `light-taupe` (nên ưu tiên `off-white cream`), `matte warm-stone` / `cool stone tiles`, `dark-walnut` (làm nền lớn), `dark glass surface`
- **Nhóm làm xấu gương mặt, trang phục và bối cảnh:**
  - `harsh cool-white fluorescent`, `fluorescent tube lighting` (gây tái xám da)
  - `visible pores`, `zero beauty filter`, `no glossy beauty filter`
  - `fatigue sweat sheen`, `greasy skin`, `messy low bun`, `stray damp strands`
  - `wrinkled shabby shirt`, `worn tank top`, `áo ba lỗ trắng`, `maroon floral cotton`, `faded pale-beige`
  - `cramped urban tube-house`, `pale aged cream-yellow walls`, `gritty`

### 3.3. Ngoại lệ theo thể loại đặc thù
Nếu kịch bản thô là thể loại **Khoa học viễn tưởng / Giật gân tối màu / Kinh dị / Cảnh trích xuất CCTV**, hãy giữ đúng bầu không khí của thể loại đó (ví dụ CCTV đen trắng `authentic grainy high-angle black-and-white monochrome indoor security CCTV surveillance footage`), nhưng lưu ý:
- Với cảnh CCTV, luôn kèm **`clear well-exposed monochrome exposure`** để camera rõ mặt và rõ hành động, tránh tối bệt không nhìn thấy gì.
- Với các diễn viên live-action trong cảnh kịch bản chính, vẫn giữ tạo hình đẹp, trang phục chỉn chu và ánh sáng rõ nét có khối.

---

## 4. Chuẩn Tối Ưu Lời Thoại Tiếng Việt (Chống Ngọng & Rõ Chữ Trên MiniMax H3)

MiniMax H3 sinh video và giọng nói đồng thời nên rất nhạy với tốc độ nói, mật độ thanh điệu và tạp âm. Bắt buộc tuân thủ **5 quy tắc vàng** sau cho mọi câu thoại tiếng Việt:

### 4.1. Ngân sách số từ theo thời lượng shot
Tốc độ phát âm tiếng Việt rõ và ít ngọng nhất trên MiniMax H3 là **2.5 – 3.2 từ/giây**:

| `duration` của shot | Khoảng thời gian nói an toàn (`from` → `to`) | Số từ tiếng Việt tối đa khuyến nghị |
| :---: | :---: | :---: |
| **5 giây** | `0.6s → 4.4s` (~3.8s nói) | **8 – 12 từ** |
| **6 giây** | `0.6s → 5.4s` (~4.8s nói) | **12 – 15 từ** |
| **7 giây** | `0.6s → 6.4s` (~5.8s nói) | **15 – 18 từ** |
| **8 giây** | `0.6s → 7.4s` (~6.8s nói) | **18 – 22 từ** |
| **9 giây** | `0.6s → 7.8s` (~7.2s nói) | **20 – 24 từ** |

### 4.2. Quy tắc tách shot khi thoại dài
- **Cấm nhồi quá 24 từ vào 1 shot** (đặc biệt tránh vượt 3.5 từ/giây).
- Nếu câu thoại trong kịch bản gốc dài hơn 22–24 từ: **bắt buộc tách thành 2 shot liên tiếp** nối mượt bằng `"@FRAME:<ID_SHOT_TRUOC>:last"` ở phần tử đầu tiên của `refs` shot sau.

### 4.3. Quy tắc viết câu thoại chống ngọng
1. **Chừa khoảng thở đầu & cuối**: Luôn chừa `0.4s–0.8s` đầu shot trước khi mở miệng (`from >= 0.5`) và kết thúc trước khi hết shot ít nhất `0.5s` (`to <= duration - 0.5`) để không bị nuốt âm đầu/cuối.
2. **Ngắt nhịp bằng dấu câu**: Dùng dấu phẩy `,`, dấu chấm `.`, hoặc dấu ba chấm `...` hợp lý mỗi 6–10 từ để model tự lấy hơi và giữ đúng thanh hỏi/ngã/nặng.
3. **Tránh từ ngữ quá lắt léo hoặc dồn thanh nặng/ngã liên tiếp**: Khi viết lại lời thoại từ kịch bản thô, ưu tiên câu ngắn, súc tích, khẩu ngữ tự nhiên, dễ phát âm tròn vành rõ chữ mà vẫn giữ nguyên sắc thái cảm xúc.
4. **Cách ly giọng nói khỏi tiếng động lớn (Clean Vocal Space)**: Không để SFX va chạm mạnh (`RẦM!`, `CHOANG!`, tiếng nhạc nền lớn) trùng đúng vào lúc nhân vật đang nói. Hãy đặt SFX ở `0.3s–0.8s` *trước* khi thoại bắt đầu hoặc *sau* khi thoại dứt.
5. **1 người nói chính / 1 shot & Khóa Voice Profile cố định**:
   - Mỗi shot chỉ nên có **1 nhân vật nói chính** để tránh lẫn giọng giữa các nhân vật.
   - Mỗi nhân vật phải có một chuỗi **Voice Profile tiếng Anh cố định** dùng giống hệt nhau ở mọi shot/mọi tập (tuổi, giới tính, vùng miền, âm sắc), ví dụ:
     - Minh Anh: `soft, timid, strained young Northern Vietnamese female voice (28yo)`
     - Hoàng Nam: `impatient, gruff, arrogant Northern Vietnamese male voice (31yo)`
     - Bà Lan: `low, stern, sarcastic older Northern Vietnamese female voice (58yo)`
     - Thảo Vy: `shrill, snarky, sharp-tongued young Northern Vietnamese female voice (24yo)`

---

## 5. Quy Tắc Liên Tục (Continuity), Hook 3 Giây & Kết CTA

### 5.1. Giữ trục không gian & nhân vật
- Quy định rõ sơ đồ vị trí ngay từ đầu (ví dụ: Minh Anh bên trái, Hoàng Nam bên phải, Bà Lan đầu bàn giữa-sau, bếp phía sau-trái, cửa chính phía sau-phải) và bảo toàn trục 180 độ xuyên suốt các cảnh đối đáp.
- Khi làm nhiều tập (`ep01`, `ep02`, `ep03`...): **giữ nguyên 100% `ASSET_ID`, `file` và `gen_prompt`** cho các nhân vật/bối cảnh dùng lại giữa các tập.

### 5.2. Cấu trúc mở đầu (Hook) & Kết thúc (Cliffhanger + CTA) cho Shorts 9:16
- **Shot 1 (Hook, 5–6 giây)**: Phải có hành động thị giác mạnh hoặc âm thanh đắt giá trong 3 giây đầu tiên (gắp miếng thịt, đập bát, giật vali, ném hộp nhung...).
- **Shot cuối (Cliffhanger + CTA, 9 giây)**:
  - Từ `0.0s → 5.5s`: Diễn biến cao trào/ánh mắt kết thúc và câu chốt (nếu có).
  - Tại đúng `5.5s`: Ghi rõ trong `subjects`, `retention`, `detail` và `sound` là **cắt dứt khoát sang màn hình đen thuần túy không chữ AI** (`Hard Cut to Pure Solid Black Screen at 5.5 seconds with zero on-screen text, holding completely dark until 9 seconds`), kèm tiếng tích tắc đồng hồ hoặc nhịp căng thẳng ở `sound`.
  - Câu hỏi tương tác (CTA) **chỉ đặt trong `subs`** từ `5.6` đến `8.9` để công cụ `postprocess.py` đốt phụ đề tiếng Việt sắc nét lên nền đen (tránh việc AI tự vẽ chữ lỗi lên hình).
- **Chữ bắt buộc hiện trên đạo cụ** (tên người gọi trên màn hình điện thoại, tiêu đề giấy nợ, chữ `REC` trên camera): Đặt trong ngoặc kép `\"...\"` và nhắc đồng bộ cả ở `ENV_*.gen_prompt` lẫn `subjects`/`retention`/`detail` của shot đó.

---

## 6. Mẫu JSON Chuẩn Đầy Đủ (Skeleton Template)

AI có thể dùng trực tiếp cấu trúc dưới đây làm khung chuẩn (bao gồm đủ: nhân vật gốc, biến thể `edit_refs`, bối cảnh, shot Hook, shot Thoại tối ưu chống ngọng, shot nối `@FRAME:...:last`, và shot Kết màn hình đen CTA):

```json
{
  "schema_version": "1.0",
  "project": {
    "id": "ten_du_an_ep01",
    "title": "Tên Phim - Tập 1: Tiêu Đề Ngắn Gọn",
    "aspect_ratio": "9:16",
    "style": "High-end Bright High-Key Cinematic Live-Action Modern Vietnamese Family Drama with polished K-Drama and C-Drama visual aesthetic, 35mm/50mm/85mm cinema prime lenses with creamy shallow depth-of-field bokeh, bright airy high-key interior lighting (abundant bright warm-white recessed ceiling downlights blended with natural daylight and soft front beauty bounce fill illuminating faces brightly and evenly, lifted open shadows with zero dark corners), bright warm ivory-cream walls, light warm-oak accents, plush bright off-white cream sofa, and bright cream-beige marble floors, luminous rosy-fair smooth cinematic skin texture with subtle flattering beauty diffusion and crisp eye catchlights, photogenic star-quality Vietnamese cast, upscale airy contemporary townhouse interior, no characters looking at camera lens",
    "non_diegetic_music": "None. Strictly diegetic dialogue and sound effects only; no background music."
  },
  "assets": {
    "CHAR_DEMO_NU_CHINH": {
      "type": "character",
      "file": "CHAR_DEMO_NU_CHINH.png",
      "remove_bg": true,
      "gen_prompt": "Vertical 9:16 medium portrait of a strikingly pretty, delicate 28-year-old Vietnamese woman with refined K-drama heroine features, luminous fair-natural smooth skin with soft cinematic glow, large expressive dark eyes with crisp catchlights, glossy dark hair gathered into a neat low bun with flattering wispy face-framing strands, wearing small pearl stud earrings and a sleek tailored pale ice-blue silk-cotton office blouse, bright flattering high-key cinema front beauty lighting with creamy bokeh, 85mm cinema prime lens, ultra-photorealistic K-drama film still."
    },
    "CHAR_DEMO_NU_CHINH_HOME": {
      "type": "character",
      "file": "CHAR_DEMO_NU_CHINH_HOME.png",
      "remove_bg": true,
      "edit_refs": [
        "CHAR_DEMO_NU_CHINH"
      ],
      "gen_prompt": "Keep the exact strikingly pretty delicate face, K-drama heroine features, luminous smooth skin, crisp eye catchlights, small pearl stud earrings, and neat low bun with wispy strands of the woman in <Picture 1>. Change her outfit from the pale ice-blue office blouse to a soft minimalist cream-blush fine cotton-modal home loungewear top. Bright flattering high-key cinema front beauty lighting with creamy bokeh, clean neutral background, vertical 9:16 medium portrait, 85mm cinema prime lens, ultra-photorealistic K-drama film still."
    },
    "ENV_DEMO_LIVING_ROOM": {
      "type": "environment",
      "file": "ENV_DEMO_LIVING_ROOM.png",
      "remove_bg": false,
      "gen_prompt": "Vertical 9:16 bright airy high-key interior medium-wide shot of an upscale contemporary Vietnamese townhouse living room: a plush bright off-white cream fabric sofa along the right wall, a bright cream-marble and light-oak coffee table in center foreground, bright polished warm cream-beige marble floor tiles, bright warm ivory-cream walls with light natural warm-oak wood-slat paneling, abundant bright warm-white 4000K recessed ceiling downlights and soft bounce fill illuminating the entire room cleanly with lifted open shadows and zero dark corners (evening twilight visible only through exterior window glass), creamy shallow depth of field, 35mm cinema prime lens, bright K-drama aesthetic, photorealistic."
    }
  },
  "shots": [
    {
      "id": "EP01_SHOT_01",
      "title": "Hành Động Mở Màn (Hook)",
      "duration": 5,
      "workflow": "ref2va",
      "refs": [
        "ENV_DEMO_LIVING_ROOM",
        "CHAR_DEMO_NU_CHINH"
      ],
      "prompt": {
        "subjects": "<Subject 1> is the bright airy upscale contemporary Vietnamese townhouse living room illuminated by abundant bright warm-white ceiling lights and soft bounce fill in <Picture 1>.\n<Subject 2> is delicate, strikingly pretty female lead in <Picture 2> standing beside the bright cream-marble coffee table in her pale ice-blue silk-cotton office blouse, setting a sleek smartphone sharply down onto the marble surface.",
        "summary": "[reference generation] A five-second vertical 9:16 hook inside <Subject 1>: <Subject 2> halts beside the bright cream-marble coffee table and sets her smartphone firmly onto the surface with a sharp clack before turning calmly toward the sofa.",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - bright contemporary living room, plush bright off-white cream sofa, bright cream-marble coffee table, bright cream-beige marble floor, and lifted bright high-key ceiling illumination from <Picture 1>.\n<Subject 2> (appears throughout [Shot 1]): exact attractive Vietnamese face, neat low bun with wispy strands, pearl stud earrings, and pale ice-blue silk-cotton blouse from <Picture 2>; luminous rosy-fair smooth cinematic skin texture with soft front fill and crisp eye catchlights; never looks at the camera lens.",
        "detail": "Vertical 9:16 K-drama high-gloss bright high-key modern family drama cinematography, 50mm cinema prime lens close-up with creamy shallow-focus bokeh inside <Subject 1>, bright clean high-key K-drama lighting with soft flattering front beauty fill and lifted open shadows, crisp vibrant colors, no cuts. No character looks at the camera lens.\n\n[Shot 1] Close-up inside <Subject 1>. From zero to two and a half seconds, <Subject 2> places her smartphone decisively onto the bright cream-marble coffee table.\n\nFrom two and a half to five seconds, she lifts her expressive eyes with crisp catchlights rightward toward the sofa in quiet tension.",
        "sound": "Dead silent room without music. Crisp sharp \"CẠCH!\" of the smartphone hitting the marble tabletop at 1.6s, followed by quiet tense room stillness."
      },
      "subs": []
    },
    {
      "id": "EP01_SHOT_02",
      "title": "Câu Thoại Ngắn Chuẩn Nhịp Tiếng Việt",
      "duration": 6,
      "workflow": "ref2va",
      "refs": [
        "ENV_DEMO_LIVING_ROOM",
        "CHAR_DEMO_NU_CHINH"
      ],
      "prompt": {
        "subjects": "<Subject 1> is the bright airy upscale contemporary Vietnamese living room in <Picture 1>.\n<Subject 2> is delicate female lead in <Picture 2> standing on the left beside the bright cream-marble table, taking a soft steady breath before speaking calmly rightward.",
        "summary": "[reference generation] A six-second vertical 9:16 dialogue close-up inside <Subject 1>: holding a composed yet hurt gaze rightward, <Subject 2> delivers a crisp 13-word Vietnamese line clearly.",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - bright contemporary living room, bright warm ivory-cream walls, and high-key bright illumination from <Picture 1>.\n<Subject 2> (appears throughout [Shot 1]): exact delicate Vietnamese face, neat low bun with wispy strands, pearl stud earrings, and pale ice-blue office blouse from <Picture 2>; luminous rosy-fair smooth cinematic skin texture with soft front fill and crisp eye catchlights; never looks at the camera lens.",
        "detail": "Vertical 9:16 K-drama high-gloss bright high-key modern family drama cinematography, 85mm cinema prime lens close-up with creamy shallow-focus bokeh on <Subject 2> inside <Subject 1>, bright clean high-key K-drama lighting with soft flattering front beauty fill and lifted open shadows, crisp vibrant colors, no cuts. <Subject 2> does not look at the camera lens.\n\n[Shot 1] Close-up inside <Subject 1>. From zero to one second, <Subject 2> steadies her breath softly.\n\nFrom one to six seconds, holding her hurt glistening gaze rightward across the table, she speaks evenly with crisp Vietnamese lip-sync.",
        "sound": "Quiet clean room acoustics with zero background music. From 0.8s to 5.2s, <Subject 2> speaks clearly in a soft, calm, strained young Northern Vietnamese female voice (28yo): \"Em đi làm cả ngày rồi, về nhà chỉ mong một bữa cơm yên ổn.\""
      },
      "subs": [
        {
          "from": 0.8,
          "to": 5.2,
          "vi": "Em đi làm cả ngày rồi, về nhà chỉ mong một bữa cơm yên ổn."
        }
      ]
    },
    {
      "id": "EP01_SHOT_03",
      "title": "Nối Cảnh Liền Mạch Bằng @FRAME",
      "duration": 6,
      "workflow": "ref2va",
      "refs": [
        "@FRAME:EP01_SHOT_02:last",
        "CHAR_DEMO_NU_CHINH"
      ],
      "prompt": {
        "subjects": "<Subject 1> is the exact frozen ending frame of the bright contemporary living room from <Picture 1>.\n<Subject 2> is female lead from <Picture 1> and <Picture 2>, bowing her gaze slightly as a single tear shimmers in her eye while adding a quiet parting line.",
        "summary": "[reference generation] A six-second vertical 9:16 tight push-in continuation from <Picture 1>: glistening with a quiet tear catching the bright front key light, <Subject 2> whispers a short follow-up line clearly.",
        "retention": "<Subject 1> (appears throughout [Shot 1]): fully_preserved - exact framing, bright high-key lighting, and bright airy background from <Picture 1>.\n<Subject 2> (appears throughout [Shot 1]): exact delicate Vietnamese face, neat low bun with wispy strands, pearl stud earrings, and pale ice-blue blouse from <Picture 1>-<Picture 2>; luminous rosy-fair smooth cinematic skin texture with crisp eye catchlights; never looks at the camera lens.",
        "detail": "Vertical 9:16 K-drama high-gloss bright high-key modern family drama cinematography, 85mm cinema prime lens subtle push-in with creamy shallow-focus bokeh continuing seamlessly from <Picture 1> onto <Subject 2>, bright clean high-key K-drama lighting with soft flattering front beauty fill and lifted open shadows, no cuts. <Subject 2> does not look at the camera lens.\n\n[Shot 1] Seamless continuation from <Picture 1>. From zero to one second, a single tear catches the bright key light in <Subject 2>'s eye.\n\nFrom one to six seconds, speaking softly without raising her voice, she finishes her thought with crisp Vietnamese lip-sync.",
        "sound": "Quiet silent room without music. From 0.8s to 4.8s, <Subject 2> speaks gently in a soft, calm, strained young Northern Vietnamese female voice (28yo): \"Nếu anh thấy phiền, từ mai em sẽ tự lo.\""
      },
      "subs": [
        {
          "from": 0.8,
          "to": 4.8,
          "vi": "Nếu anh thấy phiền, từ mai em sẽ tự lo."
        }
      ]
    },
    {
      "id": "EP01_SHOT_04",
      "title": "Cú Nhìn Kết & Màn Hình Đen CTA",
      "duration": 9,
      "workflow": "ref2va",
      "refs": [
        "ENV_DEMO_LIVING_ROOM",
        "CHAR_DEMO_NU_CHINH"
      ],
      "prompt": {
        "subjects": "<Subject 1> is the bright airy upscale contemporary Vietnamese living room in <Picture 1>, cutting cleanly to a solid pure black screen at 5.5 seconds.\n<Subject 2> is female lead in <Picture 2> standing composed on the left side in her pale ice-blue blouse, looking silently across the room before the frame snaps black.",
        "summary": "[reference generation] A nine-second vertical 9:16 cliffhanger inside <Subject 1>: <Subject 2> delivers one quiet closing question with resolute eyes before cutting cleanly to pure solid black at 5.5s with slow clock ticking.",
        "retention": "<Subject 1> (appears 0s-5.5s, pure solid black 5.5s-9s): fully_preserved - bright contemporary living room from <Picture 1>, snapping cleanly to pure solid black at 5.5s.\n<Subject 2> (appears 0s-5.5s): exact delicate Vietnamese face, neat low bun, pearl stud earrings, and pale ice-blue blouse from <Picture 2>; luminous rosy-fair smooth cinematic skin texture; never looks at the camera lens.",
        "detail": "Vertical 9:16 K-drama high-gloss bright high-key modern family drama cinematography, 50mm cinema prime lens slow push-in with creamy shallow-focus bokeh onto <Subject 2> inside <Subject 1>, bright clean high-key K-drama lighting with soft flattering front beauty fill and lifted open shadows, ending in a clean Hard Cut to Pure Solid Black Screen at 5.5 seconds with zero on-screen text, no intermediate cuts. <Subject 2> does not look at the camera lens.\n\n[Shot 1] Cliffhanger push-in inside <Subject 1>. From zero to five and a half seconds, <Subject 2> holds a steady poignant gaze across the bright room and speaks quietly with crisp Vietnamese lip-sync.\n\nAt exactly five and a half seconds, the image executes a razor-clean Hard Cut to a Pure Solid Black Screen holding completely dark until nine seconds.",
        "sound": "Clean room silence without music. From 0.7s to 4.8s, <Subject 2> speaks quietly in a soft, calm, resolute young Northern Vietnamese female voice (28yo): \"Nhưng lần này, em sẽ không nhẫn nhịn nữa.\" At 5.5s, room sound stops abruptly and heavy mechanical wall-clock ticking \"TICK... TOCK... TICK... TOCK...\" echoes steadily in pure dark silence until 9.0s."
      },
      "subs": [
        {
          "from": 0.7,
          "to": 4.8,
          "vi": "Nhưng lần này, em sẽ không nhẫn nhịn nữa."
        },
        {
          "from": 5.6,
          "to": 8.9,
          "vi": "Nếu ở vị trí của Minh Anh, bạn sẽ chọn im lặng hay bước đi?"
        }
      ]
    }
  ]
}
```

---

## 7. Checklist Tự Kiểm Tra 12 Điểm Trước Khi Xuất File

AI **bắt buộc** tự rà soát đủ 12 mục sau trước khi trả kết quả:
1. [ ] **JSON hợp lệ 100%**: Đủ ngoặc đóng mở, không trailing comma, mọi `"` bên trong chuỗi đã escape thành `\"`.
2. [ ] **Khóa `project` đúng chuẩn**: Có đủ `id` (viết liền không dấu), `title`, `aspect_ratio`, `style` (đúng tên `"style"`), `non_diegetic_music`.
3. [ ] **Phân loại `remove_bg` chuẩn**: Mọi `CHAR_*` (`character`) đều `remove_bg: true`; mọi `ENV_*` / `IMG_*` đều `remove_bg: false`.
4. [ ] **Thứ tự `refs` đúng chuẩn**: Bối cảnh (`ENV_*` / `@FRAME:...`) luôn đứng ở `refs[0]` (`<Picture 1>`); nhân vật từ `refs[1]` trở đi; tối đa 2–4 refs/shot (tối đa 5 khi đông người).
5. [ ] **Khớp chỉ số `<Picture N>`**: Mọi `<Picture N>` trong prompt đều nằm trong `1..len(refs)`, và mọi phần tử trong `refs` đều được nhắc trong prompt; không có tự tham chiếu hay vòng lặp `@FRAME`.
6. [ ] **Đủ 5 khóa `prompt` không rỗng**: `subjects`, `summary` (mở đầu `[reference generation]`), `retention`, `detail` (có `[Shot 1]`, ống kính prime, `"no cuts"`, không nhìn ống kính, `"crisp Vietnamese lip-sync"` khi có thoại), `sound`.
7. [ ] **Sạch Blacklist & Đúng chuẩn High-Key Sáng Trong**: Không còn bất kỳ từ khóa làm xấu hay kéo tối (`moody`, `cool slate-blue`, `overcast`, `evening ambient shadows`, `dramatic shadows`, `psychological drama`, `warm-greige`, `smoked-glass`, `fluorescent`, `visible pores`, `zero beauty filter`, `messy low bun`, `tank top`, `tube-house`...); cả `ENV_*` lẫn `shots` đều dùng ánh sáng sáng trong High-Key với bóng mở (`lifted open shadows`) và nội thất phản sáng sáng màu.
8. [ ] **Nhất quán phục trang & diện mạo**: Trang phục trong `subjects`/`retention`/`detail` của mọi shot trùng khớp tuyệt đối với `assets.*.gen_prompt`.
9. [ ] **Tối ưu thoại chống ngọng**: Mỗi câu thoại ≤ ngân sách từ theo bảng Mục 4.1 (~2.5–3.2 từ/giây), câu dài đã tách sang 2 shot nối `@FRAME:...:last`, có khoảng thở đầu/cuối ≥ `0.4s`, SFX không đè lên lúc nói.
10. [ ] **Khóa Voice Profile & 1 người nói/shot**: Mỗi nhân vật giữ nguyên mô tả giọng nói qua mọi shot; tối ưu 1 người nói chính/shot.
11. [ ] **Khớp `subs` với `sound`**: Mọi câu thoại đều có mục trong `subs` (`0 <= from < to <= duration`), câu chữ trùng 100% với phần trong ngoặc kép của `sound`.
12. [ ] **Mở Hook – Kết CTA**: Shot 1 hấp dẫn trong 3s đầu; shot cuối cắt màn hình đen thuần túy không chữ AI ở `5.5s`, câu hỏi CTA nằm trong `subs` từ `5.6s → 8.9s`.

---

## 8. Mẫu Câu Lệnh (Prompt) Nhanh Cho Bạn Dùng Lần Sau

### Mẫu A — Tạo Tập 1 (từ kịch bản thô mới hoàn toàn)
> *"Hãy đọc kỹ file hướng dẫn `HUONG_DAN_TAO_KICHBAN_JSON.md` và nội dung kịch bản trong file `<ten_file_kich_ban>`. Dựa đúng theo mọi quy tắc schema, phong cách hình ảnh đẹp và ánh sáng sáng trong High-Key K-Drama, quy tắc thoại tiếng Việt ngắn gọn chống ngọng và checklist 12 điểm trong hướng dẫn, hãy tạo cho tôi file kịch bản `<ten_du_an>_ep01.json` hoàn chỉnh."*

### Mẫu B — Tạo Tập 2, 3, 4... (đồng bộ với Tập 1 đã có)
> *"Hãy đọc `HUONG_DAN_TAO_KICHBAN_JSON.md`, file mẫu đã chuẩn hóa `<ten_du_an>_ep01.json`, và nội dung kịch bản thô tập mới `<ten_file_kich_ban_ep02>`. Hãy giữ nguyên 100% `ASSET_ID`, `file` và `gen_prompt` của các nhân vật dùng chung từ tập 1, bảo đảm bối cảnh `ENV_*` và các cảnh giữ ánh sáng sáng trong High-Key K-Drama, chỉ tạo thêm asset biến thể (`edit_refs`) hoặc bối cảnh mới nếu cần, tối ưu thoại tiếng Việt chống ngọng theo bảng thời lượng, và xuất ra file `<ten_du_an>_ep02.json` hoàn chỉnh."*
