# M13 · Audit elevasi visual dan animasi AniBase v2

**Basis** · Branch `public`, revisi `b4a1873`. **Status** · Audit baca saja dan usulan desain. [M14](m14-v2-elevation-plan.md) memetakan ID di bawah ke batch implementasi.

## Keputusan desain

Pertahankan tiga pengalaman yang sudah khas AniBase. Di Home, orang mengenali judul dari gambar lalu langsung melanjutkan episode. Di Movies, orang memilih satu adegan dari galeri lengkung. Di Player, gambar video mengambil alih dan kontrol mundur dari perhatian. Gunakan **posisi, kontras, dan urutan gerak** untuk menghubungkan ketiganya. Judul, posisi tontonan, dan tindakan berikutnya harus bisa ditemukan sebelum efek masuk selesai.

| Prioritas | Masalah paling terlihat atau paling sering dialami | Keputusan awal |
| --- | --- | --- |
| 1 · Membaca | Adegan terang melintasi teks hero. Di profil, dua kategori bisa memakai warna identik. | Gelapkan area baca secara lokal, tetapkan peran warna, beri penanda bentuk dan angka. |
| 2 · Menavigasi | Tirai halaman, masuknya hero dan kemunculan koleksi bisa berebut perhatian. Beberapa interpolasi dihitung per frame. | Satu gerakan dominan per aksi. Batasi ekor stagger dan gunakan waktu nyata. |
| 3 · Menonton | Subtitle, drawer, toast dan progres bersaing di ruang terbatas. | Utamakan video dan subtitle. Tempatkan hasil aksi di dekat pemicunya. |
| 4 · Mengelola | Siklus loading, data lama dan kegagalan tidak selalu mempunyai bobot visual yang berbeda. | Pertahankan hasil terakhir bila tersedia, jelaskan status aktual, tawarkan pemulihan yang benar-benar tersedia. |

### Cakupan dan bukti

Semua surface dalam [AGENTS.md](../AGENTS.md) §5 terkunci. Setiap rekomendasi berikut adalah bahan keputusan untuk batch yang kelak diminta. Perubahan besar pada komposisi atau struktur dipisahkan di **Opsional (Butuh Persetujuan)**. Settings mengikuti urutan, rail, dan form yang ada. Standar `design-taste-frontend` dipakai untuk menilai kejelasan tindakan, kesetaraan tepi, materi asli, bahasa, dan ketenangan gerak sesuai §6.

Enam gambar arsip menjadi acuan komposisi desktop. [Home](../static/assets/v2/Home.png) memperlihatkan enam kartu Resume dan koleksi List yang sama-sama berbingkai. [Anime](../static/assets/v2/Anime.png) memperlihatkan judul panjang di atas bidang terang. [Movie Detail](../static/assets/v2/AnimeMovieDetail.png) menempatkan tiga pusat perhatian di kiri, tengah, dan kanan. [Movies](../static/assets/v2/AnimeMovies.png) memperlihatkan dua still hampir sama terang di tengah lengkungan. [Player](../static/assets/v2/Player.png) menunjukkan betapa dekatnya subtitle dengan dasar video. [Profile](../static/assets/v2/Profile.png) memperlihatkan distribusi sangat timpang dan legenda yang sulit dibedakan.

Gambar arsip dapat berbeda dari build sekarang. Inventaris fitur, perilaku dan lokasi diambil dari template, CSS, JS, registrasi route serta kontrak tes. Halaman lain diaudit dari sumber. Kontras solid dihitung dari token. Kontras pada gambar, geometri responsif, biaya GPU, dan waktu frame masih memerlukan pengukuran runtime. Angka usulan di dokumen ini adalah titik awal untuk evaluasi visual.

`anibase/web/routes_pages.py:2077–2094` memetakan Library ke koleksi Home, musim ke keluarga Detail dan profil ke `/profile` serta `/mal/profile`. Stats dibahas pada pemilik datanya, yaitu profil MAL, ringkasan Movies dan runtime About. Sidebar berupa rail Settings serta panel samping Schedule dan Seiyuu. `anibase/web/routes_api.py:319` menangani `/setup/sync`. Rancangan memakai rute tersebut.

## 1 · Sistem visual

### V01 · Tipografi, bidang baca dan ritme

**Saat ini.** `static/css/home.css:316` mencapai 60 px, `static/css/anime-redesign.css:383` mencapai 3.25rem, `static/css/external-anime.css:136` mencapai 52 px. Perbedaan ukuran sudah mendukung peran halaman. Kelemahan muncul pada perpindahan ke metadata kecil dan kolom yang meluas pada monitor lebar. Aturan mobile Resume di `static/css/home.css:2280` memakai padding 16 px, sementara topbar menetapkan minimum 24 px. Periksa hasil cascade per mode.

**Arah.** Dasarkan semua tepi isi pada `padding-inline: clamp(24px, 4.5vw, 64px)`. Artwork boleh penuh. Lebar isi pada viewport 1440 menjadi 1312 px dan pada 390 menjadi 342 px. Batasi paragraf panjang secara lokal di 60–68ch. Gunakan `--v2-container-max` hanya pada blok baca terpusat. Sisakan jarak 40–56 px antarbab desktop, 28–36 px di ponsel, 16–20 px dari judul bagian ke konten, 6–8 px antara judul dan fakta.

| Peran | Spesifikasi awal | Kondisi batas |
| --- | --- | --- |
| Hero | Home 32–60 px, Detail 30–52 px, line-height 1.04–1.12, tracking Latin sekitar -0.025em | `--font-sans` Neue Montreal, `--font-jp` Noto Serif JP untuk CJK, tracking normal dan line-height 1.2 untuk JP. Izinkan tinggi konten bertambah saat zoom. |
| Nama halaman utilitas dan bagian | 28–40 px dan 20–24 px, bobot tebal | Angka jumlah 13–14 px `--v2-muted`, baseline sama. Hindari badge tambahan untuk hitungan statis. |
| Judul kartu, fakta, tubuh | 15–16 px, 13–14 px, 15–16 px dengan tinggi baris 1.5 | `min-width: 0`, judul sampai dua baris dan `title` lengkap. Sediakan nama aksesibel dan jalan ke judul lengkap di sentuh. |
| Angka | `font-variant-numeric: tabular-nums`, waktu HH:MM:SS 8ch plus ruang, nilai rata kanan | Uji angka empat digit, jam panjang, persen desimal dan skor kosong. Gunakan `nowrap` hanya pada nilai yang perlu utuh. |

Terapkan per selector halaman. `static/css/core.css:364`, `static/css/topbar.css:3`, `static/css/support-pages.css:5` menjadi titik periksa bersama. Perubahan bobot, tracking, dan ukuran berlangsung diskret. Pakai gerak M1 di bawah hanya untuk respons kontrol.

### V02 · Warna, lapisan, dan kontras

**Saat ini.** `static/css/core.css:364–385,429–456` mendefinisikan bidang netral yang sama untuk empat tema. `static/css/topbar.css:4–10` masih memuat fallback aksen literal, `static/css/support-pages.css:5–7` memakai alias lama, dan `static/css/anime-not-found.css:63–111` memakai putih dengan alpha berbeda. `templates/base.html:81–85` memuat support hanya untuk Schedule, Studio, Seiyuu. Cek selector yang benar-benar aktif sebelum mengganti satu deklarasi.

Rasio berikut memakai luminans relatif sRGB, `(Lterang + 0.05) / (Lgelap + 0.05)`, dengan warna opak. Urutan nilai selalu **canvas / surface**.

| Tema | `--v2-accent` | `--v2-accent-bright` | Implikasi |
| --- | --- | --- | --- |
| Dark Blue | 5.01 / 4.63 | 7.25 / 6.69 | Aksen teks pada surface hanya sedikit di atas sasaran. Jangan turunkan opacity label. |
| Dark Green | 7.26 / 6.71 | 9.58 / 8.85 | Watching dan Completed di MAL dapat identik. Beri pembeda bentuk. |
| Dark Orange | 8.58 / 7.92 | 11.04 / 10.19 | Watching dan On-Hold dapat identik. Batasi luas bidang terang. |
| Crimson Rose | 3.92 / 3.62 | 6.84 / 6.32 | Aksen biasa gagal sasaran teks kecil. Gunakan bright atau ink. Error memakai ikon dan oranye semantik. |

`--v2-ink` memberi 16.76 / 15.48 dan `--v2-muted` 7.15 / 6.61. Sasaran teks biasa ≥4.5:1, teks besar, batas kontrol penting dan fokus ≥3:1. Pada kaca, scrim, dan artwork ukur hasil komposit aktual di titik teks paling terang, termasuk pertengahan pergantian slide. Jika gagal, pekatkan dasar setempat hingga opak. Hindari mengandalkan bayangan teks.

**Resep lapisan.**

1. Canvas dan baris istirahat memakai `var(--v2-canvas)`. Kelompok konten dibedakan melalui jarak. Thumbnail kosong memakai `var(--v2-surface)`. Hover baris memunculkan pseudo-elemen berisi `var(--v2-accent-soft)` lewat opacity M1.
2. Bingkai artwork radius 12–14 px. Jika sudah ada bingkai luar radius 18 px dengan inset 6 px, gunakan radius dalam 12 px. Kilau tepi atas cukup satu inset 1 px `color-mix(in srgb, var(--v2-ink) 12%, transparent)`. Hairline sekunder `color-mix(in srgb, var(--v2-glass-border) 60%, transparent)`. Gunakan salah satu per tepi.
3. Kontrol mengambang memakai `--v2-glass-bg-strong` saat melintasi gambar. Dialog memakai `--v2-modal-bg`, `--v2-modal-border`, `--v2-modal-shadow` dan `--v2-modal-blur`. Backdrop saudara memakai `--v2-modal-backdrop` dan bila perlu `--v2-modal-backdrop-blur`. Satu filter per jalur leluhur. Fallback `--v2-surface` opak ketika blur tak didukung atau mahal.
4. CTA tunggal memakai latar `--v2-ink` dan teks `--v2-ink-dark`. Aksi sekunder ghost, tombol tutup tanpa bingkai. Fokus `:focus-visible` 2 px bright berjarak 3 px dengan alas canvas bila melintasi gambar. Sisakan ring di luar frame yang memotong gambar. Ikon SVG inline `currentColor`, ikon dekoratif `aria-hidden`. Target sentuh 44 px bila ruang memungkinkan.

## 2 · Koreografi bersama

### V03 · Gerak berdasarkan waktu

`static/js/home-motion.js:116` mendekati target sebesar 14% per frame. `static/js/movies.js:1115`, `schedule.js:668`, `seiyuu.js:506`, `studio.js:787` dan `about.js:464` memakai 16% pada beberapa efek pointer. Untuk menutup 90% jarak pada 14% perlu sekitar 16 frame, yakni 267 ms di 60 Hz dan 89 ms di 180 Hz. Rasanya berubah walau perangkat input sama.

Gunakan delta timestamp rAF dalam ms. Untuk mempertahankan karakter lama pada 60 Hz, `a = 1 - (1 - a60) ** (min(dt, 32) / (1000 / 60))`, lalu `current += (target - current) * a`. Inisialisasi ulang timestamp setelah tab aktif. Berhenti saat selisih <0.25 px, target hilang, atau pointer keluar. Pisahkan pembacaan geometri dari penulisan style. Jam slideshow dan playback memakai waktu sumber masing-masing.

Kode M di sini adalah acuan dokumen, bukan variabel CSS. Semua usulan animasi DOM memakai `transform`, `opacity` atau `clip-path: inset()` sederhana jika profiler menyetujuinya. Warna, ukuran akhir, arah tata letak dan border ditetapkan sekali. Blur, shadow, gradien dan teks tidak ditween.

| Kode | Gerak | Durasi dan kurva |
| --- | --- | --- |
| M1 | Hover naik 2 px, artwork di dalam frame 1 → 1.022. Tekan 1 → 0.985, lepaskan kembali. | Hover 160 ms `cubic-bezier(.22,1,.36,1)`, tekan 80 ms `cubic-bezier(.4,0,1,1)`, lepas 180 ms `cubic-bezier(.2,1.12,.35,1)`. Overshoot kecil hanya untuk transform kontrol. |
| M2 | Indikator tab atau filter berpindah dari posisi visual saat ini. Batang progress berporos kiri. | 210 ms `cubic-bezier(.2,.9,.25,1)`. Progress diskret 150 ms kurva sama. Scrub langsung tanpa easing. |
| M3 | Popover dari Y 4 px, dialog dari Y 8 px dan skala .985, drawer dari sisi terdekat. Backdrop fade terpisah. | 160 / 220 / 250 ms `cubic-bezier(.16,1,.3,1)`. Tutup 130 ms `cubic-bezier(.4,0,1,1)`. |
| M4 | Grid dari Y 10 px, X maksimal ±5 px dan opacity. Daftar padat hanya Y 6 px. | Grid 300 ms, jeda `min(i × 18,108)` ms. List 210 ms, jeda `min(i × 12,60)` ms. `cubic-bezier(.22,1,.36,1)`. |
| M5 | Navigasi memakai tirai searah perjalanan. Slide dalam halaman memakai crossfade gambar tanpa tirai. | Maju 300 ms, kembali 240 ms, fade gambar 260 ms `cubic-bezier(.22,1,.36,1)`. |
| M6 | Pergantian ikon, pesan, placeholder → gambar atau nilai yang dikonfirmasi | Opacity 120 ms `cubic-bezier(.2,0,0,1)`. Masuk pesan Y 4 px opsional, sekali. |

**Aturan interupsi.** CSS akhir terlihat secara default. Batalkan animasi lama dan ambil posisi visual sebelum menargetkan ulang. IO + WAAPI hanya untuk koleksi yang sesuai §3, satu kali per item dengan `dataset.scatterDone = '1'`, `unobserve` sesudah dipakai, maksimum 12 item bergerak per kelompok. Tampilkan sisanya langsung. Gunakan `backwards` hanya selama delay. Bersihkan animasi saat selesai, dibatalkan, halaman ditinggalkan atau node dilepas. Pisahkan transform masuk, parallax, serta hover pada lapisan berbeda. Jangan menahan opacity atau fill pada induk kaca.

**Reduced motion.** Baca `matchMedia` saat masuk dan saat preferensi berubah. Hentikan rAF dekoratif, observer gerak, zoom, autoplay hero, tilt, shimmer, snap dan efek kursor. Lepas kelas pending, tampilkan konten final, terapkan indikator segera. Kontrol manual, video, fokus, polling dan hitung mundur tetap berfungsi. Jalankan jalur sama bila WAAPI/IO hilang untuk efek yang bergantung padanya. Cursor khusus hanya pada `hover: hover` dan `pointer: fine`, berikan padanan fokus tanpa meniru posisi pointer.

### V04 · Navigasi lintas halaman dan topbar

**Bukti.** `static/css/core.css:138–215,271` menjalankan wipe 460/440 ms dengan brightness dan fallback filter. `static/js/page-transitions.js:12–88,131–170` mengatur intent, kedalaman, batas decode serta pengecualian. `/movie/<filename>` jatuh ke kedalaman default seperti `/movies`. `static/css/topbar.css:3–65` sudah memisahkan snapshot topbar dan memberi bayangan cukup lebar.

**Usulan.** Pertahankan dua pill yang terpisah oleh artwork, kurangi bayangan statis menjadi satu bayangan pendek berwarna canvas dan pantulan V02. Pastikan satu Back chevron 14×14 menggantikan merek di subhalaman, tanpa pengulangan halaman aktif. M1 pada ikon, ring fokus instan. Topbar tetap diam ketika snapshot berganti. Untuk native M5, redupkan snapshot lama lewat opacity terhadap canvas. Bila inset memicu repaint besar, gunakan fade. Fallback WebKitGTK memakai pelat canvas `translate3d` singkat, penutup 110 ms dan pembuka 190 ms, diselaraskan dengan event selesai dan timeout pengaman. Saat kembali lewat bfcache bersihkan kelas sebelum input. Evaluasi kedalaman Movie bersama tautan kembali dan history. Hindari gerak ganda saat hero sudah muncul dalam snapshot. Pertahankan pengecualian episode, mini, unduh, OAuth dan tautan eksternal.

**Berkas.** `templates/base.html:79–162`, `templates/anime.html:81–117`, `templates/player.html:57,651`, CSS/JS di atas dan `static/js/desktop-shell.js` untuk cek interaksi shell. Detail dan Player mempunyai pemuatan aset sendiri.

### V05 · Poster, progres, tab dan filter

**Bukti.** `static/css/home.css:1229,1571,1850`, `static/css/external-anime.css:890`, `static/css/mal-profile.css:782` memisahkan beberapa sistem kartu. `static/js/home-scatter.js:479` dan `static/js/movies.js:1254–1262` menulis lebar indikator. `static/css/home.css:691` menganimasikan lebar. Perubahan label panjang dan input pencarian dapat menggerakkan kontrol di sebelahnya.

**Usulan.** Poster 2:3, still episode dan Movie 16:9. Frame `overflow: hidden` dan `contain: layout paint`, gambar `object-fit: cover`, `font-size: 0`, `color: transparent`, fallback `.is-broken` dengan nama pada teks pendamping. M1 hanya untuk pointer presisi. Satu status utama di pojok yang teduh, progres determinate setinggi 3 px di bawah dengan `--v2-accent-bright` di atas dasar canvas. Angka dan label dapat dibaca tanpa hover. Pertahankan semantik `progress` native, perbarui nilainya langsung. Animasi M2 hanya pada fill visual terpisah yang sudah ada. Jika total belum diketahui, tampilkan episode aktual saja.

Untuk M2, ukur indikator yang sedang bergerak dan target relatif terhadap kontainer yang sama. Tetapkan geometri akhir sekali, balikkan dengan `translateX(xLama - xBaru) scaleX(wLama / wBaru)` berporos kiri lalu ke identitas. Lewati jika lebar nol, hitung ulang setelah font, resize dan scroll horizontal. Tempatkan animasi pada latar indikator agar teks tetap tajam. Ubah `aria-pressed` atau `aria-selected` sesuai peran segera. Search memakai ruang akhir secara diskret lalu isi fade M6. Jaga mask sticky opak dan target terakhir di atas dock. Pertahankan tab berupa link lintas dokumen sebagai link.

### V06 · Spotlight, notifikasi, dan dialog

| Komponen dan lokasi | Kondisi dan peluang | Usulan |
| --- | --- | --- |
| `templates/_spotlight.html:1–39`, `static/css/spotlight.css:3–51,463`, `static/js/spotlight.js:104,213,480,578` | Input, listbox dan hint sudah jelas. Opacity overlay dianimasikan pada induk panel kaca. Spinner berputar selama menunggu. | Pertahankan lebar 640 px dan radius 20 px. Pindahkan fade ke backdrop saudara, panel M3. Baris terpilih berlatar accent-soft dan ring terang. Jaga input fokus serta opsi aktif terlihat saat panah ditekan terus. Batalkan hasil lama, tampilkan hitungan final M6. |
| `templates/_topbar_notifications.html:17–33`, `static/css/topbar.css:426`, `static/js/topbar-notifications.js:95,192,248–253` | Panel Schedule memiliki satu tab, badge dan ringkasan. Refresh berulang mudah terasa seperti notifikasi baru. | Jadikan judul panel tenang, jam rata kanan, status relevan dengan teks dan ikon. M3 dari bel, M6 sekali hanya bila jumlah berubah. Pertahankan `syncScheduleBadge()` sebagai penulis tunggal. Bedakan jadwal kosong dengan gagal memperbarui. |
| `templates/anime.html:528,1898–1980`, `static/css/core.css:873–905` | Match Folder memiliki backdrop saudara dan dialog 640 px. Pencarian AniList, simpan, dan reset memiliki konsekuensi berbeda. | Selaraskan ukuran dengan Spotlight. Thumbnail 40×60, judul dua baris, tahun dan format di bawah, pilihan dengan tanda centang. M3 saat buka, M6 pada hasil terbaru. Kesalahan tetap di formulir dengan query dan fokus terjaga. |

Dialog modal menyimpan pemicu, membatasi Tab, memulihkan fokus sesudah Escape dan mengunci scroll hanya selama modal aktif. Popover nonmodal dapat ditutup dengan Escape tanpa menjebak Tab. Batalkan timer penutupan jika dibuka ulang. Gunakan `hidden` setelah keluar atau segera dalam mode reduce. Periksa visual viewport dengan keyboard virtual.

## 3 · Halaman utama

### H01 · Home dan Resume

**Kondisi.** `templates/index.html:16–125` memiliki empat lapisan, nomor besar, informasi slide, judul dan CTA kontekstual. `static/css/home.css:68–78,140,316,2205` memakai tinggi dasar 550 px, minimum 500 px pada layar sempit dan transisi filter gambar. `static/js/home-motion.js:89–116,144–219` menggerakkan artwork dan teks, mengganti slide tiap 5 detik ketika aktif. `anibase/web/routes_pages.py:1380` memilih set per jendela 30 menit. Pada arsip, tepi gradien horizontal menggelapkan seluruh gambar dan enam judul Resume terpotong pada lebar desktop.

**Usulan.** Jadikan area kiri bawah sebagai tempat tetap bagi status, judul dan tindakan. Gunakan dua gradien statis berbasis `--v2-canvas`, horizontal dari 85% opak di kiri ke transparan pada 70% lebar dan vertikal menuju canvas di kaki. Nilai awal ini harus lolos V02. Sisakan bagian atas dan kanan untuk wajah. Lebar judul sekitar `min(19ch, 56vw)` pada desktop dan seluruh area baca di mobile. Sediakan ruang dua baris Latin atau tiga JP sebelum metadata, dengan tinggi fleksibel jika teks membesar. Pertahankan CTA Resume atau View Details di garis dasar yang sama saat mengganti slide. Jika banner hilang, gunakan bidang surface yang berangsur ke canvas dan judul terbaca.

M5 mengganti gambar yang siap, M6 mengganti metadata bersama link secara atomik. Parallax rAF pada artwork dengan perjalanan awal maksimal 24 px dan lapisan nomor 8 px, teks tenang. Pertahankan pergantian saat hover, pause ketika fokus keyboard berada di hero, tab tersembunyi atau hero keluar layar. Indikator manual tetap aktif. Jangan kaitkan ritme slide dengan pemilihan 30 menit.

**Resume.** `templates/index.html:126–155`, `static/css/home.css:1890–2040`, `static/js/home.js:330,414`. Turunkan kontras batas kartu sehingga urutan perhatian menjadi still, judul, lalu episode dan waktu. Gunakan thumb 96×54, radius dalam 8 px, inset 6 px, teks judul 14–15 px dan 13 px untuk waktu. Saat ruang terbatas biarkan strip bergulir dan judul elipsis dengan nama lengkap. M1 pada gambar, M2 pada progres. Pertahankan akses hapus di sentuh dan keyboard. Setelah respons sukses kembalikan fokus ke tetangga, perbarui jumlah dan hilangkan band bila kosong.

### H02 · Library dalam Home

**Kondisi.** `templates/index.html:159–385,401–437` berisi anime dan Movie, filter ganda, sort, error dan empty state. `static/js/home.js:181` menyaring status, `static/js/home-scatter.js:728,878,940,1086,1219` mengelola beberapa mode dan gerak sampai 940 ms. Ada risiko tampilan mode berbeda menyampaikan progres secara berbeda.

| Mode | Arah komposisi | Interaksi |
| --- | --- | --- |
| Scatter | Pertahankan tata letak bebas. Fokuskan poster yang dituju dengan kilau statis V02 dan redupkan elemen sekunder secukupnya. Jaga judul serta hit area saat bertumpuk. | Pisahkan transform posisi akhir dari reveal M4. Zoom hanya pada gambar dalam, hentikan depth parallax saat di luar viewport. |
| Grid | Gunakan V05 di `#animeCollectionGrid`. Pertahankan lebar dasar 168 px saat memadai, jarak 16–20 px dan dua garis teks yang selaras. Pada 390 px dengan ruang 342 px, dua poster 165 px dan gap 12 px adalah acuan baca jika mode responsif mengizinkan. | M4 sekali untuk kartu baru. Setelah sort, pertahankan fokus identitas item dan hindari memainkan ulang seluruh grid. |
| List | Turunkan border kartu berulang di arsip Home. Rapatkan poster dan judul, sisakan ruang tetap untuk progres. Format `TV Short`, status `Watching` dan skor `★ 7.7` harus konsisten di markup dan hasil JS. | Hanya Y pada masuk. Sorot satu baris dengan M1 tanpa memindahkan teks. Preview pointer berhenti saat kehilangan target. |
| Dock | Kelompokkan view, filter dan sort dengan whitespace. Ikat jumlah filter ke kondisi aktif dan jaga hasil terakhir tetap terjangkau di atas dock. | M2 untuk switcher, M3 untuk popover. Pertahankan kombinasi status tayang × status tontonan, sort, dan mode tersimpan. |

Periksa `static/css/home.css:691,1229,1526,1850,2270–2311` dan selector lebih spesifik sebelum mengubah breakpoint. Pertahankan `content-visibility` serta ukuran intrinsik yang menjaga posisi scroll. Bedakan koleksi benar-benar kosong, filter nol, dan error baca.

### D01 · Detail Anime, musim, episode, Cast dan More Like This

**Kondisi.** `templates/anime.html:158–505,667–741,882–1026` menggabungkan hero, berbagai kondisi metadata, filter episode, season switcher, pasangan karakter dan pengisi suara, serta rekomendasi. `static/css/anime-redesign.css:65,383,804,949,1087,1691` menggabungkan tinggi minimum layar, grid episode 290 px, transisi lebar pencarian dan shimmer. `static/js/anime-hero-motion.js:30–40,452–590,816` memiliki animasi kelompok dan scrub tersendiri. Di arsip, label tayang dan sinopsis berbagi latar yang berubah drastis. Nama pemeran dipisahkan jarak lebar.

**Usulan.** Gunakan scrim H01 yang lebih pekat tepat di balik sinopsis. Judul 32–52 px, fakta 14 px, sinopsis 60ch dengan Read more yang mempertahankan titik baca. Sisakan jeda 20 px sebelum Resume. Jam episode memakai track tabular tetap. Metadata hilang mengutamakan nama folder dan aksi pencocokan. Jaga CTA tetap di atas bidang gelap ketika ukuran jendela pendek. Parallax hanya pada lapisan gambar. Ketika datang lewat M5, lewati intro kedua.

Bar episode mengikat hitungan, musim dan filter. M2 untuk filter, nomor dan status di baseline yang sama di bawah still. Durasi berada di sudut bawah pada alas canvas, resolusi kecil di atas bila tersedia. Watching mendapat progres dan nilai, Watched mendapat tanda dan teks. Filter cepat menampilkan hasil terbaru seketika. M4 hanya untuk entri baru. Pada Cast, rapatkan pasangan lewat dua track `minmax(0,1fr)`, nama primer dan peran muted tanpa garis tambahan. Gunakan M1 yang sama untuk link aktor dan karakter. Pada More Like This, sejajarkan garis judul dan batas atas poster setelah reveal. Pertahankan tab dan hitungan nol. Tinjau `static/js/episode-thumbnails.js:2–61` bersama F01.

### D02 · Detail Movie

**Kondisi.** `templates/anime.html:597–665`, `static/css/movie-detail.css:29–60,166`, `static/js/movie-detail.js:6`. Ada lingkar play 72 px, CTA Player, poster, dan deretan spesifikasi file. Pada arsip, mata mudah beralih antara play di tengah dan CTA kiri, sedangkan nama file dan track audio panjang berpotensi menekan angka.

**Usulan.** Pertahankan kedua target. Beri bobot utama ke tombol solid. Jadikan lingkar tengah kaca sekunder dengan tepi hairline terang statis, M1 pada ikon di dalam agar transform posisi dari hero tetap utuh. Poster 2:3 terangkat oleh satu tepi atas, tanpa halo tambahan. Pakai `--v2-muted` untuk label dan `--v2-ink` untuk nilai. File mendapat kolom fleksibel, ukuran rata kanan, bahasa boleh membungkus. Progres M2 mendahului spesifikasi hanya jika tersedia. Peringatan cleanup parsial mengikuti hasil API sebelum meninggalkan halaman.

### C01 · Movies, galeri lengkung dan Program Index

**Kondisi.** `templates/movies.html:29–144,188–303,389–395`, `static/css/movies-redesign.css:84–96,239,626,916,1209`, `static/js/movies.js:478–502,627,941–969,1115,1254`. Galeri memakai potongan gambar, ambient blur 96 px, angka latar, ticks dan navigasi. Perpindahan dari panggung ke statistik lalu toolbar memberi tiga baris kepadatan serupa. Reveal grid bisa mencapai 660 + 280 ms.

**Usulan.** Pilih satu still sebagai pusat optik. Pusat tetap tajam, tetangga memakai selubung canvas statis dengan opacity awal 0.25–0.4. Saat bergerak, interpolasikan transform panggung yang ada dan opacity selubung. Kurangi biaya ambient dengan satu bidang lebih kecil yang terpotong di panggung, blur tetap atau radial statis jika mahal. Jangan gandakan texture per kartu untuk hover. Terapkan judul, indeks, href Watch Movie dan View Details untuk satu identitas yang sama saat pilihan berubah. M2 pada tick dan M6 pada teks, tanpa menghambat klik berikutnya. Navigasi manual bekerja juga saat reduce.

Gunakan satu baseline statistik, angka ink dan label muted. Bedakan jarak antargrup 24 px dari jarak internal 6 px. Ringkasan program tetap merujuk koleksi, hitungan toolbar merujuk hasil. Program Index menempatkan urutan `3ch`, thumbnail 16:9, judul fleksibel, durasi dan skor pada track kanan. Prioritaskan judul sebelum genre di layar sempit. V05 untuk kontrol, M4 pada kartu yang baru terlihat. Saat nol atau satu judul, tampilkan state yang bisa digunakan tanpa animasi berulang.

### P01 · Player, drawer, shortcut dan rating

**Kondisi.** `templates/player.html:86–181,306–393,497–579`, `static/css/player-redesign.css:550,619,1441,1631–1836`, `static/js/player.js:588–738,1073–1119,1600–1615`. Intro mencakup animasi 1150 ms. Toolbar, seek preview dan subtitle menempati wilayah penting. Drawer dibentuk dari data episode. Terdapat modal shortcut dan Quick Rating.

**Usulan.** Pertahankan posisi video sejak render pertama. Animasikan hanya kontrol sekitar dengan M6 setelah media siap, lewati intro saat ganti episode. Di toolbar rapikan baseline label, pertahankan Next episode sebagai tindakan utama bila ada. Track seek mempunyai hit area konstan, ketebalan visual `scaleY` dari pusat. Label waktu tabular dan preview mengikuti input langsung. Uji fullscreen, PiP, subtitle dua baris dan zoom bersama `static/js/subtitles.js` dan `static/css/subtitles.css`. Tempatkan toast di wilayah bebas subtitle. Hindari membungkus renderer subtitle di transform baru.

Drawer mengikuti sisi asal dengan M3, baris aktif memakai `--v2-accent-soft`, nomor episode tabular dan ikon main. Buka pada episode sekarang, fokus ke search atau item aktif, pulihkan ke pemicu saat Escape. Dialog shortcut memakai dua track aksi dan keycap, `Shift` + `S` terpisah dari `S`. Rating memakai angka tetap dan M1 untuk pilihan, M6 pada respons tersimpan. Pertahankan penanganan shortcut saat input teks, dan peran dialog masing-masing.

### P02 · Mini Player lokal dan global

**Kondisi.** `templates/player.html:160`, `templates/_global_mini_player.html`, `static/js/player.js:3158,3242–3265`, `static/js/global-mini-player.js:224,360–438`, `static/css/global-mini-player.css:267–287`. Mode dalam Player dan mode saat menjelajah memiliki siklus berbeda. Drag menulis left/top dan progres menulis width. Kontrol mudah menabrak dock pada jendela sempit.

**Usulan.** Gunakan radius luar 16 px dan bingkai internal mengikuti inset, alas `--v2-glass-bg-strong` pada kontrol dengan ikon ink. Saat drag simpan rect awal sekali, gabungkan pointermove per rAF, gunakan translate lalu tetapkan posisi akhir sekali saat pointerup/cancel. Clamp ke area terlihat setelah resize termasuk dock. M2 pada fill, M6 pada kontrol. Pindah mode secara langsung bila komposisi video berkedip. Konfirmasi hanya satu audio, posisi, volume, riwayat dan jalur kembali utuh.

## 4 · Halaman sekunder dan utilitas

### S01 · MAL Profile dan Stats

**Kondisi.** `templates/mal_profile.html:22,74,124–205,269`, `static/css/mal-profile.css:25–27,431–467,649,788,857`, `static/js/mal-profile.js:10–14,45–137,152–261`. Profil memiliki guest state, empat angka utama, grafik 6 px, legenda dan tab status berbasis link. Completed memakai hijau tetap, On-Hold memakai amber tetap, Watching mengikuti tema. Di Green dan Orange pasangan warnanya persis sama. Segmen minimum 2 px dan gap tetap dapat membesarkan kelompok kecil. Kartu mendapat scatter meskipun §3 mengecualikan MAL Profile.

**Usulan.** Pertahankan urutan statistik, angka 26–30 px tabular dengan unit lebih kecil, label 13 px, jarak antarnilai setara. Gunakan posisi legenda sama dengan urutan segmen, angka eksplisit dan aksen hanya untuk Watching. Completed memakai ink, Plan to Watch muted, On-Hold arsiran diagonal statis dari muted dan surface, Dropped campuran muted lebih gelap. Tampilkan hitungan meski segmen terlalu kecil, hitung lebar dari proporsi sebenarnya tanpa menambah minimum palsu. Pertahankan kondisi total nol. Label hasil filter berbeda cakupan dari statistik akun. Cek contoh satu kategori dominan dan satu item langka.

Hapus scatter beserta state pending yang bergantung padanya saat batch disetujui. Tampilkan kartu langsung, M1 untuk interaksi, M2 untuk filter lokal dan progres +1, M6 untuk banner stale dan hasil. Tab status lintas dokumen memakai M5 atau tampil instan. Guest cukup satu CTA koneksi. Pertahankan kondisi akses host, grid/list, item lokal versus eksternal dan filter tersimpan.

### S02 · External Anime

**Kondisi.** `templates/external_anime.html:29–115,160–219,284–356`, `static/css/external-anime.css:42,136,526,890`, `static/js/external-anime.js:7–15,77–108,147–200`. Banner dapat diganti poster blur. Sinopsis, trailer, Cast, Relations dan rekomendasi bergantung data provider. Zoom/filter dan sorot pointer dapat menambah gerak di atas artwork yang sudah ramai.

**Usulan.** Judul 30–52 px di bidang H01, parallax gambar maksimal 20 px. Poster pengganti tetap statis dan redup agar tidak menduplikasi subjek tajam. Gunakan penanda In Local Library dan CTA lokal hanya bila ada kecocokan. Satu kolom baca 64ch jika trailer absen. Saat tersedia, kunci rasio 16:9 dan ganti poster sesudah aktivasi dengan M6. M1 pada gambar, M6 saat judul berhasil disalin. Penambahan Cast dan rekomendasi menjaga fokus Show more. Pertahankan identitas provider dan tautan aktor.

### S03 · Schedule

**Kondisi.** `templates/schedule.html:33,98,147,168,199,271`, `static/css/schedule-redesign.css:63,251`, `static/js/schedule.js:192–249,420–452,668`. Desk 336–380 px dan timeline berbagi perhatian dengan spotlight yang berubah. WAAPI memakai `forwards` dan `both` serta preload bertimer. JS mengecek reduce untuk beberapa jalur, CSS live pulse perlu penanganan sendiri.

**Usulan.** Waktu memakai track tetap minimal 5ch untuk HH:MM, judul fleksibel, episode kanan dan countdown cukup lebar. Gunakan `--v2-accent-bright` dan dot hanya pada siaran live, status berikutnya teks biasa. M2 pada pemilih hari, M4 versi list untuk slot baru. M6 pada spotlight setelah gambar siap. Batalkan handle dan abaikan preload generasi lama saat scope berganti. Jam berdetak tanpa animasi angka atau pengumuman per detik. Pada lebar kecil pertahankan tanggal terpilih terlihat di bawah topbar.

### S04 · Seiyuu

**Kondisi.** `templates/seiyuu.html:52,93,120–227`, `static/css/seiyuu.css:105,216,902`, `static/js/seiyuu.js:61–162,506–515`. Dossier dengan biografi panjang bersebelahan dengan roster peran. Preview mengikuti pointer dengan lerp dan tilt. Judul JP dan nama panjang mudah berebut ruang.

**Usulan.** Gunakan dasar panel selebar Schedule, nama Latin 22–28 px dan JP 17–20 px dengan `--font-jp`. Label fakta muted, nilai ink, peran utama dibaca dari teks. Biografi mengalir tanpa menyembunyikan link saat zoom. M4 pada peran baru, preview M6 dengan posisi V03 tanpa tilt. Batasi ke tepi viewport dan tutup saat scroll, fokus berpindah atau pointer keluar. Profil gagal tetap memberi Back dan penjelasan singkat.

### S05 · Studio

**Kondisi.** `templates/studio.html:68–171,211–316`, `static/css/studio-redesign.css:387`, `static/js/studio.js:270–383,787`, `static/js/studio-canvas.js:578–645,737–745,893–901`. Canvas WebGL, Grid dan List punya jalur render berbeda. Canvas sudah punya delta waktu, interaksi pointer, visibility dan dialog fokus. Menambahkan efek DOM pada tiap poster akan menduplikasi pekerjaan GPU.

**Usulan.** Beri urutan baca sama pada HUD dan tampilan DOM, judul ink lalu tahun serta format muted dan status lokal. V05 untuk poster DOM, M2 untuk scope dan view, M4 untuk Grid/List, M3 untuk dialog fokus. Canvas memakai renderer yang ada, tanpa pass baru. Hentikan render ketika tidak aktif. Pertahankan akses Grid/List saat context hilang, reduce atau navigasi keyboard. View, query, format, urutan dan jumlah harus tetap saling cocok.

### U01 · Settings dan rail

**Kondisi.** `templates/settings.html:44–53,245–707,880,1102,1497,1704,1852–2000`, `static/css/settings.css:69–87,553,1272,1898,3180`, `static/js/settings.js:469–502,646,1073,1865,2235,2958–3029`. Rail 190–220 px mendampingi form panjang. Penyimpanan, pembaruan, MAL dan Discord memiliki umpan balik berbeda. Progres berbasis width terasa kurang stabil saat nilai bergerak.

**Usulan terbatas.** Pertahankan DOM, urutan kategori, form dan titik scroll. Gunakan M6 pada penanda kategori aktif yang sudah ada, M2 pada fill storage dan update, teks ink untuk nilai, muted untuk bantuan. Pertahankan posisi tombol simpan dan ruang pesan saat validasi. Fokus langsung ke field yang perlu koreksi. Pastikan jalur file panjang dapat diperiksa dan checkbox Tracker Data tetap eksplisit. F02 menentukan salinan status integrasi. Tanpa scatter dan parallax.

### U02 · Setup dan Setup Loading

**Kondisi.** `templates/setup.html:25,50,103`, `static/css/setup.css`, `static/js/setup.js` menempatkan folder dan tema sebelum pemindaian. `templates/setup_loading.html:42–98`, `static/css/setup-loading.css:133,240–245`, `static/js/setup-loading.js:45–124` sudah membedakan progres diketahui, belum diketahui dan error. Dot, pulse dan gerak track berpotensi menyampaikan sinyal yang sama.

**Usulan.** Pertahankan bidang baca yang terpusat dan margin V01. Folder aktif memakai teks ink dan umpan balik tepat di bawah input, swatch terpilih memiliki centang dan ring. M1 pada pilihan dan M6 pada validasi. Saat scan gunakan satu indikator bergerak. Total belum diketahui memakai satu sorot lewat transform kemudian label statis. Saat total tersedia, M2 dan teks tabular, tetap gunakan `aria-valuenow` hanya saat pasti. Error menghentikan gerak dan memperlihatkan Retry. Selesai mengikuti status server. Hindari persentase perkiraan.

### U03 · About

**Kondisi.** `templates/project-overview.html:14–120,164–271,314–346`, `static/css/about.css:15,347–351,634,748`, `static/js/about.js:25–120,250–282,354–486`. Wordmark, dinding poster, HUD, transisi bab, sorot pointer dan snap bertemu dalam satu halaman. Lapisan ini dapat mengalihkan fokus dari versi, cakupan LAN, privasi dan kemampuan aplikasi.

**Usulan.** Pertahankan dinding poster lokal sebagai ciri khas. Saat masuk lewat tirai, biarkan wordmark langsung terbaca. Untuk kunjungan langsung, satu pengungkapan Y 6 px dan opacity 300 ms kurva M4 pada wordmark utuh. Jaga statistik runtime satu baseline, `--v2-muted` untuk deskripsi, `--v2-ink` untuk nilai. Batasi teks privasi 60ch. HUD memakai M2, hentikan gerak poster ketika bab keluar layar. Pilih satu pengendali snap agar scroll manual, keyboard dan anchor tidak dilawan. Jika artwork kosong, gunakan surface polos. Mode reduce menampilkan semua bab dalam aliran normal tanpa scrub atau scatter.

### U04 · Halaman error

**Kondisi.** `templates/anime_not_found.html:11–14`, `templates/external_anime_error.html:11–14`, `static/css/anime-not-found.css:25–159`. Shell serupa memakai sejumlah warna literal serta teks transparan. Folder lokal hilang dan informasi provider gagal membutuhkan tindakan berbeda.

**Usulan.** Pertahankan satu judul faktual, penjelasan 48–56ch dan satu aksi utama yang tersedia. Bedakan konteks folder dan provider melalui teks. Nama panjang bisa membungkus, ikon error semantik, fokus V02. Gunakan ink dan muted langsung. M1 pada aksi, teks tampil instan. Jangan tampilkan spinner setelah error final.

## 5 · Keadaan sementara dan hasil aksi

### F01 · Loading, kosong dan offline

`static/js/episode-thumbnails.js:2–4` membatasi dua pemuatan bersamaan dengan beberapa percobaan. `static/css/anime-redesign.css:1087` dan `static/css/movies-redesign.css:296,1209` menjalankan shimmer berulang. `templates/index.html:336–363` dan `templates/movies.html:389–395` memiliki cabang kosong yang berbeda. Gunakan area tetap agar keterlambatan gambar tidak memindahkan sasaran klik.

| Keadaan | Tampilan dan gerak | Pemulihan |
| --- | --- | --- |
| Respons cepat | Untuk operasi interaktif beri pressed/busy langsung. Tunda skeleton 150 ms. | Hasil cepat membatalkan timer. |
| Gambar belum siap | Frame final surface, satu bidang terang tipis bergerak dengan translateX selama 900 ms linear maksimal dua lintasan pada elemen terlihat. | M6 saat ready. Retry internal tetap tenang. `unavailable` atau rusak mendapat placeholder statis dan nama. |
| Filter nol atau koleksi kosong | Tinggi area hasil cukup untuk satu penjelasan dan tindakan, tanpa poster fiktif. | Filter nol menawarkan “Clear filters” jika aksi tersedia. Koleksi kosong mengarah ke pengaturan folder jika diizinkan. |
| Data cache saat offline | Pertahankan daftar dan cap waktu yang tersedia. Tandai “Showing cached data” hanya jika terkonfirmasi. | Refresh manual di tempat, pesan akhir mengganti busy. Fokus tetap pada pemicu. |

### F02 · Umpan balik yang mengikuti kontrak data

| Pemilik dan bukti | Masalah atau risiko | Respons yang diusulkan |
| --- | --- | --- |
| Detail `templates/anime.html:1461–1482,1644,1743–1755`, Player `static/js/player.js:1600–1615` | Penyimpanan nama, status tonton lokal, hapus dan scrobble punya hasil berbeda. | M6 pada baris yang diubah setelah sukses. Kegagalan memulihkan nilai terkonfirmasi dan memberi pesan persisten. Hapus parsial menyampaikan warning asli, tanpa menyuruh menghapus file yang sudah hilang. |
| AniList `templates/anime.html:1898–1980`, Home `static/js/home.js:102` | Pencarian, kecocokan folder dan refresh pustaka bisa dianggap satu proses sinkronisasi. | “Searching AniList…” saat query, “Match saved” sesudah simpan, status refresh mengikuti hasil aktual. Jangan menjanjikan pengiriman progres tontonan ke AniList. |
| MAL `static/js/mal-profile.js:45–137`, `static/js/settings.js:469–502`, `static/js/player.js:2086` | +1 mengubah angka setelah sukses. Resync memiliki fase pending dan batas tunggu klien. | Satu kontrol busy per aksi. “Syncing…” selama pending, “Sync still running” bila waktu tunggu UI habis. Bedakan queued, selesai, sesi berubah dan 429 dari respons. M2 pada angka progres visual dan M6 pada pesan. |
| Discord `templates/settings.html:787`, `static/js/settings.js:1865–1897`, `static/js/discord-presence.js:10` | Test koneksi dan event presence berbeda. Respons lama dapat membingungkan setelah input berubah. | Gunakan region status yang ada. “Testing…”, “Connected”, “Discord not running” atau “Invalid ID” beserta ikon. Validasi terhadap input saat ini. M6 sekali per perubahan, tanpa toast heartbeat. |

Pesan UI berbahasa Inggris. Pertahankan data konten asli. `role="status"` untuk perubahan bermakna, `role="alert"` untuk kegagalan yang memerlukan tindakan. Gabungkan pesan berulang dan jangan umumkan setiap tick. Semua state harus tetap terbaca saat animasi dimatikan.

## Opsional (Butuh Persetujuan)

Setiap opsi dapat dipilih sendiri sesudah batch dasarnya. M14 tidak memasukkannya dalam jalur standar.

| ID | Peluang besar | Eksperimen, konsekuensi dan berkas |
| --- | --- | --- |
| O1 · Home | Resume terlalu seragam ketika banyak judul panjang. | Lebarkan hanya item pertama menjadi sekitar 1.4 kali item biasa di desktop untuk dua baris judul dan posisi waktu. Pertahankan urutan data dan M1. Bandingkan kehilangan satu item terlihat dengan kemudahan melanjutkan. Berkas H01. |
| O2 · Detail | Hero setinggi layar menunda pencapaian episode pada laptop pendek. | Coba batas awal `min-height: clamp(480px, 72svh, 760px)` dengan tinggi natural untuk teks. Targetkan kepala Episodes terlihat pada 1366×768. Evaluasi pemotongan wajah dan CTA panjang. Berkas D01 dan D02. |
| O3 · Movies | Dua still sentral mudah dianggap sama aktif. | Pusatkan satu still utuh selebar kira-kira 44vw dan dua sayap terpotong simetris. Pertahankan kontrol, urutan serta M5 pendek. Perlu hit-test ulang galeri, jalur drag dan keyboard. Berkas C01. |
| O4 · Stats MAL | Distribusi timpang menyulitkan pembacaan kategori kecil. | Bandingkan batang tunggal dengan lima baris proporsional berlabel, hitungan dan persentase rata kanan. Gunakan data yang sama dan satu M6. Tambahan tinggi mengurangi ruang daftar awal. Berkas S01. |
| O5 · Settings | Rail panjang membuat lompatan ke lokasi error sulit dilacak. | Uji ringkasan perubahan kategori pada rail yang ada dan navigasi ke field pertama bermasalah. Pertahankan form asli dan penanda M2. Tinjau keyboard, sticky, host/LAN dan dirty state sebelum adopsi. Berkas U01. |
| O6 · Poster ke Detail | Kontinuitas identitas saat membuka item dari grid. | Hanya untuk pasangan poster 2:3 yang tersedia di kedua dokumen. Uji satu lapisan snapshot terisolasi dengan transform dan opacity 260 ms kurva M5. Hindari animasi ukuran bawaan, nonaktifkan tirai ganda, jatuh kembali ke V04 jika identitas ambigu, reduce atau snapshot mahal. Berkas V04, H02, D02, S02. |
