"""Unit tests for Encodra's pure logic (no Qt needed). Run: python -m pytest tests/ -q
or plain: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from encodra.media import build_command, default_output_path, parse_ffmpeg_time, probe_media


def base(**over):
    s = dict(overwrite=True, hwaccel=False, extra_global="", input_path="/tmp/in.mp4",
             cut=False, cut_in=0, cut_out=0, vcodec="libx264 (H.264)",
             resolution="source", custom_w=1920, custom_h=1080, lanczos=True,
             fps="source", custom_fps=30, preset="medium", quality_mode=0,
             crf=23, bitrate=5000, extra_video="", acodec="aac",
             audio_bitrate="128", sample_rate="source", channels="source",
             extra_audio="", faststart=True, strip_meta=False, format="mp4",
             output_path="")
    s.update(over)
    return s


class BuildCommandTests(unittest.TestCase):
    def test_default_h264(self):
        self.assertEqual(build_command(base()), [
            "ffmpeg", "-y", "-i", "/tmp/in.mp4", "-c:v", "libx264",
            "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", "/tmp/in.encoded.mp4"])

    def test_h265_crf18(self):
        cmd = build_command(base(vcodec="libx265 (H.265/HEVC)", crf=18))
        self.assertIn("libx265", cmd)
        self.assertEqual(cmd[cmd.index("-crf") + 1], "18")

    def test_cut_and_scale_lanczos(self):
        cmd = build_command(base(cut=True, cut_in=1.5, cut_out=4.0,
                                 resolution="1280x720 (HD)", fps="30"))
        self.assertEqual(cmd[cmd.index("-ss") + 1], "1.500")
        self.assertEqual(cmd[cmd.index("-vf") + 1], "scale=1280:720:flags=lanczos,fps=30")

    def test_copy_and_none(self):
        cmd = build_command(base(vcodec="copy (no re-encode)", acodec="none (disable)"))
        self.assertIn("copy", cmd)
        self.assertIn("-an", cmd)
        cmd = build_command(base(vcodec="none (disable)"))
        self.assertIn("-vn", cmd)

    def test_two_pass_bitrate(self):
        cmd = build_command(base(quality_mode=1, bitrate=8000))
        self.assertEqual(cmd[cmd.index("-b:v") + 1], "8000k")
        self.assertEqual(cmd[cmd.index("-pass") + 1], "1")

    def test_extra_args_quoted(self):
        cmd = build_command(base(extra_video='-metadata title="my video"'))
        self.assertIn("title=my video", cmd)

    def test_gif_scale(self):
        cmd = build_command(base(resolution="480:-1 (GIF)", format="gif", faststart=True))
        self.assertIn("scale=480:-1", cmd)
        self.assertNotIn("+faststart", cmd)  # faststart only for mp4/mov

    def test_default_output_path_cut_suffix(self):
        self.assertEqual(
            default_output_path("/tmp/in.mp4", "mp4", "_cut_1.0s-2.0s"),
            "/tmp/in_cut_1.0s-2.0s.encoded.mp4")


class ProbeTests(unittest.TestCase):
    def test_missing_file_returns_empty_info(self):
        info = probe_media("/tmp/does-not-exist-encodra.mp4")
        self.assertEqual(info["duration"], 0)
        self.assertEqual(info["video"], {})

    def test_parse_time(self):
        self.assertAlmostEqual(parse_ffmpeg_time("01:02:03.50"), 3723.5)


if __name__ == "__main__":
    unittest.main()
