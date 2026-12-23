/** Repeatable noise: the same input always gives the same value, so the line scrolls instead of flickering. */
export const hash = (n: number) => {
  const s = Math.sin(n * 127.1) * 43758.5453;
  return s - Math.floor(s);
};

/** Busywork as a waveform: slow waves, fast chatter and the odd spike. Roughly -1.5 to 1.5. */
export function noise(u: number): number {
  const i = Math.floor(u / 9);
  const f = u / 9 - i;
  const chatter = (hash(i) + (hash(i + 1) - hash(i)) * f) * 2 - 1;
  const cell = Math.floor(u / 61);
  const along = (((u % 61) + 61) % 61) / 61;
  const spike = hash(cell) > 0.72 ? Math.sin(along * Math.PI) * (hash(cell + 9) - 0.35) * 1.9 : 0;
  return Math.sin(u / 47) * 0.34 + Math.sin(u / 19 + 2) * 0.22 + chatter * 0.42 + spike;
}

export const smooth = (x: number) => {
  const c = Math.max(0, Math.min(1, x));
  return c * c * (3 - 2 * c);
};

/** Where the last letter of a headline ends, in viewport pixels. The line goes quiet there. */
export function headlineEnd(h: Element | null | undefined): number | null {
  if (!h) return null;
  const walker = document.createTreeWalker(h, NodeFilter.SHOW_TEXT);
  let last: Text | null = null;
  while (walker.nextNode()) if (walker.currentNode.textContent?.trim()) last = walker.currentNode as Text;
  if (!last) return null;
  const end = last.textContent!.trimEnd().length;
  const range = document.createRange();
  range.setStart(last, end - 1);
  range.setEnd(last, end);
  const rects = range.getClientRects();
  return rects.length ? rects[rects.length - 1].right : null;
}

export function inks(el: Element) {
  const css = getComputedStyle(el);
  const read = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback;
  return {
    noise: read('--am-faint', '#95a2ae'),
    brass: read('--am-accent', '#e2aa55'),
    alert: read('--am-danger', '#f2a597'),
    edge: read('--am-edge', '#75828e'),
    muted: read('--am-muted', '#a6b2bd'),
    text: read('--am-text', '#e9edf0'),
    font: read('--am-font', 'system-ui, sans-serif'),
  };
}

/** Size a canvas for sharp lines and return its drawing context in CSS pixels. */
export function fit(canvas: HTMLCanvasElement) {
  const d = Math.min(window.devicePixelRatio || 1, 2);
  const w = canvas.clientWidth;
  const h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * d) || canvas.height !== Math.round(h * d)) {
    canvas.width = Math.round(w * d);
    canvas.height = Math.round(h * d);
  }
  const cx = canvas.getContext('2d')!;
  cx.setTransform(d, 0, 0, d, 0, 0);
  cx.lineJoin = 'round';
  cx.lineCap = 'round';
  return { cx, w, h };
}
