"""Synthetic evaluator fixtures; no inference or participant data."""
import tempfile
import unittest
from pathlib import Path
from tools.cabin_benchmark import counts, read_labels, summarize, wholebody_observation


def person(center):
    points = [[center, 50] for _ in range(133)]
    scores = [1.] * 133
    return points,scores


class CabinBenchmarkTests(unittest.TestCase):
    def test_wholebody_grouping_and_calibration(self):
        a,sa=person(25)
        b,sb=person(75)
        self.assertEqual(wholebody_observation([a,b],[sa,sb],100,100,"right"),
                         counts(["driver","driver","instructor","instructor"]))
        sb[112:133]=[0.]*21
        self.assertEqual(wholebody_observation([a,b],[sa,sb],100,100,"right"),
                         counts(["driver","instructor","instructor"]))

    def test_unseparated_seats_and_wrong_layout(self):
        a,sa=person(49)
        b,sb=person(51)
        self.assertEqual(wholebody_observation([a,b],[sa,sb],100,100,"left"),
                         counts(["uncertain"]*4))
        with self.assertRaises(ValueError):
            wholebody_observation([a[:17]],[sa[:17]],100,100,"left")

    def test_missing_and_uncertain_count_against_denominator(self):
        rows=[{"pred":counts(["driver","instructor"]),"truth":(1,1),"ms":10},
              {"pred":counts(["uncertain"]),"truth":(1,0),"ms":20},
              {"pred":None,"truth":(0,0),"ms":1}]
        r=summarize(rows)
        self.assertEqual(r["exact_visible_count"],{"correct":2,"denominator":3})
        self.assertEqual(r["exact_seat_counts"],{"correct":1,"denominator":3})
        self.assertEqual(r["unavailable_frames"],1)

    def test_labels_require_unique_local_frames_and_increasing_time(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"a.jpg").write_bytes(b"fixture")
            labels=p/"labels.csv"
            header="frame,timestamp_ms,driver_hands,instructor_hands\n"
            labels.write_text(header+"a.jpg,0,1,0\n")
            self.assertEqual(len(read_labels(labels)),1)
            for invalid in ("a.jpg,0,1,0\na.jpg,2,0,0\n","../a.jpg,1,1,0\n","a.jpg,1,3,0\n"):
                labels.write_text(header+invalid)
                with self.assertRaises(ValueError):
                    read_labels(labels)


if __name__ == "__main__":
    unittest.main()
