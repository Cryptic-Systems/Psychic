import struct
import tempfile
import unittest
import wave
from pathlib import Path

from .envelope_counterfactual import (
    PROFILES, apply_envelope_counterfactual, _gain,
)


class EnvelopeCounterfactualTests(unittest.TestCase):
    def _write_stereo(self, path: Path):
        frames = [(12000, 6000), (10000, -5000), (-8000, 4000), (6000, 3000)]
        with wave.open(str(path), "wb") as writer:
            writer.setnchannels(2)
            writer.setsampwidth(2)
            writer.setframerate(12000)
            writer.writeframes(b"".join(struct.pack("<hh", *frame) for frame in frames))
        return frames

    def _read_stereo(self, path: Path):
        with wave.open(str(path), "rb") as reader:
            raw = reader.readframes(reader.getnframes())
        values = struct.unpack("<" + "h" * (len(raw) // 2), raw)
        return list(zip(values[::2], values[1::2]))

    def test_profiles_are_explicit_and_bounded(self):
        self.assertEqual(PROFILES, ("flat", "mild_decay", "moderate_decay", "front_decay", "strong_decay", "late_ramp"))
        for profile in PROFILES:
            gains = [_gain(profile, i / 100) for i in range(101)]
            self.assertTrue(all(0.0 <= gain <= 1.0 for gain in gains))
        decay_profiles = ("mild_decay", "moderate_decay", "front_decay", "strong_decay")
        terminal_gains = [_gain(profile, 1.0) for profile in decay_profiles]
        self.assertEqual(terminal_gains, sorted(terminal_gains, reverse=True))
        with self.assertRaises(ValueError):
            _gain("unknown", 0.5)

    def test_flat_profile_is_sample_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "source.wav", root / "flat.wav"
            original = self._write_stereo(source)
            apply_envelope_counterfactual(source, output, "flat")
            self.assertEqual(self._read_stereo(output), original)

    def test_shared_gain_preserves_stereo_ratio_approximately(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "source.wav", root / "decay.wav"
            self._write_stereo(source)
            apply_envelope_counterfactual(source, output, "front_decay")
            before, after = self._read_stereo(source), self._read_stereo(output)
            for (left_a, right_a), (left_b, right_b) in zip(before, after):
                if abs(left_b) > 1000 and abs(right_b) > 1000:
                    self.assertAlmostEqual(
                        left_a / right_a, left_b / right_b, delta=0.01
                    )
            self.assertLess(abs(after[-1][0]), abs(before[-1][0]))

    def test_late_ramp_removes_initial_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output = root / "source.wav", root / "late.wav"
            self._write_stereo(source)
            apply_envelope_counterfactual(source, output, "late_ramp")
            before, after = self._read_stereo(source), self._read_stereo(output)
            self.assertEqual(after[0], (0, 0))
            self.assertEqual(after[-1], before[-1])


if __name__ == "__main__":
    unittest.main()
