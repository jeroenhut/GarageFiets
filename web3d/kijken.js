// Opzij en achterom kijken tijdens het rijden (15.20). Zolang je de toets vasthoudt; een korte tik kijkt twee seconden, want
// knoppen op je stuur sturen vaak alleen een tik. De camera draait vloeiend heen en terug.
export const KANT = { a: -Math.PI / 2, d: Math.PI / 2, x: Math.PI };
const TIK = 250, // ms; korter is een tik
  DUUR = 2000;
/** zet(hoek) draait de camera. klok is er voor de test. */
export class Kijken {
  constructor(zet, klok = () => performance.now()) {
    Object.assign(this, { zet, klok, hoek: 0, doel: 0, toets: null, sinds: 0, tot: 0 });
  }
  neer(k) {
    if (!(k in KANT)) return false;
    Object.assign(this, { toets: k, doel: KANT[k], sinds: this.klok(), tot: Infinity });
    return true;
  }
  op(k) {
    if (k !== this.toets) return;
    const nu = this.klok();
    this.toets = null;
    this.tot = nu - this.sinds < TIK ? this.sinds + DUUR : nu;
  }
  /** Venster kwijt: het loslaten komt dan nooit binnen. */
  los() {
    this.toets = null;
    this.tot = 0;
  }
  /** Elk beeld, dt in seconden. Geeft true zolang de camera niet rechtuit staat. */
  tik(dt) {
    if (this.klok() >= this.tot) this.doel = 0;
    if (this.hoek === this.doel) return this.hoek !== 0;
    this.hoek += (this.doel - this.hoek) * (1 - Math.exp(-dt * 11));
    if (Math.abs(this.doel - this.hoek) < 0.004) this.hoek = this.doel;
    this.zet(this.hoek);
    return this.hoek !== 0;
  }
}
