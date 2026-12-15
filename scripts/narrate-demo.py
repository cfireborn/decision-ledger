"""Compose a captioned Decision Ledger demo from recorded UI and Kokoro narration."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import textwrap

import numpy as np
import soundfile as sf
import torch
from kokoro import KPipeline


ROOT = Path(__file__).resolve().parents[1]
WORK = Path(".capture/narrated")
OUTPUT = Path("media/videos")
SAMPLE_RATE = 24_000
FPS = 24
SAMPLES_PER_FRAME = SAMPLE_RATE // FPS
VOICE = "af_heart"


def ffmpeg(*arguments: str) -> None:
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", *arguments], capture_output=True, text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip())


def duration(path: Path) -> float:
    return float(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ], text=True).strip())


def video_frames(path: Path) -> int:
    return int(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=nb_frames", "-of", "csv=p=0", str(path),
    ], text=True).strip())


def timestamp(samples: int) -> str:
    minutes, milliseconds = divmod(round(samples * 1000 / SAMPLE_RATE), 60_000)
    hours, minutes = divmod(minutes, 60)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}"


def overlay(path: Path, font: str, size: int, position: str, color: str) -> str:
    return (
        f"drawtext=font='{font}':textfile='{path}':expansion=none:"
        f"fontsize={size}:fontcolor={color}:line_spacing=7:{position}"
    )


def render_beat(
    source: Path, start: float, end: float, frames: int,
    section: Path, title: Path, detail: Path, caption: Path, output: Path,
    crop: list[int] | None,
) -> None:
    framing = ["crop=" + ":".join(map(str, crop))] if crop else []
    filters = ",".join([
        f"trim=duration={end - start:.3f}", "setpts=PTS-STARTPTS", f"fps={FPS}", "setsar=1",
        *framing,
        "scale=1340:868:force_original_aspect_ratio=decrease:force_divisible_by=2",
        "pad=1920:1080:526+(1340-iw)/2:58+(868-ih)/2:color=0xe9ede4",
        "drawbox=x=0:y=948:w=iw:h=132:color=0x183b30:t=fill",
        "drawbox=x=78:y=130:w=48:h=3:color=0x487865:t=fill",
        overlay(WORK / "brand.txt", "Avenir Next", 36, "x=78:y=65", "0x26473a"),
        overlay(section, "Avenir Next Demi Bold", 30, "x=78:y=166", "0x356e54"),
        overlay(title, "Georgia", 66, "x=78:y=240", "0x183b30"),
        overlay(detail, "Avenir Next", 27, "x=80:y=551", "0x435849"),
        overlay(caption, "Avenir Next", 38, "x=(w-tw)/2:y=948+(132-th)/2", "0xffffff"),
        f"tpad=stop_mode=clone:stop={frames}",
    ])
    ffmpeg(
        "-ss", f"{start:.3f}", "-i", str(source), "-vf", filters,
        "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "fast",
        "-crf", "19", "-tune", "stillimage", "-pix_fmt", "yuv420p", str(output),
    )
    if video_frames(output) != frames:
        raise RuntimeError(f"{output.name} does not cover its narration cue.")


def compose() -> None:
    os.chdir(ROOT)
    WORK.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    scenes = json.loads(Path("docs/demo/narration.json").read_text(encoding="utf-8"))
    sources = {scene["capture"]: Path(".capture") / f"{scene['capture']}.webm" for scene in scenes}
    lengths = {name: duration(path) for name, path in sources.items()}
    (WORK / "brand.txt").write_text("Decision Ledger", encoding="utf-8")
    torch.set_num_threads(4)
    pipeline = KPipeline(lang_code="a", device="cpu", repo_id="hexgrad/Kokoro-82M")

    narration = []
    clips = []
    subtitles = []
    elapsed = 0
    lead = round(0.12 * SAMPLE_RATE)
    tail = round(0.25 * SAMPLE_RATE)

    for scene_no, scene in enumerate(scenes, 1):
        source = sources[scene["capture"]]
        length = lengths[scene["capture"]]
        section, title, detail = (WORK / f"{scene_no:02}-{name}.txt" for name in ("section", "title", "detail"))
        section.write_text(scene["rubric"], encoding="utf-8")
        title.write_text(scene["title"], encoding="utf-8")
        detail_text = scene["detail"]
        if "{recall}" in detail_text:
            measurement = json.loads(source.with_suffix(".json").read_text(encoding="utf-8"))
            detail_text = detail_text.replace("{recall}", f"{measurement['recallMs'] / 1000:.1f} seconds")
        detail.write_text(detail_text, encoding="utf-8")

        for beat in scene["beats"]:
            index = len(clips) + 1
            text = beat["text"]
            caption_text = textwrap.fill(text, width=58, break_long_words=False, break_on_hyphens=False)
            if len(caption_text.splitlines()) > 2:
                raise ValueError(f"Caption {index} exceeds the two-line caption space.")
            caption = WORK / f"beat-{index:02}.txt"
            caption.write_text(caption_text, encoding="utf-8")
            speech = np.concatenate([part.audio.numpy() for part in pipeline(text, voice=VOICE, speed=0.98)])
            frames = math.ceil((lead + len(speech) + tail) / SAMPLES_PER_FRAME)
            samples = frames * SAMPLES_PER_FRAME
            narration.append(np.pad(speech, (lead, samples - lead - len(speech))))

            start, end = (length + value if value < 0 else value for value in beat["range"])
            if not 0 <= start < end <= length:
                raise ValueError(f"Invalid footage range for {source.name}: {start:.2f} to {end:.2f}")
            clip = WORK / f"beat-{index:02}.mp4"
            render_beat(source, start, end, frames, section, title, detail, caption, clip, scene.get("crop"))
            clips.append(clip)
            subtitles.append(f"{index}\n{timestamp(elapsed)} --> {timestamp(elapsed + samples)}\n{caption_text}")
            elapsed += samples
            print(f"Rendered cue {index}: {elapsed / SAMPLE_RATE:.2f}s", flush=True)

    audio = WORK / "voice.wav"
    sf.write(audio, np.concatenate(narration), SAMPLE_RATE)
    manifest = WORK / "clips.ffconcat"
    manifest.write_text("".join(f"file '{clip.name}'\n" for clip in clips), encoding="utf-8")
    video = OUTPUT / "project-demo.mp4"
    ffmpeg(
        "-f", "concat", "-safe", "0", "-i", str(manifest), "-i", str(audio),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000", "-movflags", "+faststart",
        str(video),
    )
    if video_frames(video) != elapsed // SAMPLES_PER_FRAME:
        raise RuntimeError("Final video frame count does not match narration duration.")
    ffmpeg(
        "-i", str(video), "-t", "9", "-vf",
        "fps=7,scale=1100:-1:flags=lanczos,split[v][p];[p]palettegen=max_colors=112[pal];[v][pal]paletteuse=dither=bayer:bayer_scale=3",
        "-loop", "0", str(OUTPUT / "project-demo.gif"),
    )
    (OUTPUT / "project-demo.srt").write_text("\n\n".join(subtitles) + "\n", encoding="utf-8")
    print(f"Narrated demo complete: {elapsed / SAMPLE_RATE:.2f}s, {len(clips)} captions.")


if __name__ == "__main__":
    compose()
