/** Oturum verisi ve ekranda kullanilan saf hesaplar (React'ten bagimsiz, test edilir). */

export type Kimlik = "known" | "unknown" | "ambiguous" | "unverified" | "pending" | "no_adsb";
export type SaglikDurumu = "no_data" | "ok" | "suspect" | "shifted";

/** id, x, y, azimut, yukseklik, az hizi, yuk hizi, belirsizlik px, durum, ICAO, uzaklik km */
/** Hareket ipucu (ADR 13); null ya da yoksa karar icin erken. */
export type Hareket = "keskin" | "duz" | null;
export type HamIz = [number, number, number, number, number, number, number, number, Kimlik, string | null, number | null, Hareket?];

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
  /** false: gercek kamera kaydi; yoksa ya da true ise benzetim. */
  benzetim?: boolean;
  /** Yalniz canli izlemede: zamanlar ilk tutulan kareye goredir, o karenin yeri taban saniyesidir. */
  canli?: { oturum: number; taban: number; son_kare: number; gecikme: number };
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
  // Gercek kayitta kareler tam esit aralikli degildir; t'den once gelen son kare aranir.
  let alt = 0;
  let ust = o.kare.length - 1;
  while (alt < ust) {
    const orta = Math.ceil((alt + ust) / 2);
    if (o.kare[orta].t <= t + 1e-9) alt = orta;
    else ust = orta - 1;
  }
  return alt;
}

/** Verilen andan once olmayan ilk karenin zamani; olay iki kare arasina dusebilir. */
export function kareAni(o: Oturum, an: number): number {
  const i = kareNo(o, an);
  if (o.kare[i].t >= an - 1e-9) return o.kare[i].t;
  return o.kare[i + 1]?.t ?? o.sure;
}

/** Oturum saniyesini yerel saate cevirir: 13:00 + 95 sn -> 13:01:35. Baslangic saniye de icerebilir. */
export function saat(o: Oturum, t: number): string {
  const [s, d, sn = 0] = o.baslangic.split(":").map(Number);
  const n = s * 3600 + d * 60 + sn + Math.floor(t);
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

/** Yakin cisimlerin adlari ust uste binmesin: her ad icin asagi kayma, satir sayisi. */
export function adKaymasi(o: Oturum, iz: HamIz[]): number[] {
  const satir = 0.06 * o.yukseklik;
  const konan: [number, number][] = [];
  return iz.map((z) => {
    const x = z[1] + (adSolda(o, z) ? -0.12 : 0.12) * o.genislik;
    let n = 0;
    while (konan.some(([a, b]) => Math.abs(a - x) < 0.13 * o.genislik && Math.abs(b - z[2] - n * satir) < satir * 0.99)) n++;
    konan.push([x, z[2] + n * satir]);
    return n;
  });
}

export const adSolda = (o: Oturum, z: HamIz) => z[1] > o.genislik * 0.75;

/** Canli akis donmus mu? Donmus ekran, bos gokyuzu gibi gorunmemeli. */
export const kesildi = (o: Oturum, simdi: number) => !!o.canli && simdi - o.canli.son_kare > Math.max(10, 5 * o.adim);

export function dogrula(v: unknown): Oturum {
  const o = v as Oturum;
  const olcu = o && [o.genislik, o.yukseklik, o.sure, o.adim].every((x) => Number.isFinite(x) && x > 0);
  const liste = o && [o.kare, o.olay, o.izgara].every(Array.isArray) && o.kare.length > 0;
  const kareler = liste && o.kare.every((k) => Number.isFinite(k?.t) && Array.isArray(k.iz) && Array.isArray(k.saglik));
  const canli = !o?.canli || [o.canli.oturum, o.canli.taban, o.canli.son_kare, o.canli.gecikme].every(Number.isFinite);
  if (!olcu || !kareler || !canli || !o.kalibrasyon || !/^\d{2}:\d{2}(:\d{2})?$/.test(o.baslangic)) {
    throw new Error("Oturum dosyası eksik ya da bozuk.");
  }
  return o;
}
