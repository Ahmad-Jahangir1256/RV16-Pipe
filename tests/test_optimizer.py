import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from rv16.optimizer import optimize
from ui.server import SimRequest, optimize_program

ROOT = Path(__file__).resolve().parents[1]
DEMO = (ROOT / 'demo/common.asm').read_text()


class OptimizerTests(unittest.TestCase):
    def test_api(self):
        data = optimize_program(SimRequest(source=DEMO))
        self.assertEqual((data['before'], data['after']), (26, 11))
        self.assertTrue(data['target_met'])
        self.assertIn('x5, x5, 24', data['source'])

    def test_benchmarks(self):
        changed = {}
        for path in (ROOT / 'programs').glob('*.asm'):
            code = path.read_text()
            data = optimize(code)
            if data['changed']:
                changed[path.name.split('_')[0]] = (data['before'], data['after'])
            else:
                self.assertEqual(code, data['source'])
        self.assertEqual(changed, {'T1': (17, 14), 'T3': (61, 36), 'T8a': (114, 101)})

    def test_immediate_limit(self):
        code = DEMO.replace('x1, x0, 4', 'x1, x0, 7')
        self.assertEqual(optimize(code)['source'], code)
        partial = optimize(DEMO.replace('x1, x0, 4', 'x1, x0, 6'))
        self.assertIn('x5, x5, 18', partial['source'])

    def test_cannot_improve_halt(self):
        self.assertFalse(optimize('HALT')['changed'])

    def test_bad_candidate_blocked(self):
        for invalid in ['HALT', 'ADDI x2,x0,24\nADDI x5,x0,24\nHALT']:
            with patch('rv16.optimizer._rewrite', return_value=(invalid, ['test'])):
                self.assertEqual(optimize(DEMO)['source'], DEMO)

    def test_invalid_input(self):
        for text in ['INVALID x2', 'again: J again']:
            with self.assertRaises(HTTPException) as exc:
                optimize_program(SimRequest(source=text))
            self.assertEqual(exc.exception.status_code, 400)

    def test_observable_outputs(self):
        text = 'LI x6,0xFFF\nADDI x1,x0,3\nSW x1,0(x6)\nADDI x1,x0,4\nSW x1,0(x6)\nHALT'
        with patch('rv16.optimizer._rewrite', return_value=(text.replace('SW x1,0(x6)', '', 1), ['test'])):
            self.assertFalse(optimize(text)['changed'])
