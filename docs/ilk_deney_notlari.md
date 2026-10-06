# İlk Deney: CICIDS2017 (Pazartesi → Cuma) — Ön Sonuçlar

**Tarih:** 2026-10-06 · **Durum:** ön sonuç; tek test günü, genellenemez.

## Kurulum
- Eğitim: Pazartesi ilk 5 saat (5.813 pencere, yalnız normal) · Doğrulama: Pazartesi son 3 saat (3.024 pencere) · Son test: Cuma tamamı (9.450 pencere).
- Pencere 30 sn, 13 özellik, cihaz = bağlantıyı başlatan IP. Eşik doğrulamada hedef yanlış alarm oranına (%0.5 / %1 / %2) göre seçildi; Cuma sonuçlarına bakılarak hiçbir ayar değiştirilmedi.
- IF yöntemleri 5 seed ile tekrarlandı (ortalamalar verildi). Çıktılar: `experiments/cicids2017_resmi_*`, `experiments/cicids2017_duzeltilmis_*`.

## Etiket sorunu (önemli bulgu)
Resmî etiketler Bot trafiğini 12:59'da kesiyor; Zeek kayıtları enfekte 5 makinenin C&C sunucusuyla (205.174.165.73) 17:00'ye kadar konuştuğunu gösteriyor. IF yöntemlerinin "yanlış alarmlarının" çoğu bu makinelerde ve öğleden sonra yoğunlaşıyordu (enfekte makinelerde 09–12 arası %1, 13–17 arası %11–32 alarm oranı). Belgelere dayalı bir kuralla düzeltilmiş etiket sürümü oluşturuldu (`etiketler.bot_duzeltmesi`); iki sürüm de raporlanmalı.

## Düzeltilmiş etiketle sonuçlar (%1 yanlış alarm bütçesi)
| Yöntem | Yanlış alarm / saat | Alarm precision | ROC-AUC | Bot pencere yakalama | DDoS | PortScan |
|---|---|---|---|---|---|---|
| Sabit eşik | 13.3 | 0.46 | 0.76 | %1 | **%100** | %44 |
| Ortak IF | 14.0 | 0.75 | **0.85** | %21 | %44 | %42 |
| Cihaz bazlı IF | 13.1 | **0.84** | 0.84 | **%29** | %15 | %36 |

%0.5 bütçede: cihaz bazlı 6.4 YA/saat ile Bot'un %22'si; ortak IF 6.4 YA/saat ile %8; sabit eşik 9.6 YA/saat ile %1.

## Yorum (temkinli)
- Hipotezin "benzer tespitte daha az yanlış alarm" biçimi bu deneyde **desteklenmedi**: aynı bütçede yanlış alarm sayıları cihaz bazlı ve ortak IF'de benzer.
- Ters yönden bakınca (aynı yanlış alarm bütçesinde tespit) cihaz bazlı yaklaşım, **geçmişi bilinen cihazlardan gelen** sapmada (Bot) daha iyi; geçmişi olmayan saldırganda (172.16.0.1 → DDoS/PortScan) daha kötü.
- Hacimsel saldırılarda (DDoS) basit sabit eşik en iyisi; yöntemler birbirini tamamlıyor olabilir.
- Resmî etiketlerle değerlendirmede tablo çok farklı görünüyor; etiket kalitesi sonucu belirleyen bir etken.

## Sınırlar
Tek eğitim ve tek test günü; 9 olay (olay bazlı metrikler çok kaba); seed değişkenliği oturumlar arası değişkenliğin yerini tutmaz; etiket düzeltmesi yazarlarca doğrulanmadı; CICIDS2017 eski ve sentetik bir ortam.

## Sonraki adımlar
1. Kalan günler (Salı–Perşembe) ile ek test oturumları → değişkenlik ve güven aralığı.
2. Yeni cihaz politikası (geçmişi olmayan cihazlara ayrı eşik / ortak model ağırlığı).
3. Hibrit: sabit eşik + cihaz bazlı model birleşimi.
4. Laboratuvar deneyleri (UTM) — kendi bağımsız olay günlüğümüzle temiz etiket.
