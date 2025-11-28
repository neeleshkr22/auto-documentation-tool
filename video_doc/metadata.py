# video probe + timestamp formatter

from typing import Dict, Union
from pathlib import Path
import ffmpeg

def get_video_metadata(video_path: Union[str, Path]) -> Dict:
    try:
        probe = ffmpeg.probe(str(video_path))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        return {
            "duration": float(probe["format"]["duration"]),
            "width": int(video_stream.get("width", 0)),
            "height": int(video_stream.get("height", 0)),
            "fps": eval(video_stream.get("r_frame_rate", "30/1")),
            "codec": video_stream.get("codec_name", "unknown"),
            "bitrate": int(probe["format"].get("bit_rate", 0)),
        }
    except Exception:
        return {"duration": 0.0}

def format_timestamp(seconds: float) -> str:
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"