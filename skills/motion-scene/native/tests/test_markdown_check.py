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
 def test_a_note_that_cannot_be_read_is_never_ready(self):
  src=MarkdownSource(mode="file",path=self.p); self.note("# ok"); mc.write_page(src,self.d)
  self.assertIn("Ready to stream",self.read("check.html"))
  with open(self.p,"w",encoding="utf-16") as f: f.write("# hi")
  self.assertEqual(mc.write_page(src,self.d),["note is not saved as UTF-8"])
  self.assertIn("note is not saved as UTF-8",self.read("check.html")); self.assertNotIn("Ready to stream",self.read("check.html"))
  self.assertEqual(self.read("note.html"),""); self.assertEqual(self.once(),(1,"note is not saved as UTF-8"))
  self.p=self.d; self.assertEqual(self.once(),(1,"note cannot be read"))       # a folder
 def test_a_css_file_that_cannot_be_read_is_reported(self):
  self.note("# ok"); css=os.path.join(self.d,"s.css")
  with open(css,"w",encoding="utf-16") as f: f.write("body{}")
  self.assertEqual(self.once("--css",css),(1,"css file is not saved as UTF-8"))
  self.assertEqual(mc.write_page(MarkdownSource(mode="file",path=self.p,css_path=css),self.d),["css file is not saved as UTF-8"])
 def test_page_survives_a_missing_note(self):
  self.assertEqual(mc.write_page(MarkdownSource(mode="file",path=self.p),self.d),["file missing"]); self.assertEqual(self.read("note.html"),"")

if __name__=="__main__": unittest.main()


import pytest
@pytest.mark.skipif(sys.platform != "win32", reason="junctions are a Windows thing")
def test_find_files_does_not_enter_a_junction(tmp_path):
    import _winapi
    import markdown_source
    note = tmp_path / "note"; other = tmp_path / "other"
    note.mkdir(); other.mkdir(); (other / "far.png").write_bytes(b"x")
    _winapi.CreateJunction(str(other), str(note / "jump"))
    (note / "real").mkdir(); (note / "real" / "near.png").write_bytes(b"x")
    assert markdown_source._find_files({"far.png", "near.png"}, str(note)) == {"near.png": "real/near.png"}
