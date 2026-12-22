# AirControl Studio

**NOT: Pojeyi kütüphane kurulumları için Baslat.bat uzantılı dosya ile çalıştırmanız gerekmektedir.**

**Altan Duran · Sistem Analizi dersi · Final projesi**

Web kamerası ve el hareketleriyle fare, kaydırma, ses ve medya denetimi. Arayüz Türkçedir. İlk açılışta kamera kapalıdır. Kamera görüntüleri yerel bellekte işlenir. Uygulama görüntü kaydetmez ve sunucuya göndermez.

## Proje özeti

AirControl Studio, bilgisayarda sık kullanılan giriş ve medya işlemlerini temassız el hareketleriyle gerçekleştirmeye yönelik bir masaüstü uygulamasıdır. Web kamerasından alınan görüntü MediaPipe ile analiz edilir. Belirlenen hareketler, kilit ve pratik modu gibi kontrol koşulları denetlendikten sonra işletim sistemi komutlarına dönüştürülür.

- Fare hareketi, tıklama, sürükle-bırak ve kaydırma
- Sistem sesi ve medya denetimi
- Canlı kamera önizlemesi ve el iskeleti
- Pratik modu, kontrol kilidi ve hassasiyet ayarları

![AirControl Studio canlı kontrol ekranı](docs/arayuz.png)

**[Sistem Analizi dokümanı](docs/Sistem-Analizi.md)** — Problem tanımı, sistem aktörleri, fonksiyonel ve fonksiyonel olmayan gereksinimler, veri akışı, mimari ve kabul ölçütleri.

**Test durumu.** 20 Aralık 2026 tarihli otomatik kontrolde 26 test başarılı oldu. Sentetik el noktaları ve sahte aygıtlar kullanıldı. Gerçek kamera ve fiziksel cihazlarla deneme ayrıca yapılmalıdır.

## Windows'ta ilk kurulum

1. [Python 3.11 x64](https://www.python.org/downloads/windows/) kur. Kurulum ekranında Python'ı PATH'e ekle.
2. GitHub'dan indirilen ZIP'i kullanıcı hesabının yazabildiği bir yere çıkar. `Baslat.bat` ve `main.py` dosyalarının bulunduğu klasörü aç. Arşivin içinden çalıştırma.
3. **Baslat.bat** dosyasına çift tıkla. Başlatıcı proje içinde ayrı bir `.venv` oluşturur. Paket kurulumunu ve denetimini tamamlayınca pencereyi açar.
4. İlk açılışta internet gerekir. Uygulama modelin yaklaşık 7,8 MB boyutundaki sürümünü Google'dan indirip doğrular. **Model hazır** yazısını bekle.
5. **Kullanım Kılavuzu → Pratik Modunu Aç** ile başla. İzin sorulursa kameraya erişim ver. Kartları denedikten sonra pratik modunu kapat, elini kadrajdan çıkar ve yeniden göster.

Paketler değişmediği ve model sağlam olduğu sürece yeniden indirme yapılmaz. İlk kurulumda sanal ortamın ve modelin yazılabilmesi için proje klasöründe yazma izni gerekir.

## İlk dakika

| Amaç | Hareket |
| --- | --- |
| İmleci taşı | Başparmağını işaret ucundan uzak tut. Sadece işaret parmağını uzat ve iç çerçevede hareket ettir. |
| Sol tık | İmleci hedefe götür. Başparmakla işaret ucunu kısaca birleştirip ayır. |
| Çift tık | Aynı hedef üzerinde iki çimdiği 0,45 sn içinde tamamla. |
| Sürükle | Çimdiği 0,35 sn tut. Elini taşı ve parmaklarını ayır. |
| Sağ tık | İşaret ve orta parmağını V biçiminde açıp uçlarını yaklaştır. |
| Ses | İşaret ve serçe parmağını açık tut. Başparmak ile işaret ucu arasındaki mesafeyi değiştir. |
| Kaydır | Dört parmak açıkken avucunu dikey olarak taşı. |
| Oynat / duraklat | Dört parmağın kapalıyken başparmağını yukarı uzat. |
| Sonraki / önceki | Dört parmağın kapalıyken başparmağını önizlemede sağa / sola uzat. |
| Kilitle / aç | Başparmağını gizleyerek 1,2 sn yumruk yap. Yeniden kullanmak için pozu bozup tekrarla. |

Çift tıkta ilk tıklama hemen gönderilir. İkinci kısa temas aynı noktaya ikinci tıklamayı gönderir. Sisteminin çift tıklama aralığı kısaysa Ayarlar'daki değeri de kısalt. Medya komutları aktif sistem oynatıcısına gider. Birden fazla oynatıcı açıkken hedefi işletim sistemi seçer.

## Kontrolü durdurma

- **Esc**, uygulama penceresi odaktayken sistem komutlarını kilitler. Bu kilit Windows oturumunu kilitlemez. Fareyi köşeye iterek durdurma özelliği kapalıdır.
- **Duraklat** ile hareket algılamayı ve komutları durdurabilirsin. Görüntü akışı sürer. Devam ettikten sonra elini kadrajdan çıkarıp yeniden göster.
- **Pratik modu** yalnızca algılama ve arayüz geri bildirimi içindir. Etkin bir sürükleme varsa önce bırakılır. Ardından sisteme hareket komutu iletilmez. Yumruk pratiği gerçek kilit durumunu değiştirmez.
- **Kamerayı Durdur** kamera kaynağını kapatır. **Arka Plana Al** kamera akışını sürdürür. Tepsiye küçültme açıkken pencereyi kapatmak da aynı sonucu verir.
- Tamamen kapatmak için sol menüden veya tepsi simgesine sağ tıklayarak **Çıkış** seç. Tepsi desteği olmayan masaüstlerinde kapatma düğmesi uygulamadan çıkar.

## Kalibrasyon

- Elinin tamamını kadraja al. Önden ve dengeli ışık kullan. Yaklaşık 50–80 cm mesafeden başlayıp önizlemeye göre ayarla.
- İmleç titriyorsa ölü bölgeyi artır veya minimum kesim frekansını azalt. Hızlı hareketlerde imleç geriden geliyorsa beta değerini artır. Ekranın kenarlarına ulaşmak zorsa çerçeve boşluğunu artır.
- Çimdik zor algılanıyorsa eşiği küçük adımlarla artır. Varsayılan temas 0,25, bırakma 0,33, hedefi sabitleme 0,38 el boyudur. Kararsız mod geçişlerinde gereken ardışık kare sayısını artır.
- **Her İkisi** seçiliyken bir el kontrolü sürdürür. Diğer el kadraja girince el değiştirme eğilimi azaltılır. **Sadece Seçili El** son seçilen eli kullanır. İlk tercih sağ eldir.
- Yalnızca medya veya ses kullanacaksan diğer hareket gruplarını kapatabilirsin. Yumruk kilidini kapatsan da ekrandaki kilit düğmesi çalışır.
- Değişiklikler anında uygulanır ve kısa bir beklemenin ardından `settings.json` içine kaydedilir. **Ayarları Kaydet** beklemeden kaydeder. Profil yedeklemek için bu dosyayı kopyala. Geri yüklemek için uygulama kapalıyken dosyayı yerine koy.

## Sorun giderme

| Belirti | Yapılacak işlem |
| --- | --- |
| Kamera açılamıyor | Windows kamera gizlilik izinlerini kontrol et. Kamerayı kullanan diğer programları kapat. Kamera duruyorken Ayarlar'dan **Tara** seç ve bulunan aygıtı dene. Tarama 0–5 arasındaki indeksleri denetler. |
| Düşük FPS | Çözünürlüğü 640 × 480 seç, ışığı artır. Kameranın verdiği gerçek çözünürlük istenenden farklı olabilir. |
| Model indirilemedi | İnterneti ve yazma iznini kontrol edip **Yeniden Dene** seç. Gerekirse aşağıdaki resmi modeli indirip `models/hand_landmarker.task` konumuna yerleştir. |
| Sistem sesi boş | Windows'ta varsayılan bir ses çıkışı seçip kamerayı yeniden başlat. Ses aygıtı kamera oturumuyla açılır. Windows dışında ses kontrolü kapalıdır. |
| Tıklama çalışmıyor | Kilidi, pratik modunu, duraklatmayı ve fare anahtarını kontrol et. Önce işaret parmağını tek başına göster, sonra çimdik yap. |
| Pencere görünmüyor | Sistem tepsisinden **Pencereyi Göster** seç. Ayrıntılı hata çıktısı için terminalden çalıştır. Hata günlüğü gerektiğinde proje içinde `aircontrol.log` olarak oluşur. |

## Terminalden çalıştırma

Windows PowerShell'de proje dizininden çalıştır.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe main.py
```

Diğer sistemlerde Python 3.11 ile sanal ortam oluşturup aynı bağımlılık dosyasını kullan. Sanal ortamın yorumlayıcısı genellikle `.venv/bin/python` yolundadır. Paketlerin platformuna uygun sürümü bulunmalıdır. Otomasyon için masaüstü izinleri gerekebilir. Wayland oturumları ve bazı medya oynatıcıları global komutları kısıtlayabilir. İmleç eşlemesi PyAutoGUI tarafından bildirilen birincil ekrana yapılır.

## Testler

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Testler gerçek kamera, fare, ses çıkışı veya ağ kullanmaz. Çekirdek senaryoları için sentetik el noktaları, arayüz senaryoları için sanal kamera ve sahte sistem aygıtları kullanılır. PySide6 yoksa arayüz testleri atlanır. Gerçek kamerayla son kontrol için pratikte her kartı dene. Ardından boş bir klasörde tıklama, sürükleme, kaydırma, duraklatma ve tepsiden çıkışı doğrula.

## Mimari

- `main.py` tekil uygulama kilidini ve temayı kurar. `ui/main_window.py` sayfaları, tepsiyi ve kontrollü kapanışı yönetir.
- `utils/model_downloader.py` sabit sürümlü Google modelini geçici dosyaya indirir. Boyutu ve SHA-256 özeti eşleşirse dosyayı yerine taşır.
- `core/vision_worker.py` kamera ve çıkarım için iki ayrı QThread kullanır. Tek karelik kuyruk eski görüntülerin birikmesini önler. Önizleme arayüze kopyalanmış QImage olarak aktarılır.
- `core/hand_tracker.py` MediaPipe Tasks VIDEO oturumunu ve artan milisaniye damgalarını yönetir. `core/gesture_classifier.py` bilek ile orta parmak kökü arasındaki piksel mesafesini el ölçeği olarak kullanır.
- `core/filters.py` iki boyutlu hız uyarlamalı One Euro filtresini uygular. `core/system_controller.py` onaylı eylemleri yürütür ve sürükleme durumunu temizler.
- `core/config_manager.py` ayarları doğrular ve geçici dosya üzerinden kaydeder. Temalar ve Türkçe sayfalar `ui/` altındadır.

## Teknik başvurular

[MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker/python) · [Google model dosyası](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) · [Qt for Python](https://doc.qt.io/qtforpython-6/) · [pycaw](https://github.com/AndreMiras/pycaw) · [PyAutoGUI](https://pyautogui.readthedocs.io/) · [Windows fare tekerleği birimi](https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-mouse_event)
