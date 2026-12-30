# Video production specification

## Đầu vào
Đọc README, script, storyboard, character bible, cue JSON và audio do user cung cấp. Tái sử dụng workflow/project/rig Bò 002 nếu user đưa vào workspace. Không làm voice giả để che thiếu đầu vào.

## Bước dựng
1. Kiểm tra audio/lines/ hoặc voice_master.mp3. Nếu nhiều part, ghép theo thứ tự; kiểm tra không thiếu/đúp. Nếu không có audio, chỉ được dựng test visual, báo thiếu voice trước khi xuất final.
2. Đo duration từng đoạn từ file audio thật. Với line clips, lấy duration riêng, giữ khoảng nghỉ tự nhiên, xây timeline từ cue đầu đến cue cuối. Với master, dùng alignment/transcription tiếng Việt nếu có, đối chiếu lời thoại với script và sửa thủ công vùng lệch; không timing theo ký tự hoặc giả định đều nhau. Lưu cue_start, cue_end, scene, speaker và nguồn audio vào output/timeline.json.
3. Render nhân vật và set, khóa style; pilot S01 và S10 trước nếu có thể. Thầy Lợn, Cáo, 4 Bò phải giữ diện mạo nhất quán. Chỉ dùng asset có quyền.
4. Dựng toàn bộ 13 scene theo storyboard. Camera wide/mid/close thay đổi phù hợp dialogue, cử chỉ, biểu cảm và tình tiết. Mỗi câu châm biếm cần reaction beat; không spam transition, zoom hay meme âm thanh. Không thêm tình tiết ngoài kịch bản.
5. Lipsync đúng vai và đúng audio; người im không mấp máy. Phụ đề chuẩn chính tả từ voice_cues: 1–2 dòng, chia cụm theo nhịp, chữ đủ lớn, stroke/shadow tương phản. Không overlay dư thừa lời dẫn và speaker label; chỉ dùng các panel màn hình thực sự cần.
6. Giữ nguyên bài đăng và câu thoại đã duyệt. Nếu voice lệch script, dừng phát hiện và báo cue cần sửa, không tự viết lại hoặc sinh voice bù. Hook chạy ngay frame đầu, không intro/logo dài.
7. Sound design: ưu tiên voice rõ, hiệu ứng nhẹ (gõ phím, notification, ambience phòng) chỉ khi có rights hoặc tự tạo; mặc định không nhạc nền. Không lấy nhạc/âm thanh từ video tham khảo. Chuẩn hóa voice nhất quán, tránh clipping, tiếng hiệu ứng không cạnh tranh với thoại.
8. Đo/preview mobile, kiểm tra timeline, subtitle, audio, crop và scene continuity. Render lại các lỗi đã phát hiện.

## Format
- Dọc 9:16, 1080x1920, 30 fps; MP4 H.264 (yuv420p), AAC. Không ép giới hạn 3 phút hay tốc độ voice tùy tiện.
- Giữ mặt, nội dung quan trọng và subtitle trong vùng trung tâm tương đối an toàn; không đặt chữ chạm cạnh hoặc vùng nút/caption của app. Kiểm thử ở kích thước điện thoại.
- Phụ đề burned-in, font tiếng Việt rõ, bố cục ổn định. Xuất SRT độc lập nếu có thể.
- Không dùng logo/ảnh/tên thật của trường, doanh nghiệp hoặc giảng viên. Cuối video có thể có disclaimer hư cấu ngắn nếu không phá nhịp; bắt buộc để trong caption.
- Giữ twist cuối, không chèn CTA dài, không giảng giải tiếp sau punchline.

## Deliverables do Claude phải xuất
- output/story_009_final.mp4
- output/story_009_cover.png
- output/story_009_subtitles.srt
- output/timeline.json
- output/render_report.md (audio input, duration, scenes, resolution, QA, vấn đề còn lại)
- Project/code/asset nguồn gốc có thể tái dựng; nếu đã dùng repo renderer hiện có, lưu source đúng convention của repo, không phá tập cũ.

Không ghi “hoàn thành” nếu video chưa render/QA. Nếu thiếu dữ liệu thì báo đúng file thiếu và cách bổ sung.
