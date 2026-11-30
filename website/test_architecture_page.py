import hashlib
import unittest
from pathlib import Path
from html.parser import HTMLParser
import architecture_page as a

class ArchitecturePage(unittest.TestCase):
    def test_current_document(self):
        p=Path(__file__).resolve().parent.parent/"docs/ARCHITECTURE.md"
        output=a.render(p.read_text(encoding="utf-8"))
        self.assertEqual(output.count("<h1>"),1)
        self.assertIn("0.3.9+fbterm.18",output)
        self.assertIn("MCP-native distributed execution runtime",output)
        self.assertIn("not an autonomous language-model agent",output)
        self.assertIn("6229e11dcee37f9e0981b8fbb53981f851736707",output)
        self.assertIn("job_reconciliation.py",output)
        self.assertIn("LOCAL refers to the current receiver",output)
    def test_escapes_text(self):
        self.assertEqual(a.render("# FrameBridge architecture\n\n<script>x</script>"),
                         "<h1>FrameBridge architecture</h1><p>&lt;script&gt;x&lt;/script&gt;</p>")
    def test_https_links_and_unsafe_links(self):
        self.assertIn('href="https://example.org/a?b=1&amp;c=2"',
                      a.inline("[text](https://example.org/a?b=1&c=2)"))
        self.assertNotIn("<a ",a.inline("[bad](javascript:alert(1))"))
        with self.assertRaises(ValueError):
            a.inline("[bad](https://user@example.org/a)")
    def test_unsupported_blocks(self):
        with self.assertRaises(ValueError):
            a.render("# Other\n\nText")
        with self.assertRaises(ValueError):
            a.render("# FrameBridge architecture\n\n## One\n\n## One")
    def test_deterministic_render(self):
        s="# FrameBridge architecture\n\n## Details\n\n- First\n- Second"
        self.assertEqual(a.render(s),a.render(s))
if __name__=="__main__":unittest.main()
