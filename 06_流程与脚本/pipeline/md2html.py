# -*- coding: utf-8 -*-
"""把实验报告的 Markdown 机械转换为可交给 doc-converter 的 HTML（仅格式转换，不改内容）。"""
import html, re, sys, io

def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`(.+?)`', r'<code>\1</code>', s)
    return s

def is_table_sep(line):
    return re.match(r'^\s*\|?\s*:?-{2,}', line) is not None and '-' in line and set(line.replace('|', '').replace('-', '').replace(':', '').strip()) == set()

def split_row(line):
    line = line.strip()
    if line.startswith('|'): line = line[1:]
    if line.endswith('|'): line = line[:-1]
    return [c.strip() for c in line.split('|')]

def convert(md):
    lines = md.split('\n')
    out = []
    i = 0
    n = len(lines)
    in_code = False
    while i < n:
        line = lines[i].rstrip()
        if line.startswith('```'):
            if not in_code:
                out.append('<pre><code>'); in_code = True
            else:
                out.append('</code></pre>'); in_code = False
            i += 1; continue
        if in_code:
            out.append(html.escape(line, quote=False)); i += 1; continue
        # table
        if line.strip().startswith('|') and i + 1 < n and '---' in lines[i + 1]:
            out.append('<table>')
            head = split_row(line)
            out.append('<thead><tr>' + ''.join('<th>' + inline(c) + '</th>' for c in head) + '</tr></thead><tbody>')
            i += 2
            while i < n and lines[i].strip().startswith('|'):
                cells = split_row(lines[i])
                out.append('<tr>' + ''.join('<td>' + inline(c) + '</td>' for c in cells) + '</tr>')
                i += 1
            out.append('</tbody></table>')
            continue
        m = re.match(r'^(#{1,4})\s+(.*)$', line)
        if m:
            lv = len(m.group(1)); out.append('<h%d>%s</h%d>' % (lv, inline(m.group(2)), lv)); i += 1; continue
        if re.match(r'^\s*(---|\*\*\*)\s*$', line):
            out.append('<hr/>'); i += 1; continue
        if line.startswith('>'):
            buf = []
            while i < n and lines[i].startswith('>'):
                buf.append(lines[i].lstrip('>').strip()); i += 1
            out.append('<blockquote><p>' + inline(' '.join(buf)) + '</p></blockquote>')
            continue
        if re.match(r'^\s*[-*]\s+', line):
            out.append('<ul>')
            while i < n and re.match(r'^\s*[-*]\s+', lines[i]):
                out.append('<li>' + inline(re.sub(r'^\s*[-*]\s+', '', lines[i])) + '</li>'); i += 1
            out.append('</ul>'); continue
        if re.match(r'^\s*\d+\.\s+', line):
            out.append('<ol>')
            while i < n and re.match(r'^\s*\d+\.\s+', lines[i]):
                out.append('<li>' + inline(re.sub(r'^\s*\d+\.\s+', '', lines[i])) + '</li>'); i += 1
            out.append('</ol>'); continue
        if line.strip() == '':
            i += 1; continue
        buf = []
        while i < n and lines[i].strip() != '' and not lines[i].startswith(('#', '|', '>', '```', '- ', '* ')) and not re.match(r'^\s*\d+\.\s', lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append('<p>' + inline(' '.join(buf)) + '</p>')
    return '\n'.join(out)

CSS = """
body{font-family:"Microsoft YaHei","PingFang SC","SimSun",sans-serif;font-size:10.5pt;line-height:1.65;color:#1f2937;margin:0;}
h1{font-size:18pt;text-align:center;margin:0 0 14pt;color:#0f2a4a;}
h2{font-size:14pt;margin:18pt 0 8pt;padding-left:6pt;border-left:4pt solid #2563eb;color:#0f2a4a;}
h3{font-size:12pt;margin:12pt 0 6pt;color:#1e3a5f;}
h4{font-size:11pt;margin:10pt 0 4pt;color:#1e3a5f;}
p{margin:5pt 0;}
table{border-collapse:collapse;width:100%;margin:6pt 0 10pt;font-size:9pt;}
th,td{border:0.75pt solid #94a3b8;padding:3pt 5pt;vertical-align:top;text-align:left;word-break:break-word;}
th{background:#e2e8f0;font-weight:bold;}
tr:nth-child(even) td{background:#f8fafc;}
code{font-family:Consolas,"Courier New",monospace;background:#f1f5f9;padding:0 2pt;font-size:9pt;}
pre{background:#f1f5f9;border:0.75pt solid #cbd5e1;padding:6pt;font-size:8.5pt;white-space:pre-wrap;word-break:break-all;}
blockquote{margin:6pt 0;padding:4pt 8pt;border-left:3pt solid #94a3b8;background:#f8fafc;color:#334155;}
ul,ol{margin:4pt 0 6pt 18pt;padding:0;}
li{margin:2pt 0;}
hr{border:none;border-top:0.75pt solid #cbd5e1;margin:10pt 0;}
"""

def main(src, dst):
    md = open(src, encoding='utf-8').read()
    body = convert(md)
    doc = '<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><title>实验报告</title><style>%s</style></head><body>%s</body></html>' % (CSS, body)
    open(dst, 'w', encoding='utf-8').write(doc)
    print('HTML OK', dst, len(doc))

if __name__ == '__main__':
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    main(sys.argv[1], sys.argv[2])
