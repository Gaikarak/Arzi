// A sunrise flight over India, drawn live on the graphics chip: Himalayan peaks, the Ganga and its ghats, the flat hills
// of the Deccan, and Kerala's backwaters. Choosing a language flies to where it is spoken, and the water answers the voice.
// The land is worked out once, into a height map; then every pixel follows a ray over it. All of this is prepared beside
// the page, which shows a still picture meanwhile. A slow device gets a smaller picture, then stays with the still one.
const NOISE = `const float PI = 3.14159265, LEN = 120., WATER = -.30, WIDE = 52.;
float h2(vec2 p){ p = fract(p * vec2(.1031, .1130)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.y * 7.31); }
float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6. - 15.) + 10.);
  return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
const mat2 M = mat2(.8, .6, -.6, .8);
float fbm(vec2 p){ float s = 0., a = .5; for (int i = 0; i < 4; i++) { s += a * n2(p); p = M * p * 2.03 + 7.; a *= .5; } return s; }
float mid(float z){ return 1.5 * sin(z * .1178097) + .7 * sin(z * .2356194 + 1.); }                              // where the river runs
vec4 lands(float z){ vec4 d = abs(mod(z / LEN - vec4(0., 1., 2., 3.) + 2., 4.) - 2.), w = 1. - smoothstep(.38, .62, d); return w / dot(w, vec4(1.)); }`;
const BAKE = `#version 300 es
precision highp float; out vec4 o;
${NOISE}
float ridge(vec2 q){ float r = n2(q); return 1. - abs(2. * r - 1.); }

float peaks(vec2 q, float a){ float near = smoothstep(.8, 9., a), high = smoothstep(5., 26., a), r = ridge(q * .085 + 3.), s = ridge(M * q * .19 + 9.), k = ridge(q * .43 + 1.);
  return near * (.5 + 1.5 * s * r + .9 * n2(M * q * .21)) + high * (12.5 * r * r * r + 4.6 * s * s * r + 1.5 * k * r) - .46; }
float ghats(vec2 q, float x){                                                                          // x: distance from the river's middle, left is negative
  float left = smoothstep(4.2, 6.6, -x), h = floor(left * 7. + .001) / 7. * 1.25 - .5 * (1. - left), right = smoothstep(7.5, 13., x) * (.12 + .5 * n2(q * .3)) - .5;
  vec2 c = vec2(-x - 8.4, mod(q.y, 6.5) - 3.25); float id = h2(vec2(floor(q.y / 6.5), 4.)), r = length(c * vec2(1., 1.)) / (.72 + .34 * id);
  float tall = 1.7 + 3.1 * id * id, tower = tall * pow(max(1. - pow(min(r, 1.), 1.5), 0.), .62) * step(r, 1.) + .16 * tall * (1. - smoothstep(.02, .10, r)) + .45 * step(max(abs(c.x), abs(c.y)), 1.15);
  float wall = step(abs(-x - 11.), 1.2) * (.6 + 1.1 * h2(vec2(floor(q.y / 2.3), 8.)));
  return x < 0. ? h + max(tower, wall) * step(4.2, -x) : right; }
float mesas(vec2 q, float a){ float v = smoothstep(.9, 6., a), up = smoothstep(4., 17., a), m = up * (smoothstep(.36, .58, n2(q * .075 + 5.)) * 6.4 + 1.2 * n2(q * .28)) + .5 * n2(q * .33); float k = m * 1.15; m = mix(m, (floor(k) + smoothstep(.62, 1., fract(k))) / 1.15, .86 * up); return v * (m + .25) - .46; }
float lagoon(vec2 q, float a){ float bank = smoothstep(3.6, 4.4, a + 1.6 * (n2(q * .23) - .5)), far = smoothstep(16., 44., a); return bank * (.34 + .2 * n2(q * .8)) + far * 3.4 * n2(q * .07 + 2.) - .5; }

float land(vec2 q){ vec4 w = lands(q.y); float x = q.x - mid(q.y), a = abs(x), h = 0.;
  if (w.x > .001) h += w.x * peaks(q, a); if (w.y > .001) h += w.y * ghats(q, x); if (w.z > .001) h += w.z * mesas(q, a); if (w.w > .001) h += w.w * lagoon(q, a); return h; }
float H(vec2 q){ float v = smoothstep(.9, 9., abs(q.x - mid(q.y))); return land(q) + v * .5 * (n2(q * .75) - .5); }
void main(){ vec2 u = gl_FragCoord.xy / vec2(1024., 4096.); float s = u.x * 2. - 1., z = u.y * 4. * LEN; o = vec4(H(vec2(WIDE * s * abs(s) + mid(z), z))); }`;
const VIEW = `#version 300 es
precision highp float; out vec4 o_;
uniform sampler2D map; uniform vec2 R, sun; uniform vec4 cam; uniform float dpr, t, lv;
${NOISE}
float H(vec2 q){ float x = (q.x - mid(q.y)) / WIDE; return texture(map, vec2(sign(x) * sqrt(abs(x)) * .5 + .5, q.y / (4. * LEN))).r; }   // the map follows the river, with most detail at its banks
float fine(vec2 q){ vec4 w = lands(q.y); float v = smoothstep(.9, 9., abs(q.x - mid(q.y))); return H(q) + v * (1. - .8 * w.y - .55 * w.w) * (.15 * (n2(M * q * 2.1) - .5) + .13 * (n2(q * 5.3) - .5) + .05 * (n2(M * q * 13.) - .5)); }

vec3 skyc(vec3 d, vec2 p, vec4 w){
  float up = d.y; vec3 low = mat4x3(1., .60, .38, 1., .52, .20, 1., .56, .28, 1., .64, .34) * w, mida = mat4x3(.82, .46, .52, .94, .46, .30, .90, .43, .38, .88, .54, .42) * w;
  vec3 high = mat4x3(.29, .40, .73, .47, .42, .62, .40, .38, .66, .25, .47, .68) * w;
  vec3 c = mix(low, mida, smoothstep(-.02, .13, up)); c = mix(c, high, smoothstep(.10, .33, up)); c = mix(c, vec3(.05, .10, .33), smoothstep(.22, .70, up));
  float sd = length(vec2(d.x, d.y - .015)); vec3 hot = vec3(1., .70, .34);
  vec2 q = d.xy / (abs(d.y) + .22); float cl = fbm(vec2(q.x * 1.5 - t * .012, q.y * 4.2 + t * .004)), den = smoothstep(.47, .76, cl) * smoothstep(.03, .14, up) * (1. - smoothstep(.45, .8, up));
  float lit = clamp((cl - fbm(vec2(q.x * 1.36 - t * .012, q.y * 3.7 + t * .004))) * 4. + .55, 0., 1.);
  c = mix(c, mix(mix(high, vec3(.36, .25, .52), .6), vec3(1., .78, .60), lit), den * .8);
  c += hot * (exp(-sd * 5.) * .46 + exp(-sd * 14.) * .75) * (1. + .7 * lv) ;
  float an = atan(d.y, d.x); c += hot * pow(n2(vec2(an * 7. + 20., t * .10)), 3.) * exp(-sd * 3.2) * .20 * step(0., d.y);
  vec2 g = floor(p / 30.), f = fract(p / 30.) - .5; float s = h2(g);
  c += step(.86, s) * smoothstep(.07, 0., length(f - (vec2(h2(g + 3.), h2(g + 9.)) - .5) * .7)) * (.5 + .5 * sin(t * 1.4 + s * 90.)) * smoothstep(.3, .6, up) * .3 * (1. - den);
  return c;
}
float palm(vec2 p, float id){                                                                          // one palm, its foot at 0 and its crown near height 1
  float lean = (id - .5) * .55, y = clamp(p.y, 0., 1.), trunk = smoothstep(.020, .008, abs(p.x - lean * y * y) - .008 * (1. - y)) * step(0., p.y) * step(p.y, 1.);
  vec2 q = p - vec2(lean, 1.); float r = length(q * vec2(1., .9)), L = .50; if (r > L) return trunk;
  float hang = 1.15 + .9 * abs(q.x), a = (atan(q.y + hang * r * r * 1.7, q.x) + PI) / (2. * PI) * 15. + id * 5., i = floor(a), len = L * (.74 + .26 * h2(vec2(i, id * 9.))), f = abs(fract(a) - .5) / 15. * 2. * PI * r;
  float along = r / len, blade = .034 * sin(PI * min(along * .86 + .12, 1.)) * (.70 + .30 * smoothstep(.2, .5, fract(r * 46. - f * 30.)));
  float up = smoothstep(-.50, -.34, (q.y + hang * r * r * 1.7) / max(r, .01)) * smoothstep(-.37, -.29, q.y); return max(trunk, max(smoothstep(.006, -.006, f - blade) * step(along, 1.) * up, smoothstep(.055, .035, r)));
}
float boat(vec2 p, float roofed){                                                                      // a houseboat with a cane roof, or a rowing boat and its boatman
  float x = abs(p.x), c = x * x * x * x, hull = smoothstep(.015, 0., max(p.y - .13 - .25 * c, .37 * c - .02 - p.y)) * step(x, 1.);
  float cane = smoothstep(.02, 0., max(abs(p.x + .06) - .52, p.y - .42 + .42 * (p.x + .06) * (p.x + .06))) * step(.11, p.y) * (1. - .75 * step(.34, fract(p.x * 5.2)) * step(.18, p.y) * step(p.y, .27));
  vec2 m = p - vec2(.52, .13); float man = max(step(abs(m.x) - .035 + .02 * m.y, 0.) * step(0., m.y) * step(m.y, .40), step(length(m - vec2(0., .46)), .055)), pole = step(abs(p.x - .66 - .22 * (p.y - .3)), .010) * step(-.02, p.y) * step(p.y, .95);
  return max(hull, mix(max(man, pole), cane, roofed)); }

void main(){
  vec2 p = gl_FragCoord.xy / dpr; float unit = max(R.y, R.x * .62); vec3 d = normalize(vec3((p - sun) / unit, .95));
  float z0 = cam.z; vec4 here = lands(z0 + 26.); vec3 o = vec3(mid(z0 + 4.) * .8 + cam.x, 1.62 + cam.y, z0); d = normalize(d + vec3(-cam.x * .035, -cam.y * .02 - cam.w, 0.));
  vec3 L = normalize(vec3(.34, .26, .90)), c; float far = 82., s = .35, ps = s, hit = 0., disc = 0.;
  if (d.y > .001) far = min(far, max(13.5 - o.y, .1) / d.y);
  for (int i = 0; i < 130; i++) { if (s > far) break; vec3 q = o + d * s; float g = q.y - max(H(q.xz), WATER); if (g < 0.) { hit = 1.; break; } ps = s; s += max(g * .34, .0075 * s); }
  if (hit > .5) for (int i = 0; i < 5; i++) { float m = .5 * (ps + s); vec3 q = o + d * m; if (q.y < max(H(q.xz), WATER)) s = m; else ps = m; }
  vec3 air = skyc(normalize(vec3(d.x, max(d.y, 0.) * .3 + .012, d.z)), vec2(-99.), here);
  if (hit > .5) {
    vec3 q = o + d * s; float h = fine(q.xz); vec4 w = lands(q.z);
    if (h < WATER + .02) {                                                                             // water mirrors the sky and shivers with the voice
      vec2 u = q.xz * vec2(3.2, 1.3); float e = .05, a0 = fbm(u + t * .35), k = (.05 + .24 * lv) / (1. + s * .05);
      vec3 n = normalize(vec3((fbm(u + vec2(e, 0.) + t * .35) - a0) / e * -k, 1., (fbm(u + vec2(0., e) + t * .35) - a0) / e * -k)), r = reflect(d, n); r.y = abs(r.y);
      float fr = .28 + .72 * pow(1. - max(dot(-d, n), 0.), 4.); c = mix(vec3(.09, .10, .28), skyc(r, vec2(-99.), here), fr);
      float path = exp(-pow(abs(d.x - .02 * sin(q.z * 1.7 + t)) * (7. + 26. * (1. - exp(-s * .05))), 1.4)), spark = smoothstep(.50, .78, n2(vec2(q.x * 7., q.z * (3.4 + .02 * s)) + vec2(t * .5, t * .9)));   // the sun's path, broken by ripples
      c += vec3(1., .72, .36) * path * (.10 + 1.25 * spark) * (1. + lv);
      vec3 up = q; float shade = 0.; for (int i = 1; i < 7; i++) { up = q + r * float(i) * (.6 + .09 * s); shade = max(shade, smoothstep(0., .3, H(up.xz) - up.y)); }   // the banks stand in the water too
      c = mix(c, mix(vec3(.13, .11, .28), air, .35), shade * .62);
      c = mix(c, air, .18 * smoothstep(.0, .05, h - WATER + .05));
    } else {
      float e = .011 * s + .02; vec3 n = normalize(vec3(h - fine(q.xz + vec2(e, 0.)), e, h - fine(q.xz + vec2(0., e))));
      float sh = 1.; for (int i = 1; i < 8; i++) { float k = float(i) * .6; vec3 u = q + L * k + vec3(0., .05, 0.); sh = min(sh, clamp(1. + (u.y - H(u.xz)) * 2.2 / k, 0., 1.)); }
      float dif = max(dot(n, L), 0.) * sh, amb = .5 + .5 * n.y, rim = pow(1. - max(dot(n, -d), 0.), 3.), grass = smoothstep(.50, .86, n.y);
      vec3 rock = mat4x3(.37, .34, .43, .62, .45, .36, .47, .31, .29, .22, .27, .21) * w, green = mat4x3(.20, .29, .25, .46, .38, .28, .36, .38, .20, .11, .29, .15) * w;
      float steep = 1. - smoothstep(.45, .88, n.y), a = q.x + q.z, b = q.x - q.z, coarse = n2(vec2(a * 1.1, q.y * 3.1)), grain = n2(vec2(b * 3.4, q.y * 9.7)), layer = coarse * .62 + grain * .38;
      float close = exp(-s * .055); n = normalize(n + steep * (.25 + .75 * close) * (1. - .75 * w.y) * vec3(layer - .5, (grain - .5) * .7, coarse - .5) * 1.1); dif = max(dot(n, L), 0.) * sh;
      vec3 base = mix(rock, green, grass * (1. - .8 * smoothstep(1.2, 3.8, h) * w.x)); base *= mix(.66 + .40 * n2(q.xz * 5.) + .28 * close * n2(q.xz * 21.), .46 + .95 * layer, steep * (1. - .7 * w.y));
      if (w.y > .3) { float up = q.y * 5.5; base *= 1. - .22 * w.y * smoothstep(.78, .95, fract(up)) * steep; }
      float snow = w.x * smoothstep(2.3, 4.2, h + 1.7 * n2(q.xz * .8) + .9 * (layer - .5)) * smoothstep(.22, .50, n.y + .16 * (layer - .5)); base = mix(base, vec3(.80, .80, .95), snow);
      c = base * (amb * vec3(.36, .41, .80) + dif * vec3(3.3, 1.86, .98)) + rim * sh * vec3(.42, .20, .17) * (1. - .5 * snow);
    }
    float mist = 1. - exp(-s * .016 - .34 * exp(-max(q.y + .3, 0.) * 1.4) * smoothstep(5., 34., s)); c = mix(c, air, clamp(mist, 0., 1.));
  } else { c = skyc(d, p, here); s = 200.; disc = smoothstep(.041, .036, length(vec2(d.x, d.y - .015))); }
  if (here.w + here.y > .02) for (int i = 0; i < 13; i++) {                                              // palms on the banks and boats on the water, nearest last
    float cell = floor((z0 + 2.) / 3.6) + float(12 - i), id = h2(vec2(cell, 2.)), z = cell * 3.6 + 1.8 * id, k = (z - z0) / d.z; if (k < 2.4 || k > s + .6) continue;
    vec3 q = o + d * k; vec4 w = lands(z); float x = q.x - mid(z), m = 0.;
    if (w.w > .3) for (int j = 0; j < 2; j++) { float side = j == 0 ? -1. : 1., b = h2(vec2(cell, 5. + side)), size = (2.5 + 1.9 * b) * smoothstep(.3, .8, w.w), px = side * (5.2 + 2.6 * h2(vec2(cell, 9. + side))); vec2 u = vec2((x - px) * -side, q.y + .16) / size; if (abs(u.x) < .75 && u.y < 1.5) m = max(m, palm(u, b)); }
    float bx = 3.4 * (h2(vec2(cell, 17.)) - .5) + 1.1, wet = step(.66, id) * step(9., z - z0); vec2 v = vec2(x - bx, q.y - WATER + .02) / mix(.80, 1.25, step(.5, w.w)); 
    float b = wet > 0. && abs(v.x) < 1. ? max(boat(v, step(.5, w.w)), .26 * boat(vec2(v.x, -v.y * .8), step(.5, w.w))) * max(w.w, w.y) : 0.;
    c = mix(c, mix(vec3(.055, .05, .16), air, clamp(1. - exp(-k * .024), 0., .9)), max(m, b)); disc *= 1. - max(m, b);
  }
  vec2 v = p / R - .5; c *= 1. - .22 * dot(v, v); c += (h2(p + fract(t)) - .5) / 120.;
  c = max(c, 0.) * .80; c = c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14); c = mix(vec3(dot(c, vec3(.3, .59, .11))), c, 1.34); o_ = vec4(clamp(mix(c, vec3(1., .955, .83), disc), 0., 1.), 1.);
}`;


const calm = matchMedia('(prefers-reduced-motion: reduce)'), LEN = 120;
export const PLACES = {'ks-IN': 0, 'doi-IN': 0, 'ne-IN': 0, 'pa-IN': 0, 'sa-IN': 0, 'mni-IN': 0, 'brx-IN': 0,
  'hi-IN': 1, 'bn-IN': 1, 'as-IN': 1, 'ur-IN': 1, 'mai-IN': 1, 'sd-IN': 1, 'en-IN': 1,
  'mr-IN': 2, 'te-IN': 2, 'kn-IN': 2, 'gu-IN': 2, 'sat-IN': 2, 'ml-IN': 3, 'ta-IN': 3, 'od-IN': 3, 'kok-IN': 3};

export class India {
  constructor(box, sun, place = 0) {
    Object.assign(this, {box, sun, place, t: 40, loud: 0, want: 0, z: place * LEN - 30, from: 0, to: 0, k: 1, mx: 0, my: 0, cx: 0, cy: 0, scale: .72, slow: 0, seen: true, live: false});
    box.dataset.place = place;                                       // the still picture of this place, in CSS, until the first frame is drawn
    if (calm.matches) return;
    const c = this.canvas = document.createElement('canvas'), g = this.g = c.getContext('webgl2', {antialias: false, alpha: false, powerPreference: 'high-performance'});
    if (!g || !(g.getExtension('EXT_color_buffer_float') || g.getExtension('EXT_color_buffer_half_float'))) return;
    const aside = g.getExtension('KHR_parallel_shader_compile'), both = [BAKE, VIEW].map(f => this.program(f));
    const wait = () => { if (aside && both.some(p => !g.getProgramParameter(p, aside.COMPLETION_STATUS_KHR))) return setTimeout(wait, 80); if (both.every(p => g.getProgramParameter(p, g.LINK_STATUS))) this.begin(...both); }; setTimeout(wait, 80);
  }
  program(frag) {
    const g = this.g, p = g.createProgram();
    for (const [type, src] of [[g.VERTEX_SHADER, '#version 300 es\nin vec2 v; void main(){ gl_Position = vec4(v, 0., 1.); }'], [g.FRAGMENT_SHADER, frag]]) { const s = g.createShader(type); g.shaderSource(s, src); g.compileShader(s); g.attachShader(p, s); }
    g.bindAttribLocation(p, 0, 'v'); g.linkProgram(p); return p;
  }
  begin(bake, view) {
    const g = this.g, c = this.canvas, map = g.createTexture(), into = g.createFramebuffer();
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
    g.bindTexture(g.TEXTURE_2D, map); g.texStorage2D(g.TEXTURE_2D, 1, g.R16F, 1024, 4096); for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.REPEAT]]) g.texParameteri(g.TEXTURE_2D, k, v);
    g.bindFramebuffer(g.FRAMEBUFFER, into); g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, map, 0); if (g.checkFramebufferStatus(g.FRAMEBUFFER) !== g.FRAMEBUFFER_COMPLETE) return;
    g.viewport(0, 0, 1024, 4096); g.useProgram(bake); g.drawArrays(g.TRIANGLES, 0, 3); g.bindFramebuffer(g.FRAMEBUFFER, null);   // the whole land, worked out once
    g.useProgram(view); this.u = Object.fromEntries(['R', 'sun', 'cam', 'dpr', 't', 'lv'].map(n => [n, g.getUniformLocation(view, n)]));
    this.box.append(c); c.addEventListener('webglcontextlost', () => this.stop());
    new ResizeObserver(() => this.size()).observe(this.box); new IntersectionObserver(([e]) => { this.seen = e.isIntersecting; this.wake(); }).observe(this.box);
    document.addEventListener('visibilitychange', () => this.wake());
    if (matchMedia('(hover: hover)').matches) addEventListener('pointermove', e => { this.mx = e.clientX / innerWidth - .5; this.my = e.clientY / innerHeight - .5; }, {passive: true});
    this.live = true; this.size(); this.wake(); c.animate([{opacity: 0}, {opacity: 1}], {duration: 900, easing: 'ease-out'});
  }
  size() { const c = this.canvas, w = this.box.clientWidth, h = this.box.clientHeight, s = this.scale * Math.min(1, 1500 / Math.max(w, h)); c.width = Math.max(1, w * s | 0); c.height = Math.max(1, h * s | 0); this.g.viewport(0, 0, c.width, c.height); if (this.live) this.draw(); }
  level(rms) { this.want = Math.min(1, rms * 5); }
  go(place) {                                                         // fly on, always forward, to the next land of that kind
    if (place === this.place) return; this.place = place; this.box.dataset.place = place;
    const lap = 4 * LEN; let to = place * LEN - 30; while (to < this.z + 40) to += lap; this.from = this.z; this.to = to; this.k = 0; this.span = 3.2 + (to - this.z) / 110;
  }
  stop() { cancelAnimationFrame(this.raf); this.live = false; this.canvas.remove(); }
  wake() {
    cancelAnimationFrame(this.raf); let last = 0;
    const tick = now => {
      if (!this.live) return; this.raf = requestAnimationFrame(tick); const gap = last ? now - last : 16; if (last && gap < 14) return; last = now;
      const dt = Math.min(.05, gap / 1000); this.t += dt * (1 + this.loud); this.loud += (this.want - this.loud) * Math.min(1, dt * 8); this.want *= 1 - Math.min(1, dt * 2);
      if (this.k < 1) { this.k = Math.min(1, this.k + dt / this.span); const e = this.k < .5 ? 8 * this.k ** 4 : 1 - (-2 * this.k + 2) ** 4 / 2; this.z = this.from + (this.to - this.from) * e; } else this.z += dt * .34;
      this.cx += (this.mx * 1.5 - this.cx) * Math.min(1, dt * 2.5); this.cy += (-this.my * .45 - this.cy) * Math.min(1, dt * 2.5);
      this.slow = this.slow * .94 + gap * .06; if (this.slow > 34) { this.slow = 16; if (this.scale > .36) { this.scale *= .82; this.size(); } else return this.stop(); }   // smaller, then the still picture: never a stutter
      this.draw();
    };
    if (this.live && this.seen && !document.hidden) this.raf = requestAnimationFrame(tick);
  }
  draw() {
    const {g, u, canvas: c} = this, a = this.box.getBoundingClientRect(), b = this.sun.getBoundingClientRect(), lift = this.k < 1 ? Math.sin(Math.PI * this.k) ** 2 : 0;
    g.uniform2f(u.R, a.width, a.height); g.uniform2f(u.sun, b.left + b.width / 2 - a.left, a.bottom - b.top - b.height / 2); g.uniform1f(u.dpr, c.width / Math.max(1, a.width));
    g.uniform1f(u.t, this.t); g.uniform1f(u.lv, this.loud); g.uniform4f(u.cam, this.cx, this.cy + lift * 5.5, this.z % (4 * LEN) + 4 * LEN, lift * .10); g.drawArrays(g.TRIANGLES, 0, 3);
  }
}
