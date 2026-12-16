# Canlı laboratuvar testi — 16.12.2026 17:49

- Öğrenme: 90 dk normal trafik → 369 eğitim + 164 doğrulama penceresi
- Kendi modeli olan cihazlar: Mac (gözlemci), lab-istemci, lab-sunucu
- Test: 55 dk, 8 senaryo (2 tur, tohum 2026); 309 pencere, bunların 33 tanesi senaryo aralığında
- Pencere bekleme payı: 120 sn (alarm, pencere bitişinden bu kadar sonra görünür)

## Senaryolar

| # | Senaryo | Başlangıç | Süre |
|---|---|---|---|
| 1 | Büyük aktarım | 17:53:49 | 30 sn |
| 2 | Başarısız bağlantı | 17:59:46 | 40 sn |
| 3 | Ani artış | 18:07:18 | 29 sn |
| 4 | Tarama | 18:14:05 | 33 sn |
| 5 | Tarama | 18:21:33 | 33 sn |
| 6 | Ani artış | 18:27:37 | 30 sn |
| 7 | Büyük aktarım | 18:32:37 | 30 sn |
| 8 | Başarısız bağlantı | 18:37:57 | 40 sn |

## Eşik %99,5

| Yöntem | Yakalanan olay | Yanlış alarm/saat | Alarm kesinliği | Medyan gecikme (pencere) |
|---|---|---|---|---|
| Sabit eşik | 8/8 | 0.0 | 1.00 | 30 sn |
| Ortak IF | 2/8 | 0.0 | 1.00 | 45 sn |
| Cihaz bazlı IF | 2/8 | 1.1 | 0.67 | 45 sn |

## Eşik %99,0

| Yöntem | Yakalanan olay | Yanlış alarm/saat | Alarm kesinliği | Medyan gecikme (pencere) |
|---|---|---|---|---|
| Sabit eşik | 8/8 | 0.0 | 1.00 | 30 sn |
| Ortak IF | 2/8 | 0.0 | 1.00 | 45 sn |
| Cihaz bazlı IF | 2/8 | 2.2 | 0.50 | 45 sn |

## Eşik %98,0

| Yöntem | Yakalanan olay | Yanlış alarm/saat | Alarm kesinliği | Medyan gecikme (pencere) |
|---|---|---|---|---|
| Sabit eşik | 8/8 | 0.0 | 1.00 | 30 sn |
| Ortak IF | 4/8 | 4.3 | 0.56 | 30 sn |
| Cihaz bazlı IF | 2/8 | 3.3 | 0.40 | 45 sn |

## Olay bazında (eşik %99)

| Olay | Sabit eşik | Ortak IF | Cihaz bazlı IF |
|---|---|---|---|
| 1_buyuk_aktarim | ✓ | ✗ | ✗ |
| 2_basarisiz | ✓ | ✓ | ✓ |
| 3_ani_artis | ✓ | ✗ | ✗ |
| 4_tarama | ✓ | ✗ | ✗ |
| 5_tarama | ✓ | ✓ | ✓ |
| 6_ani_artis | ✓ | ✗ | ✗ |
| 7_buyuk_aktarim | ✓ | ✗ | ✗ |
| 8_basarisiz | ✓ | ✗ | ✗ |

![Zaman çizelgesi](zaman_cizelgesi.png)

Ham veriler `veri/` klasöründe: conn.log ve kayit.pcap (her arayüz), olay günlüğü, öğrenme verisi, model, puanlanmış pencereler. `ekran_videosu.mp4`: uygulamanın hızlandırılmış kaydı.

Sınırlar: tek oturum, az sayıda cihaz ve olay; sentetik kullanıcı davranışı gerçek ağ çeşitliliğini temsil etmez. Sonuçlar ön bulgudur.

## Bulgu: Isolation Forest puanının doyması

Sabit eşik 8 olayın 8'ini yanlış alarm olmadan yakaladı; Isolation Forest yöntemleri ise %99 eşiğinde 8'in 2'sini. Nedeni veriyle doğrulandı (lab-istemci, cihaz bazlı model):

| | Bağlantı (30 sn) | Farklı hedef port | Ham IF puanı | Doğrulama yüzdeliği |
|---|---|---|---|---|
| Öğrenmedeki en büyük normal değerler | 14 | 4 | en yüksek 0,669 | — |
| Ani artış | 302 | 2 | 0,591 | %90,2 |
| Tarama | 231 | 231 | 0,630 | %97,0 |
| Başarısız bağlantı | 137 | 3 | 0,587 | %90,2 |
| Büyük aktarım (150 MB) | 6 | 3 | 0,597 | %94,5 |

Normalin 20 katı bağlantı ya da 58 katı farklı port içeren pencereler, en uç *normal* pencereden (0,669) bile daha düşük puan aldı. Isolation Forest, eğitimde gördüğü değer aralığı içinde rastgele bölmeler yapar; aralığın çok dışındaki bir değer, en uç normal noktalarla aynı kenar bölmesine düşer ve onlardan "daha anormal" görünmez (puan doyar). Sabit eşik her özelliğin normal üst sınırına doğrudan baktığı için bu durumdan etkilenmez.

Yorum: Bu laboratuvarda normal trafik az çeşitli ve sapmalar tek bir özellikte çok büyük olduğundan, ölçek dışı sapmalarda kural tabanlı yaklaşım üstün geldi. CICIDS2017 sonuçlarıyla (DDoS'ta sabit eşik %100) tutarlıdır. Cihaz bazlı yaklaşımın avantajı bu oturumda gözlenmedi; 2,2 yanlış alarm/saat ile ortak modelden (0) daha çok yanlış alarm verdi. Tek oturum ve 8 olayla sınırlı bir ön bulgudur.
