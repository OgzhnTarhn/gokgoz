"""Tek goruntu dizisi icin kimlik olcutleri: gorunen, izlenen, tek_kimlik.

hedefler: kare basina {hedef_id: (x, y)} sozlugu.
izler: kare basina (M, 4) dizi; sutunlar id, x, y, skor.
"""

import numpy as np
from scipy.optimize import linear_sum_assignment

MIN_KARE = 20
BUYUK = 1e9


def _eslestir(hedefler, izler, esik, yaricap):
    """Kare basina hedef -> iz id eslesmesi; eslesmeyen hedef yok."""
    sonuc = []
    for hedef, iz in zip(hedefler, izler, strict=False):
        iz = np.asarray(iz, dtype=float).reshape(-1, 4)
        iz = iz[iz[:, 3] >= esik]
        if not hedef or len(iz) == 0:
            sonuc.append({})
            continue
        h_id = list(hedef)
        h_xy = np.array([hedef[k] for k in h_id], dtype=float)
        d = np.linalg.norm(h_xy[:, None, :] - iz[None, :, 1:3], axis=2)
        maliyet = np.where(d <= yaricap, d, BUYUK)
        satir, sutun = linear_sum_assignment(maliyet)
        eslesme = {}
        for r, c in zip(satir, sutun, strict=False):
            if d[r, c] <= yaricap:
                eslesme[h_id[r]] = int(iz[c, 0])
        sonuc.append(eslesme)
    return sonuc


def kimlik(hedefler, izler, esik, yaricap=8.0):
    """Gorunen, izlenen ve tek kimlikli hedef sayilari."""
    eslesmeler = _eslestir(hedefler, izler, esik, yaricap)
    gorunen_kare = {}
    izlenen_kare = {}
    iz_kumeleri = {}
    for hedef, eslesme in zip(hedefler, eslesmeler, strict=False):
        for k in hedef:
            gorunen_kare[k] = gorunen_kare.get(k, 0) + 1
            if k in eslesme:
                izlenen_kare[k] = izlenen_kare.get(k, 0) + 1
                iz_kumeleri.setdefault(k, set()).add(eslesme[k])
    gorunen = {k for k, n in gorunen_kare.items() if n >= MIN_KARE}
    izlenen = {k for k in gorunen if izlenen_kare.get(k, 0) * 2 >= gorunen_kare[k]}
    tek = {k for k in izlenen if len(iz_kumeleri.get(k, ())) == 1}
    return {"gorunen": len(gorunen), "izlenen": len(izlenen), "tek_kimlik": len(tek)}
