# Kip

![ci](https://github.com/evertyege/kip/actions/workflows/ci.yml/badge.svg)
![license](https://img.shields.io/badge/license-MIT-blue)

**Kip**, C99 hedefleyen, **kendi kendini derleyebilen (self-hosting)** bir Türkçe programlama dili projesidir.  
**Kip** is a Turkish programming language targeting C99, designed to bootstrap into a self-hosting compiler.

---

## Örnek / Example

```text
işlev fib(n: tam) -> tam {
    eğer n <= 1 {
        döndür n
    }
    döndür fib(n - 1) + fib(n - 2)
}

işlev ana() -> tam {
    değişken i = 0
    iken i <= 10 {
        yazdır("fib(", i, ") =", fib(i))
        i = i + 1
    }
    döndür 0
}
```

## Hızlı Başlangıç / Quick Start

Gereksinimler / Requirements: **Python 3.10+** (harici paket yok / zero external dependencies) ve **GCC / Clang** (`PATH` içinde).

```bash
# Derle ve çalıştır / Compile and run
python -m bootstrap.cli calistir ornekler/merhaba.kip

# Çalıştırılabilir dosya üret / Build native binary
python -m bootstrap.cli derle ornekler/fibonacci.kip -o fib

# Sadece C99 çıktısı üret / Emit C99 only
python -m bootstrap.cli c-uret ornekler/merhaba.kip -o merhaba.c
```

## Dil Özellikleri (Aşama 0.5 / Stage 0.5)

- **Tipler:** `tam` (`int64_t`), `ondalık` (`double`), `metin` (`const char*`), `mantık` (`bool`), `hiç` (`void`), `dizi[T]` (dinamik dizi), `yapı` (struct)
- **Anahtar Kelimeler:** `işlev`, `yapı`, `değişken`, `eğer`, `değilse`, `iken`, `döndür`, `doğru`, `yanlış`, `ve`, `veya`, `değil`
- **Yerleşikler:** `yazdır`, `ekle`, `uzunluk`, `karakter`, `alt_metin`, `metin_birlestir`, `tam_metne`, `dosya_oku`, `dosya_yaz`, `arguman_sayisi`, `arguman`
- **Tam UTF-8 Tanımlayıcılar:** `ç, ğ, ı, ö, ş, ü` içeren değişken ve işlev adları güvenli şekilde C99'a dönüştürülür.

## Self-Hosting Yol Haritası / Roadmap

- [x] **Aşama 0 (Bootstrap):** Python ile Lexer, Recursive-Descent Parser ve C99 Kod Üreteci (`gcc` backend)
- [x] **Aşama 0.5 (Sistem & Veri Yapıları):** `yapı` (struct), `dizi` (array), dosya G/Ç (`dosya_oku`, `dosya_yaz`), komut satırı argümanları ve metin işleme yerleşikleri
- [x] **Aşama 1 (Kip ile Kip Derleyicisi):** Derleyicinin kendisinin `.kip` ile yazılması ([derleyici/kip_derleyici.kip](derleyici/kip_derleyici.kip)) ve Aşama 0 ile `kip1` ikilisinin üretilmesi
- [x] **Aşama 2 (Fixpoint Doğrulaması):** `kip1` → `kip2` → `kip3` derlemelerinin birebir aynı C99 çıktısı üretmesi (CI üzerinde her commit'te otomatik doğrulanır)

## Testler / Tests

```bash
python -m unittest discover -s testler -v
```
