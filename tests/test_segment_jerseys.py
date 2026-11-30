import os
import sys
import unittest

# Keep test runners consistent regardless of how they resolve imports.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import zwift_offline as zo
import segment_result_pb2


NOW = 10 ** 12


class SegmentJerseyTests(unittest.TestCase):
    def setUp(self):
        self.real_leaderboards = zo.ALL_TIME_LEADERBOARDS
        self.real_world_time = zo.world_time
        zo.ALL_TIME_LEADERBOARDS = True
        zo.world_time = lambda: NOW

    def tearDown(self):
        zo.ALL_TIME_LEADERBOARDS = self.real_leaderboards
        zo.world_time = self.real_world_time
        zo.online.clear()

    def add(self, player_id, world_time):
        results = segment_result_pb2.SegmentResults()
        zo.add_segment_results(results, [{'player_id': player_id, 'world_time': world_time}])
        return results.segment_results[0]

    def test_active_rider_does_not_take_the_jersey(self):
        zo.online[42] = object()

        result = self.add(42, NOW - 1)

        self.assertEqual(42 + 100000, result.player_id)
        self.assertEqual(NOW - 1, result.world_time)

    def test_old_result_keeps_jersey_offset_and_fresh_timestamp(self):
        result = self.add(7, NOW - 2 * 60 * 60 * 1000)

        self.assertEqual(7 + 100000, result.player_id)
        self.assertEqual(NOW, result.world_time)

    def test_recent_result_untouched(self):
        result = self.add(7, NOW - 1)

        self.assertEqual(7, result.player_id)
        self.assertEqual(NOW - 1, result.world_time)


if __name__ == "__main__":
    unittest.main()
