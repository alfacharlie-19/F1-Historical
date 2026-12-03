// Team colours come from liveries, so some (dark navy, white) disappear against the page.
// Nudge each one toward white (dark mode) or black (light mode) until it has at least 3:1
// contrast with the surface, keeping its hue.

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
const toHex = (c) => "#" + c.map((v) => Math.round(v).toString(16).padStart(2, "0")).join("");
function lum(c) {
  const [r, g, b] = c.map((v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contrast = (a, b) => {
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
};

const cache = new Map();

export function readable(hex, surfaceHex, min = 3) {
  const key = hex + surfaceHex;
  if (cache.has(key)) return cache.get(key);
  const c = rgb(hex), s = rgb(surfaceHex);
  const target = lum(s) < 0.2 ? [255, 255, 255] : [0, 0, 0];
  let out = c;
  for (let t = 0; t <= 1 && contrast(out, s) < min; t += 0.05) {
    out = c.map((v, i) => v + (target[i] - v) * t);
  }
  const res = toHex(out);
  cache.set(key, res);
  return res;
}
