"""İlerleme raporu PDF'ini üretir: docs/rapor/ilerleme_raporu.pdf

Sayılar experiments/ altındaki sonuç dosyalarından okunur.
    .venv/bin/python docs/rapor/rapor_olustur.py
"""
import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

KOK = Path(__file__).resolve().parents[2]
CIKTI = Path(__file__).with_name("ilerleme_raporu.pdf")
GORSEL = Path(__file__).with_name("gorseller")
GORSEL.mkdir(exist_ok=True)

pdfmetrics.registerFont(TTFont("Arial", "/System/Library/Fonts/Supplemental/Arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-Bold", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold")
plt.rcParams["font.family"] = "Arial"

ss = getSampleStyleSheet()
for ad in ("Normal", "Title", "Heading1", "Heading2", "Heading3"):
    ss[ad].fontName = "Arial-Bold" if ad != "Normal" else "Arial"
N = ParagraphStyle("N", parent=ss["Normal"], fontSize=10, leading=14, spaceAfter=5)
K = ParagraphStyle("K", parent=N, fontSize=8.5, leading=11, textColor=colors.HexColor("#555555"))
H1 = ParagraphStyle("H1", parent=ss["Heading1"], fontSize=15, spaceBefore=10, spaceAfter=6,
                    textColor=colors.HexColor("#1f3b5c"), keepWithNext=1)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4, keepWithNext=1)
MAD = ParagraphStyle("M", parent=N, leftIndent=12, bulletIndent=2)
UYARI = ParagraphStyle("U", parent=N, backColor=colors.HexColor("#fff4d6"),
                       borderColor=colors.HexColor("#e0b84c"), borderWidth=0.6,
                       borderPadding=6, spaceBefore=6, spaceAfter=10)
HUCRE = ParagraphStyle("H", parent=N, fontSize=8.5, leading=10.5, spaceAfter=0)
HUCRE_B = ParagraphStyle("HB", parent=HUCRE, fontName="Arial-Bold")

YONTEM = {"sabit_esik": "Sabit eşik", "ortak_if": "Ortak IF", "cihaz_bazli_if": "Cihaz bazlı IF"}
SIRA = ["sabit_esik", "ortak_if", "cihaz_bazli_if"]
RENK = {"sabit_esik": "#8c8c8c", "ortak_if": "#4c78a8", "cihaz_bazli_if": "#e45756"}


def p(t, s=N):
    return Paragraph(t, s)


def maddeler(liste):
    return [Paragraph(m, MAD, bulletText="•") for m in liste]


def tablo(veri, genislik, baslik_renk="#1f3b5c"):
    hucreler = [[p(str(h), HUCRE_B if i == 0 else HUCRE) for h in satir]
                for i, satir in enumerate(veri)]
    t = Table(hucreler, colWidths=genislik, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c4d2")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f9fb")]),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def sonuc_oku(etiket):
    d = glob.glob(str(KOK / f"experiments/cicids2017_{etiket}_*"))[0]
    s = pd.read_csv(Path(d) / "sonuclar.csv")
    return s.groupby(["hedef_yanlis_alarm", "yontem"]).mean(numeric_only=True), \
        json.loads((Path(d) / "ayarlar.json").read_text())


resmi, _ = sonuc_oku("resmi")
duz, ayar = sonuc_oku("duzeltilmis")


def yuzde(x):
    return f"%{x * 100:.0f}"


def sonuc_tablosu(df, butce):
    satirlar = [["Yöntem", "Yanlış alarm / saat", "Alarm precision", "ROC-AUC",
                 "Bot", "DDoS", "PortScan"]]
    for y in SIRA:
        r = df.loc[(butce, y)]
        satirlar.append([YONTEM[y], f"{r.yanlis_alarm_saat_basi:.1f}", f"{r.alarm_precision:.2f}",
                         f"{r.roc_auc:.3f}", yuzde(r.yakalama_Bot), yuzde(r.yakalama_DDoS),
                         yuzde(r.yakalama_PortScan)])
    return tablo(satirlar, [3.0 * cm, 2.6 * cm, 2.3 * cm, 2.1 * cm, 1.7 * cm, 1.8 * cm, 2.1 * cm])


# ---------- Grafikler ----------
def grafik_yakalama():
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.3))
    turler = ["Bot", "DDoS", "PortScan"]
    w = 0.26
    for i, y in enumerate(SIRA):
        r = duz.loc[(0.01, y)]
        ax[0].bar([j + (i - 1) * w for j in range(3)],
                  [r[f"yakalama_{t}"] * 100 for t in turler], w, label=YONTEM[y], color=RENK[y])
    ax[0].set_xticks(range(3), turler)
    ax[0].set_ylabel("Yakalanan saldırı penceresi (%)")
    ax[0].set_title("Saldırı türüne göre yakalama (%1 bütçe)", fontsize=10)
    ax[0].legend(fontsize=8, frameon=False)
    butceler = [0.005, 0.01, 0.02]
    for y in SIRA:
        ax[1].plot([duz.loc[(b, y)].yanlis_alarm_saat_basi for b in butceler],
                   [duz.loc[(b, y)].yakalama_Bot * 100 for b in butceler],
                   "o-", color=RENK[y], label=YONTEM[y])
    ax[1].set_xlabel("Cuma günü yanlış alarm / saat")
    ax[1].set_ylabel("Bot pencere yakalama (%)")
    ax[1].set_title("Bot: yanlış alarm – yakalama dengesi", fontsize=10)
    for a in ax:
        a.spines[["top", "right"]].set_visible(False)
        a.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    yol = GORSEL / "yakalama.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_bot_saat():
    # Analiz çıktısı (2026-10-06): cihaz bazlı IF, %1 bütçe, resmî etiketle
    # "normal" sayılan pencerelerde enfekte 5 makinedeki alarm oranı ve
    # bu makinelerden C&C sunucusuna (205.174.165.73) giden bağlantı sayısı.
    saat = [9, 10, 11, 12, 13, 14, 15, 16, 17]
    alarm = [1, 1, 1, 1, 20, 18, 18, 32, 11]
    cc = [0, 724, 726, 756, 735, 756, 750, 503, 14]
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.bar(saat, cc, color="#c9d6e3", label="C&C bağlantı sayısı (Zeek)")
    ax.set_ylabel("C&C bağlantısı / saat")
    ax.axvspan(12.5, 17.5, color="#ffe9b3", alpha=0.5, zorder=0)
    ax.text(15, 820, "Resmî etikette 'BENIGN'", ha="center", fontsize=8.5)
    ax.text(10.7, 820, "Resmî etikette 'Bot'", ha="center", fontsize=8.5)
    ax.set_ylim(0, 900)
    ax2 = ax.twinx()
    ax2.plot(saat, alarm, "o-", color="#e45756", label="Alarm oranı (%)")
    ax2.set_ylabel("Etiketsiz pencerede alarm (%)")
    ax2.set_ylim(0, 40)
    ax.set_xlabel("Yerel saat (7 Temmuz 2017, Cuma)")
    ax.set_xticks(saat)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, frameon=False, loc="upper center",
              bbox_to_anchor=(0.5, -0.2), ncol=2)
    for a in (ax, ax2):
        a.spines[["top"]].set_visible(False)
    fig.tight_layout()
    yol = GORSEL / "bot_saat.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def grafik_akis():
    adimlar = ["PCAP\n(ham trafik)", "Zeek\nconn.log", "Cihaz × 30 sn\nözellik tablosu",
               "Model puanı\n(3 yöntem)", "Eşik\n(doğrulamada)", "Değerlendirme\n(etiketlerle)"]
    fig, ax = plt.subplots(figsize=(9, 1.3))
    ax.set_xlim(0, len(adimlar))
    ax.set_ylim(0, 1)
    ax.axis("off")
    for i, a in enumerate(adimlar):
        ax.add_patch(plt.Rectangle((i + 0.08, 0.15), 0.84, 0.7, fc="#e8eef5", ec="#1f3b5c", lw=1))
        ax.text(i + 0.5, 0.5, a, ha="center", va="center", fontsize=8.5)
        if i < len(adimlar) - 1:
            ax.annotate("", (i + 1.08, 0.5), (i + 0.92, 0.5),
                        arrowprops=dict(arrowstyle="->", color="#1f3b5c"))
    fig.tight_layout()
    yol = GORSEL / "akis.png"
    fig.savefig(yol, dpi=200)
    plt.close(fig)
    return yol


def sayfa_alti(canvas, doc):
    canvas.saveState()
    canvas.setFont("Arial", 8)
    canvas.setFillColor(colors.HexColor("#777777"))
    canvas.drawString(2 * cm, 1.2 * cm, "Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti — İlerleme Raporu")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Sayfa {doc.page}")
    canvas.restoreState()


# ---------- İçerik ----------
s = []
s += [Spacer(1, 1.5 * cm),
      p("Cihaz Davranışına Dayalı Ağ Trafiği<br/>Anormallik Tespiti",
        ParagraphStyle("T", parent=ss["Title"], fontSize=22, leading=28,
                       textColor=colors.HexColor("#1f3b5c"))),
      p("Ara İlerleme Raporu", ParagraphStyle("ST", parent=N, fontSize=13, alignment=TA_CENTER)),
      Spacer(1, 0.4 * cm),
      p("Melih Şenel · Kırşehir Ahi Evran Üniversitesi<br/>Rapor tarihi: 12 Kasım 2026 · "
        "Çalışma dönemi: 6 Ekim 2026",
        ParagraphStyle("A", parent=N, alignment=TA_CENTER, textColor=colors.HexColor("#555555"))),
      Spacer(1, 0.8 * cm),
      p("<b>Durum notu.</b> Bu rapor bir ara ilerleme raporudur. Burada verilen sonuçlar tek bir "
        "eğitim günü ve tek bir test gününe dayanan <b>ön sonuçlardır</b> ve genellenemez. "
        "Danışman görüşü henüz alınmamıştır. İzole sanal laboratuvar kurulmamış, kendi trafik "
        "deneylerimiz henüz yapılmamıştır.", UYARI)]

s += [p("Özet", H1),
      p("Bu çalışmada ağ cihazlarının normal iletişim davranışından sapmaları tespit eden bir "
        "prototip geliştirilmektedir. İlk aşamada kayıtlı trafik üzerinde uçtan uca çalışan bir "
        "hat kuruldu: ham paket kaydı (PCAP) Zeek ile bağlantı kayıtlarına, bunlar cihaz ve "
        "30 saniyelik pencere bazında 13 özelliğe dönüştürüldü ve üç yöntem (sabit eşik, ortak "
        "Isolation Forest, cihaz bazlı Isolation Forest) aynı yanlış alarm bütçesinde "
        "karşılaştırıldı. CICIDS2017 veri setinin Pazartesi kaydı (yalnızca normal trafik) ile "
        "eğitim ve doğrulama, Cuma kaydı (Bot, PortScan, DDoS) ile son test yapıldı."),
      p("Çalışma sırasında resmî etiketlerde bir hata bulundu: Bot (C&amp;C) trafiği öğleden sonra da "
        "sürdüğü hâlde etiketlerde normal görünüyor. Belgelere dayanan bir kuralla düzeltilmiş "
        "etiketlerde, %1 yanlış alarm bütçesinde cihaz bazlı yaklaşım Bot pencerelerinin "
        f"%{duz.loc[(0.01, 'cihaz_bazli_if')].yakalama_Bot * 100:.0f}'unu, ortak model "
        f"%{duz.loc[(0.01, 'ortak_if')].yakalama_Bot * 100:.0f}'ini, sabit eşik "
        f"%{duz.loc[(0.01, 'sabit_esik')].yakalama_Bot * 100:.0f}'ini yakaladı. Buna karşılık "
        "geçmişi olmayan bir adresten gelen DDoS'ta en iyi sonucu basit sabit eşik verdi. "
        "Hipotezin \"benzer tespitte daha az yanlış alarm\" biçimi bu deneyde desteklenmedi; "
        "yöntemlerin farklı sapma türlerinde güçlü olduğu görüldü.")]

s += [p("1. Proje Tanımı", H1),
      tablo([["Başlık", "Değer"],
             ["Araştırma sorusu", "Cihazlara özgü normal trafik profilleri, ortak bir model veya sabit "
              "eşik kullanmaya kıyasla benzer tespit oranında yanlış alarm sayısını azaltabilir mi?"],
             ["Hipotez", "Cihaz bazlı profiller, cihazlar arasındaki kullanım farklarını dikkate "
              "alarak belirli koşullarda yanlış alarmı azaltabilir."],
             ["Temel ayrım", "Anormallik saldırı ile eş anlamlı değildir; planlı yedekleme gibi normal "
              "yoğunluklar da sapma oluşturabilir. Yalnızca trafik özelliklerinden niyet çıkarılamaz."],
             ["Kapsam dışı", "Otomatik engelleme, üretim ürünü, bütün saldırıları yakalama iddiası, "
              "izinsiz ağlarda test, zararlı yazılım çalıştırma."]],
            [3.5 * cm, 12.1 * cm])]

s += [p("2. Şimdiye Kadar Yapılanlar", H1),
      tablo([["Adım", "Yapılan iş", "Çıktı"],
             ["1", "Bilgisayar envanteri çıkarıldı", "MacBook Air M4 (arm64), 16 GB RAM, ~110 GB boş "
              "disk. Ek donanım veya ücretli servis gerekmediği görüldü."],
             ["2", "Geliştirme ortamı kuruldu", "Homebrew, Python 3.12, Zeek 9.0; proje sanal ortamı "
              "(pandas, scikit-learn, streamlit, plotly); Git deposu."],
             ["3", "Özellik çıkarma hattı yazıldı ve elle doğrulandı",
              "conn.log okuyucu, cihaz × pencere özellik tablosu; örnek PCAP'te ham kayıtla birebir kontrol."],
             ["4", "CICIDS2017 verisi indirildi", "Pazartesi PCAP (10.8 GB), Cuma PCAP (8.2 GB), "
              "etiketli akışlar (272 MB); üçünün MD5 özeti resmî değerle aynı."],
             ["5", "Zeek ile işleme", "Pazartesi 66 sn, Cuma 68 sn; en fazla ~140 MB bellek."],
             ["6", "Üç yöntem ve değerlendirme kodu", "Sabit eşik, ortak IF, cihaz bazlı IF; "
              "eşik seçimi, olay ve pencere metrikleri, etiket eşleme."],
             ["7", "İlk deney", "5 seed × 3 yanlış alarm bütçesi; resmî ve düzeltilmiş etiketlerle "
              "iki sürüm; sonuçlar ve ayarlar kayıt altında."]],
            [1.4 * cm, 5.0 * cm, 9.2 * cm])]

s += [p("3. Yöntem", H1),
      Image(str(grafik_akis()), width=16 * cm, height=16 * cm * 1.3 / 9),
      p("Şekil 1. Veri akışı.", K),
      p("3.1 Özellikler", H2),
      p("Her cihaz (bağlantıyı başlatan IP) ve 30 saniyelik pencere için: bağlantı sayısı, farklı "
        "hedef IP ve port sayısı, gönderilen/alınan bayt, paket sayısı, bağlantı süresinin "
        "ortalaması, medyanı ve en büyüğü, TCP başarısız bağlantı oranı, UDP yanıtsız bağlantı "
        "oranı, bağlantılar arası sürenin ortalaması ve standart sapması (toplam 13 özellik). "
        "IP adresi yalnızca gruplama için kullanılır, modele girdi olarak verilmez."),
      p("3.2 Karşılaştırılan yöntemler", H2),
      *maddeler([
          "<b>Sabit eşik:</b> her özellik için eğitimdeki 99. yüzdelik sınır kabul edilir; puan, "
          "sınırın en çok aşıldığı özelliğin oranıdır.",
          "<b>Ortak Isolation Forest:</b> bütün cihazların pencereleriyle tek model.",
          "<b>Cihaz bazlı Isolation Forest:</b> eğitimde en az 200 penceresi olan her cihaz "
          f"({ayar['gecmisli_cihaz_sayisi']} cihaz) için ayrı model; diğerleri ve yeni cihazlar ortak "
          "modelle puanlanır. Puanlar cihazın kendi eğitim dağılımına göre ölçeklenir."]),
      p("3.3 Deney tasarımı", H2),
      tablo([["Bölüm", "Veri", "Pencere"],
             ["Eğitim", "Pazartesi ilk 5 saat (yalnızca normal)", f"{ayar['egitim_pencere']:,}".replace(",", ".")],
             ["Doğrulama", "Pazartesi son ~3 saat (eşik burada seçilir)", f"{ayar['dogrulama_pencere']:,}".replace(",", ".")],
             ["Son test", "Cuma tamamı (~8 saat); Bot, PortScan, DDoS",
              f"{ayar['test_pencere']:,}".replace(",", ".")]],
            [3 * cm, 9 * cm, 3.6 * cm]),
      Spacer(1, 6),
      *maddeler([
          "Zaman sırası korunur; eğitim, doğrulama ve test oturumları karışmaz.",
          "Her yöntemin eşiği doğrulamada aynı hedef yanlış alarm oranına (%0.5, %1, %2) göre seçilir. "
          "Cuma sonuçlarına bakılarak hiçbir model veya eşik ayarı değiştirilmedi.",
          "Etiketler yalnızca değerlendirmede kullanılır, modele verilmez.",
          "Metrikler: saat başına yanlış alarm, alarm precision, ROC-AUC, saldırı türüne göre pencere "
          "yakalama oranı, olay bazında yakalama, tespit gecikmesi.",
          "Isolation Forest yöntemleri 5 farklı seed ile tekrarlandı; ortalamalar verilmiştir."])]

s += [p("4. Teknik Kararlar ve Bulgular", H1),
      p("Çalışma sırasında sonuçları doğrudan etkileyen dört nokta tespit edildi ve gerekçesiyle "
        "kayda geçirildi:"),
      tablo([["Konu", "Sorun", "Karar"],
             ["Zeek çalışma modu", "Hızlı \"bare mode\", kaydın ortasından yakalanan bağlantıların "
              "yönünü ters yazıyor; bu da trafiği yanlış cihaza atfetmek demek.",
              "Tam mod kullanıldı; örnek kayıtta standart çıktıyla birebir aynı sonuç alındı."],
             ["UDP ve \"başarısız bağlantı\"", "Tek yönlü normal UDP trafiği (ör. mDNS) Zeek'te S0 "
              "görünüyor ve %100 başarısız sayılıyordu.",
              "Başarısız oranı yalnızca TCP için; UDP için ayrı \"yanıtsız oran\"."],
             ["Etiket zaman damgaları", "CSV saatleri yerel saat (UTC−3), dakika çözünürlüğünde ve "
              "AM/PM içermiyor (\"1:00\" = 13:00).",
              "Saat &lt; 8 ise +12; Zeek UTC zamanlarıyla eşleşme doğrulandı."],
             ["Bot etiketleri eksik", "Resmî etiketler Bot trafiğini 12:59'da kesiyor; Zeek kayıtları "
              "C&amp;C trafiğinin 17:00'ye kadar sürdüğünü gösteriyor.",
              "Belgelere dayalı kuralla düzeltilmiş etiket sürümü; iki sürüm de raporlanıyor."]],
            [3.3 * cm, 6.5 * cm, 5.8 * cm]),
      Spacer(1, 8),
      KeepTogether([
          Image(str(grafik_bot_saat()), width=16 * cm, height=16 * cm * 3.2 / 9),
          p("Şekil 2. Bot ile enfekte 5 makinede (192.168.10.5, .8, .9, .14, .15) C&amp;C sunucusuna "
            "giden bağlantılar ve resmî etiketle \"normal\" sayılan pencerelerdeki alarm oranı "
            "(cihaz bazlı IF, %1 bütçe). Alarmların arttığı saatlerde C&amp;C trafiği sürüyor; bu "
            "\"yanlış alarmların\" önemli kısmı gerçek Bot trafiğidir.", K)])]

s += [p("5. Sonuçlar", H1),
      p("5.1 Düzeltilmiş etiketlerle (%1 yanlış alarm bütçesi)", H2),
      sonuc_tablosu(duz, 0.01),
      p("Bot / DDoS / PortScan sütunları: o saldırıya ait pencerelerin yüzde kaçında alarm verildiği.", K),
      Spacer(1, 4),
      Image(str(grafik_yakalama()), width=16 * cm, height=16 * cm * 3.3 / 9),
      p("Şekil 3. Solda saldırı türüne göre yakalama, sağda farklı yanlış alarm bütçelerinde Bot "
        "yakalama oranı (düzeltilmiş etiketler).", K),
      p("5.2 %0.5 yanlış alarm bütçesi (düzeltilmiş etiketler)", H2),
      sonuc_tablosu(duz, 0.005),
      p("5.3 Resmî etiketlerle (%1 yanlış alarm bütçesi)", H2),
      sonuc_tablosu(resmi, 0.01),
      p("Resmî etiketlerle öğleden sonraki Bot trafiği \"normal\" sayıldığı için IF yöntemlerinin "
        "yanlış alarm sayısı yüksek görünüyor. Etiket kalitesi sonucu belirleyen bir etken.", K)]

se, oi, cb = (duz.loc[(0.01, y)] for y in SIRA)
s += [p("6. Değerlendirme", H1),
      *maddeler([
          "<b>Hipotez bu biçimiyle desteklenmedi.</b> Aynı bütçede cihaz bazlı ve ortak IF'in yanlış "
          f"alarm sayıları benzer (saatte {cb.yanlis_alarm_saat_basi:.1f} ve {oi.yanlis_alarm_saat_basi:.1f}).",
          "<b>Cihaz bazlı yaklaşım, geçmişi bilinen cihazların sapmasında güçlü.</b> Aynı bütçede Bot "
          f"pencerelerinin {yuzde(cb.yakalama_Bot)}'unu yakaladı (ortak IF {yuzde(oi.yakalama_Bot)}); "
          f"alarm precision en yüksek ({cb.alarm_precision:.2f}).",
          "<b>Yeni cihazdan gelen saldırıda zayıf.</b> DDoS ve PortScan'deki saldırgan adres "
          "(172.16.0.1) Pazartesi günü yalnızca 1 pencerede görüldüğü için cihaz modeli yok; bu "
          "durumda cihaz bazlı yöntem geride kalıyor.",
          f"<b>Hacimsel saldırıda basit yöntem yeterli.</b> Sabit eşik DDoS'un {yuzde(se.yakalama_DDoS)}'ünü "
          "yakaladı. Yöntemlerin birbirini tamamlayabileceği görülüyor.",
          "Bu bulgular araştırma sorusunu \"hangi yöntem hangi tür sapmada iyi?\" yönünde "
          "daraltmayı destekliyor; danışmanla birlikte değerlendirilmeli."])]

s += [p("7. Sınırlılıklar", H1),
      *maddeler([
          "Tek eğitim günü ve tek test günü; Cuma'da yalnızca 9 olay var, olay bazlı metrikler kaba.",
          "Seed tekrarları yalnızca modelin rastgeleliğini ölçer; oturumlar arası değişkenliğin yerini "
          "tutmaz, güven aralığı henüz hesaplanmadı.",
          "Bot etiket düzeltmesi bizim kuralımızdır, veri setinin yazarlarınca doğrulanmamıştır.",
          "CICIDS2017 eski (2017) ve kontrollü bir test ortamıdır; sonuçlar güncel gerçek ağlara "
          "doğrudan aktarılamaz.",
          "Etiket eşlemesi adres çifti ve dakika üzerinden yapılır; CICFlowMeter ile Zeek akışları "
          "birebir aynı değildir."])]

s += [p("8. Sonraki Adımlar", H1),
      tablo([["Öncelik", "İş", "Amaç"],
             ["1", "Danışman görüşü", "Kapsamın ve araştırma sorusunun daraltılması için onay."],
             ["2", "Kalan günler (Salı–Perşembe, ~32 GB)", "Ek test oturumları; günler arası "
              "değişkenlik ve güven aralığı; kaba kuvvet, DoS, web saldırıları."],
             ["3", "Yeni cihaz politikası ve hibrit yöntem", "Geçmişi olmayan cihazlar için ayrı eşik; "
              "sabit eşik + cihaz bazlı model birleşimi."],
             ["4", "Literatür taraması", "Özgün katkının netleştirilmesi."],
             ["5", "İzole sanal laboratuvar (UTM)", "Kendi bağımsız olay günlüğümüzle temiz etiketli "
              "kontrollü deneyler."],
             ["6", "Yerel panel (Streamlit)", "Anormallik puanı ve gözlenen değişimlerin gösterimi."]],
            [1.6 * cm, 5.5 * cm, 8.5 * cm])]

s += [KeepTogether([p("9. Tekrarlanabilirlik", H1),
      p(f"Bütün kod ve ayarlar Git deposunda (<font face='Courier'>~/Documents/ag-anormallik</font>). "
        f"Ortam: Python {ayar['python']}, scikit-learn {ayar['sklearn']}, pandas {ayar['pandas']}, "
        "Zeek 9.0.0, macOS 15.7 (arm64). Deney tek komutla yeniden çalıştırılabilir:"),
      p("<font face='Courier' size='8.5'>.venv/bin/python src/zeek_isle.py &lt;pcap&gt; &lt;cikti_dizini&gt;<br/>"
        ".venv/bin/python src/deney_cicids.py --etiket duzeltilmis</font>", N)])]

s += [p("Kaynakça", H1),
      *maddeler([
          "Sharafaldin, I., Lashkari, A. H., Ghorbani, A. A. (2018). Toward Generating a New Intrusion "
          "Detection Dataset and Intrusion Traffic Characterization. ICISSP 2018, Portekiz.",
          "Engelen, G., Rimmer, V., Joosen, W. (2021). Troubleshooting an Intrusion Detection Dataset: "
          "the CICIDS2017 Case Study. IEEE Security and Privacy Workshops (SPW).",
          "Liu, F. T., Ting, K. M., Zhou, Z.-H. (2008). Isolation Forest. IEEE ICDM 2008.",
          "Zeek Project. Zeek Documentation — conn.log. https://docs.zeek.org/en/master/reference/logs/conn.html",
          "Pedregosa, F. ve ark. (2011). Scikit-learn: Machine Learning in Python. JMLR 12, 2825–2830."])]

doc = SimpleDocTemplate(str(CIKTI), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                        topMargin=1.8 * cm, bottomMargin=2 * cm,
                        title="Ağ Trafiği Anormallik Tespiti — İlerleme Raporu", author="Melih Şenel")
doc.build(s, onFirstPage=sayfa_alti, onLaterPages=sayfa_alti)
print(CIKTI)
