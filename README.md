# ANDTI PLATFORM

**Andijon davlat texnika instituti platformalarining yagona markazi** — Python / Django.

Kirgandan keyin foydalanuvchi **bosh sahifaga (portal)** tushadi: markazda rolga ochiq platformalar ixcham
ikonka-tugmalar sifatida chiqadi (ilovalar menyusi kabi) — **BMI bo‘limi** va **Ijara bo‘limi**. Platforma ichida chap menyu va bosh sahifa faqat
o‘sha platformaga tegishli bo‘ladi. Bosh sahifaga qaytish — chap yuqoridagi ANDTI PLATFORM logotipi yoki profil
menyusidagi «Platformalar» bandi orqali. Hozirgi platformalar:

1. **BMI va ilmiy faoliyat** — diplom ishi mavzusi va ilmiy rahbarni biriktirish, kafedra → dekanat →
   ta’lim sifati bo‘limi elektron kelishuvi, QR-kodli tasdiqlangan hujjatlar, ilmiy ishlarni markazlashgan baholash.
2. **Talabalar turar joyi monitoringi** (avvalgi Next.js’dagi «ANDTI RENT» loyihasi Django’ga ko‘chirilgan) —
   ijara xonadonlari reyestri, joyida GPS va foto bilan o‘rganish anketasi, 100 ballik avtomatik baholash,
   rasmiy dalolatnoma (akt), xavfli holatlarda avtomatik topshiriq, xarita, Excel import/eksport va
   vazirlik uchun 4 varaqli hisobot.

Bitta login-parol bilan kirgan foydalanuvchi o‘z roliga tegishli barcha platformalardan foydalanadi: masalan,
o‘qituvchi BMI bo‘limida ilmiy rahbar, Ijara bo‘limida tyutor; talaba BMI bo‘limida mavzusi, ilmiy rahbari,
hujjati va ballarini, Ijara bo‘limida turar joyi, tyutori va aktlarini ko‘radi.

### Yangi platforma qo‘shish

Platformalar `core/modules.py` dagi reyestrda e’lon qilinadi. Har bir platforma — `Module` klassi: nomi,
ikonkasi, rangi, kimga ochiqligi (`allowed`) va chap menyusi (`menu`). Yangi platforma uchun Django ilovasini yarating, URL’larini ulang, `Module` klassini yozib
`MODULES` ro‘yxatiga qo‘shing — portal va menyu avtomatik yangilanadi.

## Ishga tushirish

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo          # ixtiyoriy: demo ma’lumotlar (parol: demo12345)
python manage.py runserver
```

Brauzerda: <http://127.0.0.1:8000> (portal), `/bmi/` — BMI bo‘limi, `/turar-joy/` — Ijara bo‘limi. Haqiqiy ishga tushirish uchun `python manage.py createsuperuser`
bilan administrator yarating va **Tuzilma** bo‘limida fakultet/kafedralarni kiriting.

Testlar: `python manage.py test`

### Demo hisoblar (`seed_demo` dan so‘ng, parol `demo12345`)

Tuzilma (5 fakultet, 15 kafedra), xonadonlar va talabalar ANDTI RENT’dagi namunaviy ma’lumotlardan olingan.

| Login | Rol |
|---|---|
| `admin` | Administrator (tuzilma, boshqaruv hisoblari, admin panel) |
| `rektor` | Rektor — ikkala modul bo‘yicha butun institutni kuzatadi |
| `moderator` | Moderator (nazorat inspeksiyasi) — turar joy monitoringi |
| `sifat` | Ta’lim sifati bo‘limi — BMI kelishuvi, ilmiy ishlarni baholash, mezonlar |
| `dekan_ibkt`, `dekan_avto`, … | Dekanat |
| `mudir_it`, `mudir_robot`, … | Kafedra mudiri |
| `usto_jasur`, `usto_otabek`, … | O‘qituvchi (ilmiy rahbar + tyutor) |
| `ADTI-25001` … | 4-kurs talaba: BMI + ilmiy ishlar + turar joy |
| `ADTI-21014` … | Talaba (turar joy) |

Kirishda login, Talaba ID yoki **telefon raqami** ishlatiladi. 5 marta xato kiritilsa — 10 daqiqaga bloklanadi.

## Rollar va imkoniyatlar

Ikki tizimdagi mazmunan bir xil rollar birlashtirildi:

| ANDTI RENT | BMI Platforma | Yagona rol |
|---|---|---|
| `rector` (Institut rektori) | — | **Rektor** (yangi): ikkala modulda butun institut, faqat kuzatuv va hisobotlar |
| `moderator` (Nazorat inspeksiyasi) | — | **Moderator** (yangi): turar joy monitoringi, butun institut |
| `dean` (Fakultet dekani) | Dekanat | **Dekanat** |
| `department_head` (Kafedra mudiri) | Kafedra | **Kafedra** |
| `teacher` (O‘qituvchi / tyutor) | O‘qituvchi (ilmiy rahbar) | **O‘qituvchi** — ilmiy rahbar va tyutor |
| — (login yo‘q edi) | Talaba | **Talaba** — endi turar joy holatini ham ko‘radi |
| — | Ta’lim sifati bo‘limi | **Ta’lim sifati bo‘limi** (faqat BMI va ilmiy ishlar) |

| Rol | Nima qiladi |
|---|---|
| **Administrator** | Fakultet, kafedra, yo‘nalishlarni va barcha boshqaruv hisoblarini (rektor, moderator ham) yaratadi |
| **Rektor** | Har ikki modul bo‘yicha butun institut statistikasi, reytinglar, vazirlik hisoboti |
| **Moderator** | Turar joy: barcha xonadonlar, aktlar, muammolar, xarita, tahlil |
| **Kafedra** | O‘qituvchilarni Word orqali biriktiradi; talabalarga mavzu va ilmiy rahbarni (qo‘lda yoki Word orqali) biriktiradi va kelishuvga yuboradi; kafedra o‘qituvchilarining ilmiy ishlarini baholaydi |
| **Dekanat** | Talabalarni Word yoki Excel orqali biriktiradi; fakultet bo‘yicha mavzularni kelishadi/qaytaradi; ilmiy ishlarni baholaydi; o‘qituvchi/tyutor qo‘shadi; fakultet turar joy monitoringi |
| **Ta’lim sifati bo‘limi** | Barcha mavzularni kelishadi/qaytaradi; ilmiy ishlarni baholaydi; baholash mezonlarini boshqaradi; harakatlar jurnali |
| **O‘qituvchi** | BMI: rahbarlikdagi talabalar, talabalari yuklagan ilmiy ishlarni tasdiqlash, umumiy ball va reyting; Ijara: tyutorlikdagi talabalar xonadonlari, «O‘rganish & Anketa», aktlar |
| **Talaba** | BMI: ilmiy rahbari, mavzusi va tasdiqlangan hujjati; ilmiy ishlarni yuklash va kuzatish, ballari; Ijara: turar joyi, tyutori, aktlari |

## Asosiy jarayonlar

**BMI mavzusi:** `Loyiha` → (kafedra yuboradi) → `Kelishuvda` → dekanat **va** ta’lim sifati bo‘limi kelishadi →
`Tasdiqlangan` (QR-kodli Word hujjat shakllanadi, talaba profilida paydo bo‘ladi).
Biror tomon izoh bilan qaytarsa → `Qaytarilgan` → kafedra tuzatib qayta yuboradi.
Ro‘yxatda ommaviy belgilab yuborish/kelishish mumkin.

**Ilmiy ish (maqola, tezis, monografiya, patent va boshqalar):**
1. **Talaba** ishni yuklaydi va hammuallif domlasini tanlaydi (standart — o‘z ilmiy rahbari);
   kursdoshlarini ham hammuallif qilib belgilashi mumkin.
2. **Ilmiy rahbar (domla)** hammualliflikni tasdiqlaydi yoki izoh bilan talabaga qaytaradi.
3. **Kafedra mudiri, dekanat va ta’lim sifati bo‘limi** mezonlar bo‘yicha alohida ball qo‘yadi.
4. Uchalasi kelishgach yakuniy ball (o‘rtacha) **talaba(lar) va domla hisobiga avtomatik** yoziladi; ikkalasiga
   bildirishnoma boradi. Statistikada o‘qituvchilar va talabalar reytingi shu ballar asosida shakllanadi.

Istalgan bosqichda qaytarilsa — talaba tuzatib qayta yuboradi, ish yana domla tasdig‘idan boshlanadi.

**Yuklab olish:** tasdiqlangan mavzular ro‘yxati **fakultet / kafedra / yo‘nalish / kurs / guruh / ilmiy rahbar /
o‘quv yili** kesimida Word (rasmiy ro‘yxat) yoki Excel ko‘rinishida. Talabalar ro‘yxati ham Excel’ga eksport qilinadi.

**Hujjatni tekshirish:** `/tekshirish/<kod>/` — ochiq sahifa, QR-kod shu manzilga olib boradi.
Hujjatdagi manzil `BMI_SITE_URL` muhit o‘zgaruvchisidan olinadi.

## Turar joy monitoringi (`/turar-joy/`)

Bo‘limlar ANDTI RENT’dagi bilan bir xil: Monitoring (bosh sahifa va reyting), Xonadonlar, Talabalar reyestri,
Xarita, O‘rganish aktlari, O‘rganish anketasi, Aniqlangan muammolar, Xodimlar va tyutorlar, Tahliliy hisobotlar.

* **100 ballik baholash** — `housing/scoring.py` (ANDTI RENT formulasining aynan ko‘chirmasi; anketada jonli
  hisoblanadi, serverda qayta tekshiriladi): yashash sharoiti 20, isitish va kommunal 20, sanitariya 20,
  jihozlar 15, o‘qish va dam olish 10, xavfsizlik 15. Qo‘lbola pech, nosoz gaz/elektr/isitish yoki zax —
  «xavfli» deb baholanadi va 3 kunlik muddat bilan avtomatik topshiriq ochiladi.
* Akt saqlanganda xonadon bali va shu xonadondagi barcha talabalar holati avtomatik yangilanadi.
* Rasmlar serverda 1200px / JPEG 72% gacha siqiladi.
* Excel: talabalar reyestri, 4 varaqli vazirlik hisoboti; dekanat Excel’dan talabalarni yuklaydi
  (Talaba ID bo‘lmasa «ADTI-xxxxx» beriladi).

ANDTI RENT’dagi tuzatilgan muammolar: anketa ochilganda sahifaning qulashi (React hook xatosi), hammaga ochiq
Supabase jadvallari va brauzerdagi ruxsat tekshiruvi (endi hamma tekshiruv serverda), ochiq matndagi parollar,
xotirada saqlanib qayta ishga tushganda yo‘qoladigan parol o‘zgarishlari.

## Word import formatlari

Har bir importda jadvalning birinchi qatori sarlavha; ustunlar **sarlavhadagi so‘zlar bo‘yicha** aniqlanadi
(tartib muhim emas). Namuna shablonlarni import sahifasidan yuklab olish mumkin.

| Import | Kim | Ustunlar |
|---|---|---|
| O‘qituvchilar | Kafedra | №, F.I.Sh., Lavozimi, Ilmiy darajasi, Ilmiy unvoni, Telefon, E-mail, Login (ixtiyoriy) |
| Talabalar | Dekanat | №, F.I.Sh., Talaba ID (HEMIS), Yo‘nalish shifri, Yo‘nalish nomi, Kurs, Guruh, Kafedra, Ta’lim shakli, Telefon |
| BMI mavzulari | Kafedra | №, Talaba F.I.Sh., Talaba ID, BMI mavzusi, Ilmiy rahbar F.I.Sh. |

Qayta import yozuvlarni takrorlamaydi — yangilaydi. Yangi hisoblar uchun login-parollar ekranda ko‘rsatiladi va
Word faylda yuklab olinadi; foydalanuvchi birinchi kirishda parolni almashtirishi shart.

## Profil va profil rasmi

Har bir foydalanuvchi (barcha rollar) **Profilni tahrirlash** sahifasida (`/profil/tahrirlash/`, yuqori o‘ngdagi
profil menyusi orqali) o‘z rasmini yuklaydi, almashtiradi yoki o‘chiradi, telefon va e-mailni yangilaydi;
o‘qituvchi mutaxassisligini ham kiritadi. Rasm JPG/PNG/WEBP, 5 MB gacha; serverda kvadrat qilib qirqiladi va
400×400 ga keltiriladi. Rasm platformadagi barcha ro‘yxat va profillarda initsiallar o‘rnida chiqadi.
Talaba va o‘qituvchining F.I.Sh. rasmiy ma’lumot bo‘lgani uchun uni dekanat / kafedra o‘zgartiradi.

Serverda (`DJANGO_DEBUG=0`) yuklangan fayllar (`media/`) veb-server (masalan, nginx) orqali berilishi kerak.

## Sozlamalar (muhit o‘zgaruvchilari)

| O‘zgaruvchi | Ma’nosi |
|---|---|
| `BMI_UNIVERSITY_NAME` | Hujjatlar va sarlavhalardagi OTM nomi (standart: Andijon davlat texnika instituti) |
| `BMI_SITE_URL` | QR-kod uchun platforma manzili (masalan `https://bmi.univ.uz`) |
| `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Django sozlamalari |

Barcha front-end kutubxonalar (Bootstrap 5.3, Bootstrap Icons, Chart.js, Inter shrifti) `static/vendor` ichida —
platforma internetga ulanmagan ichki tarmoqda ham to‘liq ishlaydi.

## Loyiha tuzilmasi

```
config/      — Django sozlamalari, URL’lar
core/        — tuzilma (fakultet/kafedra/yo‘nalish), bosh sahifa, statistika, bildirishnomalar,
               ruxsatlar (permissions.py), Word import (word_import.py), hujjatlar (documents.py)
accounts/    — foydalanuvchi, o‘qituvchi/talaba profillari, importlar
theses/      — BMI mavzulari va kelishuv jarayoni
research/    — ilmiy ishlar, baholash mezonlari, markazlashgan baholash
templates/   — sahifalar;  static/ — dizayn (css/main.css)
```
