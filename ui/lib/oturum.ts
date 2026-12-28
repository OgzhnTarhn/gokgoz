/** Oturum verisi ve ekranda kullanilan saf hesaplar (React'ten bagimsiz, test edilir). */

export type Kimlik = "known" | "unknown" | "ambiguous" | "unverified" | "pending" | "no_adsb";
export type SaglikDurumu = "no_data" | "ok" | "suspect" | "shifted";

/** id, x, y, azimut, yukseklik, az hizi, yuk hizi, belirsizlik px, durum, ICAO, uzaklik km */
export type HamIz = [number, number, number, number, number, number, number, number, Kimlik, string | null, number | null];

export interface Kare {
  t: number;
  iz: HamIz[];
  adsb: boolean;
  saglik: [SaglikDurumu, number, number];
}

export interface Olay {
  t: number;
  tur: "kimlik" | "adsb" | "saglik";
  iz?: number;
  durum: string;
  kayma_derece?: number;
  ucak?: number;
}

export interface Oturum {
  genislik: number;
  yukseklik: number;
  sure: number;
  adim: number;
  baslangic: string;
  kare: Kare[];
  olay: Olay[];
  izgara: { tur: "az" | "el"; derece: number; px: [number, number][] }[];
  kalibrasyon: { ucak: number; sure_saat: number; belirsizlik_derece: number };
}

export interface Yay {
  id: number;
  parca: { durum: Kimlik; nokta: [number, number][] }[];
}

const YONLER = ["kuzey", "kuzeydoğu", "doğu", "güneydoğu", "güney", "güneybatı", "batı", "kuzeybatı"];

export function yonAdi(derece: number): string {
  return YONLER[Math.round((((derece % 360) + 360) % 360) / 45) % 8];
}

export function kareNo(o: Oturum, t: number): number {
  return Math.max(0, Math.min(o.kare.length - 1, Math.floor(t / o.adim + 1e-9)));
}

/** Oturum saniyesini yerel saate cevirir: 13:00 + 95 sn -> 13:01:35 */
export function saat(o: Oturum, t: number): string {
  const [s, d] = o.baslangic.split(":").map(Number);
  const n = s * 3600 + d * 60 + Math.floor(t);
  return [Math.floor(n / 3600) % 24, Math.floor(n / 60) % 60, n % 60].map((v) => String(v).padStart(2, "0")).join(":");
}

/** Son `saniye` icindeki konumlar; iz kesilmisse yalniz son parca. */
export function kuyruk(o: Oturum, id: number, i: number, saniye = 60): [number, number][] {
  const cikti: [number, number][] = [];
  for (let k = i; k >= 0 && (i - k) * o.adim <= saniye; k--) {
    const iz = o.kare[k].iz.find((z) => z[0] === id);
    if (!iz) break;
    cikti.push([iz[1], iz[2]]);
  }
  return cikti.reverse();
}

/** Zaman seridi icin her izin (zaman, yukseklik) yayi, kimlik degistikce parcalanir. */
export function yaylar(o: Oturum): Yay[] {
  const hepsi = new Map<number, Yay>();
  for (const k of o.kare) {
    for (const z of k.iz) {
      const yay = hepsi.get(z[0]) ?? { id: z[0], parca: [] };
      hepsi.set(z[0], yay);
      const son = yay.parca.at(-1);
      if (son?.durum === z[8]) son.nokta.push([k.t, z[4]]);
      else yay.parca.push({ durum: z[8], nokta: [...(son ? [son.nokta.at(-1)!] : []), [k.t, z[4]]] });
    }
  }
  return [...hepsi.values()];
}

/** Kosulu saglayan bitisik kare araliklari (kesinti ve kayma bantlari). */
export function araliklar(o: Oturum, kosul: (k: Kare) => boolean): [number, number][] {
  const cikti: [number, number][] = [];
  let bas: number | null = null;
  for (const k of o.kare) {
    if (kosul(k) && bas === null) bas = k.t;
    if (!kosul(k) && bas !== null) {
      cikti.push([bas, k.t]);
      bas = null;
    }
  }
  if (bas !== null) cikti.push([bas, o.sure]);
  return cikti;
}

/** Sonraki (yoksa bastan ilk) incelenmemis bilinmeyen cisim olayi. */
export function sonrakiBilinmeyen(o: Oturum, t: number, incelenen: ReadonlySet<number>): Olay | null {
  const aday = o.olay.filter((e) => e.tur === "kimlik" && e.durum === "unknown" && !incelenen.has(e.iz!));
  return aday.find((e) => e.t > t + 0.5) ?? aday[0] ?? null;
}

export function dogrula(v: unknown): Oturum {
  const o = v as Oturum;
  if (!o || !Array.isArray(o.kare) || o.kare.length === 0 || !Array.isArray(o.olay)) {
    throw new Error("Oturum dosyası eksik ya da bozuk.");
  }
  return o;
}
