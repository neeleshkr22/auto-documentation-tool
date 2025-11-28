# orchestrates the whole run (func process_video)

from pathlib import Path
import json, math
from datetime import datetime
from typing import Union, Dict

from .metadata import get_video_metadata
from .audio import extract_audio
from .frames import extract_frames_sequenced
from .transcription import transcribe_audio
from .docgen import generate_documentation_with_images
from .settings import get_settings
from .chapterizer import build_chapters
from .chapter_analysis import analyze_chapters, generate_title_and_intro
from .llm_client import set_openai_key


def process_video(
    video_path: Union[str, Path],
    output_root: str | None = None,
    user_context: str | None = None,
    openai_api_key: str | None = None,
) -> Dict:

    # Set dynamic API key if provided (for web service)
    if openai_api_key:
        set_openai_key(openai_api_key)
    
    s = get_settings()
    if output_root is None:
        output_root = s.output_root
    start_time = datetime.now()
    vp = Path(video_path)
    if not vp.exists():
        raise FileNotFoundError(f"Video file not found: {vp}")

    out_dir = Path(output_root) / vp.stem
    out_dir.mkdir(parents=True, exist_ok=True)

    # Header
    print(f"\n{'='*60}")
    print(f"🎥 Processing: {vp.name}")
    print(f"{'='*60}\n")

    # Step 1: Extract metadata
    video_meta = get_video_metadata(vp)

    # Step 2: Audio
    audio_path = extract_audio(str(vp), out_dir)

    # Step 3: Frames
    frame_data = extract_frames_sequenced(str(vp), out_dir, min_interval=s.min_frame_interval)

    # Step 4: Transcription
    transcript = transcribe_audio(audio_path)

    # Chapterization
    print("\n📑 Building chapters from transcript and aligning segments/frames using LLM...")
    chapters = build_chapters(transcript, frame_data)
    print(f"   → {len(chapters)} chapters detected")

    # Generate document title + introduction from full transcript + outer frames
    print("\n📝 Generating document title and introduction from full transcript + outer frames...")
    doc_title, intro_text = generate_title_and_intro(
        transcript,
        frame_data,
        chapters,
        user_context=user_context,
    )

    # Step 5: Per-chapter analysis (UI actions + screenshot selection) with title/intro as context
    print("\n🧠 Analyzing chapters with LLM (UI actions & screenshot selection)...")
    chapters = analyze_chapters(
        chapters,
        frame_data,
        doc_title=doc_title,
        intro_text=intro_text,
        user_context=user_context,
    )


    # Step 6: Doc generation
    metadata = {
        "video": str(vp),
        "duration": video_meta.get("duration", 0),
        "transcription": transcript,
        "video_metadata": video_meta,
        "frame_count": len(frame_data),
        "chapters": chapters,
        "doc_title": doc_title,
        "intro_text": intro_text,
        "frames": frame_data,          # for timestamps (as we fixed earlier)
        "user_context": user_context,  # NEW: carry through to docgen
    }

    documentation = generate_documentation_with_images(metadata, chapters, out_dir)


    # Save doc + print path
    doc_path = out_dir / "user_documentation.md"
    doc_path.write_text(documentation, encoding="utf-8")
    print(f"\n📘 Documentation saved: {doc_path}")

    # Save metadata
    metadata_out = {
        **metadata,
        "frames": frame_data,
        "processing_time": str(datetime.now() - start_time),
        "generated_at": datetime.now().isoformat()
    }

    (out_dir / "metadata.json").write_text(json.dumps(metadata_out, indent=2), encoding="utf-8")

    # Footer
    elapsed = (datetime.now() - start_time).total_seconds()
    print(f"✅ Complete in {elapsed:.1f}s | Output: {out_dir}")
    print(f"{'='*60}\n")
    return metadata_out