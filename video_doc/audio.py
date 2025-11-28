# audio extraction

from pathlib import Path
import ffmpeg

def extract_audio(video_path: str, output_dir: Path) -> Path:
    print("🎵 Extracting audio...")
    audio_path = output_dir / "audio.wav"
    (ffmpeg.input(video_path)
           .output(str(audio_path), ac=1, ar="16000", format="wav", acodec="pcm_s16le")
           .overwrite_output()
           .run(quiet=True, capture_stdout=True, capture_stderr=True))
    return audio_path
