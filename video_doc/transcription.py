# whisper transcription + time-range text

from pathlib import Path
from typing import Dict, List
import tempfile, math, os
import soundfile as sf
from .settings import get_settings
from .types import TranscriptData
from .llm_client import openai_client


def transcribe_audio(audio_path: Path, chunk_duration: int | None = None) -> TranscriptData:
    s = get_settings()
    if chunk_duration is None:
        chunk_duration = s.chunk_duration_sec

    client = openai_client()
    print(f"🎙️ Transcribing audio via OpenAI model: {s.whisper_model}")

    data, sr = sf.read(audio_path)
    total_duration = len(data) / sr

    print(f"⏱️ Total audio length: {total_duration:.2f}s")

    num_chunks = math.ceil(total_duration / chunk_duration)
    print(f"🔪 Splitting audio into {num_chunks} chunks of ~{chunk_duration}s each")

    merged_segments: List[Dict] = []
    full_text_parts: List[str] = []
    offset_seconds = 0.0
    next_seg_id = 0  # 🔹 global segment ID counter

    for i in range(num_chunks):
        start = int(i * chunk_duration * sr)
        end = int(min((i + 1) * chunk_duration * sr, len(data)))
        chunk = data[start:end]
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            sf.write(tmp.name, chunk, sr)
            path = tmp.name
        try:
            with open(path, "rb") as f:
                tr = client.audio.transcriptions.create(
                    model=s.whisper_model,
                    file=f,
                    response_format="verbose_json",
                    timestamp_granularities=["segment"]
                )
                res = tr.model_dump() if hasattr(tr, "model_dump") else tr
            segs = res.get("segments", [])
            print(f"📝 Chunk {i + 1}/{num_chunks}: {len(segs)} segments")

            for seg in segs:
                # adjust times to be absolute
                seg["start"] += offset_seconds
                seg["end"] += offset_seconds

                # 🔹 overwrite/assign a global increasing id
                seg["id"] = next_seg_id
                next_seg_id += 1

                merged_segments.append(seg)

            full_text_parts.append(res.get("text", ""))
        finally:
            os.remove(path)
        offset_seconds += chunk_duration

    print(f"✅ Completed transcription: {len(merged_segments)} segments total")

    return {
        "model": s.whisper_model,
        "duration_sec": total_duration,
        "text": " ".join(full_text_parts).strip(),
        "segments": merged_segments,
    }


def get_transcript_for_timerange(transcript: TranscriptData, start_time: float, end_time: float) -> str:
    parts = []
    for seg in transcript.get("segments", []):
        if seg.get("start", 0) <= end_time and seg.get("end", 0) >= start_time:
            parts.append(seg.get("text", "").strip())
    return " ".join(parts)
