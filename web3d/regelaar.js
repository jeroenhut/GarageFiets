// Automatische beeldkwaliteit. De oude regeling zette bij een lage beeldsnelheid schaduw en gras uit en, zodra het weer
// soepel liep, weer aan: dat bleef knipperen. Nu gelden twee regels:
//   1. Alleen de scherpte (renderschaal) mag op en neer. Dat zie je nauwelijks, en het helpt het meest.
//   2. Al het andere gaat hooguit één keer omlaag en komt deze rit niet terug. In het nieuwe beeld blijft schaduw altijd aan.
// Lukt een stap omhoog niet, dan onthoudt de regelaar dat en wacht hij steeds langer voor hij het nog eens probeert.
export class Regelaar {
  // schaal: { min, max, nu }; trappen: [{ naam, doe }] van minst naar meest zichtbaar
  constructor({ schaal, trappen, doel = 60 }) {
    Object.assign(this, { schaal, trappen, doel });
    this.tijden = [];
    this.som = 0;
    this.laag = this.hoog = 0;
    this.klok = 0; // seconden
    this.wachtTot = 6; // eerst laten laden en inrijden
    this.straf = 30;
    this.proef = null; // laatste stap omhoog: { van, tot }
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
    this.laag = snel < this.doel * 0.86 ? this.laag + 1 : 0;
    this.hoog = snel > this.doel * 0.96 ? this.hoog + 1 : 0;
    if (this.laag >= 2) return this.omlaag(snel);
    if (this.hoog >= 5 && this.klok > (this.rust || 0)) return this.omhoog();
    return false;
  }
  omlaag(snel) {
    this.laag = this.hoog = 0;
    const s = this.schaal;
    if (this.proef && this.klok < this.proef.tot) {
      // de laatste stap omhoog was te veel: terug, en voorlopig niet nog eens
      s.nu = this.proef.van;
      this.proef = null;
      this.rust = this.klok + this.straf;
      this.straf = Math.min(600, this.straf * 4);
      return this.zet();
    }
    if (s.nu > s.min + 0.001) {
      // tekenwerk loopt mee met het aantal beeldpunten (schaal in het kwadraat); in één of twee stappen raak
      s.nu = Math.max(s.min, Math.min(s.nu - 0.05, s.nu * Math.max(0.8, Math.sqrt(snel / this.doel))));
      this.rust = this.klok + this.straf;
      return this.zet();
    }
    const trap = this.trappen.find(q => !this.gedaan.includes(q.naam));
    if (!trap) return false;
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
    this.schaal.nu = Math.round(this.schaal.nu * 100) / 100;
    this.wachtTot = this.klok + 1.5; // na een wissel hapert het beeld even; dat telt niet
    return true;
  }
}
