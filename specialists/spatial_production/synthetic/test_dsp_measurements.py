import math
import tempfile
import unittest
import wave
from pathlib import Path

try:
    from .dsp_measurements import measure_stereo
    from .generator import SceneConfig, render_scene
except ImportError:
    from dsp_measurements import measure_stereo
    from generator import SceneConfig, render_scene


def write_pcm16_stereo(path, left, right, sample_rate=8000):
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for l, r in zip(left, right):
            for value in (l, r):
                sample = max(-32768, min(32767, int(round(value * 32767))))
                frames.extend(sample.to_bytes(2, "little", signed=True))
        wf.writeframes(frames)


class StereoMeasurementTests(unittest.TestCase):
    def test_measurements_are_finite_and_abstain_on_unobservable_dimensions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.wav"
            render_scene(SceneConfig(duration_s=0.5, source_count=2,
                source_pan_offsets=(-0.5, 0.5)), path)
            result = measure_stereo(path)
            self.assertGreater(result["duration_s"], 0)
            self.assertTrue(-1.0 <= result["interchannel_correlation"] <= 1.0)
            self.assertEqual(result["observability"]["depth"],
                             "not_observable_from_these_measurements")
            self.assertEqual(result["observability"]["source_separation"],
                             "not_observable_without_source_references_or_validated_model")

    def test_low_energy_tail_windows_are_marked_invalid_for_ild(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "moving.wav"
            render_scene(SceneConfig(duration_s=1.0, source_count=1,
                movement_extent=0.2, source_kinds=("harmonic",)), path)
            result = measure_stereo(path, window_s=0.05)
            validity = result["pan_window_validity"]
            self.assertEqual(validity["total_windows"], 20)
            self.assertGreaterEqual(validity["valid_windows"], 3)
            self.assertLessEqual(validity["valid_windows"], validity["total_windows"])
            self.assertTrue(all("valid" in point and "window_rms" in point
                                for point in result["pan_trajectory_ild_proxy"]))

    def test_ms_ratio_is_invariant_to_common_gain_for_mono_and_near_mono(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            count = 4096
            mono = [0.4 * math.sin(2 * math.pi * 317 * i / 8000) for i in range(count)]
            near_mono = [0.4 * math.sin(2 * math.pi * 317 * i / 8000) for i in range(count)]
            near_right = [value + 0.002 * math.sin(2 * math.pi * 911 * i / 8000)
                          for i, value in enumerate(near_mono)]
            measurements = []
            for label, left, right in (("mono", mono, mono), ("near", near_mono, near_right)):
                pair = []
                for gain in (0.8, 0.2):
                    path = root / f"{label}-{gain}.wav"
                    write_pcm16_stereo(path, [gain * x for x in left],
                                       [gain * x for x in right])
                    pair.append(measure_stereo(path)["width_proxy"])
                self.assertAlmostEqual(pair[0]["mid_side_energy_ratio_db"],
                                       pair[1]["mid_side_energy_ratio_db"], delta=0.15)
                self.assertEqual(pair[0]["status"], "measured_proxy")
                measurements.append(pair)

    def test_silence_reports_width_as_unobservable_instead_of_fabricating_zero_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "silence.wav"
            write_pcm16_stereo(path, [0.0] * 1024, [0.0] * 1024)
            result = measure_stereo(path)
            self.assertIsNone(result["width_proxy"]["mid_side_energy_ratio_db"])
            self.assertEqual(result["width_proxy"]["status"], "insufficient_signal_energy")
            self.assertEqual(result["observability"]["width"], "insufficient_signal_energy")

    def test_rejects_non_stereo_or_non_pcm16(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mono.wav"
            with wave.open(str(path), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(8000)
                wf.writeframes(b"\x00\x00" * 100)
            with self.assertRaises(ValueError):
                measure_stereo(path)


if __name__ == "__main__":
    unittest.main()
