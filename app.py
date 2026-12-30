"""Voice Studio – dán văn bản, chọn giọng, xuất MP3."""
from __future__ import annotations

import os
import time
from pathlib import Path

import gradio as gr

import engines as eng

SOURCE_NAMES = {
    eng.TURBO: "Turbo",
    eng.NANO: "Nano",
    eng.KORVA: "Korva",
    eng.EDGE: "Edge – ONLINE, gửi văn bản tới Microsoft",
    eng.CLONE: "Giọng của tôi",
}
EXPRESSIVE = "Nhấn nhá (nghỉ theo câu)"
FONT = ["system-ui", "Segoe UI", "Roboto", "sans-serif"]


def voice_choices():
    return [
        (f"{v.name} ({SOURCE_NAMES[v.source]})" + (f" · {v.style}" if v.style else ""), v.key)
        for v in eng.list_voices()
    ]


def clone_names():
    return [v.name for v in eng.list_voices() if v.source == eng.CLONE]


def pick(key):
    if not key:
        raise gr.Error("Hãy chọn một giọng đọc.")
    return eng.find_voice(key)


def load_file(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise gr.Error("File phải là văn bản .txt mã hóa UTF-8.")


def preview(key):
    try:
        return str(eng.preview(pick(key)))
    except (ValueError, RuntimeError) as error:
        raise gr.Error(str(error))


def export(text, key, speed, style):
    voice = pick(key)
    started = time.time()
    waiting = gr.update(value=None, interactive=False)
    try:
        for done, total, path in eng.render(text, voice, speed, "mp3", expressive=style == EXPRESSIVE):
            if path is None:
                yield None, waiting, f"⏳ {voice.name}: đã đọc {done}/{total} đoạn…"
            else:
                yield (
                    str(path),
                    gr.update(value=str(path), interactive=True),
                    f"✅ Xong sau {time.time() - started:.0f} giây. Bấm **Tải MP3 về máy của bạn** để lưu file.",
                )
    except (ValueError, RuntimeError) as error:
        raise gr.Error(str(error))


def add_clone(name, sample, consent):
    if not consent:
        raise gr.Error("Bạn cần xác nhận có quyền sử dụng giọng nói này.")
    if not sample:
        raise gr.Error("Hãy tải lên hoặc ghi âm đoạn mẫu.")
    try:
        voice = eng.save_clone(name, sample)
    except (ValueError, RuntimeError) as error:
        raise gr.Error(str(error))
    return (
        gr.update(choices=voice_choices(), value=voice.key),
        gr.update(choices=clone_names(), value=None),
        f"✅ Đã lưu và chọn giọng **{voice.name}**. Mở thẻ *Xuất MP3* để dùng.",
    )


def remove_clone(name):
    if not name:
        raise gr.Error("Hãy chọn giọng cần xóa.")
    eng.delete_clone(name)
    options = voice_choices()
    return (
        gr.update(choices=options, value=options[0][1]),
        gr.update(choices=clone_names(), value=None),
        f"Đã xóa giọng **{name}**.",
    )


def build() -> gr.Blocks:
    with gr.Blocks(title="Voice Studio", analytics_enabled=False, delete_cache=(3600, 86400)) as demo:
        gr.Markdown("# Voice Studio")
        with gr.Tab("Xuất MP3"):
            with gr.Row():
                with gr.Column():
                    text = gr.Textbox(label="1. Dán văn bản", lines=16, max_lines=24, placeholder="Dán văn bản vào đây…")
                    upload = gr.UploadButton("Hoặc mở file .txt", file_types=[".txt"], size="sm")
                with gr.Column():
                    options = voice_choices()
                    voice = gr.Radio(options, value=options[0][1], label="2. Chọn giọng (bấm vào tên để nghe mẫu)")
                    sample_audio = gr.Audio(label="Giọng mẫu", interactive=False, autoplay=True, buttons=[])
                    style = gr.Radio([EXPRESSIVE, "Đọc liền mạch"], value=EXPRESSIVE, label="Kiểu đọc")
                    speed = gr.Slider(0.7, 1.5, value=1.0, step=0.05, label="Tốc độ đọc")
            with gr.Row():
                run = gr.Button("3. Xuất MP3", variant="primary", scale=3)
                stop = gr.Button("Dừng", scale=1)
                download = gr.DownloadButton("⬇ Tải MP3 về máy của bạn", variant="primary", interactive=False, scale=3)
            status = gr.Markdown()
            result = gr.Audio(label="Kết quả", interactive=False, type="filepath", buttons=[])

        with gr.Tab("Thêm giọng của tôi"):
            gr.Markdown("Dùng đoạn ghi âm rõ tiếng, một người nói, dài 3–8 giây. Giọng được lưu trên máy này.")
            clone_name = gr.Textbox(label="Tên giọng", max_lines=1)
            clone_sample = gr.Audio(label="Đoạn mẫu", buttons=[], sources=["upload", "microphone"], type="filepath")
            consent = gr.Checkbox(label="Đây là giọng của tôi, hoặc chủ giọng đã đồng ý cho tôi sử dụng.")
            save = gr.Button("Lưu giọng", variant="primary")
            clone_status = gr.Markdown()
            with gr.Row():
                saved = gr.Dropdown(clone_names(), value=None, label="Giọng đã lưu")
                delete = gr.Button("Xóa giọng", variant="stop")

        upload.upload(load_file, upload, text)
        # Mô hình dùng chung CPU nên mỗi lúc chỉ chạy một việc.
        engine = {"concurrency_id": "engine", "concurrency_limit": 1}
        voice.input(preview, voice, sample_audio, **engine)
        job = run.click(export, [text, voice, speed, style], [result, download, status], show_progress_on=result, **engine)
        stop.click(lambda: "Đã dừng.", None, status, cancels=[job], queue=False)
        save.click(add_clone, [clone_name, clone_sample, consent], [voice, saved, clone_status], **engine)
        delete.click(remove_clone, saved, [voice, saved, clone_status], **engine)
    return demo


if __name__ == "__main__":
    # Mặc định chỉ mở trên máy này. Mở ra mạng nội bộ thì ai trong mạng cũng dùng được (không đăng nhập).
    host = os.environ.get("VOICE_HOST", "127.0.0.1")
    local = host == "127.0.0.1"
    build().queue().launch(
        server_name=host, server_port=int(os.environ.get("VOICE_PORT", "7860")),
        share=False, inbrowser=local, show_error=True,
        theme=gr.themes.Soft(font=FONT, font_mono=["ui-monospace", "monospace"]),
    )
