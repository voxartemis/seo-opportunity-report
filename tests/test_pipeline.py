import json
import math
import subprocess
import sys
import tempfile
import unittest
from datetime import time, timedelta
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from openpyxl import load_workbook

from main import main
from reportkit.core import (ReportError, aggregate, build_report, load_profile,
                            normalize_key, normalize_table, parse_value, read_table)
from reportkit.excel import export_report

ROOT = Path(__file__).resolve().parents[1]


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.analytics = load_profile(ROOT / 'profiles/analytics.json')
        self.generic = load_profile(ROOT / 'profiles/reconciliation.json')

    def analytics_report(self):
        return build_report(ROOT / 'examples/analytics/left.csv', ROOT / 'examples/analytics/right.csv', self.analytics)

    def test_numeric_duration_is_seconds(self):
        self.assertEqual(parse_value(30, 'duration'), 30)
        self.assertEqual(parse_value('30', 'duration'), 30)
        self.assertEqual(parse_value('00:00:30', 'duration'), 30)
        self.assertEqual(parse_value(time(0, 0, 30), 'duration'), 30)
        self.assertEqual(parse_value(timedelta(seconds=30), 'duration'), 30)
        self.assertEqual(parse_value('00:01:02,5', 'duration'), 62.5)

    def test_bad_duration_rejected(self):
        for value in ['00:99:00', 'n/a', -1, float('inf')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_value(value, 'duration')

    def test_explicit_percentage_and_fraction(self):
        for value in ['25%', '25,0 %', '0,25', .25]:
            self.assertAlmostEqual(parse_value(value, 'rate'), .25)
        for value in [25, '25', '101%', '-1%', float('nan')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_value(value, 'rate')

    def test_localized_numbers(self):
        self.assertEqual(parse_value('1\u202f250,50', 'number'), 1250.5)
        self.assertEqual(parse_value('1 250', 'count'), 1250)
        for value in [True, '1,5', -2]:
            with self.assertRaises(ValueError):
                parse_value(value, 'count')

    def test_shared_key_normalization_preserves_semantics(self):
        self.assertEqual(normalize_key('  ДЕМО\u00a0  Насос '), 'демо насос')
        self.assertEqual(normalize_key('ＡＢＣ'), 'abc')
        self.assertNotEqual(normalize_key('AB-12'), normalize_key('AB12'))

    def test_synthetic_analytics_end_to_end(self):
        tables = self.analytics_report()
        self.assertEqual(set(tables['Matched'].key), {'демо генератор', 'демо насос'})
        self.assertEqual(len(tables['Left_clean']), 4)
        self.assertEqual(len(tables['Right_clean']), 3)
        self.assertEqual(len(tables['Issues']), 3)
        grouped = tables['Left_grouped'].set_index('key')
        self.assertAlmostEqual(grouped.loc['демо генератор', 'bounce_rate'], 10.9 / 101)
        self.assertEqual(grouped.loc['демо генератор', 'segment'], 'High engagement')
        self.assertEqual(grouped.loc['демо насос', 'segment'], 'Low engagement')
        self.assertEqual(grouped.loc['только реклама', 'time_on_site'], 30)

    def test_reconciliation_without_analytics_columns(self):
        tables = build_report(ROOT / 'examples/reconciliation/left.csv', ROOT / 'examples/reconciliation/right.csv', self.generic)
        matched = tables['Matched'].set_index('key')
        self.assertEqual(matched.loc['demo-a', 'amount_delta'], 0)
        self.assertEqual(matched.loc['demo-b', 'quantity_delta'], 1)
        self.assertEqual(matched.loc['demo-b', 'amount_delta'], 100)
        self.assertEqual(list(tables['Only_left'].key), ['demo-left'])
        self.assertEqual(list(tables['Only_right'].key), ['demo-right'])
        self.assertNotIn('segment', tables['Left_grouped'])

    def test_zero_weight_does_not_invent_a_mean(self):
        data = pd.DataFrame([{'key':'x','visits':0,'visitor_rows_sum':0,'bounce_rate':.5,'page_depth':2,'time_on_site':30}])
        result = aggregate(data, self.analytics)
        self.assertTrue(math.isnan(result.iloc[0].bounce_rate))
        self.assertEqual(result.iloc[0].segment, 'Unclassified')

    def test_blank_and_rejected_rows_are_accounted_separately(self):
        raw = pd.DataFrame([{'source_row':2,'key':'a','quantity':'bad','amount':100}, {'source_row':3,'key':'','quantity':'','amount':''}, {'source_row':4,'key':'b','quantity':1,'amount':5}])
        clean, issues = normalize_table(raw, self.generic, 'left')
        self.assertEqual(list(clean.key), ['b'])
        self.assertEqual(issues[0]['source_row'], 2)
        self.assertEqual(len(issues), 1)

    def test_bom_semicolon_csv(self):
        path = self.path / 'test.csv'
        path.write_text('Артикул;Количество;Сумма\nx;2;"1 000,5"\n', encoding='utf-8-sig')
        raw = read_table(path, self.generic['left'])
        clean, issues = normalize_table(raw, self.generic, 'left')
        self.assertEqual(clean.iloc[0].amount, 1000.5)
        self.assertEqual(issues, [])

    def test_comma_and_tab_csv(self):
        for delimiter in [',', '\t']:
            path = self.path / 'test.csv'
            path.write_text(delimiter.join(['item','quantity','amount'])+'\n'+delimiter.join(['x','2','100'])+'\n')
            self.assertEqual(len(read_table(path, self.generic['left'])), 1)

    def test_xlsx_with_and_without_service_rows(self):
        for offset in [0, 4]:
            path = self.path / 'test.xlsx'
            pd.DataFrame({'Артикул':['x'], 'Количество':[2], 'Сумма':[100]}).to_excel(path, startrow=offset, index=False)
            result = read_table(path, self.generic['left'])
            self.assertEqual(result.iloc[0].source_row, offset + 2)
            self.assertEqual(result.iloc[0]['key'], 'x')

    def test_missing_and_duplicate_headers_are_explained(self):
        path = self.path / 'test.csv'
        path.write_text('item,quantity\nx,1\n')
        with self.assertRaisesRegex(ReportError, 'amount'):
            read_table(path, self.generic['left'])
        path.write_text('item,quantity,amount,amount\nx,1,1,1\n')
        with self.assertRaisesRegex(ReportError, 'ambiguous'):
            read_table(path, self.generic['left'])

    def test_empty_and_unsupported_input(self):
        path = self.path / 'empty.csv'; path.write_text('')
        with self.assertRaisesRegex(ReportError, 'empty'):
            read_table(path, self.generic['left'])
        path = self.path / 'fake.xls'; path.write_text('x')
        with self.assertRaisesRegex(ReportError, 'Supported'):
            read_table(path, self.generic['left'])

    def test_all_invalid_still_generates_an_explainable_report(self):
        path = self.path / 'invalid.csv'; path.write_text('item,quantity,amount\nx,bad,10\n')
        tables = build_report(path, path, self.generic)
        self.assertEqual(len(tables['Matched']), 0)
        self.assertEqual(len(tables['Issues']), 2)
        output = self.path / 'out.xlsx'; export_report(tables, output)
        self.assertTrue(output.exists())

    def test_export_has_filters_freeze_and_literal_formula_strings(self):
        output = self.path / 'out.xlsx'
        export_report({'Example':pd.DataFrame({'key':['=1+1','+cmd','@demo'], 'value':[1,2,3]})}, output)
        workbook = load_workbook(output)
        sheet = workbook['Example']
        self.assertEqual(sheet.freeze_panes, 'A2')
        self.assertEqual(sheet.auto_filter.ref, 'A1:B4')
        self.assertEqual(sheet['A2'].value, '=1+1')
        self.assertEqual(sheet['A2'].data_type, 's')
        workbook.close()

    def test_failed_export_preserves_existing_output(self):
        output = self.path / 'out.xlsx'; output.write_bytes(b'old report')
        with patch.object(pd.DataFrame, 'to_excel', side_effect=RuntimeError('test failure')):
            with self.assertRaises(Exception):
                export_report({'Data':pd.DataFrame({'a':[1]})}, output)
        self.assertEqual(output.read_bytes(), b'old report')
        self.assertEqual(len(list(self.path.glob('*.xlsx'))), 1)

    def test_output_cannot_overwrite_input(self):
        path = self.path / 'source.xlsx'; path.write_bytes(b'do not change')
        self.assertEqual(main(['--left',str(path),'--right',str(path),'--output',str(path)]), 1)
        self.assertEqual(path.read_bytes(), b'do not change')

    def test_profile_validation_and_custom_thresholds(self):
        profile = self.analytics
        profile['segments'][0]['all'][0][2] = 1000
        path = self.path / 'profile.json'; path.write_text(json.dumps(profile))
        parsed = load_profile(path)
        tables = build_report(ROOT / 'examples/analytics/left.csv', ROOT / 'examples/analytics/right.csv', parsed)
        self.assertNotIn('High engagement', tables['Left_grouped'].segment.tolist())
        profile['metrics']['visits']['aggregate'] = 'mystery'; path.write_text(json.dumps(profile))
        with self.assertRaisesRegex(ReportError, 'aggregation'):
            load_profile(path)

    def test_legacy_cli_flags(self):
        result = subprocess.run([sys.executable,str(ROOT/'main.py'),'--direct',str(ROOT/'examples/analytics/left.csv'),'--organic',str(ROOT/'examples/analytics/right.csv'),'--output',str(self.path/'report.xlsx')],capture_output=True,text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('matched_keys: 2', result.stdout)

    def test_invalid_cli_is_actionable_without_traceback(self):
        result = subprocess.run([sys.executable,str(ROOT/'main.py'),'--left','missing.csv','--right','missing.csv'],capture_output=True,text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('File not found', result.stderr)
        self.assertNotIn('Traceback', result.stderr)


if __name__ == '__main__':
    unittest.main()
