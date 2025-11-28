# entry point for to call pipeline

"""
video_doc.cli
Anchit @ Joget — Production-Grade LLM-based Video Documentation Pipeline
-------------------------------------------------------------------------
Enhanced version with proper frame sequencing, image embedding, and enterprise features.

Dependencies:
    py v3.12 required
    python -m pip install "numpy<2.3.0,>=2.0" opencv-python pillow ffmpeg-python python-dotenv soundfile openai pydantic
Also requires FFmpeg installed on system.

Usage:
    python -m video_doc.cli <video_file> [-context "high level context..."]
"""

# ✅ 0.5. Extract API key from .env
# ✅ 1. Modularise the codebase
# ✅ 2. ENV vars should be coming from Pydantic models 
# 3. Image placement accuracy to be worked on by extracting metadata for the LLMs to choose the image without hallucinating

# video_doc/
#   __init__.py
#   settings.py
#   types.py
#   metadata.py
#   frames.py
#   audio.py
#   transcription.py
#   llm_client.py
#   batcher.py
#   docgen.py
#   pipeline.py
#   cli.py 

import sys, os
from .pipeline import process_video

def main():
    if len(sys.argv) < 2:
        print("Usage: python -m video_doc.cli <video_file> [-context \"high level context...\"]")
        raise SystemExit(1)

    video_file = sys.argv[1]
    if not os.path.exists(video_file):
        raise FileNotFoundError(f"Video file not found: {video_file}")

    user_context = None
    # minimal flag parsing: supports -context or --context
    if len(sys.argv) >= 4 and sys.argv[2] in ("-context", "--context"):
        user_context = sys.argv[3]

    process_video(video_file, user_context=user_context)

if __name__ == "__main__":
    main()
