import tempfile
import unittest
from pathlib import Path

from prototype import command, detect, episode, model, observed_level, sample, run_hydraulics


class PilotTests(unittest.TestCase):
    def test_official_model_and_external_control(self):
        w = model()
        self.assertEqual(len(w.junction_name_list), 388)
        self.assertEqual(len(w.tank_name_list), 7)
        self.assertNotIn('control 3', dict(w.controls()))
        self.assertNotIn('control 4', dict(w.controls()))
        _, r = run_hydraulics([(0, True)])
        self.assertGreater(sample(r, 0)['T1_m'], 0)

    def test_attacks_and_controller_separation(self):
        self.assertEqual(observed_level('bias', 10, 2.0), 5.0)
        self.assertIsNone(observed_level('missing', 10, 2.0))
        self.assertEqual(observed_level('clean', 10, 2.0), 2.0)
        self.assertEqual(detect(5.0, 2.0, 10, 'bias'), (True, 'rate'))
        self.assertFalse(command('original', None, True, None, False))
        self.assertTrue(command('fixed_on_alarm', None, True, None, False))

    def test_closed_loop_bias_changes_physics(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            baseline = episode('original', 'bias', out)
            fixed = episode('fixed_on_alarm', 'bias', out)
            self.assertGreater(baseline['T1_limit_violation_m_hours'], 0)
            self.assertEqual(fixed['T1_limit_violation_m_hours'], 0)
            self.assertGreater(fixed['PU2_commanded_on_hours'], baseline['PU2_commanded_on_hours'])
            self.assertEqual(fixed['first_alarm_hour'], 10)


if __name__ == '__main__':
    unittest.main()
