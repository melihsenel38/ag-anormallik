"""Seslendirme yönergesi üretir (insan sesi ya da ses üretim aracı için).

Çıktılar docs/film/seslendirme/ altına yazılır:
  seslendirme_metni.md   okunabilir yönetmen metni: ton, vurgu, duraklama, okunuş, zaman
  ses_araci_metni.txt    ses üretim aracına yapıştırılacak metin (<break time="…"/> etiketli)
  zamanlama.srt          her cümlenin filmdeki zamanı (kayıtları hizalamak için)

Zamanlar build/zamanlama.json'dan (film_olustur.py) okunur; filmle birebir aynıdır.

İşaretler (yönerge metninde):
  /     kısa duraklama  ~0,3 sn
  //    orta duraklama  ~0,6 sn
  ///   uzun duraklama  ~1,0 sn
  *söz* vurgulanacak sözcük
"""
import json
import re
from pathlib import Path

FILM = Path(__file__).resolve().parent
CIKTI = FILM / "seslendirme"
DURAK = {"///": 1.0, "//": 0.6, "/": 0.3}

GENEL = """\
## Genel yönerge

- **Ses karakteri:** Sıcak, güven veren, sakin bir anlatıcı. Belgesel ya da bilim
  programı tonu; reklam coşkusu yok, "yapay zekâ okuyor" tekdüzeliği de yok.
  Dinleyiciyle konuşuyormuş gibi, ama resmî Türkçe.
- **Tempo:** Dakikada yaklaşık 150 sözcük (sakin ama ağır değil). Sayılar ve terimlerde biraz yavaşla.
  Her cümlenin filmde ayrılmış bir süresi var (tablolarda "en fazla"); bunu aşma.
- **Cümle sonları:** Bildirme cümlelerinde ses yavaşça düşsün. Soru cümlesinde
  (sahne 2'nin sonu) ses hafifçe yükselsin.
- **Vurgu:** Yıldızlı (*…*) sözcüklere hafif bir vurgu yeterli; bağırma yok.
  Vurgu, sesi biraz yükseltip sözcüğü azıcık uzatarak yapılır.
- **Duraklamalar:** `/` ≈ 0,3 sn, `//` ≈ 0,6 sn, `///` ≈ 1,0 sn. Virgüllerde doğal
  nefes payı bırak, ama cümle içinde gereksiz uzun durma.
- **Sahne aralarında:** Her sahne başında yaklaşık 0,8 sn sessizlik ve geçiş
  efekti var. Anlatım efektin üstüne binmesin; cümleye zaman kodunda başla.
- **Duygu eğrisi:** Merak (1–2) → anlatıcı ve öğretici (3–7) → gerilim (8–9)
  → dürüst ve dengeli değerlendirme (10) → gururlu ama alçakgönüllü kapanış (11–12).
- **Kayıt:** Her cümleyi ayrı dosya olarak kaydet ya da üret (ör. `s03_2.wav`).
  Böylece filme yerleştirmek kolay olur. Mono, 44,1 kHz ya da 48 kHz, kırpılmasız.

## Okunuş rehberi

| Yazılış | Okunuş | Not |
|---|---|---|
| CICIDS2017 | **si-ay-si-ay-di-es iki bin on yedi** | Harf harf, akıcı; "iki bin on yedi" ayrı söylenir |
| Zeek | **zik** | Kısa "i" |
| DDoS | **di-dos** | "Di"ye hafif vurgu |
| Isolation Forest | **ay-so-ley-şın for-ıst** | İngilizce okunuş; "Forest"ta vurgu ilk hecede |
| macOS | **mek-o-es** | |
| Bot | **bot** | Türkçe gibi |
| port taraması | olduğu gibi | |
| GB | **gigabayt** | "ce-be" değil |
| % | **yüzde** | "Yüzde yirmi dokuz" (sayıdan önce) |
"""

# Sahne başına: ton, cümle başına (seslendirme metni, not)
YONERGE = {
    "s01_acilis": {
        "ton": "Davetkâr, merak uyandıran. Başlığı tane tane, bir belgesel açılışı gibi.",
        "cumleler": [
            ("*Cihaz davranışına dayalı* / ağ trafiği / *anormallik tespiti.*",
             "Başlık gibi oku; her grup arasında kısa nefes. Son sözcükte ses düşsün."),
            ("Bu kısa filmde / projenin *nasıl çalıştığını* / adım adım göreceğiz.",
             "Samimi, davet eden bir ton; hafif gülümseyerek."),
        ],
    },
    "s02_sorun": {
        "ton": "Hikâye anlatır gibi; sorunu sezdiren, son cümlede merak uyandıran.",
        "cumleler": [
            ("Bir ağdaki *her cihazın* / kendine özgü bir *iletişim alışkanlığı* vardır.",
             "Sakin, açıklayıcı."),
            ("Bir *sunucu* dakikada *yüzlerce* bağlantı kurarken, // bir *istemci* yalnızca *birkaç* bağlantı kurabilir.",
             "Karşıtlığı hissettir: 'yüzlerce' geniş, 'birkaç' küçük ve hafif."),
            ("Bütün cihazlara *tek bir ölçüt* uygulanırsa, / sunucunun *olağan* yoğunluğu bile / *alarm* üretebilir.",
             "'Olağan' sözcüğünde hafif ironi; 'alarm'da ciddileş. Ekranda bu anda alarm sesi çalıyor."),
            ("Projenin sorusu şu: /// Her cihaz için *ayrı bir normal davranış* öğrenmek, / *yanlış alarmları azaltır mı?*",
             "'Projenin sorusu şu:'dan sonra uzun durakla. Soru cümlesi: sonunda ses yükselsin."),
        ],
    },
    "s03_veri": {
        "ton": "Bilgilendirici, net. Sayılarda yavaşla.",
        "cumleler": [
            ("Çalışmada *si-ay-si-ay-di-es iki bin on yedi* veri setinin *iki günü* kullanıldı.",
             "Veri setinin adını akıcı ama anlaşılır söyle."),
            ("*Pazartesi* yalnızca *normal* trafik içeriyor; // *Cuma* ise / *Bot*, / *port taraması* / ve *di-dos* saldırıları barındırıyor.",
             "Pazartesi rahat ve düz; Cuma kısmında saldırı adlarını sayar gibi, her biri arasında kısa durak."),
            ("Ham paket kayıtları *zik* ile bağlantı kayıtlarına dönüştürülür: // *kim*, *kime*, *hangi portla*, *ne kadar veri* gönderdi.",
             "İki noktadan sonra durakla; dört soruyu ritmik, sayar gibi söyle."),
            ("Yaklaşık *on bir gigabaytlık* Pazartesi kaydı, / *altmış altı saniyede* / *üç yüz yetmiş beş bin* bağlantıya dönüştü.",
             "Hafif etkilenmiş bir ton: 'altmış altı saniyede' hızın şaşırtıcılığını taşısın."),
        ],
    },
    "s04_ozellikler": {
        "ton": "Öğretici, adım adım; ekrandaki animasyonla eşzamanlı ilerliyor hissi.",
        "cumleler": [
            ("Ardından her cihazın trafiği / *otuz saniyelik* pencerelere bölünür.",
             "'Otuz saniyelik'te hafif vurgu."),
            ("Her pencere için / *on üç özellik* hesaplanır: // bağlantı sayısı, / farklı hedef sayısı, / gönderilen bayt, / başarısız bağlantı oranı gibi.",
             "Listeyi akıcı ama tane tane oku; 'gibi'de ses düşsün."),
            ("Böylece her cihazın / her *yarım dakikası*, / bir *sayı satırıyla* özetlenmiş olur.",
             "Toparlayıcı, tatmin eden bir ton."),
        ],
    },
    "s05_yontemler": {
        "ton": "Düzenli ve dengeli; üç yöntemi aynı ağırlıkla tanıt.",
        "cumleler": [
            ("Modeller yalnızca *normal trafikle*, // Pazartesi gününün *ilk beş saatiyle* eğitilir.",
             ""),
            ("*Üç yöntem* karşılaştırılır.",
             "Kısa, kesin cümle. Ardından doğal bir nefes."),
            ("*Sabit eşik*, / her özellik için normal günün *üst sınırını* kullanır.",
             "Yöntem adını başlık gibi vurgula."),
            ("*Ortak model*, bütün cihazlar için *tek bir* *ay-so-ley-şın for-ıst* öğrenir.",
             "'Tek bir'de hafif vurgu: karşıtlık sonraki cümlede gelecek."),
            ("*Cihaz bazlı* yaklaşımda ise / yeterli geçmişi olan *her cihazın* / *kendi modeli* vardır.",
             "Projenin asıl fikri; biraz daha sıcak ve vurgulu."),
        ],
    },
    "s06_isolation": {
        "ton": "Sezgisel, keyifli; bir bilmece çözer gibi.",
        "cumleler": [
            ("*Ay-so-ley-şın for-ıst'ın* fikri *basittir*: / veriyi *rastgele çizgilerle* böler.",
             "'Basittir'den sonra durakla, sonra açıklamayı ver."),
            ("Olağan noktaları ayırmak için *çok sayıda* bölme gerekir; // olağan dışı bir nokta ise *birkaç bölmede* / *yalnız kalır*.",
             "'Yalnız kalır'ı biraz yavaşlatarak bitir; ekranda nokta ayrılıyor."),
            ("Bir noktanın / *ne kadar çabuk* yalnız kaldığı, // onun *anormallik puanı* olur.",
             "Sonuç cümlesi; net ve tok."),
        ],
    },
    "s07_esik": {
        "ton": "Titiz, güven veren; 'adil karşılaştırma' vurgusu.",
        "cumleler": [
            ("Alarm eşiği, / Pazartesinin *son üç saatinden* oluşan / *doğrulama verisinde* seçilir.",
             ""),
            ("Örneğin *yüzde birlik* bütçede, / normal pencerelerin yalnızca *yüzde biri* / eşiği aşacak şekilde ayarlanır.",
             "Sayıları net söyle."),
            ("Böylece üç yöntem / *aynı yanlış alarm bütçesiyle* / *adil* biçimde karşılaştırılır; // Cuma verisine bakılarak / *hiçbir ayar* değiştirilmez.",
             "İkinci yarıda kararlı, ilkesel bir ton."),
        ],
    },
    "s08_cuma": {
        "ton": "Hafif gerilim; sınav günü havası.",
        "cumleler": [
            ("Ardından modeller, / *hiç görmedikleri* / *Cuma* gününde test edilir.",
             "'Hiç görmedikleri'nde vurgu."),
            ("Sabahtan itibaren *Bot* trafiği başlar; / öğleden sonra *port taraması* ve *di-dos* saldırısı gelir.",
             "Olayları zaman sırasıyla, gerilim artarak anlat. Ekranda alarmlar beliriyor."),
            ("Gerçek etiketler *modele hiç verilmez*; // yalnızca alarmların *doğru olup olmadığını* ölçmek için kullanılır.",
             "İlkesel ve sakin; önemli bir güvence veriyorsun."),
        ],
    },
    "s09_etiket": {
        "ton": "Keşif anı; merak ve hafif şaşkınlık, sonra çözüme ulaşan bir rahatlama.",
        "cumleler": [
            ("Test sırasında *ilginç bir şey* fark edildi.",
             "Sır verir gibi, biraz alçak sesle. Cümleden sonra doğal bir durak."),
            ("Alarmların bir kısmı, / *Bot bulaşmış beş makinede*, / *öğleden sonra* yoğunlaşıyordu.",
             ""),
            ("Kayıtlar incelendiğinde / bu makinelerin saldırganın *komuta sunucusuyla* / *akşama kadar* haberleştiği görüldü; // ama resmî etiketler / Bot trafiğini / *öğle saatinde* bitiriyordu.",
             "Uzun cümle; nefesi iki noktalı virgüle göre ayarla. 'ama'dan sonra çelişkiyi hissettir."),
            ("Bu nedenle / belgelere dayalı, / *düzeltilmiş* bir etiket sürümü hazırlandı // ve *iki sürüm de* raporlandı.",
             "Çözüme ulaşmış, dürüst ve şeffaf bir ton."),
        ],
    },
    "s10_sonuclar": {
        "ton": "Nesnel ve dengeli; sayıları net ver. Abartma ya da hayal kırıklığı yok.",
        "cumleler": [
            ("Düzeltilmiş etiketlerle, / *yüzde birlik* bütçede / üç yöntem saatte yaklaşık / *on üç ile on dört* yanlış alarm üretti.",
             "'Benzer' sonucu sakin söyle."),
            ("*Cihaz bazlı* model, Bot pencerelerinin *yüzde yirmi dokuzunu* yakaladı; // ortak model *yüzde yirmi bir*, / sabit eşik ise *yüzde bir*.",
             "Üç sayıyı merdiven gibi, azalan bir sırayla söyle. Ekranda çubuklar beliriyor."),
            ("Buna karşılık / *di-dos* saldırısının *tamamını*, // en basit yöntem olan / *sabit eşik* yakaladı.",
             "Hafif bir sürpriz tonu; 'sabit eşik'i açıkça vurgula."),
            ("Cihaz bazlı model, / *geçmişini bildiği* cihazların değişimini daha iyi fark ediyor; // saldırgan ise / daha önce *hiç görülmemiş* bir adresten geldiğinde / zorlanıyor.",
             "Açıklayıcı; iki kısmı karşılaştırmalı bir ritimle oku."),
            ("Yani / hipotez *bu biçimiyle* desteklenmedi; /// ama *her yöntemin* / farklı bir sapma türünde *güçlü* olduğu görüldü.",
             "Dürüst ve olgun. Uzun duraktan sonra ikinci yarı umut veren, olumlu bir sonuçla bitsin."),
        ],
    },
    "s11_uygulama": {
        "ton": "Gururlu ama alçakgönüllü; bir ürünü tanıtır gibi canlı.",
        "cumleler": [
            ("Bütün bu süreç, / *Ağ Gözlem* adlı / *mek-o-es* uygulamasıyla görselleştirildi.",
             "'Ağ Gözlem'i özel ad olarak, net söyle."),
            ("Uygulama Cuma gününü / *hızlandırılmış* olarak yeniden oynatır; // ağ haritasında / alarm veren cihazlar / *kırmızıya* döner.",
             "Görüntüyü anlatır gibi."),
            ("Bir cihaz seçildiğinde, / normal profiline göre / *hangi özelliklerin saptığı* gösterilir.",
             ""),
        ],
    },
    "s12_kapanis": {
        "ton": "Toparlayıcı ve sıcak; son cümlede yavaşla, nazik bir kapanış.",
        "cumleler": [
            ("Özetle: /// *paketler* bağlantılara, / *bağlantılar* cihaz davranışına, // davranıştaki *sapmalar* da / *alarmlara* dönüşüyor.",
             "Ritmik bir zincir gibi; her halkada hafif vurgu, sonunda ses düşsün."),
            ("Sonuçlar / tek bir test gününe dayanan / *ön bulgulardır*. /// İzlediğiniz için *teşekkürler*.",
             "Birinci cümle dürüst ve ölçülü. Uzun durak. 'Teşekkürler' sıcak ve gülümseyerek."),
        ],
    },
}


def zaman_kodu(sn, srt=False):
    sn = max(sn, 0)
    s, ms = int(sn), int(round((sn - int(sn)) * 1000))
    if ms == 1000:
        s, ms = s + 1, 0
    if srt:
        return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d},{ms:03d}"
    return f"{s // 60:02d}:{s % 60:02d}.{ms // 100}"


def sade(metin):
    return metin.replace("*", "").replace("///", "").replace("//", "").replace("/", "").replace("  ", " ") \
        .replace(" ,", ",").replace(" ;", ";").replace(" :", ":").replace(" .", ".").strip()


def ses_araci(metin):
    """Yönerge işaretlerini <break> etiketlerine çevirir; vurgu işaretlerini kaldırır."""
    m = metin.replace("*", "")
    m = re.sub(r"\s*(/{1,3})\s*", lambda e: f' <break time="{DURAK[e.group(1)]:.1f}s"/> ', m)
    return re.sub(r"\s+", " ", m).strip()


def tahmini_sure(metin, kelime_dk=150):
    """İnsan anlatıcı için kaba süre tahmini: sözcükler + işaretli duraklamalar (sn)."""
    # tireli okunuşlar (si-ay-si-ay-di-es) her parça yarım sözcük sayılır
    sozcuk = sum(1 + 0.5 * (w.count("-")) for w in re.findall(r"[\w-]+", sade(metin)))
    durak = sum(DURAK[d] for d in re.findall(r"/{1,3}", metin))
    return sozcuk * 60 / kelime_dk + durak


def main():
    zam = json.loads((FILM / "build" / "zamanlama.json").read_text())
    CIKTI.mkdir(exist_ok=True)
    md = ["# Seslendirme Metni ve Yönergesi",
          "",
          "*Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti — tanıtım filmi*",
          "",
          f"Toplam süre: **{zaman_kodu(sum(z['T'] for z in zam))}** · 12 sahne · "
          f"{sum(len(z['cumleler']) for z in zam)} cümle. Zaman kodları filmin başından itibarendir "
          "(dakika:saniye.onda biri).",
          "",
          GENEL,
          "## Sahne sahne metin",
          "",
          "Her cümlede **başla** sütunu, sesin filmde başlaması gereken an; **en fazla** sütunu, "
          "bir sonraki cümleye kadarki süredir. Kayıt bundan uzun olursa sonraki cümleyle çakışır. "
          "**Tahmini** sütunu, dakikada 150 sözcük ve işaretli duraklamalarla kaba bir süre tahminidir.",
          ""]
    arac, srt, no, sigmayan = [], [], 1, []
    for k, z in enumerate(zam):
        y = YONERGE[z["id"]]
        baslik = z["baslik"] or ("Açılış" if k == 0 else "Kapanış")
        md += [f"### Sahne {k + 1} — {baslik}  `{zaman_kodu(z['film_bas'])}–{zaman_kodu(z['film_bas'] + z['T'])}`",
               "", f"**Ton:** {y['ton']}", "",
               "| # | Başla | En fazla | Tahmini | Seslendirme (/ durak, *vurgu*) | Yönerge |",
               "|---|---|---|---|---|---|"]
        arac.append(f"[Sahne {k + 1} — {baslik}]")
        cumleler = z["cumleler"]
        for i, ((bas, son, alt, _), (seslendirme, notu)) in enumerate(zip(cumleler, y["cumleler"])):
            sonraki = cumleler[i + 1][0] if i + 1 < len(cumleler) else z["T"] - 0.3
            pay = sonraki - bas - 0.15
            film_bas = z["film_bas"] + bas
            tahmin = tahmini_sure(seslendirme)
            uyari = " ⚠️ sığmayabilir: duraklamaları kısalt ya da biraz hızlı oku" if tahmin > pay else ""
            if uyari:
                sigmayan.append((z["id"], i + 1, tahmin, pay))
            md.append(f"| {i + 1} | {zaman_kodu(film_bas)} | {pay:.1f} sn".replace(".", ",")
                      + f" | ~{tahmin:.1f} sn".replace(".", ",") + f" | {seslendirme} | {(notu or '—') + uyari} |")
            arac.append(ses_araci(seslendirme))
            srt += [str(no), f"{zaman_kodu(film_bas, True)} --> {zaman_kodu(z['film_bas'] + son, True)}",
                    alt, ""]
            no += 1
        md += ["", "**Altyazıdaki metin (kontrol için):** " + " ".join(c[2] for c in cumleler), ""]
        arac.append("")
    (CIKTI / "seslendirme_metni.md").write_text("\n".join(md))
    (CIKTI / "ses_araci_metni.txt").write_text(
        "Ses üretim aracına sahne sahne yapıştırın. <break> etiketleri duraklamadır.\n"
        "Her cümleyi ayrı üretmek, filme hizalamayı kolaylaştırır.\n\n" + "\n".join(arac))
    (CIKTI / "zamanlama.srt").write_text("\n".join(srt))
    # tutarlılık: yönerge metni altyazıyla aynı sözcükleri mi taşıyor? (okunuş değişiklikleri hariç)
    for z in zam:
        for (_, _, alt, _), (s, _) in zip(z["cumleler"], YONERGE[z["id"]]["cumleler"]):
            a = set(re.findall(r"\w+", alt.lower()))
            b = set(re.findall(r"\w+", sade(s).lower()))
            eksik = a - b - {"cicids2017", "zeek", "ddos", "isolation", "forest", "forest", "macos", "11", "gb", "66",
                             "375", "bin", "lık", "ın"}
            if len(eksik) > 2:
                print(f"UYARI {z['id']}: altyazıdan eksik sözcükler {sorted(eksik)}")
    for sid, i, t, p in sigmayan:
        print(f"SIĞMAYABİLİR {sid} #{i}: tahmini {t:.1f} sn > en fazla {p:.1f} sn")
    print(f"Yazıldı: {CIKTI}")


if __name__ == "__main__":
    main()
