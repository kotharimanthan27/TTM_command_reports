import os
import tempfile
import unittest

from generate_index import generate_index


class GenerateIndexTest(unittest.TestCase):
    def test_file_links_are_url_encoded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with open('example report.html', 'w', encoding='utf-8') as f:
                    f.write('ok')
                with open('workbook.xlsx', 'w', encoding='utf-8') as f:
                    f.write('ok')

                generate_index()

                with open('index.html', 'r', encoding='utf-8') as f:
                    content = f.read()

                self.assertIn('href="example%20report.html"', content)
                self.assertNotIn('href="example report.html"', content)
                self.assertIn('href="workbook.xlsx"', content)
            finally:
                os.chdir(old_cwd)

    def test_nested_folders_reports(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                prod_mini_dir = os.path.join('Prod', 'Mini')
                os.makedirs(prod_mini_dir)
                with open(os.path.join(prod_mini_dir, 'sample mini.html'), 'w', encoding='utf-8') as f:
                    f.write('ok')
                with open(os.path.join(prod_mini_dir, 'sample mini.xlsx'), 'w', encoding='utf-8') as f:
                    f.write('ok')

                generate_index()

                with open('index.html', 'r', encoding='utf-8') as f:
                    content = f.read()

                self.assertIn('href="Prod/Mini/sample%20mini.html"', content)
                self.assertIn('href="Prod/Mini/sample%20mini.xlsx"', content)
                self.assertIn('Prod &bull; Mini', content)
                self.assertIn('Mini', content)
            finally:
                os.chdir(old_cwd)

    def test_extracts_legacy_and_modern_report_stats(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                with open('legacy_report.html', 'w', encoding='utf-8') as f:
                    f.write(
                        '<div class="summary">'
                        '<span class="pass-badge">Passed: 76</span>'
                        '<span class="fail-badge">Failed: 9</span>'
                        '<span class="na-badge">N/A: 0</span>'
                        '<span>Total: 85</span></div>'
                    )
                with open('modern_report.html', 'w', encoding='utf-8') as f:
                    f.write(
                        '<section class="cards">'
                        '<article class="card"><span class="card-label">Total executed</span><div class="card-value">50</div></article>'
                        '<article class="card pass"><span class="card-label">Passed</span><div class="card-value">50</div></article>'
                        '<article class="card fail"><span class="card-label">Failed</span><div class="card-value">0</div></article>'
                        '</section>'
                    )

                generate_index()

                with open('index.html', 'r', encoding='utf-8') as f:
                    content = f.read()

                self.assertIn('76 Pass', content)
                self.assertIn('9 Fail', content)
                self.assertIn('89%', content)
                self.assertIn('50 Pass', content)
                self.assertIn('100%', content)
                self.assertIn('Has Failures (1)', content)
                self.assertIn('100% Passed (1)', content)
            finally:
                os.chdir(old_cwd)


if __name__ == '__main__':
    unittest.main()
