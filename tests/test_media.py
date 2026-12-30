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
             extra_audio="", faststart=True, strip_meta=False,
             keep_all_tracks=True, format="mp4", output_path="")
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

    def test_svtav1_veryslow_keep_all_mkv(self):
        # Kashira's Zipang case: SVT-AV1 CRF 28, Speed=veryslow, MKV.
        # veryslow must become numeric -preset 2 (not silently dropped),
        # and all tracks must be kept/copied.
        cmd = build_command(base(
            input_path="(G_P) Zipang 03(x264)(20AECFC2).mkv",
            output_path="Zipang - 03 [AV1].mkv",
            vcodec="libsvtav1 (AV1)", preset="veryslow", crf=28,
            format="mkv", faststart=False))
        self.assertEqual(cmd, [
            "ffmpeg", "-y", "-i", "(G_P) Zipang 03(x264)(20AECFC2).mkv",
            "-map", "0", "-c:v", "libsvtav1", "-preset", "2", "-crf", "28",
            "-c:a", "copy", "-c:s", "copy", "-c:t", "copy",
            "Zipang - 03 [AV1].mkv"])

    def test_svtav1_speed_mapping(self):
        for label, num in [("placebo", "0"), ("slower", "3"), ("slow", "4"),
                           ("medium", "6"), ("fast", "8"), ("faster", "9"),
                           ("veryfast", "10"), ("superfast", "11"),
                           ("ultrafast", "12")]:
            cmd = build_command(base(vcodec="libsvtav1 (AV1)", preset=label))
            self.assertEqual(cmd[cmd.index("-preset") + 1], num, label)
            self.assertNotIn("-b:v", cmd, label)  # no -b:v 0 for SVT CRF

    def test_aom_cpu_used_and_crf_b0(self):
        cmd = build_command(base(vcodec="libaom-av1 (AV1)", preset="veryslow",
                                 crf=28, format="mkv"))
        self.assertEqual(cmd[cmd.index("-cpu-used") + 1], "1")
        self.assertEqual(cmd[cmd.index("-crf") + 1], "28")
        self.assertEqual(cmd[cmd.index("-b:v") + 1], "0")
        self.assertNotIn("-preset", cmd)

    def test_vp9_cpu_used_and_crf_b0(self):
        cmd = build_command(base(vcodec="libvpx-vp9 (VP9)", preset="medium",
                                 crf=30, format="webm", acodec="libopus (Opus)"))
        self.assertEqual(cmd[cmd.index("-cpu-used") + 1], "2")
        self.assertEqual(cmd[cmd.index("-b:v") + 1], "0")
        # bitrate mode: cpu-used stays, but -b:v is the target bitrate
        cmd = build_command(base(vcodec="libvpx-vp9 (VP9)", preset="fast",
                                 quality_mode=2, bitrate=2000, format="webm"))
        self.assertEqual(cmd[cmd.index("-cpu-used") + 1], "3")
        self.assertEqual(cmd[cmd.index("-b:v") + 1], "2000k")

    def test_keep_all_noop_for_mp4(self):
        cmd = build_command(base(format="mp4", keep_all_tracks=True))
        self.assertNotIn("-map", cmd)
        self.assertNotIn("-c:s", cmd)
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "aac")

    def test_keep_all_off_restores_old_behavior(self):
        cmd = build_command(base(vcodec="libsvtav1 (AV1)", preset="veryslow",
                                 crf=28, format="mkv", keep_all_tracks=False,
                                 faststart=False))
        self.assertNotIn("-map", cmd)
        self.assertNotIn("-c:s", cmd)
        self.assertEqual(cmd[cmd.index("-preset") + 1], "2")
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "aac")

    def test_keep_all_default_on_when_key_missing(self):
        s = base(format="mkv", faststart=False)
        del s["keep_all_tracks"]
        cmd = build_command(s)
        self.assertIn("-map", cmd)
        self.assertEqual(cmd[cmd.index("-c:a") + 1], "copy")

    def test_keep_all_respects_audio_none(self):
        cmd = build_command(base(format="mkv", acodec="none (disable)",
                                 faststart=False))
        self.assertIn("-map", cmd)
        self.assertIn("-an", cmd)
        self.assertNotIn("-c:a", cmd)
        self.assertEqual(cmd[cmd.index("-c:s") + 1], "copy")

    def test_keep_all_noop_when_video_none(self):
        cmd = build_command(base(vcodec="none (disable)", format="mkv",
                                 acodec="flac", faststart=False))
        self.assertNotIn("-map", cmd)
        self.assertIn("-vn", cmd)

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
