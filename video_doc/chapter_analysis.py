from __future__ import annotations

import re
import json
from pathlib import Path
from typing import List, Dict

from .types import ChapterInfo, FrameInfo, TranscriptData
from .settings import get_settings
from .llm_client import openai_client
from .frames import encode_image_base64

def _extract_json_from_raw(raw_content: str) -> str:
    """
    Strip Markdown code fences if present and return the inner JSON string.
    """
    s = raw_content.strip()

    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()

    return s

def generate_title_and_intro(transcript: TranscriptData,
                             frames: List[FrameInfo],
                             chapters: List[ChapterInfo],
                             user_context: str | None = None) -> tuple[str, str]:

    """
    Generate a document title + Overview/Introduction using:
      - full transcript
      - frames at the start and end of the video that are NOT in any chapter.
      - context given by the user.
    """
    s = get_settings()
    client = openai_client()

    full_text = (transcript.get("text") or "").strip()
    if not full_text:
        return "User Guide", ""

    # Collect chapter frame names
    chapter_frame_names = {
        fname
        for ch in chapters
        for fname in ch.get("frame_filenames", [])
    }

    # Frames not used in any chapter
    non_chapter_frames: List[FrameInfo] = [
        fr for fr in frames if fr["filename"] not in chapter_frame_names
    ]

    # Determine overall chapter time span
    if chapters:
        min_start = min(ch["start_time"] for ch in chapters)
        max_end = max(ch["end_time"] for ch in chapters)
    else:
        min_start, max_end = 0.0, 0.0

    # Frames at start/end of video that are outside chapter time span
    candidate_frames: List[FrameInfo] = []
    if chapters:
        for fr in non_chapter_frames:
            ts = fr.get("timestamp", 0.0)
            if ts <= min_start or ts >= max_end:
                candidate_frames.append(fr)
    else:
        candidate_frames = non_chapter_frames

    # Fallback: if still empty, just use first and last frame
    if not candidate_frames and frames:
        candidate_frames = []
        candidate_frames.append(frames[0])
        if len(frames) > 1:
            candidate_frames.append(frames[-1])

    # Build prompt content
    context_intro = "You are preparing user documentation.\n\n"
    if user_context:
        context_intro += (
            "High-level context from the user (this is authoritative if conflicts arise):\n"
            f"{user_context.strip()}\n\n"
            "If any details in the transcript or screenshots conflict with this user-provided context, "
            "treat the user-provided context as ground truth.\n\n"
        )

    text_block = {
        "type": "text",
        "text": (
            context_intro +
            "You will see the FULL transcript of the video, plus a few screenshots "
            "from the very beginning and very end of the video that are not part of "
            "the main step-by-step flow.\n\n"
            "From this, produce:\n"
            "1) A concise, human-readable document title for the guide.\n"
            "2) A short Overview/Introduction section (2–4 sentences) that explains "
            "   what the user will learn or accomplish.\n\n"
            "Do NOT include any step-by-step instructions, tips, or conclusions.\n"
            "Respond STRICTLY as a JSON object with this shape:\n"
            "{\n"
            '  \"title\": \"...\",\n'
            '  \"overview\": \"...\"\n'
            "}\n"
            "Do not add any extra keys or commentary.\n\n"
            f"Full transcript:\n{full_text}\n\n"
            "Screenshots available (filenames):\n"
            + "\n".join(f"- {fr['filename']}" for fr in candidate_frames)
        )
    }


    content = [text_block]
    for fr in candidate_frames:
        img64 = encode_image_base64(Path(fr["path"]))
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/png;base64,{img64}",
                "detail": "high"
            }
        })

    system_content = "You are a precise technical writer."
    if user_context:
        system_content = (
            f"{user_context.strip()}\n\n"
            "You are preparing user documentation. "
            "If anything in the transcript or screenshots contradicts this context, "
            "you must follow the user-provided context.\n\n"
            + system_content
        )

    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": content},
    ]


    resp = client.chat.completions.create(
        model=s.gpt_model,
        messages=messages,
        temperature=s.temperature,
        max_tokens=1000,
    )

    raw = resp.choices[0].message.content or ""
    # print("\n===== RAW LLM OUTPUT FOR TITLE/INTRO =====")
    # print(raw)
    # print("=========================================\n")

    json_str = _extract_json_from_raw(raw)
    title = "User Guide"
    overview = ""
    try:
        obj = json.loads(json_str)
        t = (obj.get("title") or "").strip()
        o = (obj.get("overview") or "").strip()
        if t:
            title = t
        if o:
            overview = o
    except Exception as e:
        print("❌ Failed to parse title/intro JSON:", e)

    return title, overview


def analyze_chapters(chapters: List[ChapterInfo],
                     frames: List[FrameInfo],
                     doc_title: str | None = None,
                     intro_text: str | None = None,
                     user_context: str | None = None) -> List[ChapterInfo]:


    """
    Stage 1 (per chapter):

    For each chapter, send:
      - its concatenated transcript text
      - all frames whose timestamps fall in this chapter

    The LLM returns:
      - summary (analysis_summary)
      - step_text (with {frame_xxx.png} placeholders)
      - chosen_frames (subset of available frames)

    We update each ChapterInfo in-place and return the list.
    """
    s = get_settings()
    client = openai_client()

    # Map filename -> full FrameInfo (to get paths for base64)
    frames_by_filename: Dict[str, FrameInfo] = {
        fr["filename"]: fr for fr in frames
    }

    enriched: List[ChapterInfo] = []

    for ch in chapters:
        chapter_index = ch["index"]
        chapter_title = ch["title"]
        chapter_text = ch["segments"]  # full text for this chapter
        frame_names = ch["frame_filenames"]

        # Gather FrameInfo objects for this chapter
        chapter_frames: List[FrameInfo] = [
            frames_by_filename[name]
            for name in frame_names
            if name in frames_by_filename
        ]

        if not chapter_frames:
            print(f"⚠️ Chapter {chapter_index} has no frames; skipping screenshot analysis.")
            ch["analysis_summary"] = chapter_text
            ch["step_text"] = chapter_text
            ch["chosen_frames"] = []
            ch["frame_captions"] = {}   # NEW: keep structure consistent
            enriched.append(ch)
            continue


        # Context: doc title + intro (for LLM, not to be repeated)
        context_lines = ""
        if doc_title:
            context_lines += f"Document title: {doc_title}\n"
        if intro_text:
            context_lines += f"Overview/Introduction:\n{intro_text}\n\n"
        if context_lines:
            context_lines += (
                "Do NOT repeat the title or introduction verbatim; they are only context.\n\n"
            )
        text_part = {
            "type": "text",
            "text": (
                f"You are analyzing chapter {chapter_index}: {chapter_title} "
                f"of a product demo video.\n\n"
                + context_lines +
                f"Transcript for this chapter:\n{chapter_text}\n\n"
                "Available screenshots (by filename):\n"
                + "\n".join(f"- {fr['filename']}" for fr in chapter_frames)
                + "\n\n"
                "Your tasks:\n"
                "1) Give a short, high-level summary of what happens in this chapter (1–3 sentences).\n"
                "2) Write clear, numbered steps that a user can follow.\n\n"
                "Screenshot rules:\n"
                "- Use as FEW screenshots as possible – typically 1–2 per chapter.\n"
                "- You MUST use NO MORE than HALF as many screenshots as numbered actions.\n"
                "- Example: 4 actions ⇒ 1–2 screenshots; 10 actions ⇒ 3–5 screenshots.\n"
                "- Do NOT attach a screenshot to every step; only use them for the most important or visually distinct UI states.\n"
                "- When you want a screenshot, insert the frame filename in curly braces, e.g. {frame_0000.png}.\n"
                "- Use ONLY filenames from the list above, exactly as written. Do NOT invent or modify names.\n"
                "- There must be AT LEAST ONE screenshot reference in 'step_text'.\n"
                "- Every filename in 'chosen_frames' MUST appear at least once in 'step_text' inside curly braces.\n"
                "- For EVERY chosen frame, provide a short, single-sentence caption in 'frame_captions'.\n\n"
                "CRITICAL PLACEMENT RULES:\n"
                "- ALWAYS place screenshot references {filename} at the END of a complete sentence or numbered step.\n"
                "- NEVER place {filename} in the middle of a sentence or before punctuation.\n"
                "- CORRECT: 'Click the Save button to continue. {frame_0005.png}'\n"
                "- INCORRECT: 'Click the Save button {frame_0005.png} to continue.'\n"
                "- CORRECT: '3. Navigate to the Settings page. {frame_0010.png}'\n"
                "- INCORRECT: '3. Navigate to the Settings page {frame_0010.png} and click Edit.'\n"
                "- Put the placeholder on its own line after the sentence if needed for clarity.\n\n"
                "Respond STRICTLY as a JSON object with this shape:\n"
                "{\n"
                '  \"summary\": \"...\",\n'
                '  \"step_text\": \"...\",\n'
                '  \"chosen_frames\": [\"frame_0000.png\", \"...\"],\n'
                '  \"frame_captions\": {\n'
                '    \"frame_0000.png\": \"Short one-sentence caption for this screenshot.\",\n'
                '    \"...\": \"...\"\n'
                "  }\n"
                "}\n"
                "Do NOT add extra top-level keys or explanations.\n"
            )
        }


        content = [text_part]

        # Attach images
        for fr in chapter_frames:
            img64 = encode_image_base64(Path(fr["path"]))
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img64}",
                    "detail": "high"
                }
            })

        base_system = (
            "You are a careful technical writer analyzing a software UI chapter "
            "using transcript text and screenshots."
        )

        if user_context:
            system_content = (
                f"{user_context.strip()}\n\n"
                "You are preparing user documentation. If any information in the transcript or "
                "screenshots conflicts with this user-provided context, treat the user context "
                "as ground truth.\n\n"
                + base_system
            )
        else:
            system_content = base_system

        messages = [
            {
                "role": "system",
                "content": system_content,
            },
            {
                "role": "user",
                "content": content,
            },
        ]


        resp = client.chat.completions.create(
            model=s.gpt_model,
            messages=messages,
            temperature=s.temperature,
            max_tokens=2000,
        )

        raw = resp.choices[0].message.content or ""

        # print(f"\n===== RAW LLM OUTPUT FOR CHAPTER {chapter_index} =====")
        # print(raw)
        # print("=====================================================\n")

        json_str = _extract_json_from_raw(raw)
        try:
            obj = json.loads(json_str)
        except Exception as e:
            print(f"❌ Failed to parse chapter {chapter_index} analysis JSON:", e)
            summary = chapter_text
            step_text = chapter_text
            chosen: List[str] = []
            frame_captions: dict[str, str] = {}
        else:
            summary = (obj.get("summary") or "").strip()
            step_text = (obj.get("step_text") or "").strip()

            chosen = obj.get("chosen_frames") or []
            if not isinstance(chosen, list):
                chosen = []

            # Keep only filenames that are actually available in this chapter
            chosen = [fn for fn in chosen if fn in frame_names]

            # NEW: frame_captions
            fc = obj.get("frame_captions") or {}
            if not isinstance(fc, dict):
                fc = {}

            # Keep only captions for chosen frames (and strip)
            frame_captions = {
                fn: (fc.get(fn, "") or "").strip()
                for fn in chosen
            }

        ch["analysis_summary"] = summary
        ch["step_text"] = step_text
        ch["chosen_frames"] = chosen
        ch["frame_captions"] = frame_captions



        enriched.append(ch)

    print(f"✅ Chapter analysis complete: {len(enriched)} chapters enriched with summaries and chosen frames.\n")
    return enriched
