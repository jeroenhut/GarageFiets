// Automatische beeldkwaliteit. De oude regeling zette bij een lage beeldsnelheid schaduw en gras uit en, zodra het weer
// soepel liep, weer aan: dat bleef knipperen. Nu gelden twee regels:
//   1. Alleen de scherpte (renderschaal) mag op en neer. Dat zie je nauwelijks, en het helpt het meest.
//   2. Al het andere gaat hooguit één keer omlaag en komt deze rit niet terug. In het nieuwe beeld blijft schaduw altijd aan.
//   3. Levert minder scherpte niets op, dan is niet de videokaart maar de processor de rem. De scherpte gaat dan meteen
//      terug (tot 15.4 bleef het beeld in dat geval de hele rit onscherp zonder dat het sneller ging).
// Lukt een stap omhoog niet, dan onthoudt de regelaar dat en wacht hij steeds langer voor hij het nog eens probeert.
const GEDULD = 8; // metingen van 1,5 s achter elkaar te traag, voor er iets verdwijnt wat je van dichtbij ziet
const rond = v => Math.round(v * 100) / 100;
export class Regelaar {
  // schaal: { min, max, nu }; trappen: [{ naam, doe, zichtbaar }] van minst naar meest zichtbaar
  constructor({ schaal, trappen, doel = 60 }) {
    Object.assign(this, { schaal, trappen, doel });
    this.tijden = [];
    this.som = 0;
    this.laag = this.hoog = 0;
    this.klok = 0; // seconden
    this.wachtTot = 6; // eerst laten laden en inrijden
    this.straf = 30;
    this.proef = null; // laatste stap omhoog: { van, tot }
    this.meting = null; // laatste stap omlaag: { van, snel }, om te zien of hij hielp
    this.processor = 0; // tot deze tijd heeft minder scherpte geen zin
    this.gedaan = [];
    this.fps = null;
  }
  /** Elk beeld: duur in seconden, bezig = er wordt net een stuk kaart geladen. Geeft true als er iets is veranderd. */
  tik(dt, bezig = false) {
    this.klok += dt;
    this.som += dt;
    this.tijden.push(dt);
    if (this.som < 1.5) return false;
    // gemiddelde zonder de traagste 5%: een enkele hapering telt niet mee, maar elk derde beeld te laat wel
    const t = this.tijden.sort((a, b) => a - b).slice(0, Math.max(1, Math.floor(this.tijden.length * 0.95))),
      midden = t.reduce((a, b) => a + b, 0) / t.length;
    this.fps = this.tijden.length / this.som;
    this.tijden = [];
    this.som = 0;
    if (this.klok < this.wachtTot || bezig) return false;
    const snel = 1 / midden;
    if (this.meting) {
      const { van, snel: eerst } = this.meting;
      this.meting = null;
      // verwachte winst als de videokaart de rem is: beeldpunten in het kwadraat. Een vijfde daarvan is het minste.
      const kans = Math.min(this.doel / eerst, (van / this.schaal.nu) ** 2);
      if (snel < this.doel * 0.94 && snel / eerst < 1 + 0.2 * (kans - 1)) {
        this.schaal.nu = van;
        this.processor = this.klok + 240;
        this.laag = this.hoog = 0;
        return this.zet();
      }
    }
    this.laag = snel < this.doel * 0.86 ? this.laag + 1 : 0;
    this.hoog = snel > this.doel * 0.96 ? this.hoog + 1 : 0;
    if (this.laag >= 2) return this.omlaag(snel);
    if (this.hoog >= 5 && this.klok > (this.rust || 0)) return this.omhoog();
    return false;
  }
  /**
   * Zet de tekenschaal een stap lager. Was de laatste stap omhoog te veel, dan gaan we terug en proberen we dat
   * voorlopig niet nog eens. Zo blijft het beeld niet heen en weer gaan.
   */
  omlaag(snel) {
    const s = this.schaal,
      hoeLang = this.laag;
    this.laag = this.hoog = 0;
    if (this.proef && this.klok < this.proef.tot) {
      // de laatste stap omhoog was te veel: terug, en voorlopig niet nog eens
      s.nu = this.proef.van;
      this.proef = null;
      this.rust = this.klok + this.straf;
      this.straf = Math.min(600, this.straf * 4);
      return this.zet();
    }
    // tekenwerk loopt mee met het aantal beeldpunten (schaal in het kwadraat); in één of twee stappen raak
    const lager = rond(Math.max(s.min, Math.min(s.nu - 0.05, s.nu * Math.max(0.8, Math.sqrt(snel / this.doel)))));
    // vergelijken na het afronden: een ondergrens van 0,576 werd anders telkens weer 0,58 (15.19)
    if (lager < s.nu && this.klok >= this.processor) {
      this.meting = { van: s.nu, snel };
      s.nu = lager;
      this.rust = this.klok + this.straf;
      return this.zet();
    }
    const trap = this.trappen.find(q => !this.gedaan.includes(q.naam));
    if (!trap) return false;
    if (trap.zichtbaar && hoeLang < GEDULD) {
      this.laag = hoeLang; // gras en bomen komen niet terug: eerst zeker weten dat het geen druk kruispunt is
      return false;
    }
    this.gedaan.push(trap.naam);
    trap.doe();
    return this.zet();
  }
  omhoog() {
    this.hoog = 0;
    const s = this.schaal;
    if (s.nu >= s.max - 0.001) return false;
    this.proef = { van: s.nu, tot: this.klok + 12 };
    s.nu = Math.min(s.max, s.nu + 0.1);
    return this.zet();
  }
  zet() {
    this.schaal.nu = rond(this.schaal.nu);
    this.wachtTot = this.klok + 1.5; // na een wissel hapert het beeld even; dat telt niet
    return true;
  }
}
