// The land behind the first page: four places in India at sunrise, modelled and filmed by art/india.py. Choosing a
// language goes to where it is spoken, and the sun glows with the voice. A still picture stands first; it stays where
// motion or data should be saved, or the browser won't play.
const calm = matchMedia('(prefers-reduced-motion: reduce)');
export const PLACES = {'ks-IN': 0, 'doi-IN': 0, 'ne-IN': 0, 'pa-IN': 0, 'sa-IN': 0, 'mni-IN': 0, 'brx-IN': 0,
  'hi-IN': 1, 'bn-IN': 1, 'as-IN': 1, 'ur-IN': 1, 'mai-IN': 1, 'sd-IN': 1, 'en-IN': 1,
  'mr-IN': 2, 'te-IN': 2, 'kn-IN': 2, 'gu-IN': 2, 'sat-IN': 2, 'ml-IN': 3, 'ta-IN': 3, 'od-IN': 3, 'kok-IN': 3};

export class India {
  constructor(box, place) {
    this.box = box; this.glow = Object.assign(document.createElement('i'), {className: 'glow'}); box.replaceChildren(this.glow); this.go(place);
    document.addEventListener('visibilitychange', () => this.wake());
  }
  go(place) {
    if (place === this.place) return; const old = this.view, v = this.view = document.createElement('div'); this.place = place;
    v.className = 'view'; v.dataset.place = place; this.glow.before(v);
    if (!calm.matches && !navigator.connection?.saveData) { const film = Object.assign(document.createElement('video'), {muted: true, loop: true, playsInline: true, disablePictureInPicture: true, src: `/static/land-${place}.mp4`}); film.tabIndex = -1; film.setAttribute('aria-hidden', 'true'); film.addEventListener('playing', () => film.classList.add('on'), {once: true}); v.append(film); this.wake(); }
    if (!old) return; const gone = () => { while (v.previousSibling) v.previousSibling.remove(); };
    if (calm.matches) return gone();
    old.animate([{transform: 'none'}, {transform: 'scale(1.6)'}], {duration: 2200, easing: 'cubic-bezier(.5,0,.6,1)', fill: 'forwards'});   // fly on towards the sun, and the next place opens there
    v.animate([{opacity: 0, transform: 'scale(1.18)'}, {opacity: 0, transform: 'scale(1.16)', offset: .25}, {opacity: 1, offset: .8}, {opacity: 1, transform: 'none'}], {duration: 2200, easing: 'cubic-bezier(.2,0,.2,1)'}).finished.then(gone, () => {});
  }
  wake() { const film = this.view.firstChild; if (film) document.hidden ? film.pause() : film.play().catch(() => {}); }
  level(rms) { this.glow.style.opacity = calm.matches ? 0 : Math.min(1, rms * 6); }
}
