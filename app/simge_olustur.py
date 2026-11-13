"""Uygulama simgesi (AppIcon.icns) üretir: ağ düğümleri ve bir alarm düğümü."""
import subprocess
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyBboxPatch

CIKTI = Path(__file__).with_name("AppIcon.icns")


def ciz(yol: Path):
    fig = plt.figure(figsize=(10.24, 10.24), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_alpha(0)
    # macOS simge ızgarası: 824 px kare, köşe yarıçapı ~%22
    ax.add_patch(FancyBboxPatch((0.1, 0.1), 0.8, 0.8, boxstyle="round,pad=0,rounding_size=0.18",
                                fc="#16273d", ec="none"))
    for i, a in enumerate(np.linspace(0, 1, 40)):
        ax.add_patch(FancyBboxPatch((0.1, 0.1 + 0.8 * a), 0.8, 0.8 / 40,
                                    boxstyle="square,pad=0", fc="#2b4c74", ec="none",
                                    alpha=0.6 * (1 - a), clip_on=True))
    merkez = (0.42, 0.5)
    dugumler = [(0.42 + 0.22 * np.cos(t), 0.5 + 0.22 * np.sin(t))
                for t in np.linspace(0.3, 2 * np.pi + 0.3, 7)[:-1]]
    alarm = (0.74, 0.70)
    for p in dugumler + [alarm]:
        ax.plot([merkez[0], p[0]], [merkez[1], p[1]], color="#9fb6d1", lw=5, alpha=0.55,
                solid_capstyle="round")
    ax.plot([dugumler[0][0], alarm[0]], [dugumler[0][1], alarm[1]], color="#e45756", lw=7,
            solid_capstyle="round")
    for p in dugumler:
        ax.add_patch(Circle(p, 0.05, fc="#54a24b", ec="white", lw=5))
    ax.add_patch(Circle(merkez, 0.075, fc="#4c78a8", ec="white", lw=6))
    for r, al in ((0.13, 0.25), (0.1, 0.45)):
        ax.add_patch(Circle(alarm, r, fc="none", ec="#e45756", lw=6, alpha=al))
    ax.add_patch(Circle(alarm, 0.065, fc="#e45756", ec="white", lw=6))
    fig.savefig(yol, transparent=True)
    plt.close(fig)


def main():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        buyuk = d / "simge.png"
        ciz(buyuk)
        iconset = d / "AppIcon.iconset"
        iconset.mkdir()
        for boyut in (16, 32, 128, 256, 512):
            for olcek in (1, 2):
                ad = f"icon_{boyut}x{boyut}{'@2x' if olcek == 2 else ''}.png"
                subprocess.run(["sips", "-z", str(boyut * olcek), str(boyut * olcek), str(buyuk),
                                "--out", str(iconset / ad)], check=True, capture_output=True)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(CIKTI)], check=True)
    print(CIKTI)


if __name__ == "__main__":
    main()
