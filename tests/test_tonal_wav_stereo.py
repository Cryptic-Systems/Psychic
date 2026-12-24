"""Regression test: Tonal PSD must not cancel anti-phase stereo channels."""
from __future__ import annotations

import json
import math
import os
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path


class TonalStereoWavBridgeTests(unittest.TestCase):
    @unittest.skipUnless(
        os.environ.get("PSYCHIC_TONAL_WAV_BRIDGE"),
        "Tonal WAV diagnostic is supplied by the CMake research target",
    )
    def test_antiphase_stereo_tone_survives_channel_power_averaging(self):
        bridge = os.environ["PSYCHIC_TONAL_WAV_BRIDGE"]
        sample_rate = 24000
        frame_count = 16384
        frequency = 1000.0
        amplitude = 0.4

        with tempfile.TemporaryDirectory(prefix="psychic-tonal-stereo-") as directory:
            wav_path = Path(directory) / "antiphase.wav"
            with wave.open(str(wav_path), "wb") as output:
                output.setnchannels(2)
                output.setsampwidth(2)
                output.setframerate(sample_rate)
                frames = bytearray()
                for index in range(frame_count):
                    phase = 2.0 * math.pi * frequency * index / sample_rate
                    sample = (
                        amplitude * math.sin(phase)
                        + 0.2 * math.sin(2.0 * phase)
                        + 0.1 * math.sin(3.0 * phase)
                    )
                    left = max(-32768, min(32767, round(sample * 32767)))
                    right = -left
                    frames.extend(struct.pack("<hh", left, right))
                output.writeframes(frames)

            completed = subprocess.run(
                [bridge, str(wav_path)],
                check=True,
                capture_output=True,
                text=True,
            )
            report = json.loads(completed.stdout)

        self.assertEqual(report["sample_rate_hz"], sample_rate)
        self.assertEqual(report["fft_size"], 8192)
        matching = [
            band for band in report["bands"]
            if band["status"] == "valid"
            and abs(band["peak_frequency_hz"] - frequency) <= 6.0
        ]
        self.assertTrue(
            matching,
            "anti-phase stereo tone vanished before Tonal PSD extraction",
        )
        # This is a cancellation regression, not a calibrated prominence test.
        # A positive local peak is sufficient; prominence depends on Bark-band
        # neighbourhood and FFT resolution and is not calibrated to 10 dB.
        self.assertGreater(max(item["peak_prominence_db"] for item in matching), 0.0)
        harmonicity = report["harmonicity"]
        self.assertEqual(harmonicity["status"], "valid")
        self.assertGreaterEqual(harmonicity["matched_harmonic_count"], 3)
        self.assertAlmostEqual(
            harmonicity["candidate_fundamental_hz"], frequency, delta=6.0
        )


if __name__ == "__main__":
    unittest.main()
