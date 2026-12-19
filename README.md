# Tin tức hằng ngày — podcast tự động

Mỗi sáng **9:00 (giờ Việt Nam)**, GitHub Actions sẽ:

1. **Gom tin** trong ~30 giờ qua từ RSS (hoặc quét trang chủ nếu RSS hỏng) của các báo chính luận
   — Nhân Dân, Báo Chính phủ, QĐND, CAND, VietnamPlus (TTXVN), VTV — và các báo lớn: VnExpress, Tuổi Trẻ,
   Thanh Niên, Dân Trí. Sửa danh sách trong `podcast/sources.py`.
2. **Chọn tin quan trọng** (ưu tiên báo chính luận và sự kiện nhiều báo cùng đưa), tải nội dung bài,
   **viết tóm tắt và kịch bản** bằng Claude.
3. **Đọc thành giọng nói** bằng ElevenLabs (chia đoạn, ghép thành 1 file MP3).
4. **Đăng lên GitHub Pages**: trang web cài được trên điện thoại (PWA) + nguồn RSS podcast `feed.xml`.

## Cài đặt một lần

1. **Gộp nhánh này vào `main`** (lịch chạy tự động chỉ hoạt động trên nhánh mặc định).
2. **Settings → Pages → Build and deployment → Source: chọn _GitHub Actions_.**
3. **Settings → Secrets and variables → Actions**
   - Secret `ELEVENLABS_API_KEY` — khoá ElevenLabs (đã có; tên phải đúng như vậy).
   - Secret `ANTHROPIC_API_KEY` — khoá Claude API để chọn tin và viết kịch bản.
     Không có khoá này, app vẫn chạy ở *chế độ dự phòng*: xếp hạng tin theo độ phủ và đọc sapo bài báo.
   - Tab **Variables** (không bắt buộc):
     | Biến | Mặc định | Ý nghĩa |
     |---|---|---|
     | `ELEVENLABS_VOICE_ID` | `JBFqnCBsd6RMkjVDRZzb` | Giọng đọc — nên chọn một giọng tiếng Việt trong Voice Library |
     | `ELEVENLABS_MODEL_ID` | `eleven_v3` | Có thể dùng `eleven_flash_v2_5` để rẻ hơn |
     | `TTS_PROVIDER` | `auto` | `auto`: dùng ElevenLabs, lỗi thì tự chuyển sang Edge TTS miễn phí; `edge`: chỉ dùng Edge TTS; `elevenlabs`: chỉ ElevenLabs |
     | `EDGE_VOICE` | `vi-VN-HoaiMyNeural` | Giọng Edge TTS: `vi-VN-HoaiMyNeural` (nữ) hoặc `vi-VN-NamMinhNeural` (nam) |
     | `TARGET_MINUTES` | `8` | Độ dài mong muốn (phút) |
     | `NUM_STORIES` | `8` | Số tin mỗi tập |
4. **Actions → Podcast tin tức hằng ngày → Run workflow** để chạy thử ngay
   (tích *dry run* để chỉ xem kịch bản trong artifact `kich-ban`, không tốn ký tự ElevenLabs).

## Nghe trên điện thoại

Mở `https://<tên-tài-khoản>.github.io/tin-tuc-hang-ngay/`:
- **Android (Chrome):** bấm *Cài ứng dụng* trên trang, hoặc menu ⋮ → *Thêm vào màn hình chính*.
- **iPhone (Safari):** nút *Chia sẻ* → *Thêm vào MH chính*.
- Hoặc thêm `…/feed.xml` vào ứng dụng podcast bất kỳ (Pocket Casts, AntennaPod, Apple Podcasts…).

App nhớ vị trí đang nghe, có chỉnh tốc độ, tua 15/30 giây, điều khiển trên màn hình khoá, danh sách tin kèm link bài gốc.

## Ghi chú

- Lịch của GitHub Actions có thể trễ 5–30 phút lúc cao điểm. Muốn có bài đúng 9:00 thì sửa cron trong
  `.github/workflows/daily-podcast.yml` sớm hơn (ví dụ `30 1 * * *` = 8:30).
- Chi phí ElevenLabs: tập 8 phút ≈ 6.000 ký tự/ngày ≈ 180.000 ký tự/tháng — hãy kiểm tra hạn mức gói.
- Chỉ giữ 30 tập gần nhất (`KEEP_EPISODES`) để kho không phình to.
- Chạy tại máy: `pip install -r requirements.txt && python -m podcast.main --dry-run`.
