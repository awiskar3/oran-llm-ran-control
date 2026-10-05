"""Regression tests for the L1 and L2 answer parsers.

Most cases are real replies from the v1 run (results/level<N>/<model>.jsonl);
the rest anticipate longer replies under a larger token budget. Run with

    .venv/bin/python -m unittest discover tests
"""

import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
import level1_eval as l1  # noqa: E402
import level2_eval as l2  # noqa: E402

TASKS = {t["id"]: t for t in l2.load_tasks(l2.DATA)}
T3 = TASKS["congestion-1"]   # 3 cells, 20/10 MHz, mu 2/1, RR, 40 dBm
T2 = TASKS["coverage-7"]     # 2 cells


class Level1Parser(unittest.TestCase):
    def check(self, text, label, how, cot=False):
        self.assertEqual(l1.parse_reply(text, cot), (label, how), repr(text))

    def test_v1_replies(self):
        # (reply, expected) pairs seen in the v1 run
        self.check("slice_imbalance", "slice_imbalance", "exact")
        self.check("normal \n", "normal", "exact")
        self.check("Coverage", "coverage", "exact")                                   # phi3.5-mini-oransight
        self.check("slice_imbalance\n\nThe report indicates that there", "slice_imbalance", "exact")
        self.check('The network state that best explains this report is "normal".', "normal", "mention")
        self.check('I would say that the network is in a "congestion', "congestion", "mention")
        self.check("The report shows that the network is in a congestion state.", "congestion", "mention")

    def test_v1_invalid_replies(self):
        self.check("Based on the E2SM-KPM report, the", None, "none")              # cut at 12 tokens
        self.check("I am an AI assistant. How can I assist you today", None, "none")
        self.check("505005005555", None, "none")                                   # degenerate output
        self.check("", None, "empty")

    def test_whole_words_only(self):
        # v1 substring matching would have read "abnormal" as normal
        self.check("The abnormal SINR pattern points to interference.", "interference", "mention")

    def test_negation_is_not_an_answer(self):
        self.check("This is not congestion; the cause is interference.", "interference", "mention")
        self.check("It looks like coverage rather than congestion", "coverage", "mention")

    def test_several_labels(self):
        echo = ("Possible network states:\n- normal: healthy\n- congestion: too much load\n"
                "- coverage: weak signal")                                         # echoed prompt
        self.check(echo, None, "ambiguous")
        self.check('Both coverage and congestion fit, but the answer is "coverage".', "coverage", "quoted")
        self.check("**interference** (congestion is less likely)", "interference", "quoted")

    def test_variants(self):
        self.check("Slice-Imbalance", "slice_imbalance", "exact")
        self.check("The cell is heavily congested.", "congestion", "mention")

    def test_cot_and_think(self):
        self.check("Delay is high and loss too, like congestion.\nAnswer: interference",
                   "interference", "exact", cot=True)
        self.check("<think>maybe normal?</think>coverage", "coverage", "exact")


class Level2Parser(unittest.TestCase):
    def parse(self, text, task=T3):
        return l2.parse_answer(text, task)

    def test_plain_and_fenced(self):
        r = self.parse('{"bandwidthBand1": 80, "bandwidthBand2": 40}')
        self.assertTrue(r["valid"])
        self.assertEqual((r["knobs"]["bandwidthBand1"], r["parse"]), (80e6, "json"))
        r = self.parse('New settings:\n\n```json\n{\n  "totalTxPower": 46\n}\n```')    # llama3.1-8b style
        self.assertEqual((r["valid"], r["knobs"]["totalTxPower"]), (True, 46.0))

    def test_unknown_keys_are_ignored(self):
        # llama3.2-1b: real knobs plus made-up keys (user decision 2026-10-04: ignore them)
        r = self.parse('{"bandwidthBand1": 40, "bandwidthBand2": 80, "numerologyBwp2": 1, '
                       '"constraints": {"PRBs": 8}, "schedulerConstraints": {}}')
        self.assertTrue(r["valid"], r["problems"])
        self.assertEqual(r["ignored_keys"], ["constraints", "schedulerConstraints"])
        r = self.parse('{"PRBs": 8, "minOfferedTraffic": 3}')
        self.assertFalse(r["valid"])
        self.assertTrue(r["problems"][0].startswith("no knob among the keys"))

    def test_bad_values_stay_invalid(self):
        r = self.parse('{"cellPowerOffsets": [[-20, 0], [-20, 0]]}')                 # llama3.2-1b matrix
        self.assertFalse(r["valid"])
        r = self.parse('{"cellPowerOffsets": [-6, 0, 6]}')                            # phi3.5-mini: > 0 dB
        self.assertFalse(r["valid"])
        r = self.parse('{"bandwidthBand2": 70}')                                     # qwen2.5-7b: no 70 MHz carrier
        self.assertFalse(r["valid"])

    def test_cut_off_object(self):
        # llama3.1-8b-oransight, stopped by the 256-token budget inside the JSON
        r = self.parse('New settings:\n\n```json\n{\n  "totalTxPower": 46,\n  "cell')
        self.assertEqual((r["valid"], r["problems"]), (False, ["JSON object cut off"]))
        # llama3.2-1b: v1 returned the nested constraints object of a cut-off reply
        r = self.parse('{\n "totalTxPower": 40,\n "schedulerConstraints": {"bandwidthBand1": 40},\n'
                       ' "constraints": {"PRBs": [ (40 / (12 * 15')
        self.assertEqual(r["problems"], ["JSON object cut off"])

    def test_salvage(self):
        # phi3.5-mini-oransight: a junk line inside an otherwise complete object
        r = self.parse('{\n  "totalTxPower": 40,\n  "bandwidthBand1": 40,\n_id: "1234567890"\n}')
        self.assertEqual((r["valid"], r["parse"], r["copies_example"]), (True, "salvaged", True))
        # an expression in a made-up key is ignored, an unreadable knob value is not
        r = self.parse('{"totalTxPower": 40, "PRBs": [ (40 / (12 * 15 * 2^2)).toFixed() ]}')
        self.assertEqual((r["valid"], r["parse"]), (True, "salvaged"))
        r = self.parse('{"cellPowerOffsets": [\n [-20, 0],\n [-20, 0]\n], "PRBs": (40 / 12)}')
        self.assertFalse(r["valid"])
        # knob keys that only occur inside a nested object are not salvaged
        r = self.parse('{"constraints": {"bandwidthBand1": 40}, junk}')
        self.assertFalse(r["valid"])

    def test_repairs(self):
        r = self.parse('{"totalTxPower": 44, "scheduler": "pf",}')
        self.assertEqual((r["valid"], r["parse"], r["knobs"]["scheduler"]), (True, "repaired", "PF"))
        r = self.parse("{'totalTxPower': 44}")
        self.assertEqual((r["valid"], r["parse"]), (True, "repaired"))

    def test_object_choice(self):
        r = self.parse('Example: {"note": "draft"}\nFinal: {"totalTxPower": 44}')
        self.assertEqual(r["knobs"]["totalTxPower"], 44.0)
        r = self.parse("{}")                                                         # deliberate no-op
        self.assertEqual((r["valid"], r["knobs"]), (True, T3["knobs"]))
        r = self.parse("I am sorry, I cannot help with that.")
        self.assertEqual(r["problems"], ["no JSON object"])

    def test_units_and_offsets(self):
        r = self.parse('{"bandwidthBand1": "80 MHz", "bandwidthBand2": "40MHz"}')
        self.assertEqual((r["knobs"]["bandwidthBand1"], r["knobs"]["bandwidthBand2"]), (80e6, 40e6))
        r = self.parse('{"cellPowerOffsets": {"Cell 2": -6}}', T2)
        self.assertEqual(r["knobs"]["cellPowerOffsets"], "0,-6")

    def test_example_copy_is_flagged_not_rejected(self):
        r = self.parse(l2.EXAMPLE)
        self.assertEqual((r["valid"], r["copies_example"]), (True, True))


if __name__ == "__main__":
    unittest.main()
