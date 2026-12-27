import os, sys, tempfile, time, unittest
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
 def _diag(self, body, files=()):
  with tempfile.TemporaryDirectory() as d:
   for f in files: open(os.path.join(d,f),"wb").close()
   p=os.path.join(d,"n.md")
   with open(p,"w",encoding="utf-8") as f: f.write(body)
   return MarkdownSource(mode="file",path=p).diagnostics()
 def test_diagnostics_names_each_image_that_will_not_show(self):
  for form in ("![a](%s)", '<img src="%s">'):
   for src,why in (("../../x.png","image is outside the note folder"),("%2e%2e/x.png","image is outside the note folder"),
                   ("//host/x.png","image is on another machine"),("file://host/x.png","image is on another machine"),
                   ("gone.png","image not found"),("file:///no/such/x.png","image not found")):
    self.assertEqual(self._diag(form%src), [f"{why}: {src}"], form%src)
 def test_diagnostics_says_where_the_image_is(self):
  with tempfile.TemporaryDirectory() as d:
   for f in ("pics/deep/My Pic.png","pics/My Pic.png",".trash/old.png"):
    os.makedirs(os.path.dirname(os.path.join(d,f)),exist_ok=True); open(os.path.join(d,f),"wb").close()
   p=os.path.join(d,"n.md")
   for src,why in (("my%20pic.png","image not found"),("../../My%20Pic.png","image is outside the note folder"),("//host/My%20Pic.png","image is on another machine")):
    with open(p,"w",encoding="utf-8") as f: f.write(f"![a]({src})")
    self.assertEqual(MarkdownSource(mode="file",path=p).diagnostics(), [f"{why}: {src} (use pics/My%20Pic.png)"])
   with open(p,"w",encoding="utf-8") as f: f.write("![a](pics/My%20Pic.png)")      # the suggestion works as written
   self.assertEqual(MarkdownSource(mode="file",path=p).diagnostics(), [])
   with open(p,"w",encoding="utf-8") as f: f.write("![a](old.png)")
   self.assertEqual(MarkdownSource(mode="file",path=p).diagnostics(), ["image not found: old.png"])
 def test_diagnostics_names_an_empty_and_a_relative_file_address(self):
  self.assertEqual(self._diag('<img src="">'), ["image has no address"])
  self.assertEqual(self._diag("![a](file:../x.png)"), ["image has a relative file: address, which is not loaded: file:../x.png"])
  self.assertEqual(self._diag("![a](file:i.png)",("i.png",)), ["image has a relative file: address, which is not loaded: file:i.png (use i.png)"])
 def test_diagnostics_names_a_drive_path(self):
  for form in ("![a](%s)", "<img src='%s'>"):
   self.assertIn("image has a drive path, which is not loaded: C:/o/x.png", self._diag(form%"C:/o/x.png"))
 def test_diagnostics_is_quiet_for_images_that_show(self):
  self.assertEqual(self._diag("![a](my%20pic.png) ![b](c#1.png) ![w](https://x.y/z.png)\n\n<img src='i.png'>\n\n`![q](gone.png)`",
                              ("my pic.png","c#1.png","i.png")), [])
 def test_diagnostics_lists_every_bad_image_once(self):
  self.assertEqual(self._diag("![a](g1.png) ![b](g2.png) ![c](g1.png)"), ["image not found: g1.png","image not found: g2.png"])
  self.assertEqual(MarkdownSource(text="![a](rel.png)").diagnostics(), [])   # typed text has no folder to check
 def test_byte_order_mark_does_not_hide_the_first_heading(self):
  with tempfile.TemporaryDirectory() as d:
   p=os.path.join(d,"n.md")
   with open(p,"w",encoding="utf-8-sig") as f: f.write("# hi")
   self.assertEqual(MarkdownSource(mode="file",path=p).render()["body"], "<h1>hi</h1>")
 def test_local_img_base(self):
  self.assertIn("file:///vault/i.png", render_markdown("![a](i.png)", "/vault"))
 def test_local_img_base_windows_drive(self):
  h=render_markdown("![a](i.png)", "C:\\vault\\notes")
  self.assertIn("file:///C:/vault/notes/i.png", h); self.assertNotIn("\\", h)
 def test_local_img_stays_in_base(self):
  for base in ("/vault", "C:\\vault", "C:/vault/"):
   for src in ("../x.png", "a/../../x.png", "..\\x.png", "%2e%2e/x.png", "a/%2E%2E/%2e%2e/x.png", "..%2fx.png", "C:/other/x.png", "c:x.png"):
    h=render_markdown(f"![alt text]({src})", base)
    self.assertNotIn("<img", h, (base, src)); self.assertIn("alt text", h, (base, src))
 def test_local_img_inside_base_kept(self):
  self.assertIn('src="file:///vault/a/i.png"', render_markdown("![a](a/b/../i.png)", "/vault"))
  self.assertIn('src="file:///C:/vault/sub/i.png"', render_markdown("![a](sub/i.png)", "C:\\vault"))
  self.assertIn('src="file:///vault/..x.png"', render_markdown("![a](..x.png)", "/vault"))
 def test_local_img_url_is_percent_coded(self):
  self.assertIn('src="file:///C:/my%20vault/%231/i.png"', render_markdown("![a](i.png)", "C:\\my vault\\#1"))
  self.assertIn('src="file:///vault/a%26b.png"', render_markdown("![a](a&b.png)", "/vault"))
  self.assertIn('src="file:///vault/my%20pic.png"', render_markdown("![a](my%20pic.png)", "/vault"))
 def test_img_network_share_refused(self):
  for base in (None, "/vault", "C:\\vault"):
   for src in ("//host/i.png", "\\\\host\\i.png"):
    h=render_markdown(f"![alt text]({src})", base)
    self.assertNotIn("<img", h, (base, src)); self.assertIn("alt text", h, (base, src))
 def test_img_file_share_refused(self):
  # A file: address with a host, or with four slashes, is a Windows network share.
  for base in (None, "/vault", "C:\\vault"):
   for src in ("file://host/share/i.png", "file:////host/share/i.png", "FILE://host/share/i.png",
               "file:\\\\host\\share\\i.png", "file://localhost//host/share/i.png",
               "file:///%5C%5Chost/share/i.png", "/\\host/i.png"):
    h=render_markdown(f"![alt text]({src})", base)
    self.assertNotIn("<img", h, (base, src)); self.assertIn("alt text", h, (base, src))
 def test_img_local_file_address_kept(self):
  for src in ("file:///C:/vault/i.png", "file://localhost/C:/vault/i.png", "file:/C:/vault/i.png",
              "file://C:/vault/i.png", "file:///vault/i.png"):
   self.assertIn(f'src="{src}"', render_markdown(f"![a]({src})", "/vault"), src)
 def test_raw_html_img_share_refused(self):
  # A raw <img> in the note never passes _img, so the sanitizer has to refuse it too.
  for src in ("//host/i.png", "\\\\host\\i.png", "/\\host/i.png", "file://host/s/i.png",
              "file:////host/s/i.png", "fi\tle://host/s/i.png"):
   h,notes=sanitize_html(f'<img alt="a" src="{src}">')
   self.assertIn('src="#"', h, src); self.assertNotIn("host", h, src)
   self.assertIn("removed network share image address", notes, src)
  h,notes=sanitize_html('<img src="file:///C:/vault/i.png"><img src="https://e.com/i.png">')
  self.assertNotIn('src="#"', h); self.assertEqual(notes, [])
  self.assertIn('href="//host/x"', sanitize_html('<a href="//host/x">l</a>')[0])   # links are left alone
 def test_raw_html_img_stays_in_base(self):
  # A raw <img> gets the rule a markdown image gets: inside the note folder or removed.
  for base, root in (("/vault", "file:///vault"), ("C:\\vault", "file:///C:/vault")):
   for src in ("../x.png", "../../x.png", "sub/../../x.png", "..\\x.png", "%2e%2e/x.png", "%2E%2E%2Fx.png"):
    h=render_markdown(f'<img alt="a" src="{src}">', base)
    self.assertIn('src="#"', h, (base, src)); self.assertNotIn("x.png", h, (base, src))
   self.assertIn(f'src="{root}/pic.png"', render_markdown('<img src="pic.png">', base))
   self.assertIn(f'src="{root}/p.png"', render_markdown('<img src="sub/../p.png">', base))
   self.assertIn(f'src="{root}/my%20pic%231.png"', render_markdown('<img src="my pic#1.png">', base))
   for src in ("https://e.com/i.png", "/abs/i.png", "file:///C:/o/i.png", "data:image/png;base64,AA"):
    self.assertIn(f'src="{src}"', render_markdown(f'<img src="{src}">', base), (base, src))
  h,notes=sanitize_html('<img src="../x.png">', "/vault")
  self.assertIn("removed image address outside the note folder", notes)
  self.assertEqual(sanitize_html('<img src="../x.png">'), ('<img src="../x.png">', []))   # no folder given: as before
 def test_img_relative_file_address_refused(self):
  # file:../x.png is relative: the page resolves it from its own folder, steps and all.
  for base in (None, "/vault", "C:\\vault"):
   for src in ("file:../x.png", "file:x.png", "FILE:..\\x.png", "file:%2e%2e/x.png", "file:sub/../../x.png"):
    h=render_markdown(f"![alt text]({src})", base)
    self.assertNotIn("<img", h, (base, src)); self.assertIn("alt text", h, (base, src))
    h=render_markdown(f'<img alt="a" src="{src}">', base)
    self.assertIn('src="#"', h, (base, src)); self.assertNotIn("x.png", h, (base, src))
  for src in ("file:/C:/vault/i.png", "file:C:/vault/i.png", "file:/vault/i.png"):
   self.assertIn(f'src="{src}"', render_markdown(f'<img src="{src}">', "/vault"), src)
 def test_img_web_and_absolute_unchanged(self):
  self.assertIn('src="https://e.com/i.png"', render_markdown("![a](https://e.com/i.png)", "/vault"))
  self.assertIn('src="/abs/i.png"', render_markdown("![a](/abs/i.png)", "/vault"))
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
class Attacks(unittest.TestCase):
 """Parsed the way a browser would: nothing that can run or redirect may survive."""
 BAD=['[x](javascript:alert(1))','![x](javascript:alert(1))','<img src="x"onerror=alert(1)>','<img src=x/onerror=alert(1)>',
  '<a href="java&#115;cript:alert(1)">x</a>','<a href=javascript:alert(1)>x</a>','<a href="java\tscript:alert(1)">x</a>',
  '<svg/onload=alert(1)>','<svg><script>alert(1)</script></svg>','<meta http-equiv="refresh" content="0;url=https://e.com">',
  '<base href="https://e.com/">','<scr<script></script>ipt>alert(1)</scr<script></script>ipt>','<iframe srcdoc="<b>x"></iframe>',
  '<b onclick="x()">x</b>','<form action="https://e.com"><input name=p></form>','<link rel=stylesheet href=//e.com/x.css>',
  '<p style="background:url(https://e.com/t)">x</p>','<img src="data:text/html,x">','<math><mi xlink:href="javascript:x">','<script>alert(1)']
 def test_no_active_html(self):
  from html.parser import HTMLParser
  for s in self.BAD:
   found=[]
   class P(HTMLParser):
    def handle_starttag(self,tag,attrs):
     if tag in ("script","svg","math","meta","base","iframe","form","link","object","embed","style"): found.append(tag)
     for k,v in attrs:
      u="".join((v or "").split()).lower()
      if k.startswith("on") or k in ("srcdoc","action") or u.startswith(("javascript:","data:text")) or "url(" in u: found.append((k,v))
   P().feed(render_markdown(s)); self.assertEqual(found,[],s)
 def test_text_after_dropped_tag_is_kept(self):
  h=render_markdown("a <script>x()</script> b\n\nnext"); self.assertIn("b",h); self.assertIn("<p>next</p>",h)
 def test_ordinary_markup_survives(self):
  self.assertIn('<img alt="a" src="data:image/png;base64,AAAA">', render_markdown("![a](data:image/png;base64,AAAA)"))
  self.assertIn('href="mailto:a@b.co"', render_markdown("[m](mailto:a@b.co)"))
  self.assertIn('href="notes/a.md#x:y"', render_markdown("[m](notes/a.md#x:y)"))
  self.assertIn("a &lt; b &amp; c", render_markdown("a < b & c"))
  self.assertIn("&lt;script&gt;", render_markdown("```\n<script>\n```\n\nafter")); self.assertIn("after", render_markdown("```\n<script>\n```\n\nafter"))
 def test_file_mode_reports_what_was_removed(self):
  with tempfile.TemporaryDirectory() as d:
   p=os.path.join(d,"t.md"); open(p,"w").write("<script>x</script>")
   self.assertIn("removed dangerous element", MarkdownSource(mode="file",path=p).diagnostics())
   self.assertIn("file missing", MarkdownSource(mode="file",path=p+"x").diagnostics())

 def test_long_blank_run_after_a_table_header_is_fast(self):
  t0=time.perf_counter(); render_markdown("a|b\n"+" "*20000+"x")
  self.assertLess(time.perf_counter()-t0, 1.0)
  self.assertIn("<table>", render_markdown("a|b\n:--|--:\n1|2")); self.assertNotIn("<table>", render_markdown("a|b\n | "))
 def test_css_cannot_close_its_style_tag(self):
  for css in ("b{}</style><script>alert(1)</script>","b{}</STYLE ><img src=x onerror=alert(1)>"):
   h=MarkdownSource(text="x",css=css).render()["html"]
   self.assertEqual(h.lower().count("</style"), 1); self.assertIn("</head><body><p>x</p></body>", h)
  keep="@media (width < 600px){p{color:red}}"
  self.assertIn(keep, MarkdownSource(text="x",css=keep).render()["html"])
 def test_first_of_a_repeated_attribute_counts(self):
  self.assertNotIn("<input", render_markdown("<input type=file type=checkbox>"))
  self.assertEqual(sanitize_html('<a href="#a" href="#b">x</a>')[0], '<a href="#a">x</a>')
 def test_unclosed_form_keeps_the_text_after_it(self):
  h=render_markdown("a <form action=x> b\n\nafter"); self.assertIn("after", h); self.assertNotIn("<form", h)
  self.assertTrue(any("unclosed <svg>" in n for n in MarkdownSource(text="<svg> b\n\nafter").diagnostics()))
 def test_deep_quotes_do_not_crash(self):
  h=render_markdown(">"*1200+" x"); self.assertIn("x", h); self.assertEqual(h.count("<blockquote>"), h.count("</blockquote>"))
 def test_emphasis_leaves_addresses_alone(self):
  self.assertIn('<a href="https://e.com/a__init__b*c*">doc <strong>b</strong></a>', render_markdown("[doc **b**](https://e.com/a__init__b*c*)"))
  self.assertIn('src="a__b__c.png"', render_markdown("![i](a__b__c.png)")); self.assertIn("<code>**x**</code>", render_markdown("`**x**`"))
 def test_diagnostics_describe_the_page(self):
  self.assertEqual(MarkdownSource(text="```\n<script>\n```").diagnostics(), [])
  self.assertIn("neutralised javascript: url", MarkdownSource(text="[x](javascript:alert(1))").diagnostics())
 def test_img_dot_steps_cannot_build_a_share_address(self):
  for src in ("file:///..//h/y.png", "file:///.//h/y.png", "file://localhost/..//h/y.png",
              "/..//h/y.png", "/%2e%2e//h/y.png", "../../../..//h/y.png", "file:/a/..//h/y.png"):
   for base in (None, "/vault"):
    self.assertNotIn("h/y.png", render_markdown(f'<img src="{src}">', base), (base, src))
    self.assertNotIn("h/y.png", render_markdown(f"![a]({src})", base), (base, src))
  for src in ("file:///C:/a/../y.png", "/a//y.png", "a//y.png", "a.png?u=..//h", "https://e.com/..//h/y.png",
              "data:image/png;base64,//..//AA"):
   self.assertIn(f'src="{src}"', render_markdown(f'<img src="{src}">'), src)
 def test_img_dot_steps_after_query_or_hash_are_refused(self):
  for src in ("a.png?x=../../y", "a.png#../../y", "a.png?x=y/..", "a.png?x=/%2e%2e/y", "a.png?x=\\..\\y"):
   h=render_markdown(f'<img src="{src}">', "/vault")
   self.assertIn('src="#"', h, src); self.assertNotIn("/vault/y", h, src)
   self.assertNotIn("<img", render_markdown(f"![a]({src})", "/vault"), src)
  for src, kept in (("a.png?v=2", "a.png%3Fv%3D2"), ("v#1/i.png", "v%231/i.png"), ("why?/i.png", "why%3F/i.png")):
   self.assertIn(f'src="file:///vault/{kept}"', render_markdown(f"![a]({src})", "/vault"), src)
 def test_style_cannot_cover_the_screen_or_load_images(self):
  for st in ("position:fixed;inset:0","position:/**/fixed","background:image-set('http://e/x' 1x)"):
   self.assertNotIn("style=", render_markdown(f'<div style="{st}">x</div>'))
  self.assertIn('style="color:red"', render_markdown('<div style="color:red">x</div>'))

if __name__=="__main__": unittest.main()


def test_built_in_themes_keep_the_note_inside_the_frame_and_readable():
    import markdown_source as ms
    for css in ms.THEMES.values():
        for rule in ("img{max-width:100%", "overflow-wrap", "white-space:pre-wrap", 'li[data-level="2"]', "a{color:"):
            assert rule in css
    own = ms.MarkdownSource(text="x", css="body{color:red}").render()["css"]
    assert own == "body{color:red}"                      # a note's own css is used as written
