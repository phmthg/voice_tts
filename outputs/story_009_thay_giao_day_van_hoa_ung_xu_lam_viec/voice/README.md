# Tạo voice ElevenLabs

## Phương án nhanh (giống workflow kênh đang sử dụng)
- Mở narration_009.txt. Toàn bộ lời kể/lời thoại đã làm sạch, không còn tên nhân vật, số scene, ký hiệu Markdown hay chỉ dẫn dựng.
- Tạo một voice master, ưu tiên ngắt câu tự nhiên. Lưu `audio/voice_master.mp3`.
- Nếu cần chia text để tạo từng phần, chia ở ranh giới câu/đoạn, không lặp hoặc bỏ từ. Lưu `audio/parts/part_001.mp3`, `part_002.mp3` ... theo thứ tự; Claude ghép và căn cue từ file voice thật.
- Chỉ dùng chế độ một giọng nếu muốn giữ format kể chuyện truyền thống. Khuyến nghị đa giọng cho câu chuyện này vì phần lớn là đối thoại.

## Phương án đa nhân vật (khuyến nghị)
- elevenlabs_dialogue.txt là reference phân vai và thứ tự thoại, không dán nguyên tên vai vào trình đọc một giọng.
- voice_cues.csv và voice_cues.json có mã cue, scene, vai, text, đường dẫn audio mong đợi.
- Mỗi file trong lines/ chỉ chứa câu thoại cần đọc, đúng thứ tự mã cue. Tạo voice tương ứng từng cue và đặt file MP3 tại audio/lines/ với cùng stem.
- Có thể sử dụng giọng chung cho Bò 1–4 nếu cần tiết kiệm thời gian/chất lượng giọng ổn định. Cáo và thầy Lợn nên khác giọng rõ ràng. Không clone giọng người thật khi không được phép.
- Nếu dùng công cụ tạo một track thoại nhiều giọng, xuất voice_master.mp3 và cung cấp cue sheet. Không cần xuất đủ 113 MP3 riêng nếu đã có master đầy đủ.

## Voice direction
- Người kể: giọng nam trẻ, tự nhiên, hài khô, ngừng nhẹ trước câu chốt. Không đọc như MC.
- Thầy Lợn: nam trung niên, tự tin, ban đầu uy quyền rồi nóng, ngượng, xuống giọng; tránh hét mọi câu, giữ phát âm rõ.
- Cáo: nam trẻ, lễ phép, thong thả, ngập ngừng đúng chỗ; không cố nhấn châm chọc.
- Bò 1: nam trưởng thành, trầm, điềm đạm.
- Bò 2: thực tế, nhẹ nhàng, hơi nhanh.
- Bò 3: hài khô, câu ngắn chậm hơn.
- Bò 4: điềm tĩnh, dứt khoát, chuyên nghiệp.

## Nhịp và pronunciation
- Đọc “form” gần âm tiếng Việt quen dùng, “workshop” và “marketing” tự nhiên; không phiên âm text trừ khi TTS phát âm sai.
- Giữ ngắt tự nhiên sau dấu chấm hoặc dấu ba chấm, không làm khoảng nghỉ quá dài.
- Câu “Có một người rồi mà” → “Ai?” → “Thầy ngồi xuống đi” nên đủ nhịp để người xem nhận ra cú lật.
- Nghe lại voice đã tạo. Đừng tự ý cắt câu hoặc giảm câu vì credit; nếu không đủ credits, chia đợt hoặc xin duyệt bản rút gọn riêng.
