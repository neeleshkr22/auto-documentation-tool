from __future__ import annotations

import json
import re
from typing import List, Tuple, Optional

from .types import (
    TranscriptData,
    TranscriptSegment,
    FrameInfo,
    ChapterInfo,
)
from .settings import get_settings
from .llm_client import openai_client


# ---------- Normalization + Helpers ----------

def _normalize(text: str) -> str:
    """
    Normalize text:
    - lowercase
    - remove punctuation
    - collapse whitespace
    """
    text = text.lower()
    # remove basic punctuation
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _normalize_for_containment(text: str) -> str:
    """
    Slightly different normalization used for 'is this chapter text
    really in the transcript?' checks. We keep it consistent with
    _normalize, but keep it separate in case we want to tune later.
    """
    return _normalize(text)


def _extract_json_from_raw(raw_content: str) -> str:
    """
    Strip Markdown code fences if present and return the inner JSON string.
    Handles things like:

    ```json
    { ... }
    ```
    """
    s = raw_content.strip()

    # If it's fenced like ```json ... ``` or ``` ... ```
    if s.startswith("```"):
        lines = s.splitlines()
        # Drop first line (``` or ```json)
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        # Drop last line if it's a fence
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()

    return s


# ---------- LLM Call ----------

def _request_chapters_from_llm(full_text: str) -> str:
    """
    Call the GPT model to:
      1) remove intro/outro
      2) split main body into chapters

    Returns the *raw content string* from the model so we can log & parse it.
    """
    s = get_settings()
    client = openai_client()

    system_msg = {
        "role": "system",
        "content": (
            "You are helping to structure a product demo transcript into clear steps.\n\n"
            "You will be given the FULL transcript of a video.\n"
            "Your tasks are:\n"
            "1) Identify and ignore the intro and outro parts (generic greetings, 'in this video', 'thanks for watching', etc.).\n"
            "2) From the remaining MAIN BODY only, split the text into an ordered list of CHAPTERS (steps).\n\n"
            "GRANULARITY:\n"
            "- Aim for between 2 and 6 chapters for a typical short demo.\n"
            "- Do NOT put the entire main body into a single chapter unless it is extremely short.\n"
            "- Each chapter should group actions that naturally belong together (e.g., logging in, configuring something, saving changes).\n\n"
            "CRITICAL CONSTRAINTS:\n"
            "- You MUST NOT paraphrase or rewrite the transcript text inside each chapter's `text`.\n"
            "- Each chapter's `text` MUST consist of exact spans copied from the transcript (you may join multiple consecutive sentences, but only via copy-paste).\n"
            "- Do NOT invent, add, or remove words inside chapter `text`.\n"
            "- You MAY choose short, descriptive `title` values that are not in the transcript (titles can be new),\n"
            "  but the `text` field must be exact transcript content.\n\n"
            "Output STRICTLY as a JSON object with this shape:\n"
            "{\n"
            "  \"chapters\": [\n"
            "    {\"index\": 1, \"title\": \"...\", \"text\": \"...\"},\n"
            "    {\"index\": 2, \"title\": \"...\", \"text\": \"...\"}\n"
            "  ]\n"
            "}\n"
            "Do NOT include any explanation, commentary, or extra keys outside this JSON.\n"
        ),
    }

    user_msg = {
        "role": "user",
        "content": (
            "Here is the full transcript of the video:\n\n"
            f"{full_text}\n\n"
            "Return only the JSON object as specified."
        ),
    }

    resp = client.chat.completions.create(
        model=s.gpt_model,
        messages=[system_msg, user_msg],
        temperature=0.0,
        max_tokens=4000,
    )

    content = resp.choices[0].message.content or ""
    return content


def _parse_and_filter_chapters(full_text: str, raw_content: str) -> Tuple[List[dict], List[dict]]:
    """
    Parse the raw LLM string as JSON and then:
      - return the parsed chapters (as sent by the LLM)
      - and a filtered version where each chapter `text` must be found in the transcript
        (after normalization).

    Also prints any chapters that are filtered out.
    """
    # print("\n===== RAW LLM OUTPUT (CHAPTER JSON STRING) =====")
    # print(raw_content)
    # print("================================================\n")

    json_str = _extract_json_from_raw(raw_content)

    try:
        obj = json.loads(json_str)
        chapters = obj.get("chapters", [])
        if not isinstance(chapters, list):
            chapters = []
    except Exception as e:
        print("❌ Failed to parse JSON from LLM output:", e)
        print("Raw content was:")
        print(raw_content)
        chapters = []

    # print("===== PARSED CHAPTERS (AS SENT BY LLM) =====")
    # print(json.dumps({"chapters": chapters}, indent=2, ensure_ascii=False))
    # print("============================================\n")

    # Filter: only keep chapters where chapter['text'] is literally in the transcript (normalized)
    norm_full = _normalize_for_containment(full_text)
    safe_chapters: List[dict] = []
    filtered_out: List[dict] = []

    for i, ch in enumerate(chapters, start=1):
        text = (ch.get("text") or "").strip()
        if not text:
            filtered_out.append(ch)
            continue

        if _normalize_for_containment(text) not in norm_full:
            filtered_out.append(ch)
            continue

        safe_chapters.append(
            {
                "index": int(ch.get("index", i)),
                "title": str(ch.get("title", f"Chapter {i}")),
                "text": text,
            }
        )

    # Log filtered-out chapters if any
    if filtered_out:
        print("⚠️  FILTERED-OUT CHAPTERS (TEXT NOT FOUND IN TRANSCRIPT AFTER NORMALIZATION):")
        print(json.dumps({"chapters": filtered_out}, indent=2, ensure_ascii=False))
        print("==========================================================================\n")

    # Re-index safe chapters cleanly
    for i, ch in enumerate(safe_chapters, start=1):
        ch["index"] = i
        if not ch.get("title"):
            ch["title"] = f"Chapter {i}"

    # print("===== FILTERED CHAPTERS (KEPT) =====")
    # print(json.dumps({"chapters": safe_chapters}, indent=2, ensure_ascii=False))
    # print("====================================\n")

    return chapters, safe_chapters


# ---------- Segment Matching Logic ----------

def _segment_overlaps_chapter(seg_text: str, chapter_norm: str) -> bool:
    """
    Check if a segment's text overlaps with the chapter text in a meaningful way.
    Fuzzy-ish, but ONLY via normalization (no modification of original segment text).

    Fuzzy check:
      - Take 6-word windows from the segment
      - Compare them ONLY against the first 12 words of the chapter
    """
    seg_norm = _normalize(seg_text)
    if not seg_norm:
        return False

    # Quick full containment either way (use full chapter_norm here)
    if seg_norm in chapter_norm or chapter_norm in seg_norm:
        return True

    seg_words = seg_norm.split()
    if not seg_words:
        return False

    # First 12 words of the chapter only
    chapter_words = chapter_norm.split()
    chapter_head_12 = " ".join(chapter_words[:12])
    if not chapter_head_12:
        return False

    # Check 6-word windows from the segment against ONLY the first 12 words of the chapter
    window = 6
    if len(seg_words) < window:
        # If the segment is shorter than 6 words, just use all of it
        phrase = " ".join(seg_words)
        return bool(phrase and phrase in chapter_head_12)

    for i in range(len(seg_words) - window + 1):
        phrase = " ".join(seg_words[i : i + window])
        if phrase and phrase in chapter_head_12:
            return True

    return False



def _find_segment_span_for_chapter(
    chapter_text: str, segments: List[TranscriptSegment]
) -> Optional[Tuple[int, int]]:
    """
    Implements the logic you described:

    - We normalize the chapter text and segment text for *comparison only*.
    - Scan segments in order.
    - If ANY part of a segment text overlaps with the chapter, mark this as start.
    - Then continue only with segment_id+1, segment_id+2, ...
      as long as each new segment text also overlaps the chapter.
    - Stop when we hit the first segment that does NOT overlap.
    - Return [start_idx, last_matching_idx].

    If nothing matches, return None.
    """
    chapter_norm = _normalize(chapter_text)
    if not chapter_norm:
        return None

    first_idx: Optional[int] = None
    last_idx: Optional[int] = None
    in_block = False

    for i, seg in enumerate(segments):
        seg_text = seg.get("text", "") or ""
        overlaps = _segment_overlaps_chapter(seg_text, chapter_norm)

        if not in_block:
            if overlaps:
                first_idx = i
                last_idx = i
                in_block = True
            # else keep scanning
        else:
            if overlaps:
                last_idx = i
            else:
                # We already started and now hit a segment outside the chapter;
                # end the consecutive block.
                break

    if first_idx is None or last_idx is None:
        return None

    return first_idx, last_idx


# ---------- Public API ----------

def build_chapters(transcript: TranscriptData,
                   frames: List[FrameInfo]) -> List[ChapterInfo]:
    """
    High-level function:

    1. Take full transcript text.
    2. Ask the GPT model to remove intro/outro and split the main body into chapters.
    3. Print raw LLM JSON and parsed chapters.
    4. Filter chapters so that chapter['text'] is always found in the original transcript
       (after normalization); log any that get filtered out.
    5. For each remaining chapter, find the consecutive segment range that overlaps it.
    6. Use that range to derive [start_time, end_time].
    7. Collect all frame filenames whose timestamps fall in that interval.

    Returns a list of ChapterInfo dicts, ready to be written into metadata.json.
    """
    full_text = (transcript.get("text") or "").strip()
    segments: List[TranscriptSegment] = transcript.get("segments", []) or []

    if not full_text or not segments:
        print("⚠️  No transcript text or segments available; skipping chapterization.")
        return []

    # 1 & 2: LLM does intro/outro removal and chapter splitting
    raw_content = _request_chapters_from_llm(full_text)

    # 3 & 4: Parse + filter + logging
    _chapters_llm, safe_chapters = _parse_and_filter_chapters(full_text, raw_content)
    if not safe_chapters:
        print("⚠️  No valid chapters after filtering; skipping chapterization.")
        return []

    chapters: List[ChapterInfo] = []

    for ch in safe_chapters:
        ch_text = ch["text"]
        span = _find_segment_span_for_chapter(ch_text, segments)
        if span is None:
            print(f"⚠️  Could not align chapter {ch['index']} ('{ch['title']}') to segments; skipping.")
            continue

        start_idx, end_idx = span
        seg_slice = segments[start_idx : end_idx + 1]

        # Derive time interval from first/last segment
        start_time = float(seg_slice[0].get("start", 0.0))
        end_time = float(seg_slice[-1].get("end", start_time))

        # Collect all frame filenames whose timestamps fall within [start_time, end_time]
        frame_filenames: List[str] = [
            fr["filename"]
            for fr in frames
            if start_time <= fr.get("timestamp", 0.0) <= end_time
        ]
        # Concatenate all segment texts into a single string
        segments_text = " ".join(
            (seg.get("text", "") or "").strip() for seg in seg_slice
        ).strip()

        chapters.append({
            "index": ch["index"],
            "title": ch["title"],
            "text": ch_text,
            "start_time": start_time,
            "end_time": end_time,
            "segment_indices": list(range(start_idx, end_idx + 1)),
            "segments": segments_text,
            "frame_filenames": frame_filenames,
            "analysis_summary": "",
            "step_text": "",
            "chosen_frames": [],
        })

    print(f"✅ Chapterization complete: {len(chapters)} chapters aligned with segments.\n")
    return chapters
