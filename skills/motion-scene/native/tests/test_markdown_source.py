import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__),".."))
from markdown_source import *

class T(unittest.TestCase):
 def test_heading(self): self.assertIn("<h1>Hi</h1>", render_markdown("# Hi"))
 def test_para_bold_em(self):
  h=render_markdown("a **b** *c*"); self.assertIn("<strong>b</strong>",h); self.assertIn("<em>c</em>",h)
 def test_strike(self): self.assertIn("<del>x</del>", render_markdown("~~x~~"))
 def test_task_unchecked_no_bullet_dup(self):
  h=render_markdown("- [ ] todo"); self.assertIn('type="checkbox"',h); self.assertNotIn("[ ]",h); self.assertIn("task-list",h)
 def test_task_checked(self):
  h=render_markdown("- [x] done"); self.assertIn("checked",h); self.assertIn("done",h)
 def test_table_align(self):
  h=render_markdown("|a|b|\n|:-:|-:|\n|1|2|"); self.assertIn("<table>",h); self.assertIn("center",h); self.assertIn("right",h)
 def test_code_fence_escapes(self):
  h=render_markdown("```py\n<x>\n```"); self.assertIn("&lt;x&gt;",h); self.assertIn("language-py",h)
 def test_inline_code(self): self.assertIn("<code>a&lt;b</code>", render_markdown("`a<b`"))
 def test_link_img(self):
  h=render_markdown("[t](https://e.com) ![a](i.png)"); self.assertIn('href="https://e.com"',h); self.assertIn('src="i.png"',h)
 def test_local_img_base(self):
  self.assertIn("file:///vault/i.png", render_markdown("![a](i.png)", "/vault"))
 def test_list_ol(self): self.assertIn("<ol>", render_markdown("1. one\n2. two"))
 def test_blockquote_hr(self):
  h=render_markdown("> q\n\n---"); self.assertIn("<blockquote>",h); self.assertIn("<hr>",h)
 def test_escape_html_text(self): self.assertIn("1 &lt; 2", render_markdown("1 < 2"))
 def test_sanitize_script(self):
  h=render_markdown("hi <script>alert(1)</script>"); self.assertNotIn("script",h); self.assertNotIn("alert",h)
 def test_sanitize_event(self):
  out,notes=sanitize_html('<p onclick="x()">hi</p>'); self.assertNotIn("onclick",out); self.assertTrue(notes)
 def test_sanitize_jsurl(self):
  out,_=sanitize_html('<a href="javascript:evil()">x</a>'); self.assertNotIn("javascript:",out)
 def test_raw_html_css_passthrough(self):
  self.assertIn('<span style="color:red">x</span>', render_markdown('<span style="color:red">x</span>'))
 def test_text_source_render(self):
  r=MarkdownSource(text="# T", css="body{color:red}").render()
  self.assertIn("obsBrowserCustomStyle",r["html"]); self.assertIn("color:red",r["html"]); self.assertEqual(r["events"],["setMarkdownHtml","setMarkdownCss"])
 def test_file_mode_poll_on_save(self):
  with tempfile.TemporaryDirectory() as d:
   p=os.path.join(d,"t.md"); open(p,"w").write("- [ ] a")
   s=MarkdownSource(mode="file",path=p); self.assertTrue(s.poll()); self.assertFalse(s.poll())
   open(p,"w").write("- [x] a"); self.assertTrue(s.poll()); self.assertIn("checked",s.render()["body"])
 def test_css_file(self):
  with tempfile.TemporaryDirectory() as d:
   p=os.path.join(d,"s.css"); open(p,"w").write("body{color:blue}")
   self.assertIn("blue", MarkdownSource(text="x",css_path=p).render()["css"])
 def test_theme_preset_autosize(self):
  s=preset("tasklist",text="- [ ] ship it"); r=s.render(); self.assertTrue(s.auto_size); self.assertGreater(r["width"],0)
 def test_unknown_preset(self): self.assertRaises(ValueError, preset, "nope")
 def test_diagnostics_missing_file(self):
  self.assertIn("file missing", MarkdownSource(mode="file",path="/nope/x.md").diagnostics())
 def test_deterministic(self):
  md="# A\n\n- [ ] b\n\n|a|\n|-|\n|1|"; self.assertEqual(render_markdown(md),render_markdown(md))
 def test_version_bumps_on_change(self):
  s=MarkdownSource(text="a"); s.render(); v=s.version; s.text="b"; s.render(); self.assertGreater(s.version,v)
 def test_estimate_size_bounds(self):
  w,h=MarkdownSource(width=800).estimate_size("x"*500); self.assertLessEqual(w,800); self.assertGreater(h,0)
if __name__=="__main__": unittest.main()
