# Voice Studio

Phần mềm chuyển văn bản tiếng Việt thành giọng nói, chạy trên máy của bạn.
Dựa trên [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (Apache 2.0).

## Cài trên máy khác

Cần có `git` và [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (Linux, macOS hoặc WSL):

```bash
git clone https://github.com/phmthg/voice_tts
cd voice_tts
./run.sh
```

Lần đầu sẽ tải thư viện (khoảng 1 GB) và mô hình giọng nên cần internet.
Giọng nhân bản không nằm trong repo. Muốn dùng lại, chép `data/user_voices_v3_turbo.json` từ máy cũ vào `data/`.

## Chạy

```bash
./run.sh
```

Mở `http://<IP của máy chạy>:7860` từ máy trong cùng mạng. Không cần đăng nhập:
ai trong mạng cũng mở được. Kết nối là HTTP, không mã hóa.
Chỉ dùng trên máy này: `VOICE_HOST=127.0.0.1 ./run.sh`. Cần có `uv`.

## Cách dùng

1. Dán văn bản hoặc mở file `.txt`.
2. Bấm vào tên giọng để nghe mẫu và chọn.
   Kiểu đọc **Nhấn nhá** đọc từng câu và nghỉ dài ngắn theo dấu câu.
3. Bấm **Xuất MP3**, rồi **Tải MP3 về máy của bạn**: trình duyệt lưu file vào máy đang mở trang. Server giữ một bản trong `outputs/`.

## Voice nhiều nhân vật từ kịch bản

Đọc `voice/voice_cues.json` trong production folder, chạy hoàn toàn trên máy này:

```bash
uv run python story_voice.py ../story_009_thay_giao_day_van_hoa_ung_xu --cues S01 --out-dir /tmp/thu   # nghe thử
uv run python story_voice.py ../story_009_thay_giao_day_van_hoa_ung_xu                                 # cả video
```

- Kết quả trong `audio/`: `voice_master.mp3`, `lines/<cue_id>.mp3`, `voice_timeline.json` (giờ bắt đầu/kết thúc từng câu).
- Phân vai dùng chung cho kênh: `story_cast.json`. Vai mới thì thêm một mục theo `voice_key`.
- `story_cast.json` hiện là bản nhanh, khịa: mọi vai pha từ Adam bựa (`mix:Adam bựa+Hải Đăng@0.6` = 60% âm sắc Hải Đăng).- Cao trào: đặt `speed`, `pitch` (nửa cung), `gain` (dB) tăng dần theo từng câu trong `voice_overrides.json`.
- Chỉnh riêng một câu: `voice/voice_overrides.json`, ví dụ `{"S13_110_cow_1": {"pause_after": 0.8, "tts_text": "...", "role": {"speed": 0.9}}}`.
- Chạy lại chỉ đọc câu chưa có. Muốn đọc lại một câu: xóa `audio/wav/<cue_id>.wav`, hoặc dùng `--cues <cue_id> --force` rồi chạy lại lệnh cả video để ghép.
- Mỗi câu được Whisper (chạy trên máy) nghe lại, sai lời thì đọc lại tối đa `takes` lần. Whisper không đánh giá được cảm xúc: vẫn cần người nghe duyệt.

Giấy phép (xem ngày 28/12/2026): VieNeu v3 Turbo và các giọng có sẵn là Apache 2.0, tác giả ghi rõ được dùng cho nội dung kiếm tiền.
Không dùng cho kênh: OmniVoice, F5-TTS ViVoice, VietTTS (trọng số phi thương mại). KorvaTTS là Apache 2.0 nhưng huấn luyện một phần từ PhoAudiobook, điều khoản dữ liệu chưa xác minh.

## Nguồn giọng

Hiện chỉ hiển thị giọng **nam miền Bắc** (Turbo: 9, Nano: 5) và giọng bạn tự nhân bản.
KorvaTTS đang ẩn vì nguồn không ghi vùng miền, có thể là giọng miền Nam.
Để hiện lại tất cả giọng trong bảng dưới, sửa `ONLY = None` và `HIDDEN_SOURCES = set()` trong `engines.py`.

| Nguồn | Số giọng | Nơi xử lý | Ghi chú |
|---|---|---|---|
| VieNeu Turbo | 25 | Trên máy | Chất lượng cao nhất, chậm nếu không có GPU |
| VieNeu Nano | 11 | Trên máy | Nhanh hơn, chất lượng thấp hơn |
| [KorvaTTS](https://github.com/dogenthq/KorvaTTS) | 10 | Trên máy | Apache 2.0; huấn luyện một phần từ sách nói |
| Microsoft Edge | 2 | **Máy chủ Microsoft** | Văn bản được gửi ra ngoài; không dùng cho nội dung nhạy cảm |
| Giọng của tôi | tùy bạn | Trên máy | Nhân bản từ đoạn mẫu 3–8 giây |

Ngày 23/12/2026, giọng Edge "Nam Minh" thường bị lỗi từ phía Microsoft; "Hoài My" hoạt động bình thường.

Lần đầu dùng mỗi nguồn offline, phần mềm tải mô hình từ Hugging Face.

## Thư mục

- `outputs/`: file âm thanh đã tạo
- `data/`: giọng đã nhân bản và giọng nghe thử
- `engines.py`: danh mục giọng và phần tổng hợp; `app.py`: giao diện

Chạy kiểm thử: `uv run pytest`
