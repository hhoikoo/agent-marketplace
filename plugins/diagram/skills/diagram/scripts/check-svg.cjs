#!/usr/bin/env node
/*
 * check-svg.cjs: geometric self-check for hand-authored SVG diagrams.
 *
 * Loads the SVG *inlined into a page DOM*, lets Chrome do real text layout,
 * then measures every text node
 * with getBoundingClientRect and reports:
 *
 *   OUT_OF_VIEWBOX  error   element extends past the SVG viewport
 *   TEXT_OVERFLOW   error   text wider/taller than the shape that contains it
 *   TEXT_ON_STROKE  error   glyphs cross a line drawn underneath them
 *   OCCLUDED_TEXT   error   text painted before an opaque shape that covers it
 *   FO_OVERFLOW     error   foreignObject content taller than its box
 *   TEXT_COLLIDE    warn    two text nodes overlap each other
 *   TINY_TEXT       warn    computed font-size below --min-font
 *   FONT_FALLBACK   warn    the first family in the stack did not resolve
 *
 * Fonts: pass --font-css <file> (or set DIAGRAM_FONT_CSS) with the @font-face
 * rules of the project's fonts, so the figure is measured against the files the
 * published page uses. Without it, FONT_FALLBACK reflects the system fonts of
 * this machine.
 *
 * Needs puppeteer or puppeteer-core, found by PUPPETEER_PATH, then by walking up
 * from the working directory and from this script, then by a plain require. For
 * puppeteer-core, or to use a specific browser, set CHROME to a Chrome or
 * Chromium binary.
 *
 * Usage:
 *   node check-svg.cjs <file.svg> [more.svg ...] [--min-font 11] [--pad 4]
 *                     [--json] [--font-css <fonts.css>] [--css <page.css>]
 *                     [--png <out.png|dir>]
 *
 * Exit: 0 clean, 1 at least one error-severity finding, 2 bad usage or crash.
 */

const fs = require('fs');
const os = require('os');
const path = require('path');

const DEFAULTS = { minFont: 11, pad: 4, fallbackWidth: 1000, fallbackHeight: 600 };

/**
 * Reads the @font-face rules of a stylesheet. A relative url() is rewritten to
 * an absolute file:// path, because the probe page lives in a scratch folder
 * and a relative path has nothing to resolve against there.
 */
function fontFaces(cssFile) {
  if (!cssFile) return '';
  const abs = path.resolve(cssFile);
  let css;
  try {
    css = fs.readFileSync(abs, 'utf8');
  } catch (e) {
    throw new Error(`cannot read font css ${abs}: ${e.message}`);
  }
  const dir = path.dirname(abs);
  const blocks = css.match(/@font-face\s*\{[^}]*\}/gi) || [];
  if (!blocks.length) console.error(`check-svg: no @font-face in ${abs}`);
  return blocks
    .map(block => block.replace(/url\((["']?)([^)"']+)\1\)/g, (match, q, target) => {
      if (target.startsWith('data:') || target.startsWith('/') || target.includes('://')) return match;
      return `url("file://${path.resolve(dir, target)}")`;
    }))
    .join('');
}

function resolvePuppeteer() {
  const tried = [];
  const fromEnv = process.env.PUPPETEER_PATH;
  if (fromEnv) {
    tried.push(fromEnv);
    try { return require(fromEnv); } catch (e) { /* fall through to the search */ }
  }
  for (const start of [process.cwd(), __dirname]) {
    let dir = start;
    for (;;) {
      for (const name of ['puppeteer', 'puppeteer-core']) {
        const candidate = path.join(dir, 'node_modules', name);
        if (fs.existsSync(candidate)) {
          tried.push(candidate);
          try { return require(candidate); } catch (e) { /* keep walking */ }
        }
      }
      const parent = path.dirname(dir);
      if (parent === dir) break;
      dir = parent;
    }
  }
  for (const name of ['puppeteer', 'puppeteer-core']) {
    tried.push(`${name} (resolver paths)`);
    try { return require(name); } catch (e) { /* reported below */ }
  }
  throw new Error(`puppeteer not found. Looked in:\n  ${tried.join('\n  ')}\n` +
    'Install puppeteer (npm install puppeteer) or set PUPPETEER_PATH; with puppeteer-core also set CHROME.');
}

function parseArgs(argv) {
  const opts = { ...DEFAULTS, json: false, css: null, fontCss: process.env.DIAGRAM_FONT_CSS || null, png: null, files: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--min-font') opts.minFont = parseFloat(argv[++i]);
    else if (a === '--pad') opts.pad = parseFloat(argv[++i]);
    else if (a === '--json') opts.json = true;
    else if (a === '--css') opts.css = argv[++i];
    else if (a === '--font-css') opts.fontCss = argv[++i];
    else if (a === '--png') opts.png = argv[++i];
    else if (a.startsWith('--')) throw new Error(`unknown option ${a}`);
    else opts.files.push(a);
  }
  if (!opts.files.length) throw new Error('give at least one .svg');
  if (!(opts.minFont >= 0) || !(opts.pad >= 0)) throw new Error('--min-font and --pad take numbers');
  return opts;
}

function pngTarget(opts, file) {
  if (!opts.png) return null;
  if (opts.files.length === 1) return path.resolve(opts.png);
  const dir = path.resolve(opts.png);
  fs.mkdirSync(dir, { recursive: true });
  return path.join(dir, `${path.basename(file, path.extname(file))}.png`);
}

const PROBE = function (cfg) {
  const svg = document.querySelector('svg');
  const findings = [];
  const vb = svg.viewBox.baseVal;
  const svgRect = svg.getBoundingClientRect();
  // user-units-per-CSS-px, so every measurement can be reported in viewBox units
  const sx = vb && vb.width ? vb.width / svgRect.width : 1;
  const sy = vb && vb.height ? vb.height / svgRect.height : 1;

  const toUser = (r) => ({
    x: +((r.left - svgRect.left) * sx).toFixed(2),
    y: +((r.top - svgRect.top) * sy).toFixed(2),
    w: +(r.width * sx).toFixed(2),
    h: +(r.height * sy).toFixed(2),
    get right() { return this.x + this.w; },
    get bottom() { return this.y + this.h; },
  });

  const vbW = vb && vb.width ? vb.width : svgRect.width;
  const vbH = vb && vb.height ? vb.height : svgRect.height;
  const vpArea = vbW * vbH;

  const texts = [...svg.querySelectorAll('text')].filter(t => t.textContent.trim());
  const fos = [...svg.querySelectorAll('foreignObject')];

  // Container candidates: filled/stroked shapes that are not the background plate.
  const SHAPES = 'rect,circle,ellipse,polygon,path';
  const containers = [...svg.querySelectorAll(SHAPES)]
    .map((el, order) => {
      const r = toUser(el.getBoundingClientRect());
      return { el, r, area: r.w * r.h, tag: el.tagName, order,
               filled: getComputedStyle(el).fill !== 'none' };
    })
    .filter(c => c.area > 0 && c.area < vpArea * 0.9)
    // An unfilled <path> is a connector, never a label's box. Its bounding box
    // is the rectangle spanned by an elbow, most of which is empty, so a label
    // sitting in the concave corner would otherwise read as "inside" it.
    .filter(c => c.filled || c.tag !== 'path');

  const desc = (el) => {
    const t = (el.textContent || '').trim().replace(/\s+/g, ' ');
    return t.length > 44 ? t.slice(0, 41) + '...' : t;
  };

  // getBoundingClientRect on <text> returns the *line box* (~1.2em tall), which
  // makes every snugly-fitted label look like it overflows. Canvas
  // actualBoundingBoxAscent/Descent give the real glyph ink extents, so rebuild
  // the vertical span from the baseline for single-line labels.
  const ctx = document.createElement('canvas').getContext('2d');
  const inkVSpan = (el, cs) => {
    if (el.querySelectorAll('tspan').length > 1) return null; // multi-line: trust the layout box
    ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const m = ctx.measureText(el.textContent);
    if (!(m.actualBoundingBoxAscent >= 0) || !(m.actualBoundingBoxDescent >= 0)) return null;
    return { asc: m.actualBoundingBoxAscent, desc: m.actualBoundingBoxDescent };
  };

  const boxes = [];
  for (const t of texts) {
    const cs = getComputedStyle(t);
    const r = toUser(t.getBoundingClientRect());
    if (r.w === 0 && r.h === 0) continue;
    const fsPx = parseFloat(cs.fontSize);
    const fsUser = fsPx * sx;
    boxes.push({ el: t, r, txt: desc(t), fs: +fsUser.toFixed(2) });

    if (fsUser < cfg.minFont - 0.01) {
      findings.push({ level: 'warn', code: 'TINY_TEXT', text: desc(t),
        detail: `font-size ${fsUser.toFixed(1)} < ${cfg.minFont} user units` });
    }

    const over = [];
    if (r.x < -0.5) over.push(`left by ${(-r.x).toFixed(1)}`);
    if (r.y < -0.5) over.push(`top by ${(-r.y).toFixed(1)}`);
    if (r.right > vbW + 0.5) over.push(`right by ${(r.right - vbW).toFixed(1)}`);
    if (r.bottom > vbH + 0.5) over.push(`bottom by ${(r.bottom - vbH).toFixed(1)}`);
    if (over.length) {
      findings.push({ level: 'error', code: 'OUT_OF_VIEWBOX', text: desc(t), stack: cs.fontFamily, weight: cs.fontWeight || '400',
        detail: `escapes viewBox ${over.join(', ')}`,
        box: `x=${r.x} y=${r.y} w=${r.w} h=${r.h}` });
    }

    // Smallest container holding either the text's centre or its anchor point.
    // Checking the anchor too catches labels that have already slid so far out
    // of their box that the centre no longer lands inside it.
    const cx = r.x + r.w / 2, cy = r.y + r.h / 2;
    let ax = cx, ay = cy, anchorOk = false;
    try {
      const m = t.getScreenCTM();
      if (m && t.hasAttribute('x') && t.hasAttribute('y')) {
        const p = svg.createSVGPoint();
        p.x = parseFloat(t.getAttribute('x') || 0);
        p.y = parseFloat(t.getAttribute('y') || 0);
        const q = p.matrixTransform(m);
        ax = (q.x - svgRect.left) * sx;
        ay = (q.y - svgRect.top) * sy;
        anchorOk = true;
      }
    } catch (e) { /* keep the centre as the anchor */ }
    // A circle or ellipse holds a point only inside its curve: its bounding box
    // has empty corners, and a label beside the shape sits in one of them.
    const inside = (c, px, py) => {
      if (c.tag === 'circle' || c.tag === 'ellipse') {
        const mx = c.r.x + c.r.w / 2, my = c.r.y + c.r.h / 2;
        return ((px - mx) / (c.r.w / 2)) ** 2 + ((py - my) / (c.r.h / 2)) ** 2 <= 1;
      }
      return px >= c.r.x && px <= c.r.right && py >= c.r.y && py <= c.r.bottom;
    };
    // Only shapes that could plausibly be a label's box count as containers.
    // Rules, tick bars and thin accent strips are narrower/shorter than the
    // text they sit beside and would otherwise produce constant false alarms.
    const hits = containers
      .filter(c => c.r.h >= r.h * 1.15 && c.r.w >= r.w * 0.35)
      .filter(c => inside(c, cx, cy) || inside(c, ax, ay))
      // Equal-area candidates mean a card stack ("N of these"). The label belongs
      // to the card the viewer sees, which is the last one painted.
      .sort((a, b) => (a.area - b.area) || (b.order - a.order));
    if (hits.length) {
      const c = hits[0];
      const ink = anchorOk ? inkVSpan(t, cs) : null;
      // Real glyph top/bottom when we can get them, else the layout box with
      // a descent allowance.
      const inkTop = ink ? ay - ink.asc * sy : r.y + fsUser * 0.2;
      const inkBottom = ink ? ay + ink.desc * sy : r.bottom - fsUser * 0.05;
      const dl = c.r.x + cfg.pad - r.x;
      const dr = r.right - (c.r.right - cfg.pad);
      const dt = c.r.y + cfg.pad - inkTop;
      const db = inkBottom - (c.r.bottom - cfg.pad);
      const bad = [];
      if (dl > 0) bad.push(`left ${dl.toFixed(1)}`);
      if (dr > 0) bad.push(`right ${dr.toFixed(1)}`);
      if (dt > 0) bad.push(`top ${dt.toFixed(1)}`);
      if (db > 0) bad.push(`bottom ${db.toFixed(1)}`);
      if (bad.length) {
        findings.push({ level: 'error', code: 'TEXT_OVERFLOW', text: desc(t), stack: cs.fontFamily, weight: cs.fontWeight || '400',
          detail: `spills out of <${c.tag}> (${c.r.w}x${c.r.h} at ${c.r.x},${c.r.y}) past pad=${cfg.pad}: ${bad.join(', ')}`,
          box: `text w=${r.w} h=${r.h}` });
      }
    }
  }

  // Text sitting ON a stroke. Distinct from OCCLUDED_TEXT, which only fires when
  // a shape is painted *over* the label. Here the label is painted last and is
  // still illegible, because a line drawn underneath runs straight through the
  // glyphs. The cylinder cap arc crossing its own label is the canonical case.
  const strokers = [...svg.querySelectorAll('path,line,polyline,circle,ellipse,rect')]
    .filter(el => {
      const cs = getComputedStyle(el);
      return cs.stroke && cs.stroke !== 'none' && parseFloat(cs.strokeWidth) > 0
             && typeof el.isPointInStroke === 'function';
    });
  for (const t of texts) {
    const r = toUser(t.getBoundingClientRect());
    if (r.w <= 0 || r.h <= 0) continue;
    // Sample across the glyph band only, inset so neighbouring lines that merely
    // run close to the label do not count.
    const y0 = r.y + r.h * 0.30, y1 = r.y + r.h * 0.70;
    const hitBy = [];
    for (const el of strokers) {
      if (t.contains(el) || el.contains(t)) continue;
      let hit = false;
      for (let i = 1; i <= 9 && !hit; i++) {
        const px = r.x + (r.w * i) / 10;
        for (const py of [y0, (y0 + y1) / 2, y1]) {
          const p = svg.createSVGPoint(); p.x = px; p.y = py;
          try { if (el.isPointInStroke(p)) { hit = true; break; } } catch (e) { /* skip */ }
        }
      }
      if (hit) hitBy.push(el.tagName);
    }
    if (hitBy.length) {
      findings.push({ level: 'error', code: 'TEXT_ON_STROKE', text: desc(t),
        detail: `glyphs cross the stroke of <${hitBy[0]}>; move the label clear or resize the shape`,
        box: `text w=${r.w} h=${r.h} at ${r.x},${r.y}` });
    }
  }

  // Arrow tips. A marker puts the tip (vbw - refX) / vbw x markerWidth stroke
  // widths past the path end, along the last segment. That tip has to touch the
  // border of the filled shape the arrow points at: more than 0.5 px inside it
  // is a crossing, more than 2 px short of it is a gap.
  const toRoot = (el, x, y) => {
    const p = svg.createSVGPoint(); p.x = x; p.y = y;
    const m = el.getCTM();
    return m ? p.matrixTransform(m) : p;
  };
  const inFill = (c, x, y) => {
    const m = c.el.getCTM();
    const p = svg.createSVGPoint(); p.x = x; p.y = y;
    try { return c.el.isPointInFill(m ? p.matrixTransform(m.inverse()) : p); }
    catch (e) { return false; }
  };
  const targets = containers.filter(c => c.filled && typeof c.el.isPointInFill === 'function');
  const MAX_GAP = 24;
  const connector = (el) => (el.getAttribute('d') || el.tagName).slice(0, 44);
  for (const el of svg.querySelectorAll('path,line,polyline')) {
    if (typeof el.getTotalLength !== 'function') continue;
    const cs = getComputedStyle(el);
    const sw = parseFloat(cs.strokeWidth) || 0;
    for (const side of ['End', 'Start']) {
      const ref = cs['marker' + side];
      const mm = ref && ref.match(/#([^")]+)/);
      const mk = mm && svg.querySelector('marker[id="' + mm[1] + '"]');
      if (!mk || sw <= 0 || mk.getAttribute('markerUnits') === 'userSpaceOnUse') continue;
      const mw = parseFloat(mk.getAttribute('markerWidth') || '3');
      const box = (mk.getAttribute('viewBox') || '').trim().split(/[\s,]+/).map(Number);
      const vbw = box.length === 4 ? box[2] : mw;
      const ahead = ((vbw - parseFloat(mk.getAttribute('refX') || '0')) / vbw) * mw * sw;
      const len = el.getTotalLength();
      const at = side === 'End' ? len : 0;
      const near = side === 'End' ? Math.max(0, len - 0.5) : Math.min(len, 0.5);
      const a = toRoot(el, el.getPointAtLength(at).x, el.getPointAtLength(at).y);
      const b = toRoot(el, el.getPointAtLength(near).x, el.getPointAtLength(near).y);
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      if (d < 1e-6) continue;
      const ux = (a.x - b.x) / d, uy = (a.y - b.y) / d;
      const tx = a.x + ux * ahead, ty = a.y + uy * ahead;
      // Shapes the arrow already sits inside are its source, not its target.
      const target = targets.filter(c => !inFill(c, tx - ux * 6 * sw, ty - uy * 6 * sw));
      const crossed = target.find(c => inFill(c, tx - ux * 0.5, ty - uy * 0.5));
      if (crossed) {
        findings.push({ level: 'error', code: 'TIP_CROSSES_BORDER', text: connector(el),
          detail: `arrowhead tip lies more than 0.5 px inside a <${crossed.tag}>; end the path ${(1.5 * sw).toFixed(1)} short of the border so the tip touches it`,
          box: `tip at ${tx.toFixed(1)},${ty.toFixed(1)}` });
        continue;
      }
      let gap = null;
      for (let s = 0.25; s <= MAX_GAP && gap === null; s += 0.25) {
        if (target.some(c => inFill(c, tx + ux * s, ty + uy * s))) gap = s;
      }
      if (gap !== null && gap > 2) {
        findings.push({ level: 'error', code: 'TIP_SHORT_OF_BORDER', text: connector(el),
          detail: `arrowhead tip stops ${gap.toFixed(1)} px short of the shape it points at; extend the path so the tip touches the border`,
          box: `tip at ${tx.toFixed(1)},${ty.toFixed(1)}` });
      }
    }
  }

  // foreignObject: does the HTML content overflow the fixed-size box?
  for (const fo of fos) {
    const inner = fo.firstElementChild;
    if (!inner) continue;
    const foH = fo.getBBox ? fo.getBBox().height : 0;
    if (inner.scrollHeight > inner.clientHeight + 2 || inner.scrollHeight > foH + 2) {
      findings.push({ level: 'error', code: 'FO_OVERFLOW', text: desc(fo),
        detail: `foreignObject content ${inner.scrollHeight}px tall vs box ${Math.round(foH)}` });
    }
  }

  // Occlusion: text painted before an opaque shape that covers it. SVG has no
  // z-index: document order is paint order, so a label emitted before its
  // container group silently disappears under it.
  const inDocOrder = [...svg.querySelectorAll('*')];
  const idx = new Map(inDocOrder.map((el, i) => [el, i]));
  const opaqueCovers = inDocOrder.filter(el => {
    if (!/^(rect|circle|ellipse|polygon|path)$/i.test(el.tagName)) return false;
    const cs = getComputedStyle(el);
    if (cs.fill === 'none' || cs.fill === '') return false;
    if (parseFloat(cs.fillOpacity) < 0.95) return false;
    if (parseFloat(cs.opacity) < 0.95) return false;
    if (/rgba\([^)]*,\s*0?\.\d+\)/.test(cs.fill)) return false;
    return true;
  }).map(el => ({ el, i: idx.get(el), r: toUser(el.getBoundingClientRect()) }))
    .filter(c => c.r.w * c.r.h < vpArea * 0.999);

  for (const b of boxes) {
    const ti = idx.get(b.el);
    const covered = opaqueCovers.find(c =>
      c.i > ti &&
      c.r.x <= b.r.x + 0.5 && c.r.y <= b.r.y + 0.5 &&
      c.r.right >= b.r.right - 0.5 && c.r.bottom >= b.r.bottom - 0.5);
    if (covered) {
      findings.push({ level: 'error', code: 'OCCLUDED_TEXT', text: b.txt,
        detail: `painted before an opaque <${covered.el.tagName}> (${covered.r.w}x${covered.r.h} at ${covered.r.x},${covered.r.y}) that fully covers it; move the text later in document order` });
    }
  }

  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i].r, b = boxes[j].r;
      const ox = Math.min(a.right, b.right) - Math.max(a.x, b.x);
      const oy = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y);
      if (ox > 1.5 && oy > 1.5) {
        findings.push({ level: 'warn', code: 'TEXT_COLLIDE',
          text: `${boxes[i].txt}  <->  ${boxes[j].txt}`,
          detail: `overlap ${ox.toFixed(1)}x${oy.toFixed(1)} user units` });
      }
    }
  }

  // Font resolution. document.fonts.check() lies about local system fonts
  // (returns true for anything that falls back), so measure instead: render a
  // probe string in `"Family", monospace` and in bare `monospace`. Identical
  // widths against two different generic fallbacks means Family did not resolve.
  //
  // The probe carries the weight the figure actually sets. A theme declares one
  // @font-face per weight and the browser only downloads the faces a page uses,
  // so probing a fixed weight reports a fallback for any family the figure uses
  // exclusively at some other weight.
  const GENERIC_FAMILY = /^(sans-serif|serif|monospace|system-ui|ui-sans-serif|ui-serif|ui-monospace|ui-rounded|math|emoji|cursive|fantasy)$/i;
  const probeWidth = (weight, family) => {
    const c = document.createElement('canvas').getContext('2d');
    c.font = `${weight} 40px ${family}`;
    return c.measureText('MWQ@ilj0\u2014한글가나').width;
  };
  const fontResolves = (name, weight) => {
    if (GENERIC_FAMILY.test(name)) return true;
    const q = `"${name.replace(/"/g, '')}"`;
    return probeWidth(weight, `${q}, monospace`) !== probeWidth(weight, 'monospace')
        || probeWidth(weight, `${q}, serif`) !== probeWidth(weight, 'serif');
  };
  const weightsByStack = new Map();
  const noteStack = (el) => {
    const style = getComputedStyle(el);
    const stack = style.fontFamily;
    if (!weightsByStack.has(stack)) weightsByStack.set(stack, new Set());
    weightsByStack.get(stack).add(style.fontWeight || '400');
  };
  for (const t of texts) noteStack(t);
  for (const fo of fos) {
    const inner = fo.firstElementChild;
    if (inner) noteStack(inner);
  }
  const fontReport = [];
  for (const [stack, weights] of weightsByStack) {
    const fams = stack.split(',').map(s => s.trim().replace(/^["']|["']$/g, ''));
    const first = fams[0];
    const used = [...weights].sort();
    const missing = used.filter(w => !fontResolves(first, w));
    const ok = missing.length === 0;
    const fallbackWeight = missing[0] || used[0];
    const resolvedTo = fams.find(f => fontResolves(f, fallbackWeight)) || 'generic default';
    fontReport.push({ stack, first, resolved: ok, resolvedTo, weights: used, missing });
    if (!ok) {
      findings.push({ level: 'warn', code: 'FONT_FALLBACK', text: first,
        detail: `"${first}" has no face at weight ${missing.join(', ')}; `
          + `this machine renders it as "${resolvedTo}"` });
    }
  }

  // Text measured in a fallback font says nothing about the font the page
  // uses. A finding that depends on the width of text is then not an error:
  // it is shown as a warning and the font warning says why.
  const fellBack = new Map(fontReport.filter(f => !f.resolved).map(f => [f.stack, new Set(f.missing)]));
  let demoted = 0;
  for (const f of findings) {
    // only text set in a weight that fell back: a weight that resolved was measured in the real font
    if (f.stack && fellBack.has(f.stack) && fellBack.get(f.stack).has(f.weight) && f.level === 'error') {
      f.level = 'warn';
      f.detail = `not verified, the font fell back: ${f.detail}`;
      demoted++;
    }
  }
  if (demoted) {
    for (const f of findings) {
      if (f.code === 'FONT_FALLBACK') {
        f.detail += `; ${demoted} text measure(s) are not verified and were reduced to warnings. `
          + 'Pass --font-css with the project\'s @font-face rules (a theme.css has them) to measure the real font';
      }
    }
  }

  return {
    viewBox: `${vbW}x${vbH}`,
    renderedCssPx: `${svgRect.width.toFixed(0)}x${svgRect.height.toFixed(0)}`,
    textNodes: texts.length,
    foreignObjects: fos.length,
    containers: containers.length,
    fonts: fontReport,
    findings,
  };
};

async function checkFile(browser, opts, file) {
  const abs = path.resolve(file);
  let svgSrc = fs.readFileSync(abs, 'utf8')
    .replace(/<\?xml[^?]*\?>\s*/gi, '')
    .replace(/<!DOCTYPE[^>]*>\s*/gi, '');

  // Render at the SVG's natural size: 1 user unit is 1 CSS px.
  const vbm = svgSrc.match(/viewBox\s*=\s*"\s*[\d.+-]+\s+[\d.+-]+\s+([\d.]+)\s+([\d.]+)/i);
  const W = vbm ? Math.ceil(parseFloat(vbm[1])) : opts.fallbackWidth;
  const H = vbm ? Math.ceil(parseFloat(vbm[2])) : opts.fallbackHeight;
  svgSrc = svgSrc.replace(/^\s*<svg/i, `<svg width="${W}" height="${H}"`);

  const pageCss = opts.css ? fs.readFileSync(path.resolve(opts.css), 'utf8') : '';
  const html = `<!doctype html><meta charset="utf-8">
<style>html,body{margin:0;padding:0;background:#fff}${opts.fontFaces}${pageCss}</style>
<div id="host">${svgSrc}</div>`;

  // A file:// document is required here: a setContent page cannot fetch file://
  // font URLs, so the faces would error out and the diagram would be measured
  // against a system fallback instead of the bundled files.
  const pageFile = path.join(opts.scratchDir, 'page.html');
  fs.writeFileSync(pageFile, html);

  const page = await browser.newPage();
  try {
    await page.setViewport({ width: W + 40, height: H + 40, deviceScaleFactor: 1 });
    await page.goto(`file://${pageFile}`, { waitUntil: 'networkidle0' });
    await page.evaluate(() => document.fonts.ready);
    const result = await page.evaluate(PROBE, { minFont: opts.minFont, pad: opts.pad });
    result.file = abs;
    const png = pngTarget(opts, file);
    if (png) {
      await page.screenshot({ path: png });
      result.png = png;
    }
    return result;
  } finally {
    await page.close();
  }
}

function printResult(r) {
  console.log(`\n=== ${path.basename(r.file)} ===`);
  console.log(`viewBox ${r.viewBox} | rendered ${r.renderedCssPx} css px | ${r.textNodes} text, ${r.foreignObjects} foreignObject, ${r.containers} container shapes`);
  for (const fr of r.fonts) {
    console.log(`  font  ${fr.resolved ? 'OK  ' : 'MISS'} first="${fr.first}" -> "${fr.resolvedTo}"`);
  }
  if (r.png) console.log(`  png   ${r.png}`);
  if (!r.findings.length) { console.log('  no findings'); return; }
  const order = { error: 0, warn: 1 };
  r.findings.sort((a, b) => order[a.level] - order[b.level] || a.code.localeCompare(b.code));
  for (const f of r.findings) {
    console.log(`  [${f.level.toUpperCase()}] ${f.code}: "${f.text}"`);
    console.log(`          ${f.detail}${f.box ? '  (' + f.box + ')' : ''}`);
  }
}

(async () => {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (e) {
    console.error(`check-svg: ${e.message}`);
    console.error('usage: node check-svg.cjs <file.svg> [...] [--min-font N] [--pad N] [--json] [--font-css fonts.css] [--css page.css] [--png out.png|dir]');
    process.exit(2);
  }

  try { opts.fontFaces = fontFaces(opts.fontCss); } catch (e) { console.error(`check-svg: ${e.message}`); process.exit(2); }
  opts.scratchDir = fs.mkdtempSync(path.join(os.tmpdir(), 'check-svg.'));

  let puppeteer;
  try {
    puppeteer = resolvePuppeteer();
  } catch (e) {
    console.error(`check-svg: ${e.message}`);
    process.exit(3);
  }
  const browser = await puppeteer.launch({
    headless: true,
    ...(process.env.CHROME ? { executablePath: process.env.CHROME } : {}),
    args: ['--allow-file-access-from-files', '--font-render-hinting=none'],
  });
  const results = [];
  let failed = false;
  try {
    for (const f of opts.files) {
      const r = await checkFile(browser, opts, f);
      if (r.findings.some(x => x.level === 'error')) failed = true;
      results.push(r);
    }
  } finally {
    await browser.close();
    fs.rmSync(opts.scratchDir, { recursive: true, force: true });
  }

  if (opts.json) {
    console.log(JSON.stringify(results, null, 1));
  } else {
    results.forEach(printResult);
    const errors = results.reduce((n, r) => n + r.findings.filter(f => f.level === 'error').length, 0);
    const warns = results.reduce((n, r) => n + r.findings.filter(f => f.level === 'warn').length, 0);
    console.log(`\n${results.length} files, ${errors} errors, ${warns} warnings\n`);
  }
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error(`check-svg: ${e.message}`); process.exit(2); });
