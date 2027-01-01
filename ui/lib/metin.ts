import { yonAdi, type HamIz, type Hareket, type Kare, type Kimlik, type Olay } from "./oturum.ts";

const sayi = (basamak: number) => new Intl.NumberFormat("tr-TR", { minimumFractionDigits: basamak, maximumFractionDigits: basamak });
export const s0 = (v: number) => sayi(0).format(v);
export const s1 = (v: number) => sayi(1).format(v);
export const s2 = (v: number) => sayi(2).format(v);

export const DURUM: Record<Kimlik, string> = {
  known: "Tanınan uçak",
  unknown: "Bilinmeyen cisim",
  ambiguous: "Belirsiz",
  unverified: "Doğrulanamıyor",
  pending: "İnceleniyor",
  no_adsb: "Uçuş verisi yok",
};

const NEDEN: Record<Kimlik, string> = {
  known: "Yönü, konumunu yayınlayan bir uçakla uyuşuyor.",
  unknown: "Bu yönde konum yayınlayan bir uçak yok.",
  ambiguous: "Bu yönde birden çok uçak var, hangisi olduğu ayırt edilemiyor.",
  unverified: "Kamera kaymış. Eşleşme bulunamaması cismin bilinmediğini göstermez.",
  pending: "Karar için birkaç ölçüm daha gerekiyor.",
  no_adsb: "Güncel uçuş verisi yok, bu yüzden karşılaştırma yapılamıyor.",
};

const HAREKET: Record<NonNullable<Hareket>, string> = {
  keskin: "Uçağa göre çok keskin dönüyor; kuş, drone ya da helikopter olabilir.",
  duz: "Düz ilerliyor, ama kuş da düz uçabilir.",
};

/** "Bilinmeyen" iddiasi ancak kamera yonu denetlendiyse guclu soylenir. */
export function neden(durum: Kimlik, saglik: Kare["saglik"][0], hareket?: Hareket): string {
  if (durum !== "unknown") return NEDEN[durum];
  return `${NEDEN.unknown} ${hareket ? HAREKET[hareket] : "Kuş da olabilir, sistem ayırt edemez."} ${saglik === "ok" ? "Kamera yönü son uçuşlarla doğrulandı." : "Kamera yönü henüz doğrulanmadı, temkinli yorumlayın."}`;
}

export const yer = (z: HamIz) => `${s0(((Math.round(z[3]) % 360) + 360) % 360)}° ${yonAdi(z[3])}, ${s0(z[4])}° yukarıda`;

export function olayMetni(e: Olay): string {
  if (e.tur === "adsb") return e.durum === "koptu" ? "Uçuş verisi kesildi" : "Uçuş verisi geri geldi";
  if (e.tur === "saglik") {
    return e.durum === "shifted" ? `Kamera kaymış, yaklaşık ${e.ucak ? s1(e.kayma_derece ?? 0) : s2(e.kayma_derece ?? 0)}°` : e.durum === "ok" ? "Kamera yönü doğrulandı" : "Kamera yönü şüpheli";
  }
  return `İz ${e.iz}: ${DURUM[e.durum as Kimlik].toLocaleLowerCase("tr-TR")}`;
}

export function saglikMetni(kare: Kare, benzetim = true): { sinif: "" | "dikkat" | "kotu"; baslik: string; aciklama: string } {
  const [durum, kayma, ucak] = kare.saglik;
  if (durum === "shifted" && ucak === 0) {
    return { sinif: "kotu", baslik: "Kamera oynadı, yönlere güvenmeyin", aciklama: `Durağan manzara yaklaşık ${s2(kayma)}° kaymış görünüyor. Bu andan sonra bilinmeyen cisim kararı verilmez.` };
  }
  if (!benzetim && durum === "no_data") {
    return { sinif: "dikkat", baslik: "Kamera yönü ayrıca doğrulanmadı", aciklama: "Yön, bu kaydın kendi uçuşlarıyla bulundu. Bağımsız doğrulama için ikinci bir kayıt gerekir." };
  }
  if (durum === "shifted") {
    return { sinif: "kotu", baslik: "Kamera kaymış, yönlere güvenmeyin", aciklama: `Son ${ucak} uçuş aynı yöne sapıyor, yaklaşık ${s1(kayma)}°. Kamerayı sabitleyip yeniden kalibre edin.` };
  }
  if (durum === "suspect") return { sinif: "dikkat", baslik: "Kamera yönü şüpheli", aciklama: `Son ${ucak} uçuşta ortak bir sapma var. Kesin karar için yeni uçuş bekleniyor.` };
  if (durum === "ok") return { sinif: "", baslik: "Kamera yönü güvenilir", aciklama: `Son ${ucak} uçuş beklenen yerde göründü.` };
  return { sinif: "dikkat", baslik: "Kamera yönü henüz denetlenmedi", aciklama: `Denetim için en az 3 uçuş gerekiyor, şu ana kadar ${ucak} uçuş geçti.` };
}
