"""Offline checks for the public playback report. No video service is contacted."""
import unittest
from report import validate


class Validate(unittest.TestCase):
    live = dict(service="twitch", key="example", tab=1, result="complete", width=1280,
                videoSamples=41, maxStall=0, maxInterval=1.3, progress=40, ended=False,
                leadProgress=10, liveSeconds=31, liveProgress=30, liveSignals=5,
                timeToSignal=2, liveFrameUpdates=14,
                frames=0, presented=19, labelSamples=0, indefiniteSamples=24,
                currentSamples=0, edgeUpdates=5, edgeAdvance=25, live=True)

    def test_live_signals(self):
        for changes in ({}, {"edgeUpdates": 0, "currentSamples": 12},
                        {"indefiniteSamples": 0, "labelSamples": 4}):
            self.assertEqual(validate([self.live | changes], "twitch"), {"twitch": 1})

    def test_inconclusive_stream(self):
        for changes in ({"indefiniteSamples": 0}, {"edgeUpdates": 0}, {"edgeAdvance": 90},
                        {"edgeAdvance": 0}, {"progress": 12}, {"maxStall": 5},
                        {"liveProgress": 24}, {"liveFrameUpdates": 0}, {"liveSignals": 0},
                        {"liveSeconds": 18}, {"timeToSignal": -1}, {"leadProgress": 35},
                        {"maxInterval": 4}, {"ended": True}, {"presented": 0}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate([self.live | changes], "twitch")

    def test_cold_start_and_batched_frames(self):
        row = self.live | {"playerAt": 44, "firstProgressAt": 48, "liveFrameUpdates": 2,
                           "presented": 0, "decoded": 1217, "frameIncreases": 862}
        self.assertEqual(validate([row], "twitch"), {"twitch": 1})
        for changes in ({"firstProgressAt": -1}, {"firstProgressAt": 30},
                        {"liveFrameUpdates": 1}, {"frameIncreases": 1}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate([row | changes], "twitch")

    def test_duplicate_switched_tab_or_wrong_scope(self):
        for rows in ([self.live, self.live], [self.live, self.live | {"tab": 3, "key": "other"}]):
            with self.assertRaises(ValueError):
                validate(rows)
        with self.assertRaises(ValueError):
            validate([self.live], "youtube")

    def test_clip_and_incomplete_results(self):
        clip = self.live | {"service": "youtube", "ended": True, "duration": 40.1, "live": False}
        self.assertEqual(validate([clip], "youtube"), {"youtube": 1})
        with self.assertRaises(ValueError):
            validate([clip | {"ended": False}])
        for state in ("ad", "verification", "stalled", "warning", "unconfirmedLive", "noFrames"):
            self.assertEqual(validate([self.live | {"result": state}], "twitch"), {"twitch": 0})


if __name__ == "__main__":
    unittest.main()
