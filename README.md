# Cihaz Davranışına Dayalı Ağ Trafiği Anormallik Tespiti

Üniversite araştırma projesi ve yazılım prototipi. **Durum:** planlama / ilk prototip. Henüz deney sonucu yok.

## Araştırma sorusu
Cihaza özgü normal trafik profilleri oluşturmak, ortak bir model ya da sabit eşik kullanmaya göre benzer tespit oranında yanlış alarm sayısını azaltabilir mi?

## Veri akışı
PCAP → Zeek `conn.log` → cihaz × zaman penceresi özellikleri → model / anormallik puanı → eşik ve alarm birleştirme → yerel panel ve rapor

## Klasörler
- `data/raw/`: indirilen ham veri (Git'e girmez)
- `data/processed/`: özellik tabloları (Git'e girmez)
- `src/`: özellik çıkarma, modeller, değerlendirme
- `notebooks/`: keşif analizleri
- `experiments/`: deney ayarları ve sonuç kayıtları
- `docs/`: literatür notları, veri envanteri, topoloji şeması

## Ağ Gözlem (macOS uygulaması)
Analiz sonuçlarını görselleştiren SwiftUI uygulaması: ağ haritası, günün alarm akışı, cihaz bazında anormallik grafiği, gözlenen sapmalar ve deney sonuçları. Cuma kaydını hızlandırılmış olarak yeniden oynatır.

```bash
.venv/bin/python src/uygulama_verisi.py   # veri.json üret (deney ayarlarıyla aynı)
./app/derle.sh                            # app/dist/Ağ Gözlem.app
```
Sunum için açılış ayarları: `AGGOZLEM_SAAT=16:00 AGGOZLEM_CIHAZ=172.16.0.1 AGGOZLEM_OYNAT=1 "app/dist/Ağ Gözlem.app/Contents/MacOS/AgGozlem"`. Boşluk tuşu oynatır/duraklatır.
