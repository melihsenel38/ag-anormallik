"""Filmin senaryosu: sahneler, başlıklar ve anlatım cümleleri.

Her cümle (altyazı, ses) çiftidir; ses None ise altyazı okunur. Ses metni,
Türkçe konuşma sentezinin (Yelda) kısaltmaları doğru okuması içindir.
Sayılar experiments/ sonuçlarıyla ve ilerleme raporuyla aynıdır.
"""

SAHNELER = [
    {
        "id": "s01_acilis",
        "baslik": "",
        "gorsel": "Açılış: proje başlığı, alt başlık 'Nasıl çalışır?', küçük bir ağ çizimi canlanır.",
        "cumleler": [
            ("Cihaz davranışına dayalı ağ trafiği anormallik tespiti.", None),
            ("Bu kısa filmde projenin nasıl çalıştığını adım adım göreceğiz.", None),
        ],
    },
    {
        "id": "s02_sorun",
        "baslik": "Sorun",
        "gorsel": ("Bir sunucu (çok bağlantı, yoğun paket akışı) ve iki istemci (az bağlantı). "
                   "Her cihazın yanında bağlantı sayacı. Tek bir yatay eşik çizgisi uygulanınca sunucu "
                   "kırmızı yanar: 'yanlış alarm'. Sonra her cihaza kendi eşiği (kendi normali) verilir, "
                   "sunucu yeşile döner. Son cümlede araştırma sorusu ekranda yazılır."),
        "cumleler": [
            ("Bir ağdaki her cihazın kendine özgü bir iletişim alışkanlığı vardır.", None),
            ("Bir sunucu dakikada yüzlerce bağlantı kurarken, bir istemci yalnızca birkaç bağlantı kurabilir.", None),
            ("Bütün cihazlara tek bir ölçüt uygulanırsa, sunucunun olağan yoğunluğu bile alarm üretebilir.", None),
            ("Projenin sorusu şu: Her cihaz için ayrı bir normal davranış öğrenmek, yanlış alarmları azaltır mı?", None),
        ],
    },
    {
        "id": "s03_veri",
        "baslik": "Veri ve bağlantı kayıtları",
        "gorsel": ("İki gün kartı: Pazartesi (yalnızca normal, 10,8 GB) ve Cuma (Bot, PortScan, DDoS; 8,8 GB). "
                   "Sonra paket akışı bir 'Zeek' huninden geçip conn.log tablosu satırlarına dönüşür "
                   "(sütunlar: zaman, kaynak, hedef, port, protokol, bayt). Sayaç 375.412 bağlantıya, "
                   "süre 66 sn'ye ulaşır."),
        "cumleler": [
            ("Çalışmada CICIDS2017 veri setinin iki günü kullanıldı.",
             "Çalışmada, Si Ay Si Ay Di Es iki bin on yedi veri setinin iki günü kullanıldı."),
            ("Pazartesi yalnızca normal trafik içeriyor; Cuma ise Bot, port taraması ve DDoS saldırıları barındırıyor.",
             "Pazartesi yalnızca normal trafik içeriyor. Cuma ise Bot, port taraması ve Di Dos saldırıları barındırıyor."),
            ("Ham paket kayıtları Zeek ile bağlantı kayıtlarına dönüştürülür: kim, kime, hangi portla, ne kadar veri gönderdi.",
             "Ham paket kayıtları Ziik ile bağlantı kayıtlarına dönüştürülür. Kim, kime, hangi portla, ne kadar veri gönderdi."),
            ("Yaklaşık 11 GB'lık Pazartesi kaydı, 66 saniyede 375 bin bağlantıya dönüştü.",
             "Yaklaşık on bir gigabaytlık Pazartesi kaydı, altmış altı saniyede üç yüz yetmiş beş bin bağlantıya dönüştü."),
        ],
    },
    {
        "id": "s04_ozellikler",
        "baslik": "Cihaz × 30 saniye özellikleri",
        "gorsel": ("Tek bir cihazın zaman çizgisi; bağlantılar zaman ekseninde noktalar. Çizgi 30 saniyelik "
                   "dilimlere bölünür. Bir dilim büyüyüp 13 özelliklik bir karta dönüşür (bağlantı sayısı, farklı "
                   "hedef IP, farklı hedef port, gönderilen bayt, … TCP başarısız oranı …), değer çubuklarıyla. "
                   "Sonunda kartlar bir tablo satırları gibi alt alta dizilir. Gerçek veri: veri['uygulama'] "
                   "pencereleri ve meta.ozellikler."),
        "cumleler": [
            ("Ardından her cihazın trafiği otuz saniyelik pencerelere bölünür.", None),
            ("Her pencere için on üç özellik hesaplanır: bağlantı sayısı, farklı hedef sayısı, gönderilen bayt, başarısız bağlantı oranı gibi.", None),
            ("Böylece her cihazın her yarım dakikası, bir sayı satırıyla özetlenmiş olur.", None),
        ],
    },
    {
        "id": "s05_yontemler",
        "baslik": "Normal davranışı öğrenme",
        "gorsel": ("Pazartesi zaman çizgisi: ilk 5 saat 'Eğitim', son 3 saat 'Doğrulama'. Sonra üç sütun/kart "
                   "sırayla belirir, uygulama renkleriyle: Sabit eşik (gri; özellik çubukları ve her birinde "
                   "kesikli üst sınır çizgisi), Ortak IF (mavi; bütün cihazların noktaları tek bulutta, tek model), "
                   "Cihaz bazlı IF (kırmızı; her cihazın ayrı küçük bulutu ve kendi sınırı; yeni cihaz için "
                   "'geçmiş yok → ortak model' notu)."),
        "cumleler": [
            ("Modeller yalnızca normal trafikle, Pazartesi gününün ilk beş saatiyle eğitilir.", None),
            ("Üç yöntem karşılaştırılır.", None),
            ("Sabit eşik, her özellik için normal günün üst sınırını kullanır.", None),
            ("Ortak model, bütün cihazlar için tek bir Isolation Forest öğrenir.",
             "Ortak model, bütün cihazlar için tek bir ayzoleyşın forest öğrenir."),
            ("Cihaz bazlı yaklaşımda ise yeterli geçmişi olan her cihazın kendi modeli vardır.", None),
        ],
    },
    {
        "id": "s06_isolation",
        "baslik": "Isolation Forest sezgisi",
        "gorsel": ("2 boyutlu nokta bulutu (yoğun küme + bir aykırı nokta, köşede 'temsilî görsel' notu). "
                   "Rastgele dikey/yatay bölme çizgileri birer birer çizilir; aykırı nokta 2-3 bölmede tek "
                   "başına bir hücrede kalır ve kırmızı parlar, sayaç 'bölme: 3'. Aynı anda kümenin içindeki "
                   "bir nokta için bölmeler devam eder, sayaç 'bölme: 11'e çıkar. Son cümlede iki sayaç "
                   "yan yana: 'az bölme = yüksek anormallik puanı'."),
        "cumleler": [
            ("Isolation Forest'ın fikri basittir: veriyi rastgele çizgilerle böler.",
             "Ayzoleyşın forestın fikri basittir: veriyi rastgele çizgilerle böler."),
            ("Olağan noktaları ayırmak için çok sayıda bölme gerekir; olağan dışı bir nokta ise birkaç bölmede yalnız kalır.", None),
            ("Bir noktanın ne kadar çabuk yalnız kaldığı, onun anormallik puanı olur.", None),
        ],
    },
    {
        "id": "s07_esik",
        "baslik": "Alarm eşiği",
        "gorsel": ("Doğrulama verisindeki normal pencere puanlarının histogramı (sağa çarpık). Dikey eşik "
                   "çizgisi sağdan sola kayar ve sağında kalan alan %1 olduğunda durur; etiket '%1 yanlış alarm "
                   "bütçesi'. Sonra üç yöntem için üç ayrı histogram/eşik küçük çoklu olarak yan yana, hepsi %1. "
                   "Son cümlede Cuma verisinin üzerinde bir kilit simgesi ve 'Cuma'ya bakılarak ayar yok'."),
        "cumleler": [
            ("Alarm eşiği, Pazartesinin son üç saatinden oluşan doğrulama verisinde seçilir.", None),
            ("Örneğin yüzde birlik bütçede, normal pencerelerin yalnızca yüzde biri eşiği aşacak şekilde ayarlanır.", None),
            ("Böylece üç yöntem aynı yanlış alarm bütçesiyle adil biçimde karşılaştırılır; Cuma verisine bakılarak hiçbir ayar değiştirilmez.", None),
        ],
    },
    {
        "id": "s08_cuma",
        "baslik": "Cuma: son test",
        "gorsel": ("GERÇEK VERİ: Cuma günü 09:00–17:00 zaman ekseni (yerel saat = UTC-3). Bir oynatma imleci "
                   "soldan sağa ilerler; cihaz bazlı IF'in alarm pencereleri (veri['uygulama'] puanları > 99) "
                   "imleç geçtikçe çubuk/nokta olarak belirir. Saldırı olayları (olaylar: Bot mor, PortScan "
                   "turkuaz, DDoS turuncu) ilgili cümlede bant olarak vurgulanır. Son cümlede etiketlerin "
                   "yanında 'modele verilmez' rozetli bir göz/kilit."),
        "cumleler": [
            ("Ardından modeller, hiç görmedikleri Cuma gününde test edilir.", None),
            ("Sabahtan itibaren Bot trafiği başlar; öğleden sonra port taraması ve DDoS saldırısı gelir.",
             "Sabahtan itibaren Bot trafiği başlar. Öğleden sonra port taraması ve Di Dos saldırısı gelir."),
            ("Gerçek etiketler modele hiç verilmez; yalnızca alarmların doğru olup olmadığını ölçmek için kullanılır.", None),
        ],
    },
    {
        "id": "s09_etiket",
        "baslik": "Bir bulgu: eksik etiketler",
        "gorsel": ("GERÇEK VERİ: Bot bulaşmış 5 makineden (192.168.10.5, .8, .9, .14, .15) C&C sunucusuna "
                   "(205.174.165.73) giden saatlik bağlantı sayısı çubukları (09–17, veri['uygulama'] akislar). "
                   "Üstünde resmî etiket şeridi: 12:59'a kadar 'Bot', sonrası 'BENIGN' (sarı vurgulu). "
                   "Alarm noktaları öğleden sonra yoğunlaşır. Son cümlede şerit düzeltilir: tamamı 'Bot' olur, "
                   "'Resmî' ve 'Düzeltilmiş' iki etiket sürümü rozeti."),
        "cumleler": [
            ("Test sırasında ilginç bir şey fark edildi.", None),
            ("Alarmların bir kısmı, Bot bulaşmış beş makinede öğleden sonra yoğunlaşıyordu.", None),
            ("Kayıtlar incelendiğinde bu makinelerin saldırganın komuta sunucusuyla akşama kadar haberleştiği görüldü; ama resmî etiketler Bot trafiğini öğle saatinde bitiriyordu.", None),
            ("Bu nedenle belgelere dayalı, düzeltilmiş bir etiket sürümü hazırlandı ve iki sürüm de raporlandı.", None),
        ],
    },
    {
        "id": "s10_sonuclar",
        "baslik": "Sonuçlar",
        "gorsel": ("GERÇEK VERİ (veri['deney']['duzeltilmis'], bütçe 0.01): önce 'saatte yanlış alarm' çubukları "
                   "(13,1 / 14,0 / 13,3 benzer). Sonra saldırı türüne göre yakalama gruplu çubukları: Bot "
                   "(cihaz %29 > ortak %21 > sabit %1), DDoS (sabit %100). İlgili cümlede ilgili çubuk vurgulanır. "
                   "Sonda iki kart: 'Bilinen cihazın değişimi → cihaz bazlı güçlü' ve 'Yeni adresten hacimsel "
                   "saldırı → sabit eşik güçlü'; üstte 'Hipotez bu biçimiyle desteklenmedi'."),
        "cumleler": [
            ("Düzeltilmiş etiketlerle, yüzde birlik bütçede üç yöntem saatte yaklaşık on üç ile on dört yanlış alarm üretti.", None),
            ("Cihaz bazlı model, Bot pencerelerinin yüzde yirmi dokuzunu yakaladı; ortak model yüzde yirmi bir, sabit eşik ise yüzde bir.", None),
            ("Buna karşılık DDoS saldırısının tamamını, en basit yöntem olan sabit eşik yakaladı.",
             "Buna karşılık Di Dos saldırısının tamamını, en basit yöntem olan sabit eşik yakaladı."),
            ("Cihaz bazlı model, geçmişini bildiği cihazların değişimini daha iyi fark ediyor; saldırgan ise daha önce hiç görülmemiş bir adresten geldiğinde zorlanıyor.", None),
            ("Yani hipotez bu biçimiyle desteklenmedi; ama her yöntemin farklı bir sapma türünde güçlü olduğu görüldü.", None),
        ],
    },
    {
        "id": "s11_uygulama",
        "baslik": "Ağ Gözlem uygulaması",
        "gorsel": ("varliklar/uygulama_bot.png, uygulama_ddos.png, uygulama_deney.png ekran görüntüleri, "
                   "macOS pencere çerçevesi gibi gölgeli bir kartta. Yavaş yakınlaştırma/kaydırma (Ken Burns). "
                   "2. cümlede DDoS anı görüntüsünde haritaya yakınlaşılır ve alarm düğümü etrafında halka; "
                   "3. cümlede 'Gözlenen sapmalar' paneline (sağ alt) yakınlaşılır."),
        "cumleler": [
            ("Bütün bu süreç, Ağ Gözlem adlı macOS uygulamasıyla görselleştirildi.",
             "Bütün bu süreç, Ağ Gözlem adlı mek o es uygulamasıyla görselleştirildi."),
            ("Uygulama Cuma gününü hızlandırılmış olarak yeniden oynatır; ağ haritasında alarm veren cihazlar kırmızıya döner.", None),
            ("Bir cihaz seçildiğinde, normal profiline göre hangi özelliklerin saptığı gösterilir.", None),
        ],
    },
    {
        "id": "s12_kapanis",
        "baslik": "",
        "gorsel": ("Kapanış: veri akışı özeti tek satırda (PCAP → Zeek → özellikler → model → eşik → alarm) "
                   "ikonlarla belirir; altında 'Sonuçlar tek bir test gününe dayanan ön bulgulardır.' "
                   "Sonra proje başlığı ve 'Melih Şenel · Kırşehir Ahi Evran Üniversitesi' yazısı, yavaş kararma."),
        "cumleler": [
            ("Özetle: paketler bağlantılara, bağlantılar cihaz davranışına, davranıştaki sapmalar da alarmlara dönüşüyor.", None),
            ("Sonuçlar tek bir test gününe dayanan ön bulgulardır. İzlediğiniz için teşekkürler.", None),
        ],
    },
]
