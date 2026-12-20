# AirControl Studio — Sistem Analizi

**Altan Duran · Sistem Analizi dersi · Final projesi**

## 1. Problem ve çözüm

Bilgisayarda imleci yönetmek, sayfayı kaydırmak veya medya oynatmayı kontrol etmek için çoğunlukla fiziksel giriş aygıtları kullanılır. AirControl Studio, bu işlemlerin bir bölümünü standart bir web kamerasından algılanan el hareketleriyle yapmayı sağlar. Kullanıcı, kamera önünde belirlenmiş hareketleri yaparak sistem komutları gönderebilir. Kalibrasyon ve pratik modu ilk kullanımda hareketlerin güvenli biçimde öğrenilmesini destekler.

## 2. Kapsam ve aktörler

| Aktör / bileşen | Sistemdeki görevi |
| --- | --- |
| Kullanıcı | Kamerayı başlatır, el hareketi yapar, kontrolü kilitler, duraklatır veya ayarları değiştirir. |
| Web kamerası | Görüntü karelerini uygulamaya iletir. |
| Görüntü işleme modeli | Elin eklem noktalarını tahmin eder. |
| İşletim sistemi | İzin verilen fare, kaydırma, ses ve medya komutlarını uygular. |

Uygulama yerel masaüstü yazılımıdır. Üyelik sistemi veya uzak veritabanı gerektirmez. Kamera kareleri kaydedilmez. Kullanıcı tercihleri yerel JSON dosyasında saklanır.

## 3. Fonksiyonel gereksinimler

| İşlev | Beklenen davranış |
| --- | --- |
| Kamera ve algılama | Kullanıcı kamerayı başlatıp durdurabilir. El noktaları algılanır ve isteğe bağlı olarak önizleme üzerinde gösterilir. |
| Fare kontrolü | İmleç taşıma, sol tık, çift tık, sağ tık ve sürükle-bırak işlemleri tanınır. |
| Kaydırma, ses ve medya | Belirlenen el hareketleri uygun sistem komutuna dönüştürülür. |
| Pratik modu | Algılama sonucu arayüzde izlenir. Sistem komutları gönderilmez. |
| Kontrol güvenliği | Kilitleme ve duraklatma komutları otomasyonu engeller. Aktif sürükleme güvenli şekilde sonlandırılır. |
| Ayarlar | Kamera, aktif el, çözünürlük, hassasiyet ve hareket grupları düzenlenebilir. |
| Durum takibi | Aktif hareket, FPS, algılanan el, kilit ve ses durumu arayüzden izlenebilir. |

## 4. Fonksiyonel olmayan gereksinimler

- **Tepki süresi.** Kamera yakalama ve çıkarım ayrı iş parçacıklarında yürütülür. Tek karelik kuyruk eski karelerin birikmesini azaltır.
- **Kararlılık.** One Euro filtresi, ölü bölge, ardışık kare denetimi ve hareket eşikleri yanlış komutları ve imleç titreşimini azaltır.
- **Gizlilik.** Kamera akışı uygulama içinde işlenir. İlk model indirme dışında algılama için internet gerekmez.
- **Kullanılabilirlik.** Türkçe masaüstü arayüzü, hareket kılavuzu, pratik modu ve ayarlanabilir hassasiyet sunulur.
- **Bakım.** Görüntü işleme, hareket sınıflandırma, sistem komutları, arayüz ve yapılandırma ayrı modüllerde tutulur.
- **Uyumluluk.** Hedef ortam Windows, Python 3.11 x64 ve web kamerasıdır. Sistem sesi için Windows ses aygıtı gerekir.

## 5. Veri ve işlem akışı

```mermaid
flowchart TD
    A["Kamera görüntüsü"] --> B["OpenCV ile kare hazırlama"]
    B --> C["MediaPipe el noktaları"]
    C --> D["Hareket sınıflandırma ve filtreleme"]
    D --> E{"Komut göndermek serbest mi?"}
    E -->|Evet| F["Fare, ses veya medya komutu"]
    E -->|Hayır| G["Sistem komutu engellenir"]
    D --> H["Arayüz geri bildirimi"]
    I["Kullanıcı ayarları"] --> D
    I --> E
    I --> J["settings.json"]
```

Kilit, pratik modu, duraklatma ve etkin hareket ayarları komutun yürütülmesini belirler. El kaybolduğunda hareket durumu güvenli şekilde temizlenir.

## 6. Teknoloji ve modüller

| Teknoloji / modül | Kullanım amacı |
| --- | --- |
| Python 3.11 | Uygulama ve iş mantığı |
| PySide6 | Masaüstü arayüzü ve iş parçacıkları |
| OpenCV | Kamera görüntüsü alma |
| MediaPipe | El noktalarını çıkarma |
| NumPy ve One Euro filtresi | Geometrik ölçüm ve imleç yumuşatma |
| PyAutoGUI | Fare ve medya komutları |
| Pycaw / comtypes | Windows ses denetimi |
| JSON | Yerel yapılandırma |

## 7. Kabul ve test senaryoları

| Senaryo | Kabul ölçütü |
| --- | --- |
| Pratik modu | Hareket algılansa bile fare, ses veya medya komutu tetiklenmez. |
| Fare hareketi ve tıklama | Geçerli hareket beklenen komuta dönüştürülür. Kesilen çimdik yanlış tıklama üretmez. |
| Kilit ve duraklatma | Komutlar engellenir ve sürükleme serbest bırakılır. |
| Kamera hatası | Hata arayüzden izlenebilir ve yeniden deneme yapılabilir. |
| Ayarlar | Geçerli ayarlar kaydedilir ve tekrar okunur. Bozuk yapılandırma güvenli biçimde ele alınır. |

20 Aralık 2026 tarihinde 21 çekirdek ve 5 arayüz testi, toplam 26 otomatik test başarılı oldu. Testler sentetik el noktaları ve sahte donanım bileşenleri kullanır. Gerçek kamera, fiziksel giriş aygıtları ve ses çıkışıyla uçtan uca deneme ayrıca yapılmalıdır.

## 8. Sınırlamalar

Elin kadraj dışında kalması, zayıf ışık, kamera çözünürlüğü ve örtüşen parmaklar hareket tanımayı etkileyebilir. Fare eşlemesi birincil ekranı hedefler. Medya komutunun hangi oynatıcıya gideceği işletim sistemine bağlıdır. İlk kurulum paketlerin ve el algılama modelinin indirilebilmesi için internet gerektirir.

## 9. Kullanım

[Kurulum ve kullanım kılavuzuna dön](../README.md).
