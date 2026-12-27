import contextlib, io, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import markdown_check as mc
from markdown_source import MarkdownSource

class T(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d=t.name; self.p=os.path.join(self.d,"n.md")
 def note(self, text):
  with open(self.p,"w",encoding="utf-8") as f: f.write(text)
 def once(self, *a):
  o=io.StringIO()
  with contextlib.redirect_stdout(o): code=mc.main([self.p,"--once",*a])
  return code,o.getvalue().strip()
 def read(self, name):
  with open(os.path.join(self.d,name),encoding="utf-8") as f: return f.read()
 def test_once_prints_and_sets_the_exit_code(self):
  self.note("# hi"); self.assertEqual(self.once(),(0,"Ready to stream"))
  self.note("![a](gone.png)"); self.assertEqual(self.once(),(1,"image not found: gone.png"))
  os.remove(self.p); self.assertEqual(self.once(),(1,"file missing"))
 def test_page_shows_the_note_and_each_problem_escaped(self):
  self.note('# hi\n\n<img src="&lt;b&gt;.png">'); probs=mc.write_page(MarkdownSource(mode="file",path=self.p),self.d)
  self.assertEqual(len(probs),1); page=self.read("check.html")
  self.assertIn("1 thing to fix",page); self.assertIn("&lt;b&gt;.png",page); self.assertNotIn("<b>",page)
  self.assertIn("Check again",page); self.assertIn("<h1>hi</h1>",self.read("note.html"))
  self.note("# ok"); mc.write_page(MarkdownSource(mode="file",path=self.p),self.d)
  self.assertIn("Ready to stream",self.read("check.html"))
 def test_page_survives_a_missing_note(self):
  self.assertEqual(mc.write_page(MarkdownSource(mode="file",path=self.p),self.d),["file missing"]); self.assertEqual(self.read("note.html"),"")

if __name__=="__main__": unittest.main()
