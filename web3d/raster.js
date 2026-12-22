// Hoogte en kleur van het terrein per rasterpunt (5 m), voor alles wat op de grond moet staan: gras, bloemen, bomen,
// voetgangers. Wordt duizenden keren per seconde gevraagd. Daarom geen losse objecten met een tekst als sleutel, maar
// blokken van 32 bij 32 punten in één stuk geheugen. Een punt op de rand van twee tegels telt mee zolang één van de twee
// geladen is.
const N = 32,
  V = 6; // y, groen, bos, r, g, b
export class Hoogteraster {
  constructor() {
    this.clear();
  }
  clear() {
    this.blokken = new Map();
    this.sleutel = null;
    this.blok = null;
  }
  zoek(i, j) {
    const k = ((i >> 5) + 32768) * 65536 + (j >> 5) + 32768;
    if (k !== this.sleutel) {
      this.sleutel = k;
      this.blok = this.blokken.get(k) || null;
    }
    return this.blok;
  }
  zet(i, j, y, groen, bos, r, g, b) {
    let q = this.zoek(i, j);
    if (!q) {
      q = this.blok = { v: new Float32Array(N * N * V), n: new Uint8Array(N * N), totaal: 0 };
      this.blokken.set(this.sleutel, q);
    }
    const p = (j & 31) * N + (i & 31);
    q.n[p]++;
    q.totaal++;
    q.v.set([y, groen ? 1 : 0, bos ? 1 : 0, r, g, b], p * V);
  }
  weg(i, j) {
    const q = this.zoek(i, j),
      p = (j & 31) * N + (i & 31);
    if (!q?.n[p]) return;
    q.n[p]--;
    if (!--q.totaal) {
      this.blokken.delete(this.sleutel);
      this.sleutel = this.blok = null;
    }
  }
  /** Vult uit = [y, groen, bos, r, g, b]; false als hier geen terrein geladen is. */
  punt(i, j, uit) {
    const q = this.zoek(i, j),
      p = (j & 31) * N + (i & 31);
    if (!q?.n[p]) return false;
    for (let k = 0, a = p * V; k < V; k++) uit[k] = q.v[a + k];
    return true;
  }
}
