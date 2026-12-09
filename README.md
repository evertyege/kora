# Kora

![ci](https://github.com/evertyege/kora/actions/workflows/ci.yml/badge.svg)
![license](https://img.shields.io/badge/license-MIT-blue)
![release](https://img.shields.io/github/v/release/evertyege/kora?style=flat-square)

**Kora**, C99 hedefleyen, modüler, hata konumu raporlayan ve **kendi kendini derleyebilen (self-hosting)** Türkçe programlama dilidir.  
**Kora** is a self-hosting Turkish programming language targeting C99 with module imports (`içe_aktar`), UTF-8 identifiers, and line/column diagnostics.

---

## Self-Hosting Mimarisi / Bootstrapping Architecture

```mermaid
flowchart LR
    S0["Stage 0 (Python Bootstrap)"] -->|"derler / compiles"| K1["kora1 (Native Binary)"]
    SRC["derleyici/kora_derleyici.kora"] --> K1
    K1 -->|"derler / compiles"| C2["kora2.c"] -->|"gcc -std=c99 -O2"| K2["kora2 (Native Binary)"]
    K2 -->|"derler / compiles"| C3["kora3.c"]
    C2 ---|"SHA-256 Fixpoint =="| C3
```

---

## Örnek / Example

```text
içe_aktar "../kutuphane/matematik.kora"
içe_aktar "../kutuphane/metin.kora"

işlev ana() -> tam {
    yazdır("2^10 =", us(2, 10))
    yazdır("EBOB(48, 18) =", ebob(48, 18))
    yazdır("İçerir mi:", icerir_mi("Kora Programlama Dili", "Kora"))
    döndür 0
}
```

## Hızlı Başlangıç / Quick Start

Gereksinimler / Requirements: **Python 3.10+** (harici paket yok / zero external dependencies) ve **GCC / Clang** (`PATH` içinde).

```bash
# Derle ve çalıştır / Compile and run
python -m bootstrap.cli calistir ornekler/merhaba.kora

# Çok dosyalı modül örneğini çalıştır / Run multi-file module example
python -m bootstrap.cli calistir ornekler/modul_ornegi.kora

# Etkileşimli Kora kabuğu (REPL) / Interactive REPL shell
python -m bootstrap.cli kabuk

# Çalıştırılabilir dosya üret / Build native binary
python -m bootstrap.cli derle ornekler/fibonacci.kora -o fib

# Sadece C99 çıktısı üret / Emit C99 only
python -m bootstrap.cli c-uret ornekler/merhaba.kora -o merhaba.c
```

## Dil Özellikleri / Language Features

- **Tipler:** `tam` (`int64_t`), `ondalık` (`double`), `metin` (`const char*`), `mantık` (`bool`), `hiç` (`void`), `dizi[T]` (dinamik dizi), `yapı` (struct)
- **Anahtar Kelimeler:** `işlev`, `yapı`, `içe_aktar`, `değişken`, `eğer`, `değilse`, `iken`, `için`, `kır`, `devam`, `döndür`, `doğru`, `yanlış`, `ve`, `veya`, `değil`
- **Standart Kütüphane (`kutuphane/`):** `matematik.kora` (`mutlak`, `en_buyuk`, `en_kucuk`, `us`, `ebob`), `metin.kora` (`icerir_mi`, `tekrarla`) ve `dizi.kora` (`dizi_toplam`, `dizi_en_buyuk`, `dizi_icerir_mi`)
- **Yerleşikler:** `yazdır`, `ekle`, `uzunluk`, `bayt_kodu`, `karakter`, `alt_metin`, `metin_birlestir`, `bol`, `tam_metne`, `metin_tam_sayiya`, `metin_ondaliga`, `ondalik_metne`, `karekok`, `sin`, `cos`, `tavan`, `taban`, `dosya_oku`, `dosya_bayt_oku`, `dosya_yaz`, `arguman_sayisi`, `arguman`
- **Hata Raporlama:** Sözdizimi ve blok/parantez hatalarında Türkçe `Satır X, Sütun Y` konum bildirimi
- **Tam UTF-8 Tanımlayıcılar:** `ç, ğ, ı, ö, ş, ü` içeren değişken ve işlev adları güvenli şekilde C99'a dönüştürülür

## Yol Haritası / Roadmap

- [x] **Aşama 0 (Bootstrap):** Python ile Lexer, Recursive-Descent Parser ve C99 Kod Üreteci (`gcc` backend)
- [x] **Aşama 0.5 (Sistem & Veri Yapıları):** `yapı`, `dizi[T]`, dosya G/Ç, CLI argümanları ve metin işleme yerleşikleri
- [x] **Aşama 1 (Kip → Kora Self-Hosting):** Derleyicinin kendisinin `.kora` ile yazılması ([kora_derleyici.kora](derleyici/kora_derleyici.kora))
- [x] **Aşama 2 (Fixpoint Doğrulaması):** `kora1` → `kora2` → `kora3` byte-by-byte C99 fixpoint testi (CI'da otomatik)
- [x] **Aşama 3 (Modüller & Tanılama):** `içe_aktar` modül sistemi, `kutuphane/` standart kütüphanesi ve satır/sütun hata raporlaması

## Testler / Tests

```bash
python -m unittest discover -s testler -v
```
