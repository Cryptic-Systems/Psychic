import math
import tempfile
import unittest
import wave
from pathlib import Path

try:
    from .time_frequency_spatial_cues import extract_time_frequency_cues
except ImportError:
    from time_frequency_spatial_cues import extract_time_frequency_cues


def _write_stereo(path, left, right, rate=24000):
    import struct
    payload = bytearray()
    for a, b in zip(left, right):
        payload.extend(struct.pack("<hh",
            int(max(-1.0, min(1.0, a)) * 32767),
            int(max(-1.0, min(1.0, b)) * 32767)))
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(2)
        stream.setsampwidth(2)
        stream.setframerate(rate)
        stream.writeframes(payload)


class TimeFrequencySpatialCueTests(unittest.TestCase):
    def test_identical_channels_have_zero_ild_and_ipd_and_unit_coherence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "identical.wav"
            rate = 24000
            signal = [0.5 * math.sin(2 * math.pi * 1000 * i / rate)
                      for i in range(rate)]
            _write_stereo(path, signal, signal, rate)
            report = extract_time_frequency_cues(path)
        self.assertGreater(report["valid_frame_fraction"], 0.99)
        self.assertTrue(all(abs(row["cues"][2]["ild_db_left_over_right"]) < 1e-6
                            for row in report["frames"] if row["valid"]))
        self.assertTrue(all(abs(row["cues"][2]["ipd_rad"]) < 1e-6
                            for row in report["frames"] if row["valid"]
                            and row["cues"][2]["ipd_rad"] is not None))
        self.assertGreater(report["interframe_cross_spectral_coherence_by_frequency"]["1000.0"], 0.999)

    def test_silence_is_unsupported_not_zero_spatial_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "silence.wav"
            silence = [0.0] * 4096
            _write_stereo(path, silence, silence)
            report = extract_time_frequency_cues(path)
        self.assertEqual(report["valid_frame_count"], 0)
        self.assertEqual(report["valid_frame_fraction"], 0.0)
        self.assertTrue(all(value is None for value in
                            report["interframe_cross_spectral_coherence_by_frequency"].values()))
        self.assertTrue(all(not row["valid"] and row["cues"] == []
                            for row in report["frames"]))

    def test_phase_is_reported_as_circular_radians(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "phase.wav"
            rate = 24000
            left = [0.5 * math.sin(2 * math.pi * 1000 * i / rate)
                    for i in range(rate // 2)]
            right = [0.5 * math.sin(2 * math.pi * 1000 * i / rate + 0.7)
                     for i in range(rate // 2)]
            _write_stereo(path, left, right, rate)
            report = extract_time_frequency_cues(path)
        phases = [row["cues"][2]["ipd_rad"] for row in report["frames"]
                  if row["valid"] and row["cues"][2]["ipd_rad"] is not None]
        self.assertTrue(phases)
        self.assertTrue(all(-math.pi <= value <= math.pi for value in phases))
        self.assertGreater(report["interframe_cross_spectral_coherence_by_frequency"]["1000.0"], 0.99)

    def test_rejects_invalid_frame_geometry_and_nyquist_probes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "valid.wav"
            silence = [0.1] * 2048
            _write_stereo(path, silence, silence)
            with self.assertRaises(ValueError):
                extract_time_frequency_cues(path, frame_size=500)
            with self.assertRaises(ValueError):
                extract_time_frequency_cues(path, probe_frequencies_hz=(12000.0,))


if __name__ == "__main__":
    unittest.main()
