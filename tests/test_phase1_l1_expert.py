import csv
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from phase1_l1_expert_materials import CLASSES, FIELDS, forms, preserve, select


class ExpertMaterialTests(unittest.TestCase):
    def test_targeted_selection_balances_classes_and_preserves_flags(self):
        items = [dict(id=f'{label}-{i}', label=label) for label in CLASSES for i in range(8)]
        flagged = {items[1]['id'], items[2]['id']}
        chosen = select(items, flagged, quota=3)
        self.assertEqual(chosen, select(list(reversed(items)), flagged, quota=3))
        self.assertEqual(Counter(row['label'] for row in chosen), {label: 3 for label in CLASSES})
        self.assertTrue(flagged <= {row['id'] for row in chosen})
        with self.assertRaises(ValueError):
            select(items, flagged, quota=1)
        with self.assertRaises(ValueError):
            select(items, {'foreign'}, quota=3)
        with self.assertRaises(ValueError):
            select(items + [items[0]], flagged, quota=3)

    def test_resume_preserves_human_edits_and_requires_complete_consistent_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'annotations.csv'
            with path.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerow(dict(audit_id='A001'))
            self.assertEqual(forms(path, ['A001'])[0]['status'], 'PENDING')
            with path.open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerow(dict(audit_id='A001', diagnosis='indeterminate', plausible_causes='',
                                     confidence='2', well_posed='uncertain', rationale='Synthetic test only'))
            annotated = path.read_bytes()
            preserve(path, annotated)
            self.assertEqual(forms(path, ['A001'])[0]['status'], 'COMPLETE')
            with self.assertRaises(ValueError):
                preserve(path, b'blank replacement')
            self.assertEqual(path.read_bytes(), annotated)
            with self.assertRaises(ValueError):
                forms(path, ['foreign'])

    def test_truncated_and_overlong_csv_rows_fail_safely(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'annotations.csv'
            for row in ('A001\n', 'A001,,,,,,unexpected\n'):
                path.write_text(','.join(FIELDS) + '\n' + row)
                with self.assertRaisesRegex(ValueError, 'exactly six text fields'):
                    forms(path, ['A001'])


if __name__ == '__main__':
    unittest.main()
