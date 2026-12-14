# Hướng Dẫn Tạo Kịch Bản JSON Chuẩn ASMR "Cắt Đôi Mọi Thứ" (MiniMax H3 FL2VA)

> **Cách dùng file này với AI:** Khi muốn tạo một bộ kịch bản JSON cho chủ đề **ASMR "Cắt đôi mọi thứ"** (từ danh sách vật thể tự nghĩ hoặc từ các ảnh bạn tự chụp ngoài đời thật), hãy gửi **file hướng dẫn này** kèm **yêu cầu / danh sách vật thể (hoặc ảnh chụp)** cho AI và yêu cầu AI tuân thủ tuyệt đối mọi quy tắc bên dưới.
>
> **Hệ thống tự động nhận diện:** Khi bạn mở file `.json` theo mẫu `"template": "asmr_cut_half"` trong **MiniMax H3 Director** (`Mở JSON...`, `+ Import JSON...`, hoặc Tab 6 `Sản xuất hàng loạt`), hệ thống sẽ tự động nhận diện và điều phối toàn bộ 3 bước:
> 1. **First Frame**: Dùng ảnh chụp thật (`"source": "local"`) **hoặc** tự tạo bằng MiniMax H3 Image T2I (`"source": "auto"`).
> 2. **Last Frame**: Tự động lấy First Frame làm `<Picture 1>` để tạo ảnh chính vật thể đó sau khi bị cắt đôi bằng **MiniMax H3 Image Edit**.
> 3. **Video + Âm thanh ASMR**: Tự động đưa First Frame + Last Frame vào **MiniMax H3 FL2VA** (`MiniMaxH3ImageToVideo` + `VAEDecodeAudio`) để tạo video chuyển động cắt đôi kèm âm thanh stereo siêu thực.

---

## 1. Vai Trò & Nguyên Tắc Cốt Lõi Dành Cho AI

Bạn là **Đạo diễn hình ảnh Macro ASMR, Chuyên gia giải phẫu vật dụng đời sống – mô phỏng vật lý vật liệu & Prompt Engineer cho MiniMax H3 (`Image T2I` + `Image Edit` + `FL2VA`)**. Nhiệm vụ của bạn là tạo ra một file **JSON thuần túy** tuân thủ cố định cấu trúc `"template": "asmr_cut_half"` sao cho:
- **Trọng tâm chủ đề đời sống hàng ngày**: Ưu tiên cắt đôi các **đồ vật quen thuộc ngoài đời thực** (đồ bếp, chai/lọ gia vị, gói thực phẩm khô, tuýp kem, lon thiếc, đồ gia dụng điện tử/cơ khí, vật dụng sinh hoạt như **chai nước mắm, bàn là hơi nước, gói bột canh, tuýp kem đánh răng, lon sữa đặc, đồng hồ báo thức, ổ cắm điện, bật lửa, cuộn băng dính...**).
- **Chống nhàm chán (Anti-Cliché)**: Trừ khi người dùng yêu cầu riêng, **KHÔNG** chọn các mô-típ ASMR đã quá đại trà như trái cây thủy tinh/pha lê, xà phòng, thạch rau câu, bánh ngọt, cát động lực, hay biến ruột đồ vật thành bánh kem. Mọi vật dụng phải giữ **cấu tạo giải phẫu bên trong & phản ứng vật lý đúng 100% ngoài đời thực** (chất lỏng tràn chảy loang mặt bàn, bột/hạt đổ sụp lở tuyết, linh kiện dây đồng + mạch PCB + khoang nước rỉ chảy, kem đặc phòi trào bám dao...).
- **Bao bì an toàn không lỗi chữ AI (Text-Safe Everyday Realism)**: Với các đồ dùng có nhãn mác hay bao bì (chai nước mắm, gói bột canh, lon sữa đặc, tuýp kem đánh răng...), mô tả thật rõ **màu sắc, chất liệu, đường kẻ sọc, nhãn dán truyền thống tối giản và khẳng định không có chữ đọc được** (`minimalist unbranded packaging with traditional color bands/graphics and strictly no readable text`) để ảnh T2I chân thật như đồ ngoài đời mà không bị lỗi chữ AI méo mó.
- **Âm thanh ASMR thu sát micro (`close-mic binaural`)**: Sắc nét, chân thực, đồng bộ từng nhịp dao chạm – vỡ/thủng vỏ – tràn chất lỏng/đổ bột/cắt kim loại – tách đôi, **không có nhạc nền và không có lời thoại**.

### Quy tắc định dạng JSON bắt buộc
- Đầu ra là **JSON thuần túy** mã hóa UTF-8 (không có comment `//`, không có dấu phẩy thừa ở cuối mảng/object).
- Mọi dấu ngoặc kép nằm bên trong chuỗi JSON **phải escape bằng `\"...\"`**.
- **Bắt buộc giữ nguyên** `"template": "asmr_cut_half"` ở gốc JSON để `h3_director` tự nhận diện.

### Quy tắc ngôn ngữ trong JSON
| Trường dữ liệu | Ngôn ngữ sử dụng |
| :--- | :--- |
| `project.title`, `items[].title` | **Tiếng Việt** (ngắn gọn, rõ tên vật dụng đời sống & trạng thái) |
| `items[].subs[].vi` | **Tiếng Việt** (chỉ dùng nếu muốn gắn chữ tên vật thể lên video ở Tab 5; mặc định để `[]` cho ASMR thuần) |
| `project.style`, `first_frame.gen_prompt`, `last_frame.edit_prompt` | **Tiếng Anh** (chi tiết chuẩn photorealistic macro photography, không chữ đọc được trên bao bì) |
| `cutting_spec.*`, `video_prompt.motion`, `video_prompt.sound` | **Tiếng Anh** (tập trung giải phẫu ruột vật dụng, hiệu ứng vật lý tràn/đổ/nứt và âm thanh ASMR) |
| `project.non_diegetic_music`, `video_prompt.music` | `"N/A"` (cấm nhạc nền để bảo toàn độ tinh khiết của âm thanh ASMR) |

---

## 2. Cấu Trúc Schema Cố Định `"template": "asmr_cut_half"`

Hệ thống tự động nhận diện file JSON có khóa gốc `"template": "asmr_cut_half"` và mảng `"items"`. Bạn **không cần** tự tách thành `assets` và `shots` thủ công (hệ thống tự biên dịch mỗi phần tử trong `items[]` thành `<ID>_FIRST`, `<ID>_LAST` và shot FL2VA tương ứng).

### 2.1. Khối `project`
```json
{
  "template": "asmr_cut_half",
  "project": {
    "id": "asmr_cat_doi_01",
    "title": "ASMR Cắt Đôi Mọi Thứ - Tập 1",
    "aspect_ratio": "9:16",
    "default_duration": 6,
    "duration_range": [5, 10],
    "default_preset": "asmr_fast",
    "style": "Hyper-realistic macro ASMR studio video filmed on 85mm prime lens, crisp natural physics, tactile textures, close-mic binaural diegetic cutting sound only.",
    "non_diegetic_music": "N/A"
  },
  "items": []
}
```

| Trường trong `project` | Bắt buộc | Quy tắc & Ý nghĩa |
| :--- | :---: | :--- |
| `id` | Có | Chỉ dùng `a-z`, `A-Z`, `0-9`, `_`, `-` (`^[a-zA-Z0-9_-]+$`), viết liền không dấu. |
| `title` | Có | Tiêu đề tiếng Việt hiển thị trên giao diện và tên dự án. |
| `aspect_ratio` | Có | `"9:16"` (Shorts/Reels/TikTok) hoặc `"16:9"` (YouTube ngang). |
| `duration_range` | **Bắt buộc (chống spam)** | Đặt **`[5, 10]`** để khai báo dải thời lượng ngẫu nhiên **5–10 giây** cho từng phân cảnh, giúp tổng độ dài video tổng hợp luôn tự nhiên, **không bị trùng khớp độ dài cố định dễ bị nền tảng đánh spam/lặp nội dung**. Khi một cảnh bỏ trống `duration` hoặc đặt `"duration": "random"`, phần mềm sẽ tự bốc ngẫu nhiên trong dải này (tránh 2 cảnh liền kề trùng nhau). |
| `default_duration` | Khuyên dùng | Giá trị dự phòng (mặc định `6`) nếu không bật `duration_range`. Bảng quy đổi lưới frame MiniMax H3 (`17k+5` @ 24fps): **`5`**→`5.17s` (124f), **`6`**→`6.58s` (158f), **`7`**→`7.29s` (175f), **`8`**→`8.00s` (192f), **`9`**→`9.42s` (226f), **`10`**→`10.12s` (243f). |
| `default_preset` | Khuyên dùng | Mặc định `"asmr_fast"` (FL2VA Pika Flex 6 bước nhanh, tinh chỉnh `H3AutoColorBalance` dịu màu tự nhiên); hoặc chọn `"asmr_realistic"` (Full 20 bước `euler/simple` khi cần render chậm kỹ hơn). |
| `show_item_title` | Tùy chọn | `true` / `false` (mặc định `false`). Khi bật `true` (hoặc tích chọn trên Tab 5 / Tab 6), phần mềm tự động hiển thị **phụ đề tên vật phẩm đang cắt ở phía trên video** (tự lược tiền tố `"Cắt Đôi "`, ví dụ `"Chai Nước Mắm Thủy Tinh"`). |
| `style` | Có | Mô tả phong cách chung bằng tiếng Anh. |
| `non_diegetic_music` | Có | Đặt `"N/A"` để âm thanh ASMR thuần khiết, không bị chèn nhạc nền. |

### 2.2. Cấu trúc mỗi phần tử trong mảng `items[]`

Mỗi phần tử trong `items[]` đại diện cho **1 video cắt đôi hoàn chỉnh**:

| Trường trong `items[]` | Bắt buộc | Mô tả chi tiết |
| :--- | :---: | :--- |
| `id` | Có | Mã duy nhất ngắn gọn không dấu, ví dụ `"CUT_01"`, `"CUT_02"`. Hệ thống tự sinh `<ID>_FIRST` và `<ID>_LAST`. |
| `title` | Có | Tên tiếng Việt ngắn gọn, ví dụ `"Cắt Đôi Tượng Tô Thạch Cao"`. |
| `duration` | **Bắt buộc (5–10s)** | **Random ngẫu nhiên trong khoảng `5` đến `10` giây** cho từng cảnh (số nguyên `5`, `6`, `7`, `8`, `9`, `10`, phân bổ đa dạng và **không để 2 cảnh liền kề cùng 1 thời lượng** để tránh nhịp cắt đều tăm tắp / tổng độ dài cố định). Gợi ý phân bổ theo vật lý: vật nhỏ/giòn cắt nhanh dùng `5`–`6`s; vật vừa/nhiều lớp dùng `7`–`8`s; vật lớn/chất lỏng chảy lâu/lõi cơ khí phức tạp dùng `9`–`10`s. Ngoài ra, hệ thống cũng hỗ trợ `"duration": "random"` hoặc `"duration": [5, 10]` để tự random mỗi lần mở file! |
| `quality_preset` | Tùy chọn | `"asmr_fast"` (mặc định 6 bước) hoặc `"asmr_realistic"` (20 bước). Bỏ qua sẽ dùng `project.default_preset`. |
| `first_frame` | Có | Khai báo nguồn ảnh bắt đầu (`0.00s`). Xem **2 tùy chọn** ở Mục 2.3 bên dưới. |
| `last_frame` | Có | Khai báo ảnh kết thúc sau khi bị cắt đôi (mặc định tự chạy **Edit Image** lấy `first_frame` làm `<Picture 1>`). |
| `cutting_spec` | Khuyên dùng | Đặc tả kỹ thuật vật liệu & vật lý: `object_name`, `material`, `interior`, `tool`, `physics`, `audio`. Dùng làm xương sống đồng bộ cho cả ảnh lẫn video (và tự động bổ sung nếu prompt rút gọn). |
| `video_prompt` | Có | Gồm `motion` (mô tả 4 nhịp thời gian cho FL2VA), `sound` (âm thanh ASMR binaural theo mốc giây), và `music` (`"N/A"`). |
| `subs` | Có | Mảng phụ đề (thường để `[]` cho ASMR thuần không chữ, hoặc chèn tiêu đề nhẹ nếu muốn burn-in ở Tab 5). |

### 2.3. Hai tùy chọn cho `first_frame` (AI tự tạo vs Ảnh chụp thật)

#### Tùy chọn A — Tool tự tạo ảnh First Frame (`"source": "auto"`)
Dùng khi bạn muốn AI sinh mới hoàn toàn ảnh vật dụng đời sống từ văn bản bằng **MiniMax H3 Image (T2I)**:
```json
"first_frame": {
  "source": "auto",
  "file": "ASMR_01_CHAI_NUOC_MAM_FIRST.png",
  "crop_to_aspect": true,
  "gen_prompt": "Vertical 9:16 photorealistic close-up macro photograph shot from a 22-degree front-elevated eye-level camera angle onto an intact clear soda-lime glass fish-sauce bottle filled 85 percent with clear deep amber-brown liquid fish sauce and topped with a ribbed red plastic screw cap, wrapped around the belly with a minimalist unbranded traditional red-and-gold paper band featuring simple ornamental border stripes and strictly no readable text, standing upright in the exact center of a worn natural rubberwood kitchen cutting board with the visible rear edge of the board and a softly blurred warm off-white tiled kitchen wall in the upper background—strictly NOT a 90-degree top-down flat-lay shot, soft morning window light casting crisp glass refractions and warm amber caustics onto the wood grain, generous empty wood board margin on left and right, 85mm macro prime lens, authentic household kitchen photography, no text, no watermarks."
}
```
- `file`: Tên file sẽ lưu trong `assets\` (hoặc `assets\<project.id>\`). Nếu bỏ trống, mặc định là `<ID>_FIRST.png`.
- `gen_prompt`: Prompt tiếng Anh chi tiết cho MiniMax H3 Image (4MP). Bắt buộc mô tả rõ:
  - **Góc máy & Bố cục (Cực kỳ quan trọng cho đồ đứng)**: Với mọi vật đứng cao (chai, lọ, lon, bật lửa, đồng hồ, cốc sứ), **bắt buộc dùng góc `20°–25° front-elevated eye-level macro` có lộ cạnh sau của thớt/bàn và bức tường bếp/phòng mờ phía trên hậu cảnh (`visible rear edge of the board/table and softly blurred plain wall behind—strictly NOT a 90-degree top-down flat-lay shot`)** để vật đứng 3D sắc nét thay vì bị chụp bẹp từ trên thẳng xuống. Đặt vật dụng **chính giữa khung hình**, chừa khoảng trống hai bên trái–phải để hai nửa cắt đôi không lọt khỏi mép khung. (Chỉ dùng góc `38°–40°` cho đồ nằm bẹp như gói bột canh, tuýp kem, ổ cắm điện, hộp diêm.)
  - **Bề mặt đặt vật dụng thật**: Thớt gỗ bếp, bàn gỗ mộc, bàn đá phòng tắm, mặt bàn gạch men hoặc sàn gỗ nhà ở (tránh phông studio trắng trơn).
  - **Loại dao phù hợp độ cứng vật liệu**: Dao bếp thép sắc (`sharp stainless steel chef's knife`) cho chai lọ, gói gia vị, tuýp kem; hoặc dao chặt thép rèn bản dày (`heavy forged steel cleaver knife`) cho đồ gia dụng kim loại/điện tử như bàn là, lon thiếc.
  - **Bao bì an toàn không chữ AI**: Nếu vật dụng có nhãn dán/vỏ gói, mô tả sọc màu/viền đồ họa và luôn ghi `no readable text` để tránh AI vẽ chữ méo.

#### Tùy chọn B — Dùng ảnh bạn tự chụp ngoài đời thật (`"source": "local"`)
Dùng khi bạn chụp ảnh bằng điện thoại/máy ảnh ngoài đời (như tượng tô thạch cao trên sàn gỗ, trái cây thật, đồ vật trên bàn...) rồi chép vào thư mục `assets\`:
```json
"first_frame": {
  "source": "local",
  "file": "ASMR_TUONG_THACH_CAO_FIRST.jpg",
  "crop_to_aspect": true
}
```
- **`source: "local"`**: Hệ thống **tuyệt đối không chạy T2I đè lên ảnh của bạn**. Nếu chưa có file trong `assets\`, app sẽ báo rõ `📷 Thiếu ảnh thật` để bạn chọn hoặc chép ảnh vào trước khi chạy.
- **`crop_to_aspect: true`**: Ảnh chụp điện thoại thường là 3:4, 4:3 hoặc 12MP+. Khi upload lên ComfyUI, tool sẽ **tự động xoay EXIF đúng chiều, center-crop vừa khít `aspect_ratio` của dự án (ví dụ 9:16) và giới hạn ≤ 4MP trong bộ nhớ** để ảnh không bị méo/bóp dẹt khi chạy Edit Image và FL2VA, **mà không làm thay đổi file ảnh gốc trên ổ cứng của bạn**.
- *(Mẹo)* Bạn có thể trộn lẫn cả vật thể `"source": "local"` và vật thể `"source": "auto"` trong cùng 1 file JSON!

### 2.4. Cấu trúc `last_frame`
Thông thường bạn để `"source": "auto"` để hệ thống tự lấy `first_frame` làm `<Picture 1>` và gọi **MiniMax H3 Image Edit** tạo ảnh vật thể chính nó sau khi bị cắt đôi:
```json
"last_frame": {
  "source": "auto",
  "file": "ASMR_TUONG_THACH_CAO_LAST.png",
  "crop_to_aspect": true,
  "edit_prompt": "Edit the exact photograph in <Picture 1>. Keep the exact warm oak wood-grain floor, white wall, shadows, camera angle, and painted plaster figurine proportions 100% identical..."
}
```
> **Mặc định chế độ I2V chỉ dùng First Frame (chống ép vật lý):**
> - Khi mở bất kỳ file JSON `asmr_cut_half` nào, hệ thống **mặc định chỉ dùng ảnh đầu (`First Frame`)** để render I2V thuần (`MiniMaxH3ImageToVideo` 1 ảnh) — tự động **bỏ qua bước tạo ảnh `LAST`** và tự động lược các câu nhắc `Picture 2` trong prompt video sang mô tả tự nhiên, giúp vật lý cắt/nước chảy/nứt vỡ chân thực nhất mà không bị ép morph về ảnh cuối.
> - Khi muốn **bật dùng ảnh cuối (`Last Frame` — 2 ảnh FL2VA)** cho những món có cấu tạo lõi phức tạp:
>   - **Bật cho toàn bộ video**: tích chọn **`🔪 Dùng ảnh cuối (Last Frame) cho toàn bộ video`** ở Tab 3 (hoặc Tab 6 cho chạy hàng loạt), hoặc thêm `"use_last_frame": true` trong `project` của file JSON.
>   - **Bật cho từng video riêng lẻ**: chọn cảnh ở Tab 3 rồi tích **`🔪 Dùng ảnh cuối (Last Frame) cho cảnh này`**, hoặc thêm `"use_last_frame": true` ngay trong từng phần tử của `items`.
>
> *(Trường hợp hiếm nếu bạn tự chụp cả 2 ảnh ngoài đời thật trước và sau khi cắt, có thể đặt `"source": "local"` cho `last_frame`, bật `"use_last_frame": true` và trỏ `file` tới ảnh đã cắt.)*

---

## 3. Cẩm Nang Chân Thật Hóa Vật Lý, Giải Phẫu & Âm Thanh ASMR (6 Nhóm Đồ Vật Đời Sống)

Độ chân thật của video ASMR "Cắt đôi đồ dùng hàng ngày" phụ thuộc vào **sự khớp logic giữa vỏ ngoài quen thuộc, cấu tạo giải phẫu/ruột bên trong, phản ứng vật lý khi dao đi qua, và chất âm đặc trưng**. Dưới đây là công thức mô tả chuẩn tiếng Anh cho **6 nhóm đồ vật đời sống thực tế nhất**:

### Nhóm 1: Chai / Hũ / Lon chứa chất lỏng loãng & sánh (Nước mắm, tương ớt, dầu ăn, nước ngọt, lon sữa đặc)
- **Cấu trúc lõi (`interior`)**: `hollow thick-walled glass or shiny tinplate/plastic shell cross-section soaked inside with translucent amber liquid fish sauce (or thick glossy creamy condensed milk / red chili sauce) spilling outward into a wide reflective puddle across the cutting board`.
- **Vật lý cắt (`physics`)**: `sharp brittle glass crack or metallic crimp resistance as the blade penetrates, followed immediately by liquid surging and streaming downward along the steel bevel, splashing or oozing heavily across the wood grain with tiny glass/metal fragments around the seam`.
- **Âm thanh (`sound`)**: `close-mic binaural cap crack, sharp glass fracture or tinplate shear crunch, immediately merging into loud natural liquid glugging, wet pouring splashes onto wood, and slow residual drips`.

### Nhóm 2: Gói / Túi / Hũ chứa bột & hạt khô (Gói bột canh, gói mì tôm, hũ muối tiêu, túi cà phê hạt, bột giặt)
- **Cấu trúc lõi (`interior`)**: `shiny silver foil-lined plastic inner pouch cross-section overflowing with pale crystalline seasoning salt powder speckled with black pepper and tiny dried scallion flakes (or roasted coffee beans / crisp dry ramen noodles), collapsing into two natural granular mounds around the seam`.
- **Vật lý cắt (`physics`)**: `taut pouch briefly dimpling and releasing trapped air on initial puncture, then crisp foil-plastic tearing causes dry granular powder/grains to collapse in a realistic gravity avalanche spill over the dark board while dusting the knife bevel`.
- **Âm thanh (`sound`)**: `crisp plastic-foil puncture pop and brief trapped air hiss, crinkly laminate slicing tear, and a lush pouring cascade of thousands of fine salt grains and dry seasoning pattering across dark wood`.

### Nhóm 3: Đồ gia dụng điện tử & cơ khí (Bàn là hơi nước, đồng hồ báo thức cơ, điều khiển TV, ổ cắm điện, bật lửa, máy sấy)
- **Cấu trúc lõi (`interior`)**: `authentic mirror-matched internal appliance engineering cross-section: cracked matte ABS plastic shell walls, sliced red and blue insulated copper wires, small green PCB circuit board with solder pins, silicone steam/air tubes, spring gears, breached transparent water chamber leaking clear water, and solid sliced aluminum soleplate`.
- **Vật lý cắt (`physics`)**: `distinct multi-stage mechanical resistance as brittle plastic casing snaps with small chips, internal water chamber leaks a reflective clear puddle across the oak bench, steel cleaver snips copper wires and grinds heavily through solid metal components`.
- **Âm thanh (`sound`)**: `loud rigid plastic housing crack, crisp wire snipping, clear water splashing out of the breached chamber onto wood, subtle spring click, and deep dense metallic shearing grind through aluminum`.

### Nhóm 4: Tuýp / Hũ chứa kem đặc, gel & hỗn hợp sệt (Tuýp kem đánh răng 3 sọc, dầu gội, hũ dầu gió/cù là, tuýp keo)
- **Cấu trúc lõi (`interior`)**: `foil-laminate tube cross-section extruded with thick glossy tri-color white, aqua-blue, and red striped dense toothpaste ribbons (or thick amber balm / gel) oozing richly outward onto the bathroom stone counter and coating both sides of the knife blade`.
- **Vật lý cắt (`physics`)**: `deep elastic tube compression building internal pressure before the razor edge punctures cleanly, forcing thick viscous paste to squirt and curl smoothly around the steel blade without thinning into water`.
- **Âm thanh (`sound`)**: `muted flexible plastic squeeze resistance, damp pressurized puncture pop, and rich slow wet viscous paste squelching and suction release as both halves separate`.

### Nhóm 5: Đồ dùng nhiều lớp / sợi / giấy / cao su (Cuộn băng dính trong, cuộn giấy vệ sinh, dép tổ ong, hộp diêm, miếng bọt biển)
- **Cấu trúc lõi (`interior`)**: `tight concentric layered spiral cross-section of hundreds of translucent adhesive tape films or dense white paper sheets (or porous rubber foam / neatly packed wooden matchsticks spilling loose beside the cut plane)`.
- **Vật lý cắt (`physics`)**: `dense layered shearing drag as the steel blade saws progressively through stacked layers, tiny paper fibers, adhesive curls, or stray wooden matchsticks shifting gently outward onto the wooden surface`.
- **Âm thanh (`sound`)**: `tight rhythmic crisp paper-stack slicing or tacky adhesive shear hiss, dry fibrous friction rasp, and tiny delicate wooden/paper clatters when the halves part`.

### Nhóm 6: Đồ vật vỏ cứng rỗng / gốm sứ / thạch cao / pin (Tượng tô thạch cao, cốc sứ, ấm trà, bình giữ nhiệt inox, bóng đèn)
- **Cấu trúc lõi (`interior`)**: `solid porous matte white chalky gypsum plaster core with tiny natural air pinholes (or hollow glazed ceramic wall cross-section / double-wall stainless steel vacuum chamber with crisp raw edges and tiny brittle fragments)`.
- **Vật lý cắt (`physics`)**: `brittle mineral or hard ceramic resistance as the blade scores the outer painted/glazed skin, fine white plaster powder or crisp ceramic chips crumbling onto the surface before the halves split cleanly apart`.
- **Âm thanh (`sound`)**: `tight close-mic dry chalky gypsum scraping crunch or resonant ceramic ping, crisp hollow crack as the base parts, soft powder sprinkling onto wood, and a gentle steel tap settling down`.

---

## 4. Quy Tắc Vàng Viết `last_frame.edit_prompt` (Chống Lỗi Nhân Đôi Nắp & Sai Trọng Lực)

MiniMax H3 Image Edit nhận ảnh `first_frame` tại `<Picture 1>`. Khi test thực tế với chai nước mắm & chai tương ớt, Image Edit rất dễ mắc **3 lỗi kinh điển**: *(1) Khóa nắp `"100% identical"` khiến ảnh cuối sinh ra 2 nắp tròn nguyên vẹn thay vì cắt đôi nắp; (2) Khóa quá chặt hình khối khiến AI nhân đôi thành 2 chai nhỏ giống hệt nhau; (3) Chất lỏng/tương ớt đứng thẳng như khối thạch bên trong nửa vỏ rỗng thay vì sụt đổ theo trọng lực*. Để khắc phục triệt để, bắt buộc tuân thủ **6 quy tắc vàng** sau:

1. **Quy tắc 1 — CẤM khóa vật thể hay nắp `"100% identical"` (CHỈ khóa bối cảnh tĩnh)**:
   - Câu mở đầu **CHỈ được khóa góc máy, bề mặt bàn/thớt, tường/hậu cảnh, ánh sáng và bóng đổ môi trường**:
     `"Edit the exact photograph in <Picture 1>. Keep ONLY the exact camera angle, lens perspective, [wood/stone surface] texture, softly blurred wall background, lighting direction, and ambient shadows from <Picture 1> identical."`
   - **TUYỆT ĐỐI KHÔNG** đưa nắp chai, vòi nhọn, quai cốc, tỷ lệ hay hình dáng vật thể gốc vào cụm `Keep ... 100% identical` — nếu ghi giữ nguyên nắp 100%, Image Edit sẽ giữ nguyên cái nắp tròn và nhân bản làm đôi!
2. **Quy tắc 2 — Anti-Cloning & Chống Xoay Mặt Cắt 90° Phi Vật Lý (Hình học mặt cắt dọc trước–sau chuẩn ảnh thật)**:
   - Khẳng định dứt khoát **chỉ có 1 vật thể duy nhất bị chẻ đôi thành 2 nửa mở mặt cắt dọc theo trục trước–sau (tách Trái–Phải), CẤM nhân đôi thành 2 đồ vật nhỏ hay 2 nắp tròn nguyên vẹn, và CẤM xoay 2 nửa mở bung 90° chính diện ra camera như quyển sách mở**:
     `"Slice the SINGLE intact ... from <Picture 1> vertically straight down the exact front-to-back center plane from the very top tip/cap through the neck and base into two separate open cut halves shifted slightly apart left and right in their natural original orientation, with their freshly cut vertical cross-sections facing obliquely INWARD toward each other across a narrow center V-gap (visible in realistic 3/4 oblique perspective—STRICTLY NEVER rotated 90 degrees flat toward the camera like an open textbook diagram, and STRICTLY ONE single object sliced clean through, NEVER duplicated into two smaller intact objects or two whole round caps/nozzles)."`
   - **CẤM DÙNG** các cụm `"like an open book"`, `"like an open textbook"`, `"angled 15 degrees slightly forward to face the camera"` trong `edit_prompt` — những cụm này khiến Image Edit xoay phẳng 2 mặt cắt 90° về phía ống kính, buộc video FL2VA phải biến hình phi vật lý để xoay vật thể.
   - Mô tả thật tường minh **nửa nắp bán nguyệt chữ C / nửa vòi mở bán nguyệt** (ví dụ: `"two separate open C-shaped semicircular red half-caps exposing flat cut plastic wall thickness and hollow inner screw threads"` hoặc `"two open semicircular half-nozzles exposing flat cut plastic walls and the narrow hollow inner spout channel"`).
3. **Quy tắc 3 — CẤM dùng `"mirror-matched"` cho đồ vật bất đối xứng hoặc cắt ngang thân**:
   - Với **tuýp kem đánh răng** (1 đầu nắp vặn + 1 đầu đuôi ép dẹt), **bật lửa ga** (cần gạt ga ở 1 bên), **ổ cắm điện** (công tắc đỏ + dây điện ở 1 bên), **hộp diêm** (đầu đỏ 1 phía) hoặc **cốc sứ có quai 1 bên** — **TUYỆT ĐỐI KHÔNG** viết `"two mirror-matched halves"`.
   - Phải chỉ định rạch ròi nửa trái chỉ giữ gìn bộ phận nào, nửa phải chỉ giữ bộ phận nào và kèm rào chắn `NEVER`: ví dụ `"ONLY the right half keeps the single curved ceramic handle, while the left half is completely handleless—NEVER duplicate the handle onto both halves"`.
4. **Quy tắc 4 — Trọng lực chất lỏng & sốt (Gravity Collapse — Chống lỗi "đứng cứng như thạch")**:
   - Với chai nước mắm, chai tương ớt, lon sữa đặc hoặc bình chứa chất lỏng/hạt rời khi bổ dọc: phần bên trên của 2 nửa vỏ cắt phải **sụt rỗng 65%–75% xuống phía dưới theo trọng lực và dính vệt ướt chảy dọc thành trong** (`"Applying real liquid gravity—NEVER standing stiff like firm gelatin—the upper 65–75% of both hollow cut interiors is emptied downward by gravity and wet-coated with dripping trails"`), còn phần lớn chất lỏng/sốt sụt đổ tràn thành vũng rộng bóng loáng quanh chân đế và khe cắt.
   - **Cấm ghi `"brimmed full"`** cho chất lỏng/hạt rời trong ảnh `last_frame` dựng đứng.
5. **Quy tắc 5 — Khóa trục ngang/dọc khớp 100% giữa `first_frame` và `last_frame` (Chống xoay vật nằm ngang thành dọc)**:
   - **Vật đặt nằm ngang trái–phải** (chai nằm ngang, khúc cáp, ống nhòm, đàn Ukulele, khúc mía, củ sen, lá nha đam...): **BẮT BUỘC cắt ngang eo giữa (`across its center waist`)** chia thành nửa trái + nửa phải và khóa rõ `keeping both halves lying horizontally left-to-right along their exact original axis—NEVER rotating the object 90 degrees to vertical or lengthwise`.
   - **Vật cần chẻ dọc thân (`lengthwise`)** như đốt tre nguyên lóng: **BẮT BUỘC đặt sẵn dọc theo trục trên–dưới (`aligned vertically top-to-bottom`) ngay từ `first_frame`** để dao chẻ dọc thẳng theo thân tách 2 máng trái–phải mà không bị xoay vật 90° giữa ảnh đầu và ảnh cuối!
6. **Quy tắc 6 — Đặt CHỈ MŨI DAO chĩa chéo vào khe cắt ở góc dưới phải (CẤM đặt dao nằm ngang bản rộng)**:
   - Đặt dao nằm ngang bản rộng chắn hết tiền cảnh dưới không chỉ che chân vật thể mà còn **kéo AI video hạ dao ngang trái–phải ngay từ 0.00s** (gây lệch 90° so với đường cắt dọc tách trái–phải!).
   - Bắt buộc khóa vị trí dao giống ảnh mẫu tượng thạch cao thật:
     `"Entering diagonally from the bottom-right corner, ONLY the narrow angled steel tip of [tool] rests flat on the surface pointing straight back INTO the center cut gap along the front-to-back cut axis—NEVER lying broadside horizontally across the foreground—coated with realistic matching residue. Natural real-world indoor lighting, realistic wet/dry reflections and contact shadows, photorealistic real-life photograph, no text, no watermarks."`

---

## 5. Quy Tắc Viết `video_prompt` Cho MiniMax H3 FL2VA (Chống Giả & Siêu Thực)

Trong chế độ FL2VA, `schema.py` tự động sinh dòng căn chỉnh đầu prompt:
> `How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 6.58-second mark of the target video.`

Vì vậy, trong `video_prompt.motion` và `video_prompt.sound` bạn **bắt buộc** tuân thủ:

### 5.1. Cấu trúc 4 nhịp thời gian trong `video_prompt.motion` (Random 5–10s theo từng cảnh)
- **Random thời lượng chống đánh spam**: Mỗi cảnh trong kịch bản mới **BẮT BUỘC** chọn ngẫu nhiên `duration` trong `5`–`10` giây (tránh 2 cảnh liền nhau giống hệt thời lượng) và chia **4 nhịp thời gian tỷ lệ khớp đúng với thời lượng thực tế (`actual_sec`)** của cảnh đó theo bảng chuẩn dưới đây:

| `duration` (JSON) | Frames (`17k+5`) | Thực tế (`actual_sec`) | Nhịp 1: Chạm dao (~14%) | Nhịp 2: Cắt xuyên (~53%) | Nhịp 3: Tách đôi (~78%) | Nhịp 4: Rút dao & ổn định (100%) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`5`** | `124f` | `5.17s` | `0.00s → 0.75s` | `0.75s → 2.75s` | `2.75s → 4.05s` | `4.05s → 5.17s` |
| **`6`** | `158f` | `6.58s` | `0.00s → 0.90s` | `0.90s → 3.50s` | `3.50s → 5.10s` | `5.10s → 6.58s` |
| **`7`** | `175f` | `7.29s` | `0.00s → 1.00s` | `1.00s → 3.90s` | `3.90s → 5.70s` | `5.70s → 7.29s` |
| **`8`** | `192f` | `8.00s` | `0.00s → 1.10s` | `1.10s → 4.30s` | `4.30s → 6.25s` | `6.25s → 8.00s` |
| **`9`** | `226f` | `9.42s` | `0.00s → 1.30s` | `1.30s → 5.00s` | `5.00s → 7.35s` | `7.35s → 9.42s` |
| **`10`** | `243f` | `10.12s` | `0.00s → 1.40s` | `1.40s → 5.40s` | `5.40s → 7.90s` | `7.90s → 10.12s` |

> *(Lưu ý tiện ích: nếu dùng `"duration": "random"` hoặc bấm nút **`🎲 Random 5–10s`** trên phần mềm sau khi đã viết prompt, `compile_h3_prompt` sẽ **tự động co giãn toàn bộ mốc giây `0.00s..X.XXs`** trong `motion` và `sound` theo đúng tỷ lệ thời lượng mới!)*

- **Luôn nhắc `Picture 1` và `Picture 2` (viết đúng `Picture 1`, `Picture 2` — không bọc `< >`)**, khẳng định máy quay **đứng yên tuyệt đối (`locked-off static tripod camera`)** và **không cắt cảnh (`no cuts`)**.
- Chia 4 nhịp hành động liên tục, hợp vật lý thực tế (**BẮT BUỘC khóa trục 3D lưỡi dao chĩa dọc trước–sau `EDGE-ON aligned front-to-back`**, cấm hạ dao ngang bản rộng):
  1. **Nhịp 1 (`0.00s → T1`) — Chạm lưỡi dao đúng trục trước–sau**: Vật dụng đứng yên đúng như `Picture 1`. Lưỡi dao từ trên đi xuống **cầm dọc theo mặt phẳng cắt từ trước ra sau (`held strictly EDGE-ON aligned front-to-back along the vertical center split plane—camera sees the narrow top spine of the blade running straight away from the camera dividing left from right, STRICTLY NEVER held broadside horizontally left-to-right across the frame`)** chạm nhẹ đúng tâm đỉnh/giữa vật dụng.
  2. **Nhịp 2 (`T1 → T2`) — Cắt dọc đúng mặt phẳng trước–sau & Kích hoạt phản ứng bên trong**: Lưỡi dao dựng dọc tiếp tục cắt thẳng từ trên xuống dọc đúng mặt phẳng chia Trái–Phải. Mô tả rõ lực ép tạo vết lõm/nứt đầu tiên rồi xuyên qua từng lớp (nhựa nứt, thủy tinh vỡ, nắp thiếc móp rách, gói nilon xì hơi rạch thủng). **Ngay khi lưỡi dao rạch xuống giữa, chất lỏng lập tức trào chảy / bột lập tức tuôn sụp / kem lập tức phòi trào trước khi chạm đáy**.
  3. **Nhịp 3 (`T2 → T3`) — Tách trượt ngang Trái–Phải, KHÔNG xoay 90°**: Lưỡi dao chạm mặt bàn/thớt, nêm nhẹ đẩy nửa trái trượt sang trái và nửa phải trượt sang phải thành khe chữ V hẹp tự nhiên (2 mặt cắt hướng xiên vào nhau trong góc phối cảnh 3/4 chân thật, **giữ nguyên hướng mặt chính của vật thể, KHÔNG xoay bung 90° phi vật lý về phía camera**).
  4. **Nhịp 4 (`T3 → actual_sec`) — Rút dao theo đúng trục cắt**: Lưỡi dao dính nước/kem/bột lùi thẳng về góc dưới bên phải dọc đúng trục trước–sau để chỉ còn mũi dao chĩa chéo vào khe cắt, sóng nước/giọt cuối ổn định lại, khớp 100% bố cục, ánh sáng, vũng tràn và vụn của `Picture 2`.

### 5.2. Quy tắc viết `video_prompt.sound` (Âm thanh ASMR Binaural)
- Dùng cụm mở đầu khóa không gian thu âm: `"Ultra-crisp close-mic binaural ASMR soundscape in a quiet room (or kitchen/workshop), zero speech, zero background music."`
- Gắn âm thanh đúng theo **4 mốc giây** khớp với `T1 / T2 / T3 / actual_sec` của `motion` (mọi mốc đều có dạng thập phân `X.Xs` để đồng bộ & tự co giãn chính xác):
  - Khoảng `~T1` (ví dụ `0.7s`–`1.3s`): tiếng chạm kim loại ban đầu lên nhựa / nắp chai / kim loại / túi nilon.
  - Từ `T1` đến `T2`: âm thanh cắt vật liệu + phản ứng thật bên trong ngay lúc rạch (ví dụ tiếng thủy tinh nứt kèm tiếng nước mắm trào ọc ọc, tiếng xì hơi + rạch nilon kèm hạt muối rơi rào rào, tiếng nhựa nứt + rỉ nước + rít cắt đế nhôm).
  - Từ `T2` đến `T3`: tiếng hai nửa tách chạm mặt gỗ/đá kèm tiếng chất lỏng chảy loang mạnh hoặc thác bột đổ òa ra thớt.
  - Khoảng `~85% actual_sec` (trước khi kết thúc clip): tiếng nhỏ giọt/hạt cuối rơi lách tách nhẹ và tiếng lưỡi dao hạ xuống mặt gỗ/đá (`soft steel blade tap settling on wood/stone`), sau đó tĩnh lặng.
- **`video_prompt.music`**: Bắt buộc để `"N/A"`.

### 5.3. Blacklist — Từ khóa & Mô-típ CẤM DÙNG (gây cảm giác CGI / AI giả / nhàm chán)
Tuyệt đối **không dùng** các từ khóa hoặc mô-típ sau trong `gen_prompt`, `edit_prompt`, và `video_prompt`:
- Từ khóa CGI giả: `CGI`, `3D render`, `Blender`, `Octane render`, `Unreal Engine`, `plastic gloss`, `airbrushed`, `hyper-saturated`, `neon glow`, `morphs magically`, `teleports`, `dissolves`, `glowing energy cut`, `laser beam`
- Mô-típ ASMR đã quá cũ/giả tạo: `crystal glass fruit`, `soap carving`, `kinetic sand`, `cake-or-fake`, `sponge cake interior`, `fake jelly interior`, `clean dry cut with no liquid spill` (với vật chứa nước/kem/dầu)
- Lỗi chữ & âm thanh: `garbled readable text on packaging`, `cinematic epic music`, `background soundtrack`, `dramatic trailer beat`, `voiceover`, `narrator`, `watermark`, `text overlay`, `subtitle`, `logo`

---

## 6. Mẫu JSON Chuẩn Đầy Đủ (Ảnh Thật `local` & Chai Nước Mắm `auto`)

> **Mẹo xem thêm mẫu full 15 đồ dùng đời sống (`source: "auto"`):** Hãy mở sẵn file **`kich-ban\ASMR\DO_VAT_HANG_NGAY\asmr_cat_doi_do_dung_hang_ngay_01.json`** (hoặc các tập trong `BEN_TRONG_CO_GI`, `CONG_NGHE_CO_KHI`, `THIEN_NHIEN_KHOANG_VAT`) trong repo — các file đó áp dụng đầy đủ 6 quy tắc vàng chống nhân đôi nắp/vòi, khóa dao trục trước–sau và đúng trọng lực.

Dưới đây là cấu trúc mẫu chuẩn mới nhất gồm cả **tùy chọn `local`** (`duration: 7` → `7.29s`) và **tùy chọn `auto`** (`duration: 9` → `9.42s`) kèm `"duration_range": [5, 10]` chống độ dài cố định:

```json
{
  "template": "asmr_cut_half",
  "project": {
    "id": "asmr_cat_doi_mau",
    "title": "ASMR Cắt Đôi Vật Dụng Đời Sống - Mẫu Chuẩn (Ảnh Thật & AI Tự Tạo)",
    "aspect_ratio": "9:16",
    "default_duration": 6,
    "duration_range": [5, 10],
    "default_preset": "asmr_fast",
    "style": "Hyper-realistic close-up macro ASMR everyday-life footage filmed on 85mm prime lens, natural indoor real-world lighting, authentic internal anatomy and material physics with realistic gravity spills, crisp close-mic binaural diegetic cutting audio only.",
    "non_diegetic_music": "N/A"
  },
  "items": [
    {
      "id": "CUT_01",
      "title": "Cắt Đôi Tượng Tô Thạch Cao (Ảnh Thật)",
      "duration": 7,
      "quality_preset": "asmr_fast",
      "first_frame": {
        "source": "local",
        "file": "ASMR_TUONG_THACH_CAO_FIRST.jpg",
        "crop_to_aspect": true
      },
      "last_frame": {
        "source": "auto",
        "file": "ASMR_TUONG_THACH_CAO_LAST.png",
        "crop_to_aspect": true,
        "edit_prompt": "Edit the exact photograph in <Picture 1>. Keep ONLY the exact camera angle, lens perspective, warm oak wood-grain floor texture, white wall background, indoor lighting direction, and ambient shadows from <Picture 1> identical. Slice the SINGLE intact hand-painted plaster bear figurine from <Picture 1> vertically straight down its exact front-to-back center plane from the top tip of the yellow star through the teal hood, white face, red bow, and turquoise base into two separate open cut halves shifted slightly apart left and right in their natural original forward-facing orientation on the wood floor, with their freshly cut vertical cross-sections facing obliquely INWARD toward each other across a narrow center V-gap (visible in realistic 3/4 oblique perspective—STRICTLY NEVER rotated 90 degrees flat toward the camera like an open textbook diagram, and STRICTLY ONE figurine cut clean through, NEVER duplicated into two smaller intact figurines or two intact whole stars). Along both uninterrupted planar vertical cut faces, show two sliced half-stars at the top, thin painted teal, yellow, white, pink, and red outer acrylic shell edges, and a solid raw matte white porous chalky gypsum plaster cross-section interior with tiny natural air pinholes. Scatter fine white plaster dust and small crumbly plaster chips along the floor line between both halves. Entering diagonally from the bottom-right corner, ONLY the narrow angled steel tip of a sharp stainless steel chef's knife blade dusted with fine white plaster powder rests flat on the wood floor pointing straight back INTO the center cut gap along the front-to-back cut axis—NEVER lying broadside horizontally across the foreground. Natural indoor lighting, realistic contact shadows, photorealistic real-life photograph, no text, no watermarks."
      },
      "cutting_spec": {
        "object_name": "hand-painted white plaster bear figurine",
        "material": "matte acrylic-painted porous gypsum plaster",
        "interior": "solid matte white porous chalky gypsum plaster core with tiny natural air pinholes and cleanly split yellow half-stars at the crown",
        "tool": "a sharp stainless steel chef's knife",
        "physics": "brittle chalky resistance as the steel blade slices straight down through the top star and painted shell, crumbling fine white plaster dust and small brittle chips onto the wooden floor",
        "audio": "Close-mic dry chalky gypsum scraping crunch and fine dust sprinkling onto oak wood"
      },
      "video_prompt": {
        "motion": "[Shot 1] Hyper-realistic live-action macro ASMR video transitioning smoothly from Picture 1 at 0.00s to Picture 2 at the final frame, filmed on a locked-off static tripod camera with crisp real-world indoor lighting and natural shadows, no cuts. From 0.00s to 1.00s, the painted plaster figurine stands untouched on the warm wood-grain floor exactly as in Picture 1 while a real stainless steel chef's knife descends from above held strictly EDGE-ON aligned front-to-back along the vertical center split plane (camera sees the narrow top spine of the blade running straight away from the camera dividing LEFT from RIGHT—STRICTLY NEVER held broadside horizontally left-to-right across the frame) and touches the exact top center of the yellow star. From 1.00s to 3.90s, steady downward hand force drives the edge-on steel blade vertically down through the yellow star and plaster body; realistic chalky gypsum resistance is felt as the blade scores through the painted shell and solid white plaster core, shedding fine white plaster powder and tiny brittle flakes downward onto the floor. From 3.90s to 5.70s, the blade reaches the wooden floor and splits the single figurine cleanly in half, sliding the left half slightly left and the right half slightly right into a natural narrow V-gap while keeping both halves in their original forward-facing orientation with cut faces facing obliquely inward toward each other (NO impossible 90-degree rotation toward the camera), revealing the raw porous matte white gypsum cross-sections and sliced top half-stars. From 5.70s to 7.29s, the knife pulls straight back along the same front-to-back cut axis so only its narrow angled tip rests diagonally from the bottom-right corner pointing into the center gap as final white plaster dust settles naturally, matching Picture 2's exact spacing, residue, shadows, and composition.",
        "sound": "Ultra-crisp close-mic binaural ASMR soundscape in a quiet room, zero speech, zero background music. Subtle metallic tap as the blade touches the painted plaster star at 0.9s, followed from 1.1s to 3.9s by intense gritty chalky gypsum scraping and dense dry mineral crunching as the knife saws down through solid plaster. At 4.1s, a crisp hollow split and soft wooden contact thud occur as both plaster halves shift apart while fine powdery flakes sprinkle onto the oak floor until 5.7s, ending with a gentle steel blade tap settling on wood at 6.2s.",
        "music": "N/A"
      },
      "subs": []
    },
    {
      "id": "CUT_02",
      "title": "Cắt Đôi Chai Nước Mắm Thủy Tinh (AI Tự Tạo)",
      "duration": 9,
      "quality_preset": "asmr_fast",
      "first_frame": {
        "source": "auto",
        "file": "ASMR_CHAI_NUOC_MAM_FIRST.png",
        "crop_to_aspect": true,
        "gen_prompt": "Vertical 9:16 photorealistic close-up macro photograph shot from a 22-degree front-elevated eye-level camera angle onto an intact clear soda-lime glass fish-sauce bottle filled 85 percent with clear deep amber-brown liquid fish sauce and topped with a ribbed red plastic screw cap, wrapped around the belly with a minimalist unbranded traditional red-and-gold paper band featuring simple ornamental border stripes and strictly no readable text, standing upright in the exact center of a worn natural rubberwood kitchen cutting board with the visible rear edge of the board and a softly blurred warm off-white tiled kitchen wall in the upper background—strictly NOT a 90-degree top-down flat-lay shot, soft morning window light casting crisp glass refractions and warm amber caustics onto the wood grain, generous empty wood board margin on left and right, 85mm macro prime lens, authentic household kitchen photography, no text, no watermarks."
      },
      "last_frame": {
        "source": "auto",
        "file": "ASMR_CHAI_NUOC_MAM_LAST.png",
        "crop_to_aspect": true,
        "edit_prompt": "Edit the exact photograph in <Picture 1>. Keep ONLY the exact camera angle, lens perspective, worn natural rubberwood kitchen cutting board texture, softly blurred warm off-white kitchen wall background, morning window lighting, and ambient shadows from <Picture 1> identical. Slice the SINGLE intact glass fish-sauce bottle from <Picture 1> vertically straight down its exact front-to-back center plane from the top center of the ribbed red plastic cap through the neck, paper band, and bottom glass base into two separate standing open cut halves shifted slightly apart left and right in their natural original orientation, with their freshly cut vertical cross-sections facing obliquely INWARD toward each other across a narrow center V-gap (showing both interiors clearly in realistic 3/4 oblique perspective—STRICTLY NEVER rotated 90 degrees flat toward the camera like an open textbook diagram) on the wooden board—STRICTLY ONE single bottle sliced clean through, NEVER duplicated into two smaller intact bottles or two whole round caps. Along the vertical cut plane, show two separate open C-shaped semicircular red half-caps exposing flat cut red plastic wall thickness and hollow inner screw threads, crisp thick clear sheared glass wall cross-sections, and sliced red-and-gold paper band edges. Applying real liquid gravity, the upper 75 percent of both hollow split glass halves is emptied downward and wet-coated inside with glistening golden-amber dripping trails, while nearly all the translucent amber-brown fish sauce has poured down into a wide reflective spilled puddle flooding across the rubberwood board around the base and center gap along with scattered tiny clear glass splinters. Entering diagonally from the bottom-right corner, ONLY the narrow angled steel tip of a sharp stainless steel chef's knife blade thoroughly wet with glistening amber liquid rests flat on the cutting board pointing straight back INTO the center cut gap along the front-to-back cut axis—NEVER lying broadside horizontally across the foreground. Natural real-world indoor kitchen lighting, realistic wet reflections and contact shadows, photorealistic real-life photograph, no text, no watermarks."
      },
      "cutting_spec": {
        "object_name": "clear glass bottle filled with amber liquid fish sauce",
        "material": "thick clear soda-lime glass bottle with ribbed red plastic screw cap and thin paper band",
        "interior": "hollow thick-walled clear glass cross-section with two open C-shaped semicircular red half-caps exposing inner threads, upper interior emptied downward by gravity with wet dripping trails, and amber fish sauce flooding a wide reflective puddle across the cutting board",
        "tool": "a sharp stainless steel chef's knife",
        "physics": "brittle cap crunch slicing the red cap into two semicircular halves followed by sharp glass fracture under steady downward blade pressure, immediately draining liquid downward by gravity into a wide puddle across the rubberwood grain with tiny glass splinters",
        "audio": "Close-mic binaural plastic cap crunch and sharp brittle glass crack merging into loud amber liquid glugging, wet pouring splashes onto wood, and slow residual drips"
      },
      "video_prompt": {
        "motion": "[Shot 1] Hyper-realistic live-action macro ASMR video transitioning smoothly from Picture 1 at 0.00s to Picture 2 at the final frame, filmed on a locked-off static tripod camera with crisp natural kitchen window light and realistic wet reflections, no cuts. From 0.00s to 1.30s, the intact clear glass fish-sauce bottle stands centered on the rubberwood cutting board with blurred kitchen wall behind exactly as in Picture 1 while a sharp stainless steel chef's knife descends from above held strictly EDGE-ON aligned front-to-back along the vertical center split plane (camera sees the narrow top spine of the blade running straight away from the camera dividing LEFT from RIGHT—STRICTLY NEVER held broadside horizontally left-to-right across the frame) and touches the exact center of the red plastic cap. From 1.30s to 4.90s, steady heavy downward hand force splits the ribbed red cap straight down into two open semicircular half-caps and cracks down the thick glass bottle neck and walls; crisp fractures race down the vertical seam while translucent amber-brown fish sauce drains rapidly downward by gravity out of the bottle and streams over the cutting board as the blade cuts through the paper band and lower glass belly. From 4.90s to 7.30s, the steel blade reaches the cutting board and eases both open cut bottle halves slightly apart left and right into a natural narrow V-gap while keeping both halves in their original forward-facing orientation with freshly cut vertical faces angled obliquely inward toward each other (NO impossible 90-degree rotation toward the camera), revealing the hollow C-shaped half-caps, wet emptied upper glass walls, and a wide glistening amber puddle with tiny scattered glass splinters. From 7.30s to 9.42s, the wet knife pulls straight back along the same front-to-back cut axis so only its narrow angled steel tip rests diagonally from the bottom-right corner pointing into the center gap while liquid ripples calm and final drops trickle onto the surface, matching Picture 2's exact drained glass interior, semicircular cut cap edges, spilled puddle, shadows, and composition.",
        "sound": "Ultra-crisp close-mic binaural ASMR soundscape in a quiet kitchen, zero speech, zero background music. Sharp metallic tap as the steel edge touches the red plastic cap at 1.1s, followed from 1.4s to 4.9s by tense plastic crunching and sharp brittle glass fracturing immediately joined by loud natural liquid glugging and gushing down the blade. From 4.9s to 7.3s, heavy amber liquid splashes and spreads smoothly across the rubberwood cutting board with delicate glass tinkles and wet bubbling trickles, ending with slow residual dripping patters and a soft steel blade tap settling on wet wood at 7.9s.",
        "music": "N/A"
      },
      "subs": []
    }
  ]
}
```

---

## 7. Hướng Dẫn Chạy Tự Động Trên MiniMax H3 Director

1. **Chuẩn bị ảnh thật (nếu có item `"source": "local"`)**:
   - Đặt file ảnh bạn chụp (`.jpg`, `.png`, `.webp`...) vào thư mục `assets\` với đúng tên đã khai báo trong `first_frame.file` (ví dụ `assets\ASMR_TUONG_THACH_CAO_FIRST.jpg`).
   - Hoặc mở Tab **2. Ảnh tham chiếu (Assets)** → chọn `<ID>_FIRST` → bấm **`Chọn file ảnh...`** (phần mềm sẽ tự chuyển `Nguồn ảnh` sang `local` để không bao giờ ghi đè ảnh thật của bạn).
2. **Mở JSON, Random thời lượng (nếu cần) & Chạy 1-Click**:
   - Trên thanh công cụ trên cùng, bấm **`Mở JSON...`** chọn file JSON ASMR của bạn (ứng dụng tự nhận diện, báo thống kê ảnh `auto` / `local`, và nếu JSON có `"duration_range": [5, 10]` kèm `"duration": "random"` thì tự random thời lượng 5–10s ngay khi mở).
   - Với các file JSON cũ đang để cứng `duration: 6`, bạn chỉ cần bấm nút **`🎲 Random 5–10s`** ở **Tab 3 (`Kịch bản & Cảnh quay`)** để random lại toàn bộ thời lượng 5–10s trong bộ nhớ mà không cần sửa tay file JSON cũ (hệ thống tự động co giãn mốc giây trong prompt cho khớp thời lượng mới).
   - Kết nối GPU ở Tab 1 hoặc bấm **`🔗 Kết nối nhanh`**.
   - Bấm **`▶ Chạy tất cả (Đa GPU)`**:
     - **Bước 1/2**: Hệ thống tự tạo tất cả `FIRST` còn thiếu (với các mục `auto`) — mặc định chỉ dùng First Frame nên bỏ qua tạo ảnh `LAST` trừ khi bạn tích bật **`🔪 Dùng ảnh cuối (Last Frame)`**.
     - **Bước 2/2**: Hệ thống tự động render tất cả video **MiniMax H3 I2V/FL2VA** (kèm âm thanh stereo native) và lưu vào `outputs\<project.id>\`.
3. **Chạy nhiều file JSON qua đêm (Tab 6)**:
   - Bạn cũng có thể đưa nhiều file JSON ASMR vào **Tab 6 (`Sản xuất hàng loạt`)** → tích **`🎲 Random thời lượng 5–10s mỗi cảnh`** để mọi kịch bản (kể cả kịch bản cũ) đều tự random độ dài 5–10s khi render, bật `Tự động ghép video dài` và tích **`🏷 Hiện tên vật phẩm phía trên video (khi ghép)`** nếu muốn tự động chèn phụ đề tên vật phẩm đang cắt ở phía trên video tổng hợp.
4. **Ghép nhiều clip cắt đôi thành 1 video dài & Hiện tên vật phẩm phía trên (Tab 5)**:
   - Sau khi render xong các vật thể, mở **Tab 5 (`Hậu kỳ & Ghép Video`)**:
     - Tích **`🏷 Hiển thị phụ đề tên vật phẩm đang cắt (phía trên video)`** nếu muốn gắn tên từng món (ví dụ `"Tảng Đá Ngọc Lam Turquoise Mạng Nhện"`) ở phía trên khung hình (xem trước trực tiếp ở khung **Xem trước VietSub** bên phải, tự chỉnh font/cỡ chữ/màu chữ/hộp nền mờ).
     - Tắt hoặc giữ `Tự động ghép cứng VietSub` tùy nhu cầu, rồi bấm **`🎬 Ghép Video Hoàn Chỉnh`**.

---

## 8. Checklist Tự Kiểm Tra 11 Điểm & Mẫu Câu Lệnh Nhanh

### Checklist 11 điểm bắt buộc trước khi xuất JSON
1. [ ] **JSON hợp lệ 100%**: UTF-8 thuần túy, không comment, không trailing comma, đã escape `\"`.
2. [ ] **Đúng template cố định**: Có khóa `"template": "asmr_cut_half"`, khối `"project"` (kèm `"duration_range": [5, 10]`), và mảng `"items"`.
3. [ ] **Random thời lượng 5–10s chống đánh spam**: Mỗi cảnh trong `items[]` có `duration` ngẫu nhiên từ **`5` đến `10` giây** (hoặc `"random"`), phân bổ đa dạng, **không để 2 cảnh liền kề giống hệt nhau** và **mốc giây 4 nhịp trong `motion`/`sound` khớp tỷ lệ đúng với `actual_sec`** (`5.17s`..`10.12s`).
4. [ ] **Khớp `source` ở `first_frame` & Góc máy 3D chuẩn**: Ảnh AI tự tạo đặt `"source": "auto"` + góc `20°–25°` có lộ cạnh bàn/tường mờ cho vật đứng (`NOT 90-degree flat-lay`); ảnh chụp thật ngoài đời đặt `"source": "local"` + đúng tên `file`.
5. [ ] **Bật `crop_to_aspect: true`**: Để ảnh chụp điện thoại (3:4, 4:3, 12MP+) tự động căn đúng khung hình video khi upload mà không làm hỏng file gốc.
6. [ ] **`last_frame.edit_prompt` chống nhân đôi nắp & chống xoay 90° ĐÚNG**: CHỈ khóa `Keep ONLY ... background/camera/lighting identical` (tuyệt đối KHÔNG khóa nắp/vòi/tỷ lệ vật thể `100% identical`), mô tả rõ nửa nắp bán nguyệt chữ C / nửa vòi mở + câu chặn `NEVER two smaller intact objects`, `NEVER rotated 90 degrees`, `NEVER lying broadside horizontally`, không dùng `"mirror-matched"` cho vật bất đối xứng, chỉ để mũi dao chĩa chéo vào khe cắt ở góc dưới phải.
7. [ ] **Giải phẫu, vật lý & trọng lực khớp tuyệt đối**: Phần trên bên trong chai/lọ đựng chất lỏng phải sụt rỗng 65%–75% theo trọng lực đổ xuống vũng tràn (không đứng cứng như thạch, không ghi `brimmed full`); vật nằm ngang giữ nguyên trục ngang (`NEVER rotating the object 90 degrees to vertical`); vỏ/lõi/vụn/loại dao ăn khớp giữa `cutting_spec`, `last_frame.edit_prompt` và `video_prompt.motion`.
8. [ ] **Đủ 4 nhịp trong `video_prompt.motion` + Khóa dao `EDGE-ON aligned front-to-back`**: Bắt đầu bằng `[Shot 1]`, nhắc `Picture 1` và `Picture 2` (không bọc `< >`), camera khóa tĩnh, không cắt cảnh (`no cuts`), lưỡi dao luôn chĩa dọc trước–sau (`STRICTLY NEVER held broadside horizontally`), tách ngang trái–phải không xoay 90° (`NO impossible 90-degree rotation`), rút dao dọc đúng `front-to-back cut axis`.
9. [ ] **Âm thanh ASMR binaural sắc nét**: `video_prompt.sound` gắn mốc giây thập phân (`X.Xs`) khớp tỷ lệ với `motion`, mô tả âm sắc đúng vật liệu + tiếng chất lỏng chảy/bột đổ/kim loại rít, cấm lời thoại và cấm nhạc nền.
10. [ ] **Không nhạc nền**: Cả `project.non_diegetic_music` lẫn `video_prompt.music` đều đặt `"N/A"`.
11. [ ] **Sạch Blacklist & Anti-Cliché**: Không chứa từ khóa CGI giả, không lặp mô-típ nhàm chán (trái cây pha lê, xà phòng, bánh giả đồ vật), không có chữ lỗi đọc được trên bao bì.

### 3 Mẫu Câu Lệnh (Prompt) Nhanh Cho Bạn Dùng Lần Sau

#### Mẫu A — Tạo 1 loạt vật dụng đời sống hàng ngày để AI tự tạo toàn bộ ảnh (`source: "auto"`)
> *"Hãy đọc kỹ file hướng dẫn `HUONG_DAN_TAO_JSON_ASMR_CAT_DOI.md`. Hãy thiết kế cho tôi một file kịch bản JSON chuẩn `"template": "asmr_cut_half"` gồm 15 vật dụng thân thuộc trong đời sống hàng ngày thuộc nhiều nhóm cơ chế vật lý khác nhau (tràn chất lỏng, đổ bột/hạt, lộ mạch cơ khí, phòi kem đặc, xẻ nhiều lớp, nứt giòn...). Tất cả dùng `"source": "auto"`, `"duration_range": [5, 10]` và **random `duration` từng cảnh ngẫu nhiên từ 5 đến 10 giây** (không lặp liên tiếp cùng thời lượng, chia mốc giây 4 nhịp `motion`/`sound` khớp tỷ lệ `actual_sec`), `quality_preset: "asmr_fast"`, mô tả giải phẫu bên trong & hiệu ứng tràn/đổ/âm thanh ASMR chân thật nhất, bao bì tối giản không lỗi chữ AI, tuân thủ đủ checklist 11 điểm và xuất ra JSON hoàn chỉnh."*

#### Mẫu B — Tạo JSON từ các ảnh đồ vật bạn tự chụp ngoài đời (`source: "local"`)
> *"Hãy đọc kỹ file hướng dẫn `HUONG_DAN_TAO_JSON_ASMR_CAT_DOI.md` và xem các ảnh chụp thật tôi đính kèm (tên file: `<ten_file_1.jpg>`, `<ten_file_2.jpg>`...). Hãy phân tích chính xác vật liệu, cấu tạo ruột bên trong ngoài đời thật, hiệu ứng tràn/vỡ/đổ phù hợp khi cắt, góc máy, mặt bàn/nền, ánh sáng thực tế trong từng ảnh và tạo cho tôi file JSON chuẩn `"template": "asmr_cut_half"` với `"first_frame": {"source": "local", ...}`, `"duration_range": [5, 10]` và random `duration` từng cảnh từ 5 đến 10 giây (mốc giây `motion`/`sound` khớp tỷ lệ từng cảnh) để tool render video ASMR chân thật nhất."*

#### Mẫu C — Trộn lẫn cả ảnh chụp thật (`local`) và vật dụng đời sống AI tự tạo (`auto`)
> *"Hãy đọc kỹ `HUONG_DAN_TAO_JSON_ASMR_CAT_DOI.md`. Tạo cho tôi file JSON chuẩn `"template": "asmr_cut_half"` gồm ảnh chụp thật `<ten_file.jpg>` (`"source": "local"`) ở mục đầu và thêm 5 vật dụng đời sống hàng ngày (`"source": "auto"`, mỗi món 1 cơ chế chảy nước / đổ bột / lộ mạch điện cơ khí khác nhau) ở các mục sau, đặt `"duration_range": [5, 10]` và random `duration` mỗi cảnh từ 5 đến 10 giây (không trùng độ dài liên tiếp), giữ chuẩn vật lý – âm thanh ASMR siêu thực và checklist 11 điểm."*
