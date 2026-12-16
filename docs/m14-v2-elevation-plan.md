# M14 · Rencana eksekusi elevasi AniBase v2

**Status** · Batch 01–03 sudah diterapkan dan dipertahankan. Pengguna membatalkan Batch 04–14 dan opsi O1–O6 setelah meninjau Home. Rencana yang dibatalkan disimpan sebagai arsip dan persetujuan sebelumnya dicabut. Rujukan awal ada di [audit M13](m13-v2-elevation-audit.md).

## Urutan dan batas perubahan

| Fase | Batch | Hasil yang dapat dinilai |
| --- | --- | --- |
| Fondasi | 01–03 | Tipografi, kontras, ritme gerak, navigasi dan overlay konsisten di empat tema. |
| Alur utama | 04–08 | Home → Library → Detail → Player, termasuk jalur Movies dan kembali melalui Mini Player. |
| Penemuan dan profil | 09–11 | Halaman eksternal, jadwal, orang, studio, profil dan statistik terbaca saat data padat atau terbatas. |
| Utilitas dan penutup | 12–14 | Form, persiapan pustaka, About, error, serta evaluasi akhir lintas perangkat. |

Nomor menentukan urutan yang disarankan. Prasyarat menentukan kapan sebuah batch aman dijalankan terpisah. Satu batch adalah unit review visual. Pecah commit per subfitur bila menyentuh dua siklus interaksi, misalnya Player dan Mini Player. Catat bukti, masalah terbuka dan titik pemulihan sesudah setiap batch. Hindari mencampur perubahan layout opsional dengan koreksi motion.

### Pagar implementasi

- Baca ulang bagian M13 yang dirujuk dan diff terhadap baseline sebelum mengedit. Rekam keadaan lama pada data uji yang sama. Semua nama berkas pendek di bawah berada di `templates/` untuk HTML, `static/css/` untuk CSS dan `static/js/` untuk JS.
- Gunakan Flask/Jinja, CSS dan JS lokal. Pertahankan ID, `name`, `data-*`, pranala, urutan fokus, storage key, action token, batas host/LAN, payload, status HTTP dan teks yang diuji. Database, pemindai, worker, playback engine dan integrasi Python tetap menjadi sumber data. Bila status yang diinginkan belum disediakan, gunakan status yang diketahui dan catat kebutuhan terpisah.
- Ubah selector pemiliknya, singkirkan aturan yang digantikan dalam lingkup yang sama. Hindari reset global baru. Gunakan token V01–V02 yang tersedia. Pertahankan empat tema, font offline dan bahasa Inggris untuk UI. Jangan memasukkan CSS, handler atau skrip inline baru. Area lama seperti `anime.html:1121,1709` dan `player.html:606` perlu pemetaan event sebelum menyentuhnya. Jika harus diekstrak, pindahkan hanya fungsi terkait dan buktikan satu listener per aksi.
- M1–M6 mengacu pada tabel V03 di M13. Terapkan per komponen yang disetujui. Reuse fungsi yang ada, buat helper lokal bersama hanya setelah minimal dua pemanggil benar-benar punya siklus yang sama. Jangan menambah loop global. Kerjakan progress dan slider beserta penulis JS serta CSS-nya dalam commit yang sama.
- Gunakan runtime sementara yang terisolasi untuk verifikasi di tahap implementasi. Gunakan respons terkontrol untuk offline, 429, retry, session berubah, file hilang dan penghapusan parsial. Hindari aksi nyata terhadap koleksi atau akun pengguna.

## Fase I · Fondasi

### Batch 01 · Baseline, tepi dan warna

**Rujukan** V01–V02. **Prasyarat** persetujuan batch fondasi. **Berkas** `core.css`, `topbar.css`, `support-pages.css`, `base.html`, `anime.html` dan `player.html` sebagai pemuat aset.

1. Simpan pembanding visual dari daftar verifikasi akhir. Ukur tepi shell, baseline teks, tinggi sticky dan kontras aktual. Tandai alias lokal yang sudah menunjuk token sah. Periksa apakah selector lama di support-pages cocok dengan DOM aktif.
2. Rapikan fallback literal dan alias lama yang aktif di shell. Pertahankan nilai dasar token v2. Gunakan bright untuk label kecil pada latar gelap dan ukur ring pada artwork. Terapkan ritme V01 hanya pada elemen shell terkait. Tunda selector per halaman ke batch pemiliknya.
3. Samakan bentuk Back dan topbar pada dua jalur template, pertahankan pengecualian Player dan Setup. Pastikan fokus terlihat di bawah area titlebar desktop. Cek CSS tanpa dukungan backdrop.

**Lulus bila** tepi kiri/kanan mengikuti clamp dalam toleransi pembulatan 1 px, tepat satu merek atau Back, halaman aktif tidak diduplikasi, dan target kontras M13 tercapai. Cek `tests.test_desktop` dan `tests.test_seo_meta`. Jika ada perubahan pada body di luar cakupan, sempitkan selector sebelum melanjutkan.

**Hasil Batch 01** · Implementasi lokal selesai. Shell memakai token v2 untuk bidang, teks, fokus dan badge. Topbar mengikuti tepi minimum 24 px di layar sempit dan panel notifikasi tetap di dalam viewport. Back berbagi gaya dan mempertahankan tujuan serta label tiap halaman. Pemeriksaan selector menunjukkan aturan legacy di `support-pages.css` tidak menemukan pembungkusnya pada tiga template yang memuatnya, sehingga berkas itu tidak perlu diubah.

- Chromium headless, fixture header dari template repo dengan latar terang. Pengecekan geometri mencakup dua layout header, empat tema dan tujuh lebar dari 320 hingga 1440 px. Baseline lulus 24/56 kombinasi, hasil Batch 01 lulus 56/56.
- Kontras yang dihitung terhadap canvas atau latar komposit putih mencapai 11.31:1 untuk teks utama pill, 5.71:1 untuk teks muted panel, serta minimum 6.84:1 untuk ring fokus terhadap alas canvas dari empat tema.
- 105 tes lulus pada modul Desktop, SEO, External Anime dan Movie Player. Diff dan kurung kurawal CSS lolos pemeriksaan. Render di native WebKitGTK dengan titlebar OS dan inspeksi kontras piksel per halaman belum diperiksa.
- Pemulihan memakai diff Batch 01 untuk CSS shell dan referensi versi aset. Persetujuan visual pengguna masih terbuka.

### Batch 02 · Transisi halaman dan pengendalian motion

**Rujukan** V03–V04. **Prasyarat** 01. **Berkas** `core.css`, `topbar.css`, `page-transitions.js`, pemuat `base.html`, `anime.html`, `player.html`. Tinjau `desktop-shell.js`.

1. Sinkronkan durasi M5 dengan `LEAVE_SAFETY_MS`, `ENTER_CLEANUP_MS`, event akhir dan jalur pembatalan. Pertahankan batas decode. Ganti brightness pada snapshot dengan opacity dan hapus tween filter fallback.
2. Uji native dan fallback masing-masing. Pastikan hanya satu engine menangani satu navigasi. Pertahankan topbar terpisah, `#v2RenderReady`, `__ANIBASE_VT_ACTIVE`, history dan arah kembali. Cek khusus kedalaman `/movie/` ketika kembali ke `/movies` melalui tautan biasa.
3. Terapkan reduce saat preferensi berubah, `pagehide` dan `pageshow`. Lepaskan kelas, timer, overlay penghalang input dan intent usang. Terapkan rumus delta V03 pada efek per halaman di batch pemiliknya.

**Lulus bila** maju, Back, Forward, klik cepat, pemuatan lambat dan kembali dari bfcache tidak menyisakan tirai. Ctrl/Cmd+klik, hash, unduh, OAuth, episode berikut dan Mini Player mengikuti jalur asli. Jika clip-path mahal, turunkan ke fade atau pelat transform. Verifikasi `tests.test_desktop` dan `tests.test_image_lcp_cls`.

**Hasil Batch 02** · Tirai native memakai 300 ms maju dan 240 ms kembali. Fallback memakai transform 110 ms untuk menutup dan 190 ms untuk membuka. Pemilihan arah dan state navigasi kini berada di satu skrip pada tiga template pemuat. Rute Movie Detail terbaca sebagai halaman turunan dan intent memakai path serta query tujuan.

- Fixture HTTP di Chromium lulus pada jalur native dan fallback paksa. Cakupan meliputi maju, kembali dari Movie Detail, Back/Forward, tautan anchor, gambar lambat, serta reduced motion di tengah navigasi. Gecko dan WebKitGTK aktual, pemulihan bfcache yang terkonfirmasi, dan profil frame 144–180 Hz belum diukur.
- `node --check`, `git diff --check` dan keseimbangan kurung CSS lolos. Tes Desktop dan Image LCP/CLS lulus 81/81 pada pengulangan. Percobaan awal gagal pada tes tutup jendela yang menilai pemanggilan thread secara langsung.
- Pemulihan memakai diff Batch 02 pada aturan tirai `core.css`, `page-transitions.js`, dan tiga template pemuat beserta versi asetnya.

### Batch 03 · Spotlight, notifikasi dan Match Folder

**Rujukan** V06 dan F01–F02. **Prasyarat** 01–02. **Berkas** `_spotlight.html`, `spotlight.css`, `spotlight.js`, `_topbar_notifications.html`, `topbar.css`, `topbar-notifications.js`, `anime.html`, `core.css`.

1. Kerjakan Spotlight sebagai contoh M3. Pisahkan opacity backdrop dari panel, periksa Escape, buka ulang selama keluar, fokus dan hasil pencarian yang datang terlambat. Terapkan pola pada Match Folder sesuai struktur yang sudah ada.
2. Pertahankan perbedaan listbox, modal dan popover. Sinkronkan state aksesibel sebelum menjalankan transisi. Gunakan pesan final M6, skeleton tertunda F01 dan label hasil AniList berdasarkan aksi aktual.
3. Ringkas gerak notifikasi ke perubahan jumlah yang relevan. Jangan membuat timer atau sumber hitungan baru. Verifikasi stale, kosong dan error secara terpisah.

**Lulus bila** Ctrl+K dapat diketik segera, panah dan Enter memilih hasil yang tampak, scroll kembali ke tempat semula, dan satu aksi simpan mengirim satu request. Uji `tests.test_spotlight` dan `tests.test_external_anime` serta cocokkan metadata Anime dan Movie secara manual di runtime uji.

**Hasil Batch 03** · Spotlight dan Match Folder memisahkan fade backdrop dari panel, mengembalikan fokus saat ditutup, dan membatalkan pencarian lama. Spotlight menahan keyboard pada input dan tombol tutup. Match Folder menahan permintaan simpan ganda dan memasang ulang listener saat musim berubah. Notifikasi Schedule membedakan hasil kosong, gagal dimuat, dan data terakhir setelah refresh gagal. Hitung mundur memperbarui baris yang sama dan badge bergerak hanya ketika angka tampilannya berubah.

- 67 tes lulus pada Spotlight, External Anime, Movie Player dan Build. Pemeriksaan sintaks tiga skrip, kurung CSS dan whitespace diff lulus.
- Fixture HTTP Chromium meliputi Ctrl+K, Tab, Escape, buka ulang, respons terlambat, pemilihan hasil, satu request ketika tombol simpan diklik dua kali, payload Anime dan Movie, serta Schedule kosong, tidak tersedia dan data lama. Simpan Match Folder memakai respons kegagalan terkontrol untuk memeriksa pemulihan UI. Koneksi AniList langsung dan tampilan native desktop belum diperiksa.
- Pemulihan mencakup CSS overlay, script Spotlight dan Schedule, pemuatan ulang script Match Folder, entri aset build dan versi referensi template.

## Fase II · Halaman utama (arsip, dibatalkan)

### Batch 04 · Home hero dan Resume

**Rujukan** H01, V01–V03, F01. **Prasyarat** 02. **Berkas** `index.html`, `home.css`, `home-motion.js`, `home.js`.

1. Kalibrasi scrim pada banner putih, gelap, pusat wajah, banner hilang dan judul multibaris. Sesuaikan baseline CTA dan ruang fakta. Periksa batas 860/861 px agar lapisan dengan tinggi persentase tetap memiliki tinggi riil.
2. Beri satu pemilik waktu slide, pertahankan pemilihan set per 30 menit dan ritme 5 detik saat aktif. Terapkan delta V03 pada parallax. Sinkronkan gambar, label, tujuan CTA, `inert` dan `aria-pressed` saat pindah manual maupun otomatis.
3. Rapikan tepi Resume, waktu dan kontras thumb. Ubah fill visual ke M2. Pertahankan navigasi keyboard, tombol hapus, jumlah dan penanganan error.

**Lulus bila** 0/1/5 slide, judul panjang, hover lebih dari satu interval, fokus keyboard, tab hidden, Resume kosong dan hapus item terakhir bekerja. Kegagalan menghapus mempertahankan item. Periksa `tests.test_image_lcp_cls`, `tests.test_watch_history`. Jika terjadi flash atau CTA salah, pulihkan pergantian gambar dan state sebagai satu unit.

### Batch 05 · Koleksi, poster dan filter Home

**Rujukan** H02 dan V05. **Prasyarat** 04. **Berkas** `index.html`, `home.css`, `home.js`, `home-scatter.js`.

1. Cocokkan sumber markup Jinja dengan node yang dibangun JS. Terapkan V05 pada Grid, lalu List dan Scatter. Pisahkan thumbnail lanskap dari poster 2:3. Pertahankan `content-visibility` dan tinggi intrinsik yang diuji.
2. Terapkan M2 pada switcher, M3 pada filter dan sort. Ukur ulang sesudah font siap. Cegah pembagian nol saat dock tersembunyi. Batalkan gerak lama ketika mode berubah sebelum animasi selesai.
3. Terapkan batas M4 untuk reveal, lindungi transform posisi poster Scatter. Jika IO, WAAPI atau JS terlambat, hasil awal tetap terlihat. Pastikan cursor dekoratif tidak menangkap klik.

**Lulus bila** kombinasi status tayang × status tontonan × sort konsisten untuk tiga mode, fokus terjaga, jumlah cocok, filter nol dapat direset dan item terakhir dapat diklik. Uji 1, 12 dan ≥500 item di data uji, termasuk JP, poster rusak dan progres kosong. Jalankan `tests.test_image_lcp_cls` dan `tests.test_watch_history`.

### Batch 06 · Detail Anime dan Movie

**Rujukan** D01–D02, V05, F01–F02. **Prasyarat** 03 dan 05. **Berkas** `anime.html`, `anime-redesign.css`, `anime-hero-motion.js`, `episode-thumbnails.js`, `movie-detail.css`, `movie-detail.js`.

1. Kerjakan hero bersama lebih dahulu. Bedakan metadata lengkap, folder tanpa kecocokan dan Movie. Lindungi countdown, resume, play eksternal, hapus dan tautan studio. Pertahankan ukuran hero locked.
2. Terapkan filter M2, skeleton F01 dan M4 pada episode, Cast dan rekomendasi. Bedakan ready, queued dan unavailable dari state yang tersedia. Biarkan antrean, retry dan batas konkurensi thumbnail tetap berlaku.
3. Rapikan fokus visual Movie, tabel spesifikasi dan progres. Periksa tautan `?t=0`, resume, file bernama panjang dan Movie tanpa durasi. Tampilkan hasil parsial sesuai respons server.

**Lulus bila** musim, grid/list, pencarian episode, penamaan ulang, status watched, tab rekomendasi dan Match Folder berfungsi saat hasil terlambat. Klik poster aktor menuju aktor yang benar. Jalankan `tests.test_movie_player`, `tests.test_watch_history` dan `tests.test_image_lcp_cls`. Pisahkan commit varian Movie agar dapat dipulihkan sendiri.

### Batch 07 · Movies

**Rujukan** C01 dan V05. **Prasyarat** 05–06. **Berkas** `movies.html`, `movies-redesign.css`, `movies.js`.

1. Ukur biaya galeri dengan dan tanpa ambient pada scene sama. Ubah opacity tetangga dan luas ambient tanpa mengubah geometri lengkung. Pastikan indeks aktif tunggal menggerakkan judul, counter, ticks dan kedua link.
2. Satukan perilaku slider M2 dengan Home. Batasi M4, interpolasikan preview berbasis waktu, hentikan pekerjaan visual ketika tab atau panggung tidak terlihat.
3. Selaraskan statistik program dan hasil filter. Jaga Program Index, tampilan widescreen, search, sort, filter status dan pemulihan state.

**Lulus bila** nol, satu dan banyak Movie tetap bisa dinavigasi. Setelah input beruntun, tombol Watch dan Detail mengarah ke item yang tertulis. Periksa `tests.test_movie_player` dan `tests.test_image_lcp_cls`. Turunkan ambient ke bidang statis jika ada repaint layar penuh.

### Batch 08 · Player dan Mini Player

**Rujukan** P01–P02 dan F02. **Prasyarat** 02, 06–07. **Berkas** `player.html`, `player-redesign.css`, `player.js`, `_global_mini_player.html`, `global-mini-player.css`, `global-mini-player.js`. Cek kompatibilitas `subtitles.css`, `subtitles.js`, Plyr dan `discord-presence.js`.

1. **08A** Prioritaskan frame pertama, M6 pada kontrol dan toast. Terapkan M3 pada drawer buatan JS, shortcut dan rating. Uji input teks terhadap shortcut, fokus kembali, subtitle dan kontrol pada video terang. Jaga hit area seek, marker dan preview.
2. **08B** Terapkan transform drag Mini Player dan M2 pada progres. Pisahkan transform drag dari gerak buka/tutup. Finalisasi posisi pada cancel, release dan resize. Pertahankan pemulihan posisi saat browse dan kembali.
3. Verifikasi `Shift` + `S` untuk AniSkip, `S` untuk screenshot, pergantian episode, PiP, fullscreen, player eksternal gagal, reconnect, pergantian subtitle, review dan status MAL. Gunakan respons simulasi untuk operasi eksternal.

**Lulus bila** playback tidak dimulai ulang karena animasi, satu sumber audio aktif, subtitle terbaca, waktu dan volume sesuai, satu perubahan status per aksi. Jalankan `tests.test_shortcuts`, `tests.test_movie_player`, `tests.test_seek_preview`, `tests.test_watch_history`, `tests.test_discord_presence` dan `tests.test_mal_rate_review`. Pulihkan 08B langsung jika handoff gagal.

## Fase III · Penemuan dan profil (arsip, dibatalkan)

### Batch 09 · External Anime dan Schedule

**Rujukan** S02–S03. **Prasyarat** 03 dan 06. **Berkas** `external_anime.html`, `external-anime.css`, `external-anime.js`, `schedule.html`, `schedule-redesign.css`, `schedule.js`.

1. Kalibrasi hero eksternal pada kedua provider, poster saja dan tanpa gambar. Pertahankan aksi berdasarkan kecocokan lokal. Batasi gerak copy, trailer dan Show more pada area yang berubah.
2. Kerjakan Schedule secara terpisah. Terapkan jam tabular, M2 hari, M4 list dan M6 spotlight. Bersihkan WAAPI tertahan serta callback preload terdahulu. Matikan pulse dalam mode reduce.

**Lulus bila** profil aktor, link provider dan trailer tanpa data ditangani. Coba perpindahan hari, scope, status live, data kosong dan offline. Bandingkan ringkasan bell dengan data relevan menurut logika aslinya. Jalankan `tests.test_external_anime` dan `tests.test_spotlight` serta walkthrough Schedule.

### Batch 10 · Seiyuu dan Studio

**Rujukan** S04–S05. **Prasyarat** 05 dan 09. **Berkas** `seiyuu.html`, `seiyuu.css`, `seiyuu.js`, `studio.html`, `studio-redesign.css`, `studio.js`, `studio-canvas.js`.

1. Selaraskan tepi panel Seiyuu dengan Schedule. Terapkan tipografi JP, M4 peran baru, preview V03 yang dibatasi viewport dan padanan keyboard.
2. Selaraskan toolbar Studio, HUD dan fokus poster dengan Grid/List. Pisahkan lifecycle canvas dari reveal DOM. Tinjau visibility, destroy dan pemulihan fallback jika WebGL tidak tersedia.
3. Uji perubahan filter saat preview aktif, keyboard saat dialog terbuka, peran kosong, gambar rusak dan nama panjang. Pastikan Grid/List dapat diakses saat canvas gagal.

**Lulus bila** pergantian mode tidak menggandakan listener dan rAF, fokus kembali ke pemicu yang valid, dan filter serta URL konsisten. Lakukan walkthrough dari Cast dan tautan studio lalu Back. Periksa `tests.test_external_anime` untuk jalur tautan terkait.

### Batch 11 · MAL Profile dan statistik

**Rujukan** S01, V02 dan F02. **Prasyarat** 05. **Berkas** `mal_profile.html`, `mal-profile.css`, `mal-profile.js`.

1. Perbaiki tabrakan warna Green dan Orange lewat pemetaan kategori S01. Pertahankan nilai angka dan urutan legenda. Evaluasi 0, satu kategori, mayoritas >90%, segmen kecil, pembulatan dan nilai kosong.
2. Lepaskan scatter khusus MAL beserta kelas pending dan pemanggilan reset. Periksa kartu langsung terlihat walau JS gagal. Terapkan M2 hanya pada kontrol lokal serta progres dan M6 pada hasil.
3. Uji guest, akun aktif, profil cache, filter lokal, tab status berbasis URL, +1 sukses atau ditolak, reload dan refresh gagal. Bedakan total akun dengan daftar hasil.

**Lulus bila** setiap kategori dapat dikenali tanpa warna, jumlah akhir sesuai data dan klik ganda tidak menambah dua episode selama pending. Jalankan `tests.test_mal_profile`, `tests.test_mal_scrobble` dan `tests.test_mal_rate_review`.

## Fase IV · Utilitas dan penyelesaian (arsip, dibatalkan)

### Batch 12 · Settings, integrasi dan backup

**Rujukan** U01 dan F02. **Prasyarat** 03 dan 11. **Berkas** `settings.html`, `settings.css`, `settings.js`.

1. Pertahankan rail, urutan, anchor, tombol simpan dan form. Terapkan M6 pada penanda aktif serta pesan dan M2 pada fill yang sudah ada. Cek perubahan tema selagi form memiliki isian yang belum disimpan.
2. Gunakan hasil aktual untuk uji Discord, resync MAL dan maintenance. Uji disabled, input berubah selama request, pending, error 429, session berubah dan batas tunggu UI. Pertahankan metode, token, identitas job dan interval polling. Hindari pesan sukses dari respons lama.
3. Periksa kontras QR dan quiet zone putih, status LAN pending restart, mapping, shortcuts, auto-import, ekspor dan inspeksi backup. Verifikasi pemilihan Tracker Data tetap eksplisit setelah file diganti dan warning restore terbaca.

**Lulus bila** validasi tidak menggeser fokus ke field tersembunyi, respons salah tidak tampak sukses, pengaturan dan pilihan backup yang dikirim identik dengan baseline. Jalankan `tests.test_settings_paths`, `tests.test_shortcuts`, `tests.test_discord_presence`, `tests.test_backup_shutdown_cache_b6` dan `tests.test_routes_and_hygiene_b8`.

### Batch 13 · Setup, About dan error

**Rujukan** U02–U04. **Prasyarat** 02 dan 12. **Berkas** `setup.html`, `setup_loading.html`, `setup.css`, `setup-loading.css`, `setup.js`, `setup-loading.js`, `project-overview.html`, `about.css`, `about.js`, `anime_not_found.html`, `external_anime_error.html`, `anime-not-found.css`.

1. Terapkan indikator pilihan tema, validasi folder dan progres U02. Periksa fase scan, metadata, gagal, Retry dan complete. Pertahankan urutan POST awal dan GET status dari `data-sync-url`.
2. Selaraskan intro About dengan navigasi. Matikan gerak poster saat tak terlihat, gunakan satu pemilik snap dan uji keyboard di setiap bab. Cek runtime lokal, LAN, integrasi tidak aktif dan statistik tak tersedia.
3. Rapikan warna dan fokus error. Coba nama folder panjang serta provider offline. Pertahankan pranala keluar yang cocok dengan konteks.

**Lulus bila** startup gagal dapat dipulihkan, pergantian tahap sesuai data, seluruh isi About dapat dijangkau saat reduce dan setiap halaman error punya aksi yang valid. Jalankan `tests.test_setup`, `tests.test_about`, `tests.test_external_anime` serta `tests.test_seo_meta`. Pisahkan perubahan Setup dari About dan error untuk pemulihan per halaman.

### Batch 14 · Pemeriksaan akhir dan perbaikan terukur

**Rujukan** V01–V06, F01–F02 dan seluruh batch yang sudah diterapkan. **Prasyarat** selesainya lingkup yang disetujui. **Berkas** hanya pemilik regresi yang dibuktikan dalam lingkup tersebut.

- Ulangi jalur lintas halaman dengan cache dingin dan hangat. Bandingkan terhadap baseline yang sama. Selesaikan masalah fokus, kontras, overflow, gerak ganda atau biaya frame per penyebab.
- Cek dependensi CSS, template pemuat mandiri dan versi aset. Periksa diff akhir untuk mendeteksi perubahan tak sengaja pada route, test fixture, teks terikat tes, file vendor atau aset lokal.
- Rekam hasil per batch, lingkungan dan keterbatasan. Tandai pemeriksaan yang belum bisa dilakukan sebagai belum terukur. Minta penilaian visual pengguna untuk menerima hasil akhir surface yang disetujui sesuai `AGENTS.md`.

## Protokol verifikasi saat implementasi

### Pemeriksaan setiap batch

1. Jalankan `node --check static/js/<nama>.js` pada setiap JS yang disentuh. Cek keseimbangan kurung kurawal CSS, selector orphan, warna literal baru, token legacy, animasi `all`, dan sisa `fill` pada elemen hidup.
2. Naikkan `v='N'` pada **semua** referensi `url_for` untuk CSS/JS yang berubah. Temukan referensi dengan `rg -n 'nama-aset' templates` termasuk pemuatan mandiri. Pastikan template hasil render mengeluarkan URL versi terbaru.
3. Jalankan tes terkait melalui `.venv/bin/python -m unittest tests.<modul> -v` sesuai daftar batch. Baca assertion yang memeriksa markup literal, contohnya `tests/test_image_lcp_cls.py:113–143`, `tests/test_movie_player.py:215–219` dan `tests/test_about.py:89`. Uji UI manual untuk properti yang tidak diperiksa unittest.
4. Periksa `git diff --check`, daftar berkas dan perbedaan render sebelum/sesudah dengan data identik. Pisahkan perbaikan jika butuh perubahan backend atau kontrak baru. Jika batch gagal, pulihkan perubahan spesifik batch beserta versi asetnya, pertahankan pekerjaan lain dan ulangi skenario yang gagal.

### Matriks visual dan aksesibilitas

| Dimensi | Sampel wajib untuk area terdampak | Bukti penerimaan |
| --- | --- | --- |
| Tema | Dark Blue, Dark Green, Dark Orange dan Crimson Rose pada keadaan normal, fokus, terpilih, disabled, error | Kontras terukur untuk teks dan ring sesuai V02. Tanda selain warna membedakan status penting. |
| Ukuran | 1920×1080, 1440×900, 1366×768, 1024×768, 820×1180, 768×1024, 390×844 dan lebar 320. Uji zoom 200%. | Screenshot area terdampak pada desktop dan ponsel di tiap tema. Cek batas breakpoint, tepi, judul JP, tooltip, toolbar sticky dan aksi terakhir. Tidak ada scroll horizontal body. |
| Input | Tab, Shift+Tab, Enter, Escape, panah, Ctrl+K, mouse cepat, sentuh, drag cancel, keyboard virtual | Fokus terlihat dan terpulihkan, tidak ada aksi yang mensyaratkan hover. Dialog dan popover punya perilaku fokus yang sesuai. |
| Kondisi | Kosong, data banyak, teks panjang, poster hilang, jaringan tertunda, offline, error parsial, gambar sangat terang | Ruang media stabil, aksi dapat dipulihkan, status data lama eksplisit dan tanpa penambahan request karena animasi. |
| Engine | Chromium native jika tersedia, Gecko dan WebKitGTK fallback, desktop shell, LAN seluler | Satu transisi per navigasi, glass tetap terbaca dengan atau tanpa blur, playback dan kontrol sesuai akses. |
| Gerak | Normal, reduce sejak awal, ganti preferensi di tengah animasi, tab hidden, kembali dari history | Tidak ada konten terjebak opacity nol, overlay tertinggal atau loop dekoratif berjalan di tab tersembunyi. |

### Pengukuran 144–180 Hz

Target berikut adalah kriteria usulan untuk implementasi. Gunakan perangkat GPU kelas menengah yang tersedia dan catat model, driver, browser, resolusi, DPR, refresh aktual serta mode daya. Bedakan laju presentasi UI dari frame rate video. Hindari menyimpulkan performa 180 Hz dari layar 60 Hz.

| Refresh aktual | Waktu per frame | Sasaran awal p95 pekerjaan JS animasi per frame |
| --- | --- | --- |
| 60 Hz | 16.67 ms | ≤4 ms |
| 144 Hz | 6.94 ms | ≤2 ms |
| 180 Hz | 5.56 ms | ≤1.5 ms |

1. Rekam baseline dan hasil pada perangkat, data, tema, posisi dan skenario sama. Lakukan tiga pengulangan 10 detik setelah pemanasan. Pisahkan pemuatan dingin, decode gambar/video dan interaksi stabil. Rekam timeline browser, frame yang terlambat, layout, paint, komposisi dan jumlah layer. Interval rAF saja tidak membuktikan presentasi mulus.
2. Skenario utama meliputi scroll hero ke grid panjang, ubah mode dan filter cepat, pindah 10 pilihan Movies, buka-tutup Spotlight, ubah scope Schedule, drag Studio, buka drawer saat video berjalan, lalu drag Mini Player. Bandingkan waktu untuk mendekati target pointer pada refresh berbeda. Selisih durasi yang diinginkan maksimal satu frame terlama dalam perbandingan.
3. Targetkan ≥95% frame interaksi stabil tersaji pada interval layar, tanpa rangkaian tiga frame terlewat yang berasal dari efek UI, tanpa forced layout berulang dalam loop dan tanpa lonjakan layout saat gambar muncul. Setelah 20 siklus buka/tutup atau navigasi, cek pertumbuhan listener, observer, node terlepas, animasi tertahan dan tekstur. Verifikasi tidak ada pertumbuhan menetap setelah idle.
4. Bila biaya berlebih, kurangi luas ambient dan blur, hapus transform dekoratif sekunder, batasi jumlah item bergerak, lalu ganti clip-path mahal dengan opacity. Pertahankan fokus, progres dan hasil aksi. Hindari `will-change` permanen pada seluruh grid. Ukur ulang satu perubahan tiap kali.

### Rekaman penerimaan

Untuk tiap batch isi catatan dengan revisi awal/akhir, ID M13, file berubah, lingkungan, tangkapan sebelum/sesudah, hasil tes dan skip, temuan visual, frame terlewat, langkah pemulihan dan keputusan pengguna. Jika pemeriksaan belum tersedia, laporkan perangkat atau keadaan yang belum tercakup secara spesifik.

## Opsi O1–O6 (arsip, dibatalkan)

Eksperimen berikut berada di luar Batch 01–14. Lihat konsep dan file lengkap di [M13](m13-v2-elevation-audit.md#opsional-butuh-persetujuan). Tiap opsi berdiri sendiri dan dapat dibatalkan dengan mengembalikan commit eksperimennya.

| Opsi | Setelah | Tolok ukur untuk memilih |
| --- | --- | --- |
| O1 · Resume unggulan | 04 | Judul panjang lebih mudah dikenali dan item berikut tetap mudah dijangkau. |
| O2 · Hero Detail adaptif | 06 | Kepala Episodes terlihat lebih awal tanpa memotong CTA atau subjek penting. |
| O3 · Satu still pusat | 07 | Pengguna dapat menebak judul aktif dari still dan tujuan klik selalu cocok. |
| O4 · Lima baris Stats | 11 | Kategori kecil bisa dibandingkan dengan cepat pada seluruh tema dan daftar masih mudah dicapai. |
| O5 · Ringkasan rail Settings | 12 | Pengguna menemukan field bermasalah tanpa kehilangan input, posisi atau konteks kategori. |
| O6 · Poster ke Detail | 02, 05, 06, 09 | Hanya satu snapshot bergerak, tanpa flash, klik tertunda atau biaya presentasi di atas target. |
