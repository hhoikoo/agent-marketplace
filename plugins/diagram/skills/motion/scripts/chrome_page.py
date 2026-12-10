"""Build the page chrome-ref.sh screenshots. Standard library only.

    chrome_page.py <in.svg> <page.html> <WxH> <scope> <step or ''> <css> [css ...]

Prints "W H", the window size in CSS px.
"""
import os
import re
import sys

from theme import Theme


def absolute_urls(css, base):
    def fix(m):
        target = m.group(2)
        if target.startswith(("data:", "/", "#")) or "://" in target:
            return m.group(0)
        return 'url("file://%s")' % os.path.join(base, target)
    css = re.sub(r'url\((["\']?)([^)"\']+)\1\)', fix, css)
    # a screenshot has no second chance to repaint, so block on every face
    return re.sub(r"font-display\s*:\s*[^;}]+", "font-display:block", css)


def main():
    svg_path, page, size, scope, step, *css_paths = sys.argv[1:]
    w, h = (float(v) for v in size.lower().split("x"))
    theme = Theme.load(css_paths, scope)
    bg = theme.var("bg") if theme.has("bg") else "#ffffff"
    styles = "".join("<style>%s</style>" % absolute_urls(open(p, encoding="utf-8").read(),
                                                         os.path.dirname(os.path.abspath(p)))
                     for p in css_paths)
    svg = open(svg_path, encoding="utf-8").read()
    svg = re.sub(r"<\?xml[^?]*\?>\s*", "", svg)
    vb = re.search(r'viewBox\s*=\s*"([^"]+)"', svg).group(1).replace(",", " ").split()
    vbw, vbh = float(vb[2]), float(vb[3])
    fw = min(w, h * vbw / vbh)
    hide = ""
    if step != "":
        k = int(step)
        hide = "".join('[data-at="%d"]{visibility:hidden}' % n for n in range(k + 1, 100))
    tag = re.match(r"[a-zA-Z][\w-]*", scope).group(0)
    rest = scope[len(tag):]
    classes = " ".join(re.findall(r"\.([\w-]+)", rest))
    html = (
        '<!doctype html><meta charset="utf-8">%s<style>'
        "html,body{margin:0;padding:0;background:%s}"
        "#ref-host{width:%gpx!important;height:%gpx!important;padding:0!important;margin:0!important;"
        "box-sizing:border-box!important;display:flex!important;align-items:center!important;"
        "justify-content:center!important;overflow:hidden!important;background:%s!important}"
        "#ref-host::before,#ref-host::after{display:none!important}"
        "#ref-host>svg{width:%gpx!important;height:auto!important;max-width:none!important;"
        "max-height:none!important;display:block!important;flex:none!important}%s</style>"
        '<body><%s id="ref-host" class="%s">%s</%s></body>'
        % (styles, bg, w, h, bg, fw, hide, tag, classes, svg, tag))
    with open(page, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("%d %d" % (round(w), round(h)))


if __name__ == "__main__":
    main()
