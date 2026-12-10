import unittest

import textkit


class AppTest(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(textkit.slug("Weekly Report"), "weekly-report")

    def test_title(self):
        self.assertEqual(textkit.title("weekly report"), "Weekly Report")
