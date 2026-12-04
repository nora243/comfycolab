# ComfyUI MiniMax H3 v3 Full Pro - Google Colab Launcher

Bộ script 1-Click khởi tạo **ComfyUI** kèm **8 Workflow MiniMax H3 Full Pro** trên **Google Colab Pro** (hỗ trợ G4 / L4 / A100), kết nối thẳng qua **Cloudflare Quick Tunnel** và tự động nạp sẵn workflow tối ưu trên trình duyệt.

---

## 1. Cấu trúc tối ưu v3 Full Pro (Gói 2)

- **Tự tách nền ảnh mẫu (`H3AutoNeutralBG`):** Tự động tách nền ảnh nhân vật trước khi đưa vào `Ref2VA` sang nền xám trung tính (`0.5`), giúp khóa nhận diện khuôn mặt và trang phục sạch sẽ mà không bị lẫn ánh sáng nền cũ.
- **Tăng tốc & da thật hơn (`Pika H3 Flex 6-step` + `Turbo LoRAs` + `Realism LoRA`):** Mặc định dùng bản tinh chỉnh `Pika H3 Flex` 6 bước (hoặc Turbo 4/8 bước), kết hợp tải sẵn `fal/MiniMax-H3-Realism-People-LoRA` (từ khóa `r34l1sm`) để giảm hiện tượng "da nhựa bóng dầu".
- **2-Pass 3D Latent Upscale (`LBH-123-AI`):** Render thô nhanh ở độ phân giải thấp, phóng đại trực tiếp trong không gian latent 24-channel (giữ nguyên âm thanh stereo gốc) rồi vẽ tinh chỉnh lại lỗ chân lông/tóc/vải mà không qua vòng lặp VAE 5B nặng nề.
- **Cứu nét mặt cảnh xa (`Carasibana/ComfyUI-H3-FaceRefine`):** Tự động dò mặt trên từng frame bằng `face_yolov8m.pt`, vẽ lại vùng mặt sắc nét và ghép khớp audio/lip-sync.
- **Khử ám đỏ + Upscale 2x trên GPU Colab (`H3AutoColorBalance` + `RealESRGAN_x2plus`):** Triệt tiêu tông da ám đỏ đặc trưng của H3 và phóng đại 2x lên ~1080p ngay trên GPU Colab (thay thế cho RTX VSR vốn không chạy được trên Linux/Colab).

---

## 2. Bộ 8 Workflow đã cài sẵn

Mở nhanh từ cửa sổ `Start-ComfyH3.bat` hoặc nhấn **`W`** trong giao diện ComfyUI:

1. **`01_MiniMax_H3_FL2VA_T2V_Pro.json`** — Phím **`[O]`** *(Mặc định)*: Text → Video + Audio (Pika Flex 6-step + Khử ám đỏ + Upscale 2x).
2. **`02_MiniMax_H3_FL2VA_I2V_Pro.json`** — Phím **`[I]`**: Ảnh đầu/cuối → Video + Audio (Pika Flex 6-step + Khử ám đỏ + Upscale 2x).
3. **`03_MiniMax_H3_Ref2VA_Pro.json`** — Phím **`[R]`**: Reference-to-Video (Auto Tách nền xám + Pika Flex 6-step + Khử ám đỏ + Upscale 2x).
4. **`04_MiniMax_H3_3D_Latent_Upscale_I2V.json`**: 2-Pass 3D Latent Upscale I2V (tùy chọn bật thêm `RealESRGAN_x2plus` bằng `Ctrl+B`).
5. **`05_MiniMax_H3_3D_Latent_Upscale_Ref2VA.json`** — Phím **`[U]`**: Auto Tách nền + 2-Pass 3D Latent Upscale Ref2VA (chuyên trị da nhựa, tóc bệt).
6. **`06_MiniMax_H3_FaceRefine_PostProcess.json`** — Phím **`[F]`**: Xử lý hậu kỳ cứu nét mặt nhỏ/cảnh xa trên video đã xuất và giữ lip-sync.
7. **`07_MiniMax_H3_Image_T2I.json`** — Phím **`[G]`**: Tạo ảnh bằng **MiniMax H3 Image** (6-step).
8. **`08_MiniMax_H3_Image_Edit.json`** — Phím **`[E]`**: Sửa ảnh / ghép nhiều ảnh tham chiếu (`<Picture 1>`, `<Picture 2>`).

> **Mẹo `Ctrl + B`:** Trong mọi workflow, bạn có thể click vào các node màu (`Auto Tach Nen Xam`, `Khu Am Do`, `Upscale 2x RealESRGAN`) rồi nhấn **`Ctrl + B`** để bật/tắt tức thì.

---

## 3. Hướng dẫn nhanh

1. **Lần đầu:** Click đúp **`Setup-FirstTime.bat`**.
2. **Hàng ngày:** Click đúp **`Start-ComfyH3.bat`**, bấm **`Enter`** (`[0] TU DONG: G4 -> L4 -> A100`).
3. **Xong việc:** Bấm **`S`** trong cửa sổ launcher (hoặc chạy **`Stop-ComfyH3.bat`**) để kéo video về `outputs\` và tắt GPU Colab.
