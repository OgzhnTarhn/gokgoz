"""Etiket hatasi deneyi: ayni model, farkli bozulmus egitim etiketleri, temiz test etiketi.

Kosul adlari: temiz | sabit16 | rastgele16 | eksik50. Sonuna "+tepe" eklenirse etiket egitimden
once goruntudeki yerel tepeye oturtulur. Aynalama/dondurme kullanilmaz; kullanilsaydi sabit
kaymanin yonu karisir ve deney baska bir seyi olcerdi.

Ornek: uv run python tools/etiket_deneyi.py temiz sabit16 sabit16+tepe --tohum 0 1 2
"""

import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from gokgoz.detector import PointNet, decode, loss_fn, make_target
from gokgoz.labels import drop_flights, flight_shift, snap_to_peak

ONBELLEK = Path("data/aot/onbellek")
KIRPMA, PENCERE = 640, 256
HEDEF = r"(?:Airplane|Helicopter)"


def yukle(bolum):
    d = np.load(ONBELLEK / f"{bolum}.npy", mmap_mode="r")
    k = pd.read_parquet(ONBELLEK / f"{bolum}.parquet")
    k["x"], k["y"] = (k.gt_left + k.gt_right) / 2, (k.gt_top + k.gt_bottom) / 2
    k["hedef"] = k.id.str.match(HEDEF)
    return d, k


def etiketle(d, k, kosul, tohum):
    """Hedef etiketlerini kosula gore bozar; (x, y, tutuldu) dondurur."""
    ad, *ek = kosul.split("+")
    tur, sayi = re.fullmatch(r"([a-z]+)(\d*)", ad).groups()
    sayi = float(sayi or 0)
    ucus = k.flight_id.to_numpy()
    xy, tut = k[["x", "y"]].to_numpy(float), np.ones(len(k), bool)
    if tur in ("sabit", "rastgele"):
        kip = {"sabit": "fixed", "rastgele": "random"}[tur]
        xy = xy + flight_shift(ucus, sayi, kip, tohum)
    elif tur == "eksik":
        tut = drop_flights(ucus, sayi / 100, tohum)
    elif tur != "temiz":
        raise ValueError(kosul)
    if "tepe" in ek:
        yaricap = max(1.5 * sayi, 8.0)
        for i in np.flatnonzero(k.hedef.to_numpy()):
            x, y = xy[i]
            x0, y0 = int(np.clip(x - 96, 0, 2448 - 192)), int(np.clip(y - 96, 0, 2048 - 192))
            yama = np.asarray(d[k.sira.iloc[i], y0 : y0 + 192, x0 : x0 + 192])
            yeni, _ = snap_to_peak(yama, np.array([x - x0, y - y0]), yaricap)
            xy[i] = yeni + [x0, y0]
    return xy, tut


def parcalari_hazirla(d, k, aygit):
    """Goruntu parcalarini bir kez keser; yerleri butun kosul ve tohumlarda aynidir."""
    r = np.random.default_rng(1234)
    hedef, gercek = k.hedef.to_numpy(), k[["x", "y"]].to_numpy(float)
    parca, bilgi = [], []
    for sira, g in k.groupby("sira").indices.items():
        ana = g[hedef[g]][0]
        for tur in ("hedef", "arka"):
            if tur == "hedef":
                m = gercek[ana] + r.uniform(-150, 150, 2)
            else:
                m = np.array([r.uniform(0, 2448), r.uniform(0, 2048)])
            x0 = int(np.clip(m[0] - KIRPMA / 2, 0, 2448 - KIRPMA))
            y0 = int(np.clip(m[1] - KIRPMA / 2, 0, 2048 - KIRPMA))
            parca.append(np.array(d[sira, y0 : y0 + KIRPMA, x0 : x0 + KIRPMA]))
            bilgi.append((g, x0, y0, tur == "hedef"))
    return torch.from_numpy(np.stack(parca)).to(aygit), bilgi


class Havuz:
    """Ortak parcalara kosulun etiketlerini baglar, her adimda rastgele pencere keser."""

    def __init__(self, parcalar, k, xy, tut, tohum, aygit):
        self.parca, bilgi = parcalar
        self.r, self.aygit = np.random.default_rng(tohum), aygit
        hedef, gercek = k.hedef.to_numpy(), k[["x", "y"]].to_numpy(float)
        yari = np.maximum(k.cap.to_numpy(float), 8.0)
        self.nokta, self.yoksay = [], []
        for g, x0, y0, _ in bilgi:
            p = xy[g[hedef[g] & tut[g]]] - [x0, y0]
            self.nokta.append(p[((p >= 0) & (p < KIRPMA)).all(1)])
            o = g[~hedef[g]]
            self.yoksay.append(np.column_stack([gercek[o] - [x0, y0], yari[o]]))
        self.merkez = np.flatnonzero([b[3] for b in bilgi])

    def grup(self, n):
        # %70 hedefli parcadan, %30 herhangi birinden.
        idx = np.where(
            self.r.random(n) < 0.7,
            self.r.choice(self.merkez, n),
            self.r.integers(0, len(self.parca), n),
        )
        x, noktalar, yoksay = [], [], torch.zeros(n, 1, PENCERE // 4, PENCERE // 4, dtype=bool)
        eks = (np.arange(PENCERE // 4) + 0.5) * 4
        for j, i in enumerate(idx):
            p = self.nokta[i]
            if len(p) and self.r.random() < 0.8:
                c = p[self.r.integers(len(p))] + self.r.uniform(-110, 110, 2) - PENCERE / 2
            else:
                c = self.r.uniform(0, KIRPMA - PENCERE, 2)
            x0, y0 = np.clip(c, 0, KIRPMA - PENCERE).astype(int)
            x.append(self.parca[i, y0 : y0 + PENCERE, x0 : x0 + PENCERE])
            q = p - [x0, y0]
            noktalar.append(q[((q >= 0) & (q < PENCERE)).all(1)])
            for ox, oy, yr in self.yoksay[i]:
                m = (eks[None] - (ox - x0)) ** 2 + (eks[:, None] - (oy - y0)) ** 2 < (yr + 8) ** 2
                yoksay[j, 0] |= torch.from_numpy(m)
        x = torch.stack(x)[:, None].float() / 255
        kazanc = torch.from_numpy(self.r.uniform(0.7, 1.4, (n, 1, 1, 1))).float().to(self.aygit)
        orta = x.mean((2, 3), keepdim=True)
        return ((x - orta) * kazanc + orta).clamp(0, 1), noktalar, yoksay.to(self.aygit)


def egit(havuz, tohum, adim, grup, aygit, genislik=16):
    torch.manual_seed(tohum)
    m = PointNet(genislik).to(aygit)
    opt = torch.optim.AdamW(m.parameters(), 2e-3, weight_decay=1e-4)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=adim, pct_start=0.1)
    olcek = torch.amp.GradScaler()
    toplam = 0.0
    for i in range(adim):
        x, noktalar, yoksay = havuz.grup(grup)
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
    return m.eval()


@torch.no_grad()
def tara(m, d, aygit):
    """Butun kareleri tam cozunurlukte tarar; (kare, x, y, puan) dizisi dondurur."""
    cikti = []
    for i in range(len(d)):
        x = torch.from_numpy(np.array(d[i])).to(aygit)[None, None].float() / 255
        with torch.autocast("cuda"):
            c = m(x)
        t = decode(c.float(), k=50)[0]
        t = t.cpu().numpy() if hasattr(t, "cpu") else np.asarray(t)
        cikti.append(np.column_stack([np.full(len(t), i), t]))
    return np.concatenate(cikti).astype(np.float32)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("kosul", nargs="+")
    p.add_argument("--tohum", type=int, nargs="+", default=[0, 1, 2])
    p.add_argument("--adim", type=int, default=3000)
    p.add_argument("--grup", type=int, default=32)
    p.add_argument("--genislik", type=int, default=16, help="agin kanal sayisi; hizli model 8")
    p.add_argument("--bolum", default="dogrulama", choices=["dogrulama", "test"])
    p.add_argument("--cikti", type=Path, default=Path("runs/etiket"))
    a = p.parse_args()
    aygit, parcalar = "cuda", None
    torch.backends.cudnn.benchmark = True
    d, k = yukle("egitim")
    dt, _ = yukle(a.bolum)
    ozet_veri = hashlib.sha256((ONBELLEK / "egitim.parquet").read_bytes()).hexdigest()[:16]
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    for tohum in a.tohum:
        for kosul in a.kosul:
            ek = "" if a.genislik == 16 else f"_w{a.genislik}"
            yer = a.cikti / f"{kosul}{ek}_s{tohum}"
            if (yer / f"tespit_{a.bolum}.npy").exists():
                continue
            t0 = time.time()
            yer.mkdir(parents=True, exist_ok=True)
            model_yolu = yer / "model.pt"
            if model_yolu.exists():
                m = PointNet(a.genislik).to(aygit)
                m.load_state_dict(torch.load(model_yolu, weights_only=True))
                m.eval()
            else:
                print(kosul, "tohum", tohum, flush=True)
                xy, tut = etiketle(d, k, kosul, tohum)
                parcalar = parcalar or parcalari_hazirla(d, k, aygit)
                havuz = Havuz(parcalar, k, xy, tut, tohum, aygit)
                m = egit(havuz, tohum, a.adim, a.grup, aygit, a.genislik)
                torch.save(m.state_dict(), model_yolu)
                h = k.hedef.to_numpy()
                hata = np.hypot(*(xy - k[["x", "y"]].to_numpy(float))[h].T)
                bilgi = {
                    "kosul": kosul, "tohum": tohum, "adim": a.adim, "grup": a.grup,
                    "genislik": a.genislik,
                    "commit": commit, "veri": ozet_veri, "sure_sn": round(time.time() - t0, 1),
                    "etiket_hatasi_medyan_px": round(float(np.median(hata)), 2),
                    "etiket_orani": round(float(tut[h].mean()), 3),
                }  # fmt: skip
                (yer / "ozet.json").write_text(json.dumps(bilgi, indent=2), encoding="utf-8")
                del havuz
            np.save(yer / f"tespit_{a.bolum}.npy", tara(m, dt, aygit))
            print(kosul, tohum, f"{time.time() - t0:.0f} sn", flush=True)


if __name__ == "__main__":
    main()
