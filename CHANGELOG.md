# Değişiklik Günlüğü

## v0.4.0

Slicer (`kora-slicer`) yazılırken bulunan dil eksiklerinin giderilmesi. Hem Python bootstrap hem kendi kendini
derleyen derleyici (`derleyici/kora_derleyici.kora`) aynı çıktıyı üretir (`testler`: v0.4 parite testi).

### Dil
- **Dosyalar arası `yapı`:** içe aktarılan dosyadaki yapı tipleri artık kullanan dosyada tanınır.
- **Diziler referans tipidir:** `dizi[T]` değişkenleri heap üzerindeki bir başlığa işaret eder; bir işlev içinde
  `ekle` yapmak çağıranı da etkiler. (Yapılar hâlâ değerle geçer.) **Davranış değişikliği:** eskiden atama/argüman
  dizi kopyası gibi davranırdı; artık aynı diziyi paylaşır. Kopya için `dizi_kopya` kullanın.
- **Tipli boş dizi:** `[]` beklenen tipten tiplenir (`döndür []`, işlev argümanı, yapı alanı, atama, `ekle`).
  Verilmeyen dizi alanları yapı literalinde otomatik boş dizi olur.
- **Elemanlı dizi literalleri** ifade bağlamında artık elemanları korur (`f([1, 2, 3])`).
- **`sabit ADI: tip = ifade`:** global sabitler; atanamaz, `içe_aktar` ile paylaşılır.

### Yerleşikler
`tama`, `ondaliga`, `yuvarla` (floor(x+0.5)), `tan`, `asin`, `acos`, `atan2`, `kuvvet`, `dosya_ekle`,
`dosya_var_mi`, `girdi_oku`, `cikis`, `rastgele`.

**Uyarı:** bu adlarla kullanıcı işlevi tanımlamak artık hata verir (yerleşik ad çakışması). Örn. `yuvarla` yazdıysanız
silin, yerleşiği kullanın.

### Standart kütüphane
- `matematik`: `PI`, `E_SAYISI`, `mutlak_o`, `en_buyuk_o`, `en_kucuk_o`, `sinirla`, `kare`, `derece_radyan`,
  `radyan_derece`, `okek`, `faktoriyel`, `asal_mi`
- `metin`: `bosluk_mu`, `kirp`, `baslar_mi`, `biter_mi`, `birlestir`, `degistir`, `kucuk_harf`, `buyuk_harf` (yalnızca ASCII), `tersle`
- `dizi`: `dizi_kopya`, `dizi_ters`, `dizi_sirala` (kararlı), `dizi_birlestir`, `ondalik_dizi_toplam/en_buyuk/en_kucuk`

### Tanılama (yalnızca Python bootstrap)
Hata mesajlarında dosya adı, işlev çağrısı argüman sayısı denetimi, `sabit` değiştirme ve yerleşik ad çakışması hataları.
Kendi kendini derleyen sürüm bu ek denetimleri henüz yapmaz; geçerli programlar için çıktı aynıdır.

### Testler
25 test (9 yeni): v0.4 örneği, referans dizileri, yapı alanı boş dizi, dosya ekleme, sabit, yerleşik ad, argüman sayısı,
hata mesajında dosya adı, yeni standart kütüphane + self-hosting v0.4 paritesi.
