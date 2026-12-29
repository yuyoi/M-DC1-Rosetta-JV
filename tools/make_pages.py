"""firmware/mdc1_panel/web_src/page_*.html -> firmware/mdc1_panel/pages.h (the phone pages /tb and /space, kept in the ESP's flash).
  python tools/make_pages.py        Change the .html files, not pages.h."""
import os, glob
HERE = os.path.dirname(os.path.abspath(__file__)); FW = os.path.join(os.path.dirname(HERE), 'firmware', 'mdc1_panel'); out = ['// Made by tools/make_pages.py from web_src/page_*.html: change those, not this.', '#pragma once', 'namespace pages {']
for f in sorted(glob.glob(os.path.join(FW, 'web_src', 'page_*.html'))):
    name = os.path.basename(f)[5:-5].upper(); t = open(f, encoding='utf-8').read(); tag = 'PG' + name
    if ')' + tag + '"' in t: raise SystemExit('%s holds the raw string end marker' % f)
    parts = [t[i:i + 12000] for i in range(0, len(t), 12000)]                 # MSVC-style limits do not apply to gcc, but keep the lines sane
    out.append('static const char %s[] PROGMEM = %s;' % (name, '\n'.join('R"%s(%s)%s"' % (tag, p, tag) for p in parts)))
    print('%s: %d bytes' % (name, len(t.encode('utf-8'))))
out.append('}  // namespace pages'); open(os.path.join(FW, 'pages.h'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
