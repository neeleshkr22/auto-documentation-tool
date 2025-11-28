# frame extraction with intelligent deduplication
from pathlib import Path
from typing import List, Optional, Dict
import re
import subprocess
from PIL import Image
import base64
import json
import shutil

from .settings import get_settings
from .metadata import get_video_metadata, format_timestamp
from .types import FrameInfo


def calculate_frame_quality(frame_path: Path) -> float:
    """Simple quality metric using file size."""
    try:
        return float(frame_path.stat().st_size)
    except:
        return 0.0


def get_frame_phash_ffmpeg(frame_path: Path) -> str:
    """
    Generate perceptual hash using PIL (FFmpeg-extracted frames).
    Returns a string representation of the frame's visual signature.
    """
    try:
        img = Image.open(frame_path).convert('L').resize((8, 8), Image.Resampling.LANCZOS)
        pixels = list(img.getdata())
        avg = sum(pixels) / len(pixels)
        return ''.join(['1' if p > avg else '0' for p in pixels])
    except:
        return ""


def run_cmd(cmd: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def get_video_duration_ffprobe(video_path: str) -> Optional[float]:
    """Return accurate duration in seconds using ffprobe."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path)
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if proc.returncode != 0:
            return None
        out = (proc.stdout or "").strip()
        if not out:
            return None
        return float(out)
    except Exception:
        return None


def detect_scene_timestamps_ffmpeg(video_path: str, scene_threshold: float = 0.6, duration: float = 0) -> List[float]:
    """
    Multi-pass FFmpeg detection to catch UI changes.
    Adaptive based on video duration for better short video handling.
    """
    all_timestamps = set() 
    
    # Pass 1: Standard scene detection
    print(f"   Pass 1: Scene detection (threshold={scene_threshold})...")
    timestamps_pass1 = _ffmpeg_scene_detect(video_path, scene_threshold)
    all_timestamps.update(timestamps_pass1)
    print(f"   Pass 1 found: {len(timestamps_pass1)} candidates")


    
    # Pass 2: Moderate scene detection (balanced)
    if duration > 0 and duration < 60:
        lower_threshold = max(0.10, scene_threshold * 0.25)  # Moderate for short videos
    elif duration > 0 and duration < 300:
        lower_threshold = max(0.08, scene_threshold * 0.20)  # More aggressive for medium videos
    else:
        lower_threshold = max(0.06, scene_threshold * 0.15)  # Very aggressive for long videos
    
    print(f"   Pass 2: Aggressive scene detection (threshold={lower_threshold})...")
    timestamps_pass2 = _ffmpeg_scene_detect(video_path, lower_threshold)
    all_timestamps.update(timestamps_pass2)
    print(f"   Pass 2 found: {len(timestamps_pass2)} additional candidates")
    
    # Pass 3: Frame sampling to catch UI interactions (form fills, typing, etc)
    # Only for short videos - longer videos have enough from Pass 1+2
    if duration > 0 and duration < 120:  # For videos under 2 minutes
        print(f"   Pass 3: Frame sampling...")
        timestamps_pass3 = _ffmpeg_frame_diff_detect(video_path, duration)
        all_timestamps.update(timestamps_pass3)
        print(f"   Pass 3 found: {len(timestamps_pass3)} additional candidates")
    
    result = sorted(all_timestamps)
    print(f"   Total unique candidates: {len(result)}")
    return result


def _ffmpeg_scene_detect(video_path: str, scene_threshold: float) -> List[float]:
    """Single pass scene detection."""
    filter_expr = f"select='gt(scene\\,{scene_threshold})',showinfo"
    cmd = [
        "ffmpeg", "-hide_banner", "-nostdin",
        "-i", str(video_path),
        "-vf", filter_expr,
        "-f", "null", "-"
    ]
    proc = run_cmd(cmd)
    stderr = proc.stderr or ""

    timestamps = []
    for m in re.finditer(r"pts_time:([0-9]+\.[0-9]+)", stderr):
        try:
            timestamps.append(float(m.group(1)))
        except ValueError:
            continue

    return timestamps


def _ffmpeg_frame_diff_detect(video_path: str, duration: float = 0) -> List[float]:
    """Use FFmpeg's sampling to find frames with changes - catches form fills."""
    # Adaptive sampling: more aggressive for longer videos to catch form fills
    if duration > 0 and duration < 90:  # Videos up to 1.5 minutes
        sample_every = 75  # Every 75 frames (~2.5s) - catches form fills
    elif duration > 0 and duration < 180:  # 1.5-3 min videos
        sample_every = 60  # Every 60 frames (~2s) - more frames
    elif duration > 0 and duration < 600:  # 3-10 min videos  
        sample_every = 50  # Every 50 frames (~1.7s) - catch form interactions
    else:  # Very long videos (>10 min)
        sample_every = 60  # Every 60 frames (~2s)
    
    # Sample every N frames to catch gradual UI changes
    filter_expr = f"select='not(mod(n\\,{sample_every}))',showinfo"
    
    cmd = [
        "ffmpeg", "-hide_banner", "-nostdin",
        "-i", str(video_path),
        "-vf", filter_expr,
        "-f", "null", "-"
    ]
    proc = run_cmd(cmd)
    stderr = proc.stderr or ""
    
    timestamps = []
    for m in re.finditer(r"pts_time:([0-9]+\.[0-9]+)", stderr):
        try:
            timestamps.append(float(m.group(1)))
        except ValueError:
            continue
    return timestamps


def extract_frame_at_timestamp(video_path: str, ts: float, out_path: Path, max_size: Optional[tuple] = None) -> None:
    """Extract a single frame at timestamp using ffmpeg."""
    cmd = [
        "ffmpeg", "-hide_banner", "-nostdin",
        "-ss", f"{ts:.6f}",
        "-i", video_path,
        "-frames:v", "1"
    ]
    if max_size:
        w, h = max_size
        scale_filter = f"scale='min({w},iw)':'min({h},ih)':force_original_aspect_ratio=decrease"
        cmd += ["-vf", scale_filter]
    cmd += [str(out_path)]
    proc = run_cmd(cmd)
    if proc.returncode != 0:
        if not out_path.exists():
            raise RuntimeError(f"ffmpeg failed extracting frame at {ts}s: {proc.stderr}")


            


def extract_frames_sequenced(video_path: str, output_dir: Path,
                             min_interval: float = 2.0,
                             max_frames: int = 100,
                             sample_interval: float = 10.0) -> List[FrameInfo]:
    """
    Smart frame extraction using multi-pass FFmpeg detection.
    (Legacy parameters min_interval/sample_interval ignored - uses intelligent detection instead)
    """
    s = get_settings()
    output_dir.mkdir(parents=True, exist_ok=True)
    frame_dir = output_dir / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)

    # Get duration
    duration = get_video_duration_ffprobe(video_path)
    meta = get_video_metadata(video_path)
    if not duration:
        duration = float(meta.get("duration", 0) or 0)

    print(f"\n[VIDEO] {duration:.1f}s ({duration/60:.1f} min), {meta.get('width')}x{meta.get('height')}")
    print(f"[STRATEGY] Using smart multi-pass FFmpeg detection")
    
    # Use FFmpeg multi-pass detection
    scene_threshold = 0.4
    print(f"\n[STEP 1] Extracting candidates using multi-pass FFmpeg...")
    candidates = detect_scene_timestamps_ffmpeg(video_path, scene_threshold=scene_threshold, duration=duration)
    candidates = [float(t) for t in candidates if t is not None and t >= 0]
    
    # Limit candidates by max_frames
    if len(candidates) > max_frames * 2:
        step = len(candidates) / (max_frames * 2)
        candidates = [candidates[int(i * step)] for i in range(max_frames * 2)]
    
    # Always include start and end frames
    if 0.0 not in candidates:
        candidates = [0.0] + candidates
    
    end_time = duration - 0.5
    if end_time > 0 and end_time not in candidates:
        candidates.append(end_time)
    
    candidates = sorted(set(candidates))
    print(f"[STEP 2] Extracting {len(candidates)} candidate frames...")
    
    # Extract all candidates to temp
    temp_dir = frame_dir / "temp_candidates"
    temp_dir.mkdir(exist_ok=True)
    
    temp_frames = []
    for idx, ts in enumerate(candidates):
        temp_path = temp_dir / f"temp_{idx:05d}.png"
        try:
            extract_frame_at_timestamp(video_path, ts, temp_path, max_size=s.max_image_size)
            temp_frames.append((ts, temp_path))
        except Exception:
            continue
    
    print(f"[STEP 3] Computing perceptual hashes for {len(temp_frames)} frames...")
    
    # Compute hashes and detect black frames
    frame_data = []
    for ts, path in temp_frames:
        phash = get_frame_phash_ffmpeg(path)
        if phash:
            bits_set = phash.count('1')
            is_black = bits_set < 3
            frame_data.append({"timestamp": ts, "path": path, "hash": phash, "is_black": is_black})

    
    print(f"[STEP 4] Deduplicating frames (removing consecutive black frames)...")
    
    # Trust FFmpeg detection - only remove consecutive black frames
    selected_frames = []
    for i, frame in enumerate(frame_data):
        if i == 0:
            selected_frames.append(frame)
            continue
        
        # Only skip consecutive black frames
        if frame.get("is_black") and selected_frames[-1].get("is_black"):
            continue
        
        selected_frames.append(frame)
    

    
    # Apply max_frames limit if needed
    if len(selected_frames) > max_frames:
        print(f"[STEP 4.5] Sampling {max_frames} frames evenly (keeping first & last)...")
        first_frame = selected_frames[0]
        last_frame = selected_frames[-1]
        middle_frames = selected_frames[1:-1]
        
        available_slots = max_frames - 2
        if available_slots > 0 and len(middle_frames) > available_slots:
            step = len(middle_frames) / available_slots
            kept_middle = [middle_frames[int(i * step)] for i in range(available_slots)]
            selected_frames = [first_frame] + kept_middle + [last_frame]
        elif available_slots <= 0:
            selected_frames = [first_frame, last_frame]
    
    duplicates_removed = len(frame_data) - len(selected_frames)
    print(f"[STEP 5] Kept {len(selected_frames)}/{len(frame_data)} frames (removed {duplicates_removed} duplicates)")
    
    # Save final frames
    print(f"[STEP 6] Saving final frames...")
    out: List[FrameInfo] = []
    
    for idx, frame_info in enumerate(selected_frames):
        ts = frame_info["timestamp"]
        temp_path = frame_info["path"]
        
        final_filename = f"frame_{idx:04d}.png"
        final_path = frame_dir / final_filename
        
        try:
            if final_path.exists():
                final_path.unlink()
            temp_path.rename(final_path)
            
            img = Image.open(final_path)
            size = img.size
            
            out.append(FrameInfo(
                index=idx,
                filename=final_path.name,
                path=str(final_path),
                timestamp=round(ts, 3),
                timestamp_formatted=format_timestamp(ts),
                size=size,
                quality_score=round(calculate_frame_quality(final_path), 2),
                file_size=final_path.stat().st_size
            ))
        except Exception as e:
            print(f"  Warning: Failed to save frame at {ts:.1f}s: {e}")
    
    # Cleanup temp directory
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    
    print(f"\n[COMPLETE] Extracted {len(out)} frames using smart detection")
    return out


def encode_image_base64(image_path: Path) -> str:
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")
