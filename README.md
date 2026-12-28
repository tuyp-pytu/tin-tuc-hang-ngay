# Tin tức hằng ngày — podcast tự động

Mỗi sáng (khoảng **8:15–9:00 giờ Việt Nam**), GitHub Actions sẽ:

1. **Gom tin** trong ~30 giờ qua từ RSS (hoặc quét trang chủ nếu RSS hỏng) của các báo chính luận
   — Nhân Dân, Báo Chính phủ, QĐND, CAND, VietnamPlus (TTXVN), VTV — và các báo lớn: VnExpress, Tuổi Trẻ,
   Thanh Niên, Dân Trí. Sửa danh sách trong `podcast/sources.py`.
2. **Chọn tin quan trọng** (ưu tiên báo chính luận và sự kiện nhiều báo cùng đưa), gộp các bài cùng sự kiện
   để đối chiếu nguồn, tải nội dung bài, **viết tóm tắt và kịch bản** bằng AI (Google Gemini hoặc Claude) theo khung
   [`podcast/khung_kich_ban.md`](podcast/khung_kich_ban.md) (sửa file này để đổi cách viết).
   Văn bản được làm sạch: bỏ nhãn [Ảnh]/[Video], dòng ghi nguồn, chú thích ảnh; đọc đúng ngày tháng, viết tắt.
3. **Đọc thành giọng nói** bằng Microsoft Edge TTS (miễn phí, không cần khoá). Nếu Edge lỗi, tự chuyển sang
   Gemini TTS (khi có `GEMINI_API_KEY`), rồi Google Translate TTS, để ngày nào cũng có bản tin. Có sẵn mã cho ElevenLabs
   và dễ thêm dịch vụ khác (Google Cloud TTS, FPT.AI, Viettel AI…) trong `podcast/tts.py`.
4. **Đăng lên GitHub Pages**: trang web cài được trên điện thoại (PWA) + nguồn RSS podcast `feed.xml`.

## Cài đặt một lần

1. **Gộp nhánh này vào `main`** (lịch chạy tự động chỉ hoạt động trên nhánh mặc định).
2. **Settings → Pages → Build and deployment → Source: chọn _GitHub Actions_.**
3. **Settings → Secrets and variables → Actions**
   - Secret `GEMINI_API_KEY` — khoá Google Gemini (lấy miễn phí tại https://aistudio.google.com/apikey),
     **hoặc** `ANTHROPIC_API_KEY` — khoá Claude (https://console.anthropic.com). Có cả hai thì mặc định dùng Gemini;
     đổi bằng biến `LLM_PROVIDER` = `claude`.
     Không có khoá nào, app vẫn chạy ở *chế độ dự phòng*: gộp tin theo sự kiện và đọc lời dẫn bài báo.
     Nếu AI lỗi, app cũng tự chuyển sang chế độ dự phòng để vẫn có bản tin.
   - Tab **Variables** (không bắt buộc):
     | Biến | Mặc định | Ý nghĩa |
     |---|---|---|
     | `EDGE_VOICE` | `vi-VN-HoaiMyNeural` | Giọng Edge TTS: `vi-VN-HoaiMyNeural` (nữ) hoặc `vi-VN-NamMinhNeural` (nam) |
     | `LLM_PROVIDER` | `auto` | `gemini` hoặc `claude`; `auto` = dùng khoá nào có (ưu tiên Gemini) |
     | `GEMINI_MODEL` | tự chọn | Để trống: tự chọn model Flash mới nhất đang có. Có thể đặt ví dụ `gemini-pro-latest` |
     | `TTS_PROVIDER` | `edge` | Giọng đọc chính: `edge`, `gemini`, `gtts`, `elevenlabs` |
     | `GEMINI_VOICE` | `Kore` | Giọng Gemini TTS (ví dụ `Kore`, `Puck`, `Charon`, `Aoede`) |
     | `NUM_VN` | `5` | Số tin trong nước (mục Tin nóng / chính trị – xã hội) |
     | `NUM_WORLD` | `4` | Số tin chính trị thế giới |
4. **Actions → Podcast tin tức hằng ngày → Run workflow** để chạy thử ngay
   — nhớ chọn nhánh **main** (tích *dry run* để chỉ xem kịch bản trong artifact `kich-ban`).

## Nghe trên điện thoại

Mở `https://<tên-tài-khoản>.github.io/tin-tuc-hang-ngay/`:
- **Android (Chrome):** bấm *Cài ứng dụng* trên trang, hoặc menu ⋮ → *Thêm vào màn hình chính*.
- **iPhone (Safari):** nút *Chia sẻ* → *Thêm vào MH chính*.
- Hoặc thêm `…/feed.xml` vào ứng dụng podcast bất kỳ (Pocket Casts, AntennaPod, Apple Podcasts…).

App nhớ vị trí đang nghe, có chỉnh tốc độ, tua 15/30 giây, điều khiển trên màn hình khoá, danh sách tin kèm link bài gốc.

## Ghi chú

- Lịch của GitHub Actions có thể trễ (có khi vài tiếng), nên workflow đặt 6 mốc 8:17, 8:47, 10:17, 12:17, 15:17, 18:17:
  lần nào chạy trước thì tạo bản tin, các lần sau tự bỏ qua — và là lần thử lại nếu lần trước lỗi.
- Edge TTS là dịch vụ đọc to của trình duyệt Edge, không phải API chính thức; nếu Microsoft chặn, hãy chuyển sang
  dịch vụ khác qua `TTS_PROVIDER`.
- Dùng lại ElevenLabs: bỏ dấu `#` ở 3 dòng `ELEVENLABS_*` trong workflow, đặt `TTS_PROVIDER=elevenlabs`
  và dùng khoá có quyền *Text to Speech*.
- Chỉ giữ 30 tập gần nhất (`KEEP_EPISODES`) để kho không phình to.
- Chạy tại máy: `pip install -r requirements.txt && python -m podcast.main --dry-run`.
- Gói Gemini miễn phí có giới hạn số lần gọi mỗi ngày (app chỉ gọi 2 lần/ngày) và Google có thể dùng dữ liệu
  gửi lên để cải thiện sản phẩm; nội dung ở đây là tin báo công khai nên không đáng ngại.

## Chạy đúng giờ bằng cron-job.org (khuyên dùng)

Lịch hẹn giờ của GitHub có thể trễ nhiều tiếng hoặc bỏ lượt. Để bản tin có đúng giờ, nhờ cron-job.org (miễn phí)
gọi GitHub chạy workflow:

1. **Tạo token GitHub:** https://github.com/settings/personal-access-tokens/new → *Fine-grained token*.
   Repository access: *Only select repositories* → `tin-tuc-hang-ngay`.
   Permissions → Repository permissions → **Actions: Read and write**. Bấm *Generate token* và chép lại.
2. **Tạo lịch:** đăng ký https://cron-job.org → *Create cronjob*:
   - URL: `https://api.github.com/repos/tuyp-pytu/tin-tuc-hang-ngay/actions/workflows/daily-podcast.yml/dispatches`
   - Schedule: mỗi ngày lúc **8:30**, múi giờ *Asia/Ho_Chi_Minh*
     (nên thêm một lịch thứ hai lúc 9:30 để thử lại nếu lần đầu lỗi — đã có bản tin thì tự bỏ qua).
   - Tab *Advanced*: Request method **POST**; Headers:
     `Authorization: Bearer <token vừa tạo>`, `Accept: application/vnd.github+json`;
     Request body: `{"ref":"main"}`.
   - Bấm *Test run*: kết quả **204** là thành công (vào tab Actions sẽ thấy workflow đang chạy).
3. Một lần chạy mất khoảng 10–20 phút, nên lịch 8:30 sẽ có bản tin trước 9 giờ.
