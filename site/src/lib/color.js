// Team colours come from liveries, so some (deep navy, white, pale yellow) either read as
// ink or vanish on the white sheet. Each colour keeps its hue and chroma, but its OKLab
// lightness is clamped into the chart band (L 0.43–0.78, the dataviz validator's light-mode
// band), then darkened further if needed to reach 3:1 contrast with the surface.

const L_MIN = 0.43;
const L_MAX = 0.78;

function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
const toHex = (c) => "#" + c.map((v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, "0")).join("");

const toLin = (v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const fromLin = (v) => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * Math.max(v, 0) ** (1 / 2.4) - 0.055);

function toOklab(c) {
  const [r, g, b] = c.map(toLin);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}
function fromOklab([L, a, b]) {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ].map(fromLin);
}

function lum(c) {
  const [r, g, b] = c.map(toLin);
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
  const s = rgb(surfaceHex);
  let [L, a, b] = toOklab(rgb(hex));
  L = Math.min(L_MAX, Math.max(L_MIN, L));
  let out = fromOklab([L, a, b]);
  while (contrast(out, s) < min && L > L_MIN) {
    L = Math.max(L_MIN, L - 0.02);
    out = fromOklab([L, a, b]);
  }
  const res = toHex(out);
  cache.set(key, res);
  return res;
}
