import io, json, unittest
from unittest.mock import patch
from xml.etree import ElementTree
from generate_fireplace import fetch, parse_links, render


class FireplaceTests(unittest.TestCase):
    @patch('generate_fireplace.urlopen')
    def test_fetch(self, api):
        stats = dict(totalCommitContributions=15, totalPullRequestContributions=2)
        data = {'data':{'user':{'contributionsCollection':stats}}}
        api.return_value = io.BytesIO(json.dumps(data).encode())
        self.assertEqual(fetch('user','test'), (15,2))

    def test_default_links(self):
        links, placeholders = parse_links('', 'octo')
        self.assertEqual([label for label,_ in links], ['LinkedIn','Instagram','GitHub'])
        self.assertEqual(links[2][1], 'https://github.com/octo')
        self.assertEqual(placeholders, ['LinkedIn','Instagram'])

    def test_custom_links(self):
        links, placeholders = parse_links('Portfolio=https://a.dev/?q=(1);\nGitHub', 'octo')
        self.assertEqual(links[0], ('Portfolio','https://a.dev/?q=%281%29'))
        self.assertEqual(placeholders, [])

    def test_bad_links(self):
        for text in ['Blog', 'X=javascript:alert(1)', 'a;b;c;d']:
            with self.assertRaises(ValueError):
                parse_links(text, 'octo')

    def test_artwork(self):
        links, _ = parse_links('A & <B>=https://a.dev; GitHub', 'user')
        for n in [0,1,100]:
            svg = render('user', links, n, n)
            ElementTree.fromstring(svg)
            self.assertIn(f'+{n} Logs',svg)
            self.assertIn('A &amp; &lt;B&gt;',svg)
            self.assertIn('@keyframes blaze',svg)
            self.assertNotIn('<script',svg)


if __name__ == '__main__':
    unittest.main()
