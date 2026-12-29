"""Yer (Svanstrom) deneyi: PointNet(8) ince ayar ve yontem karsilastirmasi.

Ornek: uv run python tools/yer_deney.py egit --tohum 0 1 2 --adim 1500 --grup 32
       uv run python tools/yer_deney.py olc --bolum dogrulama
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from gokgoz.detector import PointNet, decode, loss_fn, make_target
from gokgoz.evaluate import ImageResult, bootstrap_ci, paired_diff_ci, recall_at_fppi
from gokgoz.tophat import tophat_detect

ONBELLEK = Path("data/svanstrom/onbellek")
BASLANGIC = Path("runs/etiket/temiz_w8_s0/model.pt")
Y, G = 512, 640
PENCERE = 256
HEDEFLER = ("AIRPLANE", "HELICOPTER", "DRONE")
TOHUMLAR = (0, 1, 2)
TOPHAT_KERNEL = (9, 15, 31, 51)
YARICAP, FPPI = (8, 0.5), 0.1
BOYUT = {"0-16": (0, 16), "16-32": (16, 32), "32-64": (32, 64), "64+": (64, 1e9)}


def yukle(bolum):
    d = np.load(ONBELLEK / f"{bolum}.npy", mmap_mode="r")
    k = pd.read_parquet(ONBELLEK / f"{bolum}.parquet")
    return d, k


def kare_bilgisi(k, n, egitim):
    """Kare basina klip, hedef noktalari, boyutlari ve kus yoksayma kutulari."""
    klip = [""] * n
    hedef = [np.zeros((0, 2), np.float32) for _ in range(n)]
    cap = [np.zeros(0, np.float32) for _ in range(n)]
    kus = [np.zeros((0, 3), np.float32) for _ in range(n)]
    for sira, g in k.groupby("sira"):
        i = int(sira)
        klip[i] = g.klip.iloc[0]
        h = g[g.sinif.isin(HEDEFLER)]
        b = g[g.sinif == "BIRD"]
        hedef[i] = h[["x", "y"]].to_numpy(np.float32).reshape(-1, 2)
        cap[i] = h.cap.to_numpy(np.float32).reshape(-1)
        yari = np.maximum(b.cap.to_numpy(np.float32), 8.0)
        yari = yari + 8 if egitim else yari / 2 + 8
        kus[i] = np.column_stack([b[["x", "y"]].to_numpy(np.float32), yari]).reshape(-1, 3)
    return klip, hedef, cap, kus


def sinif_agaci(k):
    """Sinif -> klip -> kare listesi agaci; her sinif esit olasilikla secilir."""
    agac = {s: {} for s in HEDEFLER}
    for sira, klip in k[["sira", "klip"]].itertuples(index=False):
        sinif = klip.rpartition("_")[0]
        if sinif in agac:
            agac[sinif].setdefault(klip, []).append(int(sira))
    return {s: list(v.values()) for s, v in agac.items() if v}


def grup(r, d, hedef, kus, agac, n, aygit):
    """Rastgele 256x256 kirpmalardan yigin, noktalar ve yoksayma maskesi uretir."""
    siniflar = list(agac)
    x, noktalar = [], []
    yoksay = torch.zeros(n, 1, PENCERE // 4, PENCERE // 4, dtype=bool)
    eks = (np.arange(PENCERE // 4) + 0.5) * 4
    for j in range(n):
        hedefli = r.random() < 0.8
        while True:
            sinif = siniflar[r.integers(len(siniflar))]
            klip = agac[sinif][r.integers(len(agac[sinif]))]
            sira = klip[r.integers(len(klip))]
            if not hedefli or len(hedef[sira]):
                break
        p = hedef[sira]
        if hedefli:
            c = p[r.integers(len(p))] + r.uniform(-110, 110, 2) - PENCERE / 2
        else:
            c = r.uniform(0, [G - PENCERE, Y - PENCERE])
        x0, y0 = np.clip(c, 0, [G - PENCERE, Y - PENCERE]).astype(int)
        im = np.array(d[sira, y0 : y0 + PENCERE, x0 : x0 + PENCERE])
        q = p - [x0, y0]
        q = q[((q >= 0) & (q < PENCERE)).all(1)]
        b = kus[sira]
        b = np.column_stack([b[:, 0] - x0, b[:, 1] - y0, b[:, 2]]) if len(b) else b
        if r.random() < 0.5:
            im = im[:, ::-1]
            q = np.column_stack([PENCERE - q[:, 0], q[:, 1]]) if len(q) else q
            b = np.column_stack([PENCERE - b[:, 0], b[:, 1], b[:, 2]]) if len(b) else b
        x.append(im)
        noktalar.append(q)
        for ox, oy, yr in b:
            m = (eks[None] - ox) ** 2 + (eks[:, None] - oy) ** 2 < yr**2
            yoksay[j, 0] |= torch.from_numpy(m)
    x = torch.from_numpy(np.stack(x)).to(aygit)[:, None].float() / 255
    kazanc = torch.from_numpy(r.uniform(0.7, 1.4, (n, 1, 1, 1))).float().to(aygit)
    orta = x.mean((2, 3), keepdim=True)
    return ((x - orta) * kazanc + orta).clamp(0, 1), noktalar, yoksay.to(aygit)


def egit(a):
    aygit = "cuda"
    torch.backends.cudnn.benchmark = True
    d, k = yukle("egitim")
    d = np.asarray(d[:])  # 1,2 GB; rastgele okuma diskten yavas kaliyor
    _, hedef, _, kus = kare_bilgisi(k, len(d), egitim=True)
    agac = sinif_agaci(k)
    for tohum in a.tohum:
        yer = Path("runs/yer") / f"s{tohum}"
        model_yolu = yer / "model.pt"
        if model_yolu.exists():
            continue
        yer.mkdir(parents=True, exist_ok=True)
        torch.manual_seed(tohum)
        m = PointNet(8).to(aygit)
        m.load_state_dict(torch.load(BASLANGIC, weights_only=True))
        opt = torch.optim.AdamW(m.parameters(), 1e-3)
        plan = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.adim, eta_min=0.0)
        olcek = torch.amp.GradScaler()
        r = np.random.default_rng(tohum)
        toplam = 0.0
        for i in range(a.adim):
            x, noktalar, yoksay = grup(r, d, hedef, kus, agac, a.grup, aygit)
            h, o, mk = (t.to(aygit) for t in make_target(noktalar, PENCERE, PENCERE))
            with torch.autocast("cuda"):
                c = m(x)
            kayip = loss_fn(c.float(), h, o, mk, yoksay)
            opt.zero_grad(set_to_none=True)
            olcek.scale(kayip).backward()
            olcek.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(m.parameters(), 5.0)
            olcek.step(opt)
            olcek.update()
            plan.step()
            toplam += float(kayip.detach())
            if (i + 1) % 500 == 0:
                print(f"  adim {i + 1} kayip {toplam / 500:.3f}", flush=True)
                toplam = 0.0
        torch.save(m.state_dict(), model_yolu)
        print("tohum", tohum, "kaydedildi", flush=True)


@torch.no_grad()
def tara(m, d, aygit):
    """Butun kareleri tam cozunurlukte tarar; kare basina (N, 3) tespit dondurur."""
    cikti = []
    for i in range(len(d)):
        x = torch.from_numpy(np.array(d[i])).to(aygit)[None, None].float() / 255
        with torch.autocast("cuda"):
            c = m(x)
        cikti.append(decode(c.float(), k=50)[0].astype(np.float64))
    return cikti


def model_yukle(yol, aygit):
    m = PointNet(8).to(aygit)
    m.load_state_dict(torch.load(yol, weights_only=True))
    return m.eval()


def tophat_tespit(d, kernel):
    return [tophat_detect(np.asarray(d[i]), kernel=kernel) for i in range(len(d))]


def tophat_sec(d, klip, hedef, cap, yok):
    """Dogrulama setinde recall'i en yuksek kernel'i ve o kernel'in tespitlerini secer."""
    en_iyi, en_iyi_k, en_iyi_t = -1.0, TOPHAT_KERNEL[0], None
    for k in TOPHAT_KERNEL:
        t = tophat_tespit(d, k)
        sonuc = [ImageResult(klip[i], t[i], hedef[i], cap[i], yok[i]) for i in range(len(d))]
        r, _ = recall_at_fppi(sonuc, YARICAP, FPPI)
        if r > en_iyi:
            en_iyi, en_iyi_k, en_iyi_t = r, k, t
    return en_iyi_k, en_iyi_t


def yontem_ozet(sonuclar, idx, cap, tohumlar):
    """Bir yontemin tohum listesi icin recall, aralik ve boyut recall'lari."""
    r = [recall_at_fppi(s, YARICAP, FPPI)[0] for s in sonuclar]
    boyut = {}
    for ad, sinir in BOYUT.items():
        rb = [recall_at_fppi(s, YARICAP, FPPI, sinir)[0] for s in sonuclar]
        n_hedef = sum(int(((cap[i] >= sinir[0]) & (cap[i] < sinir[1])).sum()) for i in idx)
        boyut[ad] = {"recall": float(np.mean(rb)), "hedef": n_hedef}
    return {
        "recall": float(np.mean(r)),
        "tohum_id": list(tohumlar),
        "tohumlar": [float(x) for x in r],
        "aralik": list(bootstrap_ci(sonuclar[0], YARICAP, FPPI)),
        "boyut": boyut,
    }


def fark_ozet(a_list, b_list):
    """paired_diff_ci tohum basina; ortalama fark ve tohum 0 araligi."""
    f = [paired_diff_ci(a, b, YARICAP, FPPI) for a, b in zip(a_list, b_list, strict=True)]
    return {
        "fark": float(np.mean([x[0] for x in f])),
        "tohum_farklari": [float(x[0]) for x in f],
        "aralik": [float(f[0][1]), float(f[0][2])],
    }


def kus_yaniti(k, tespitler, ucak_sonuclar):
    """Kus kutularinin, ucak grubunda 0.1 fppi esigini asan tespitle kapsanma orani."""
    kus = k[k.sinif == "BIRD"]
    if not len(kus):
        return {"kutu": 0, "yanit": float("nan"), "tohumlar": []}
    oranlar = []
    for t, s in zip(tespitler, ucak_sonuclar, strict=False):
        _, esik = recall_at_fppi(s, YARICAP, FPPI)
        bulunan = 0
        for sira, x, y, c in kus[["sira", "x", "y", "cap"]].itertuples(index=False):
            det = t[int(sira)]
            if len(det) == 0:
                continue
            r = max(8.0, c / 2)
            d2 = (det[:, 0] - x) ** 2 + (det[:, 1] - y) ** 2
            if np.any((d2 <= r * r) & (det[:, 2] >= esik)):
                bulunan += 1
        oranlar.append(bulunan / len(kus))
    return {"kutu": int(len(kus)), "yanit": float(np.mean(oranlar)), "tohumlar": oranlar}


def yuvarla(x):
    if isinstance(x, dict):
        return {k: yuvarla(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [yuvarla(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return round(float(x), 4)
    if isinstance(x, np.integer):
        return int(x)
    return x


def olc(a):
    aygit = "cuda"
    torch.backends.cudnn.benchmark = True
    d, k = yukle(a.bolum)
    n = len(d)
    klip, hedef, cap, yok = kare_bilgisi(k, n, egitim=False)
    if a.bolum == "dogrulama":
        kernel, tophat_t = tophat_sec(d, klip, hedef, cap, yok)
    else:
        dd, kd = yukle("dogrulama")
        kd_klip, kd_hedef, kd_cap, kd_yok = kare_bilgisi(kd, len(dd), egitim=False)
        kernel, _ = tophat_sec(dd, kd_klip, kd_hedef, kd_cap, kd_yok)
        tophat_t = tophat_tespit(d, kernel)
    yontemler = {
        "havadan": [
            tara(model_yukle(Path(f"runs/etiket/temiz_w8_s{s}/model.pt"), aygit), d, aygit)
            for s in TOHUMLAR
        ],
        "ek": [
            tara(model_yukle(Path(f"runs/yer/s{s}/model.pt"), aygit), d, aygit) for s in TOHUMLAR
        ],
        "tophat": [tophat_t],
    }
    gruplar = {
        "ucak": [i for i in range(n) if klip[i].startswith(("AIRPLANE", "HELICOPTER"))],
        "drone": [i for i in range(n) if klip[i].startswith("DRONE")],
    }
    sonuc = {
        "bolum": a.bolum,
        "fppi": FPPI,
        "yaricap": list(YARICAP),
        "tophat_kernel": kernel,
        "gruplar": {},
    }
    ucak_sonuc = {}
    for g, idx in gruplar.items():
        gs = {}
        for ad, tespitler in yontemler.items():
            sonuclar = [
                [ImageResult(klip[i], t[i], hedef[i], cap[i], yok[i]) for i in idx]
                for t in tespitler
            ]
            if g == "ucak":
                ucak_sonuc[ad] = sonuclar
            gs[ad] = yontem_ozet(sonuclar, idx, cap, TOHUMLAR if ad != "tophat" else (0,))
        sonuc["gruplar"][g] = {"kare": len(idx), "yontemler": gs}
    sonuc["farklar"] = {
        "ucak": {
            "havadan-tophat": fark_ozet(
                ucak_sonuc["havadan"], ucak_sonuc["tophat"] * len(TOHUMLAR)
            ),
            "ek-havadan": fark_ozet(ucak_sonuc["ek"], ucak_sonuc["havadan"]),
        }
    }
    sonuc["kus"] = {
        ad: kus_yaniti(k, tespitler, ucak_sonuc[ad]) for ad, tespitler in yontemler.items()
    }
    sonuc = yuvarla(sonuc)
    yol = Path("docs/sonuclar") / f"yer_{a.bolum}.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    metin = json.dumps(sonuc, indent=2, ensure_ascii=False)
    yol.write_text(metin + "\n", encoding="utf-8")
    print(metin)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    alt = p.add_subparsers(dest="komut", required=True)
    e = alt.add_parser("egit", help="PointNet(8) ince ayar")
    e.add_argument("--tohum", type=int, nargs="+", default=[0, 1, 2])
    e.add_argument("--adim", type=int, default=1500)
    e.add_argument("--grup", type=int, default=32)
    o = alt.add_parser("olc", help="yontemleri olcer")
    o.add_argument("--bolum", default="dogrulama", choices=["dogrulama", "test"])
    a = p.parse_args()
    if a.komut == "egit":
        egit(a)
    else:
        olc(a)


if __name__ == "__main__":
    main()
