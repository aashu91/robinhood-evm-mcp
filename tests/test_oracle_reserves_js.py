# tests/test_oracle_reserves_js.py
# Verifies the frontend Trust Bank reserves math and Chainlink decimal normalization.

import os
import subprocess
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

JS_CHECK = r"""
const assert = require('assert');
const m = require('./js/oracle_reserves.js');
assert.strictEqual(m.scaleOraclePrice(359694000000, 8), 3596.94);
assert.strictEqual(m.scaleOraclePrice(4100000000, 8), 41);
assert.strictEqual(m.oracleSourceLabel(1), 'Chainlink');
assert.strictEqual(m.oracleSourceLabel(2), 'Pyth');
const v = m.computeReserveValuation(100, 25.5, 3596.94, 41);
assert.strictEqual(v.goldUsd, 359694);
assert.strictEqual(v.silverUsd, 1045.5);
assert.strictEqual(v.totalUsd, 360739.5);
assert.strictEqual(m.formatUsd(v.totalUsd), '$360,739.50');
"""


class TestFrontendReservesMath(unittest.TestCase):
    def test_js_reserves_math(self):
        try:
            result = subprocess.run(
                ["node", "-e", JS_CHECK],
                cwd=ROOT_DIR,
                capture_output=True,
                text=True,
                timeout=30
            )
        except FileNotFoundError:
            self.skipTest("Node.js is not available")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
