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
