"""Media probing, presets and FFmpeg command building (pure logic)."""

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path


def probe_media(path: str) -> dict:
    info = {"duration": 0, "video": {}, "audio": {}, "format": {}}
    try:
        cmd = ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10,
                           creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        data = json.loads(r.stdout)
        fmt = data.get("format", {})
        info["format"] = {"name": fmt.get("format_name", ""),
                          "size": int(fmt.get("size") or 0),
                          "bit_rate": int(fmt.get("bit_rate") or 0),
                          "duration": float(fmt.get("duration") or 0)}
        info["duration"] = info["format"]["duration"]
        for stream in data.get("streams", []):
            if stream.get("codec_type") == "video" and not info["video"]:
                info["video"] = {"codec": stream.get("codec_name", ""),
                                 "width": int(stream.get("width") or 0),
                                 "height": int(stream.get("height") or 0),
                                 "fps": stream.get("r_frame_rate", "")}
            elif stream.get("codec_type") == "audio" and not info["audio"]:
                info["audio"] = {"codec": stream.get("codec_name", ""),
                                 "sample_rate": stream.get("sample_rate", ""),
                                 "channels": int(stream.get("channels") or 0)}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        # ffprobe missing / timed out / unparseable output: caller shows N/A.
        pass
    return info


# ─── Presets ──────────────────────────────────────────────────────────────────

PRESETS = {
    "Custom": {},
    "Web (H.264)": {"vcodec": "libx264", "acodec": "aac", "format": "mp4", "crf": 23, "preset": "medium",
                    "audio_bitrate": 128, "resolution": "source", "extra": ["-movflags", "+faststart"]},
    "Web (H.265)": {"vcodec": "libx265", "acodec": "aac", "format": "mp4", "crf": 28, "preset": "medium",
                    "audio_bitrate": 128, "resolution": "source", "extra": ["-movflags", "+faststart"]},
    "YouTube 1080p": {"vcodec": "libx264", "acodec": "aac", "format": "mp4", "crf": 20, "preset": "slow",
                      "audio_bitrate": 192, "resolution": "1920x1080", "extra": ["-movflags", "+faststart"]},
    "YouTube 4K": {"vcodec": "libx264", "acodec": "aac", "format": "mp4", "crf": 18, "preset": "slow",
                   "audio_bitrate": 256, "resolution": "3840x2160", "extra": ["-movflags", "+faststart"]},
    "Mobile 720p": {"vcodec": "libx264", "acodec": "aac", "format": "mp4", "crf": 26, "preset": "fast",
                    "audio_bitrate": 96, "resolution": "1280x720", "extra": ["-movflags", "+faststart"]},
    "Discord 8MB": {"vcodec": "libx264", "acodec": "aac", "format": "mp4", "crf": 30, "preset": "fast",
                    "audio_bitrate": 64, "resolution": "source",
                    "extra": ["-movflags", "+faststart", "-fs", "8388608"]},
    "GIF Output": {"vcodec": "gif", "acodec": "none", "format": "gif", "crf": 0, "preset": "",
                   "audio_bitrate": 0, "resolution": "480:-1", "extra": []},
    "Audio MP3": {"vcodec": "none", "acodec": "libmp3lame", "format": "mp3", "crf": 0, "preset": "",
                  "audio_bitrate": 192, "resolution": "none", "extra": []},
    "Audio FLAC": {"vcodec": "none", "acodec": "flac", "format": "flac", "crf": 0, "preset": "",
                   "audio_bitrate": 0, "resolution": "none", "extra": []},
    "Lossless H.264": {"vcodec": "libx264", "acodec": "flac", "format": "mkv", "crf": 0, "preset": "veryslow",
                       "audio_bitrate": 0, "resolution": "source", "extra": []},
    "VP9 WebM": {"vcodec": "libvpx-vp9", "acodec": "libopus", "format": "webm", "crf": 30, "preset": "",
                 "audio_bitrate": 128, "resolution": "source", "extra": ["-b:v", "0", "-cpu-used", "4"]},
}


# ─── Speed labels ─────────────────────────────────────────────────────────────
# The UI shows x264-style speed names for every codec; translate them to each
# encoder's own numeric scale here. Lower = slower = better compression.
# (libx264/libx265 take the names directly via -preset.)

SVTAV1_PRESETS = {"placebo": 0, "veryslow": 2, "slower": 3, "slow": 4,
                  "medium": 6, "fast": 8, "faster": 9, "veryfast": 10,
                  "superfast": 11, "ultrafast": 12}
AOM_CPU_USED = {"placebo": 0, "veryslow": 1, "slower": 2, "slow": 3,
                "medium": 4, "fast": 5, "faster": 6, "veryfast": 7,
                "superfast": 8, "ultrafast": 8}
VP9_CPU_USED = {"placebo": 0, "veryslow": 0, "slower": 1, "slow": 1,
                "medium": 2, "fast": 3, "faster": 3, "veryfast": 4,
                "superfast": 5, "ultrafast": 5}


def parse_ffmpeg_time(t: str) -> float:
    """Parse an FFmpeg HH:MM:SS.xx timestamp into seconds."""
    parts = t.split(":")
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])


def _split_extra(text: str) -> list:
    """Split user-typed extra FFmpeg args, honoring quotes."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        return shlex.split(text)
    except ValueError:
        return text.split()


def default_output_path(input_path: str, fmt: str, suffix: str = "") -> str:
    """Auto-generated output path next to the input file."""
    p = Path(input_path)
    return str(p.with_name(f"{p.stem}{suffix}.encoded.{fmt}"))


def build_command(s: dict) -> list:
    """Build the FFmpeg argv from a plain settings dict.

    Pure function (no Qt), so it can be unit-tested. Keys mirror the
    widgets in encodra.app.EncoderApp._collect_settings().
    """
    cmd = ["ffmpeg"]
    if s.get("overwrite"):
        cmd.append("-y")
    if s.get("hwaccel"):
        cmd.extend(["-hwaccel", "auto"])
    cmd.extend(_split_extra(s.get("extra_global", "")))
    if s.get("input_path"):
        cmd.extend(["-i", s["input_path"]])

    # Cut
    if s.get("cut"):
        inp, outp = s.get("cut_in", 0), s.get("cut_out", 0)
        if outp > inp:
            cmd.extend(["-ss", f"{inp:.3f}", "-to", f"{outp:.3f}"])

    # Keep all tracks (MKV only): map every input stream and copy audio,
    # subtitles and font attachments instead of dropping/transcoding them.
    # No-op for other containers, where ASS subtitles/fonts would break muxing.
    vc = (s.get("vcodec") or "").split(" ")[0]
    keep_all = (s.get("keep_all_tracks", True)
                and (s.get("format") or "").lower() in ("mkv", "mka")
                and vc != "none")
    if keep_all:
        cmd.extend(["-map", "0"])

    # Video
    if vc not in ("copy", "none"):
        filters = []
        res_text = s.get("resolution", "source")
        if res_text == "Custom":
            filters.append(f"scale={s.get('custom_w')}:{s.get('custom_h')}")
        elif res_text != "source":
            m = re.match(r"(\d+)x(\d+)", res_text)
            if m:
                w, h = m.group(1), m.group(2)
                if s.get("lanczos") and vc in ("libx264", "libx265"):
                    filters.append(f"scale={w}:{h}:flags=lanczos")
                else:
                    filters.append(f"scale={w}:{h}")
            elif ":" in res_text:  # e.g. "480:-1 (GIF)"
                scale = res_text.split(" ")[0]
                if re.fullmatch(r"-?\d+:-?\d+", scale):
                    filters.append(f"scale={scale}")
        fps_text = s.get("fps", "source")
        if fps_text == "Custom":
            filters.append(f"fps={s.get('custom_fps')}")
        elif fps_text != "source":
            filters.append(f"fps={fps_text}")
        if filters:
            cmd.extend(["-vf", ",".join(filters)])
        cmd.extend(["-c:v", vc])
        pr = s.get("preset", "")
        if vc in ("libx264", "libx265") and pr:
            cmd.extend(["-preset", pr])
        elif vc == "libsvtav1" and pr in SVTAV1_PRESETS:
            cmd.extend(["-preset", str(SVTAV1_PRESETS[pr])])
        elif vc == "libaom-av1" and pr in AOM_CPU_USED:
            cmd.extend(["-cpu-used", str(AOM_CPU_USED[pr])])
        elif vc == "libvpx-vp9" and pr in VP9_CPU_USED:
            cmd.extend(["-cpu-used", str(VP9_CPU_USED[pr])])
        qm = s.get("quality_mode", 0)
        if qm == 0:
            cmd.extend(["-crf", str(s.get("crf", 23))])
            if vc in ("libaom-av1", "libvpx-vp9"):
                # Without -b:v 0 these encoders do constrained quality,
                # not true constant quality.
                cmd.extend(["-b:v", "0"])
        elif qm == 1:
            cmd.extend(["-b:v", f"{s.get('bitrate')}k", "-pass", "1"])
        else:
            cmd.extend(["-b:v", f"{s.get('bitrate')}k"])
        cmd.extend(_split_extra(s.get("extra_video", "")))
    elif vc == "copy":
        cmd.extend(["-c:v", "copy"])
    else:
        cmd.extend(["-vn"])

    # Audio (keep-all-tracks copies it untouched, unless audio is disabled)
    ac = (s.get("acodec") or "").split(" ")[0]
    if keep_all and ac != "none":
        cmd.extend(["-c:a", "copy"])
    elif ac not in ("copy", "none"):
        cmd.extend(["-c:a", ac, "-b:a", f"{s.get('audio_bitrate')}k"])
        sr = s.get("sample_rate", "source")
        if sr != "source":
            cmd.extend(["-ar", sr])
        ch = s.get("channels", "source")
        if ch != "source":
            cmd.extend(["-ac", ch.split(" ")[0]])
        cmd.extend(_split_extra(s.get("extra_audio", "")))
    elif ac == "copy":
        cmd.extend(["-c:a", "copy"])
    else:
        cmd.extend(["-an"])

    if keep_all:
        # Subtitles and font attachments, copied as-is.
        cmd.extend(["-c:s", "copy", "-c:t", "copy"])

    if s.get("faststart") and s.get("format") in ("mp4", "mov"):
        cmd.extend(["-movflags", "+faststart"])
    if s.get("strip_meta"):
        cmd.extend(["-map_metadata", "-1"])

    out = (s.get("output_path") or "").strip()
    if not out and s.get("input_path"):
        out = default_output_path(s["input_path"], s.get("format", "mp4"))
    if out:
        cmd.append(out)
    return cmd
