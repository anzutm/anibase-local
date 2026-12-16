---
status: completed
baseline: 5a6dbcd
---

# M2 — Rencana perbaikan backend

Sumber temuan dan tingkat risiko ada di [M1 — Audit backend global](m1-backend-global-audit.md). Batch 1–11 sudah dikerjakan. Bagian penutupan mencatat batas verifikasi dan temuan yang masih terbuka.

| Batch | Status | Commit public |
| --- | --- | --- |
| 1–3 | Diimplementasikan dan diverifikasi | `ce71855` |
| 4–5 | Diimplementasikan dan diverifikasi | `2c3ab3e` |
| 6–8 | Diimplementasikan dan diverifikasi di kedua checkout | `43fca50` |
| 9–11 | Diimplementasikan dan diverifikasi di kedua checkout | `4394b5a` |

## Hasil implementasi Batch 1–3

| Batch | Perubahan |
| --- | --- |
| 1 | Request playback memvalidasi tipe, batas nilai dan keberadaan media. Validasi backup mencakup struktur mapping legacy. Streaming dan poster/banner membuka berkas melalui pemeriksaan containment. Linux memakai descriptor direktori untuk pembukaan berkas dan penghapusan media. |
| 2 | Server dan tray menjalankan bootstrap idempoten secara eksplisit. Migrasi SQLite mengatur WAL, mengambil write lock sebelum membaca skema, dan menyimpan versi skema bersama perubahan dalam transaksi. |
| 3 | Kegagalan tulis FTS aktif diteruskan ke transaksi katalog. Rebuild menyiapkan metadata sebelum transaksi penulisan. Server menyimpan penanda sebelum menghapus folder agar scanner bisa mengulangi pembersihan katalog setelah kegagalan. |

Verifikasi di Linux mencakup 412 tes dari 13 modul dengan 411 lulus dan satu tes browser dilewati. Fixture tambahan menguji migrasi bersamaan, rollback migrasi dan FTS, serta rekonsiliasi katalog yang aman diulang. Tes memakai runtime sementara. Jalur native Windows belum dijalankan.

Kontrak sukses dan route frontend tetap sama. Payload playback yang tidak valid atau media yang hilang sekarang menerima 4xx. Match dan delete yang bertabrakan dengan scan menerima 409. Jika folder sudah terhapus dan katalog masih perlu dibersihkan, delete mengembalikan HTTP 500 dengan `deleted: true` dan `error: "catalog_cleanup_pending"`.

## Hasil implementasi Batch 4–5

| Batch | Perubahan |
| --- | --- |
| 4 | Migrasi riwayat dan status watch mencatat penanda di transaksi yang sama dengan impor JSON. Tabel SQLite yang kosong tetap sah setelah restart. Fallback JSON untuk tampilan tidak menulis balik ke SQLite. Heartbeat membaca, menghitung, dan menyimpan status dalam satu transaksi. Backup dan scrobble dijadwalkan setelah commit, dan heartbeat untuk transisi watched yang sama tidak memicu scrobble ganda. |
| 5 | Skema SQLite v2 menyimpan pemilik dan generasi autentikasi pada antrean MAL. Cache profil, animelist, dan status mengikuti sesi akun aktif. Riwayat scrobble dan antrean hanya tersedia bagi pemiliknya. Respons OAuth, refresh token, atau data yang berasal dari sesi lama tidak disimpan setelah pergantian akun. Kredensial tetap terenkripsi. Entri lama tanpa pemilik dipertahankan dan dikecualikan dari replay otomatis. |

Verifikasi di Linux memakai database sementara dan respons provider yang disimulasikan. Rangkaian tes terarah menghasilkan 335 tes lulus di public dan 345 di private. Sebanyak 10 tes Security B2 di public dan 18 tes Ongoing Tracker di private juga lulus saat dijalankan terpisah. Regresi yang diperiksa mencakup penghapusan entri terakhir, heartbeat bersamaan, lock SQLite, disk penuh, migrasi antrean tanpa menebak pemilik, dan respons MAL yang tiba setelah pergantian akun.

Route dan field sukses tetap sama. Gagal menyimpan progres karena SQLite sibuk menghasilkan HTTP 503, sedangkan penyimpanan penuh menghasilkan HTTP 507. Tes koneksi MAL hanya mengembalikan `valid: true` setelah profil terverifikasi. Gagal menghapus kredensial ditampilkan sebagai error di Settings. Replay per akun dibatasi berdasarkan pemilik.

## Hasil implementasi Batch 6–8

| Batch | Perubahan |
| --- | --- |
| 6 | Replay memeriksa progres terbaru di MAL dan melewati item yang sudah didahului progres tersebut atau oleh perubahan manual yang lebih baru. Konfirmasi replay memakai revisi baris sehingga pekerjaan yang masuk saat request berlangsung tetap ada. Pekerja dan durasi flush dibatasi, retry dijadwalkan, dan HTTP 429 menghentikan flush. Refresh token berjalan satu kali untuk beberapa pemanggil yang bersamaan. Deduplikasi tersimpan per item di SQLite v3. |
| 7 | Restore memvalidasi backup lalu menulis bagian SQLite terpilih dalam satu transaksi. Progres lokal yang lebih baru dipertahankan. Snapshot pemulihan dipakai untuk mengembalikan Settings, JSON mirror, dan konfigurasi observer ketika restore gagal. Tracker MAL hanya dipulihkan jika dipilih dan pemiliknya cocok. VACUUM yang gagal memunculkan pesan error dan klik dari Settings tidak mengirim ulang request secara otomatis. |
| 8 | Seluruh request GraphQL AniList memakai jalur timeout dan cooldown bersama. Schedule melakukan satu refresh pada satu waktu dan dapat menyajikan snapshot sebelumnya saat refresh berjalan atau gagal. Heartbeat hanya membaca cache dan katalog lokal untuk metadata. Profil MAL membaca status watch lokal sekali untuk memilih episode. |

Verifikasi di Linux memakai runtime sementara dan respons provider yang disimulasikan. Rangkaian tes terarah lulus dengan 375 tes di public dan 387 di private. Regresi mencakup revisi antrean saat replay berlangsung, penurunan progres manual, HTTP 429, refresh token bersamaan, kegagalan observer saat restore, VACUUM sibuk, dan refresh Schedule bersamaan. Pemeriksaan sintaks `settings.js` lulus di kedua checkout.

Settings tetap memakai field sukses yang ada dan menampilkan detail ketika resync gagal atau masih menyisakan item. Profil MAL memakai status animelist yang dikembalikan provider atau cache. Pemulihan ke versi yang hanya mendukung SQLite v2 memerlukan snapshot yang kompatibel. Jika kompensasi restore gagal, snapshot lokal disimpan dan restore berikutnya ditahan sampai pemulihan diselesaikan.

## Hasil implementasi Batch 9–11

| Batch | Perubahan |
| --- | --- |
| 9 | Pekerjaan gambar metadata dibatasi menjadi empat worker dan 24 pekerjaan termasuk yang sedang berjalan. Pemanasan poster, refresh metadata, dan pemulihan AniList menolak duplikat serta pekerjaan yang melewati kapasitas. Watchdog memakai satu scheduler dengan batas 256 judul. Proxy membatasi empat fetch aktif dan 16 penunggu, memakai satu fetch untuk URL yang sama, dan menulis gambar ke file sementara sebelum menerbitkannya ke cache. |
| 10 | Worker Discord memiliki koneksi dan loop IPC. Handshake, respons, tes koneksi, dan penutupan diberi batas waktu. Gagal clear tetap diikuti penutupan transport. Deteksi dan launch player memakai aturan executable yang sama. Satu monitor memeriksa proses player agar request tidak membuat satu thread tunggu untuk setiap launch. |
| 11 | Endpoint lama `POST /clear_rpc` dan wrapper `dispatch_discord_rpc_update()` tetap tersedia untuk pemanggil lama. Player web memakai `POST /api/discord/presence`. `rebuild_anime_fts()` sekarang dapat dijalankan sebagai operasi perbaikan indeks dengan `.venv/bin/python -m anibase.repair_search`. Jalankan dari root repo setelah menutup AniBase dan tray. Perintah memakai lokasi data runtime yang sama dengan aplikasi. |

Pemeriksaan rilis sumber `scripts/release_check.py --project-only` lulus 3/3 di kedua checkout, memakai runtime sementara. Repo public menjalankan 711 tes dengan 707 lulus. Repo private menjalankan 807 tes dengan 803 lulus. Masing-masing melewati empat tes. Pemeriksaan ini mencakup kompilasi Python, rangkaian tes, dan aset proyek.

### Pengukuran Linux

Satu proses dengan database dan cache sementara menerima burst 256 pekerjaan gambar serta menjalankan siklus Discord dan player dengan Unix socket simulasi dan proses anak singkat. Sebanyak 24 pekerjaan gambar diterima. Tujuh request proxy berhasil berbagi empat fetch upstream. Request untuk URL tambahan saat semua slot aktif menerima HTTP 503.

| Fase | Thread | RSS | Isi `/proc/self/fd` |
| --- | ---: | ---: | ---: |
| Sebelum beban | 1 | 51.292 KiB | 4 |
| Saat burst proxy dan metadata aktif | 13 | 53.268 KiB | 8 |
| Setelah proxy dan metadata selesai | 1 | 53.888 KiB | 4 |
| Saat Discord dan player aktif | 4 | 53.960 KiB | 10 |
| Setelah shutdown | 1 | 53.980 KiB | 4 |

Jumlah thread dan entri descriptor kembali ke angka awal. RSS tetap sekitar 2,6 MiB di atas baseline pada akhir pengukuran singkat ini. Pengukuran ini belum membuktikan penggunaan memori stabil selama berhari-hari.

### Penutupan audit

- **API-05 dan API-06** diuji melalui burst, duplikasi key, penolakan saat kapasitas habis, koneksi upstream putus, kegagalan menulis cache, retry, dan shutdown. Timeout proxy mencakup redirect dan baca respons. Durasi resolver DNS sistem tetap di luar kontrol aplikasi.
- **INT-07 dan INT-08** diuji melalui IPC Linux yang tidak menjawab handshake, clear yang gagal, penutupan worker, validasi izin POSIX, dan path yang hanya berbeda huruf besar dan kecil. Aturan skrip Windows diuji dengan fixture. Discord Desktop dan player pada Windows native masih perlu uji langsung.
- **CT-05** diverifikasi dari registrasi route, pemanggil web, re-export, dan tes. Kompatibilitas untuk klien luar repo dipertahankan karena pemakainya belum diketahui. Perintah repair berhasil membangun ulang indeks yang sengaja dihapus dari database sementara pada kedua checkout.
- **CT-01** Settings menyediakan pilihan Tracker Data pada ekspor dan restore. Restore bersifat opt-in, hanya tersedia setelah inspeksi menemukan data tracker, dan tetap memeriksa kecocokan pemilik MAL.
- **INT-04** Settings menjalankan resync manual di satu worker dan membaca statusnya secara berkala. Job terikat ke sesi MAL. Pemanggil API lama tetap dapat meminta hasil sinkron.
- **API-07** Penghapusan Movie mencoba setiap langkah cleanup secara terpisah. API dan halaman detail melaporkan cleanup parsial jika file sudah dihapus tetapi sebagian cache atau data tontonan gagal dibersihkan.

## Kontrak eksekusi

- Gunakan Flask, SQLite/FTS5, Jinja, dan layanan lokal yang sudah ada. Terapkan perubahan melalui entry point normal untuk mode server dan tray.
- Pertahankan route, nama field sukses, ID, atribut `data-*`, dan tampilan v2 yang dikunci di [AGENTS.md](../AGENTS.md). Tambahkan detail error lewat feedback yang sudah tersedia. Jika kontrak sukses perlu perubahan, buktikan kebutuhan dari pemanggil aktual dan review perubahan perilaku itu bersama batch pemiliknya.
- Jalankan tes dengan direktori runtime, SQLite, cache dan pustaka media sementara. Stub waktu, provider, IPC, dan subprocess. Pakai koneksi SQLite terpisah untuk tes kontensi dan barrier deterministik untuk tes race. Gunakan fixture Linux untuk symlink dan lifecycle resource, serta fixture Windows untuk aturan executable.
- Sebelum batch migrasi diterapkan pada data pengguna, siapkan backup konsisten dan uji migrasi dari salinan sintetis skema versi lama. Di versi yang mendukung perubahan skema, pertahankan data lama selama masa transisi. Pemulihan dari backup yang kompatibel diperlukan jika rollback versi aplikasi melintasi perubahan skema yang tidak kompatibel.
- Setiap batch harus menyertakan hasil tes terarah, diff kontrak request/response terhadap baseline, serta cara rollback. Untuk batch lintas frontend, ikuti pemeriksaan cache-buster, sintaks JS, paritas tema, dan penguncian surface di `AGENTS.md`.

## Batch 1 · Validasi request dan batas filesystem

**Temuan** API-01, API-02, API-04.

- **Validasi request.** Normalisasikan JSON/form dan pakai validator identitas yang sama untuk history dan watch status. Validasi field sebelum ada efek samping, dengan batas tipe, ukuran, nilai finite, serta identitas Movie dan episode season yang sah. Normalisasikan backup lama sebelum validasi struktur bersarang.
- **Resolusi file.** Hilangkan cache yang menyimpan keputusan containment. Pakai pemeriksaan pada waktu akses untuk media dan poster/banner, dan pastikan operasi sensitif tetap berada di root sampai file dibuka atau diubah. Pertahankan fallback poster, Range, seek preview, dan error 404 yang diharapkan.
- **Lulus bila** payload invalid konsisten menghasilkan 4xx, player host dan LAN masih dapat menyimpan progres sah, resolusi path memeriksa ulang perubahan symlink, dan stream yang terputus menutup handle.
- **Verifikasi** `tests.test_security_b1`, `tests.test_security_b2`, `tests.test_settings_paths`, `tests.test_seek_preview`, `tests.test_movie_player`. **Rollback** revert batch kode saja. Tidak ada migrasi.

## Batch 2 · Bootstrap dan skema

**Temuan** CT-06, DB-05.

- **Pisahkan bootstrap.** Ganti import `main` dari layanan dengan dependency paket. Jalankan bootstrap secara eksplisit sekali per proses, sambil menjaga re-export yang masih dipakai.
- **Versikan skema.** Setel WAL di luar transaksi migrasi, ambil write lock sebelum memeriksa kolom, dan naikkan `user_version` bersama DDL yang berhasil. Bedakan FTS5 tidak terpasang dari kegagalan lock atau skema.
- **Lulus bila** entry point server/tray tidak menginisialisasi data dua kali, DB baru dan fixture DB lama mencapai versi skema yang sama, startup paralel aman, serta fault injection membuktikan versi dan skema ikut rollback.
- **Verifikasi** `tests.test_desktop`, `tests.test_fts5_hwaccel`, `tests.test_setup`, `tests.test_data_sync_b3`. **Rollback** pertahankan perubahan skema awal yang aditif. Pulihkan snapshot kompatibel jika perlu turun ke versi yang tidak dapat membaca skema.

## Batch 3 · Katalog dan pemulihan FTS

**Temuan** DB-01, bagian rebuild DB-07, API-07. **Prasyarat** Batch 1–2.

- **Satukan perubahan katalog dan FTS.** Audit insert/update/delete untuk scan penuh, scan satu judul, dan match metadata. Gunakan satu transaksi bagi tabel dan indeks aktif. Siapkan data rebuild di luar write lock dan masukkan ulang entri secara batch. Tambahkan jalur repair indeks internal dengan aturan eksplisit untuk mode tanpa FTS.
- **Koordinasikan delete.** Selaraskan scope serializer katalog dengan scanner. Jika file sudah terhapus tetapi pembersihan katalog gagal, simpan pekerjaan rekonsiliasi yang idempoten dan laporkan hasil parsial dengan jelas. Hindari success palsu pada refresh atau mapping yang gagal mempublikasikan perubahan.
- **Lulus bila** fixture membuktikan paritas library/FTS setelah insert, update, delete dan scan parsial. Error setelah penghapusan FTS mengembalikan snapshot indeks sebelumnya. Scan yang tumpang tindih tidak menghidupkan judul terhapus dan rekonsiliasi aman diulang.
- **Verifikasi** `tests.test_fts5_hwaccel`, `tests.test_data_sync_b3`, `tests.test_spotlight`, `tests.test_routes_and_hygiene_b8`. **Rollback** revert caller dan helper transaksi sebagai satu unit, lalu rebuild dari katalog dan cache saat dibutuhkan.

## Batch 4 · Watch state dan migrasi legacy

**Temuan** DB-02, DB-03, API-03. **Prasyarat** Batch 1–2.

- **Sumber data tunggal.** Tandai migrasi JSON selesai dalam transaksi seeding. Biarkan penghapusan terakhir tetap kosong setelah restart. Pisahkan fallback tampilan dari pemulihan yang benar-benar menulis ke DB.
- **Commit sebelum efek samping.** Baca, hitung dan simpan transisi watch dalam satu operasi. Setelah commit, jadwalkan backup dan scrobble berdasarkan transisi yang tersimpan. Gunakan retry terbatas untuk busy dan tampilkan error sah jika penulisan tetap gagal.
- **Lulus bila** dua heartbeat di sekitar threshold menghasilkan satu transisi scrobble, aturan mark/unmark tetap konsisten saat request bertumpuk, tabel kosong tidak dipulihkan sendiri, dan lock/ENOSPC tidak menghasilkan respons sukses.
- **Verifikasi** `tests.test_watch_history`, `tests.test_perf_resilience_b4`, `tests.test_movie_player`, `tests.test_mal_scrobble`. **Rollback** pertahankan penanda legacy dan snapshot DB/JSON terbaru yang telah tervalidasi.

## Batch 5 · Akun MAL dan cache milik akun

**Temuan** INT-01, INT-02, CT-02. **Prasyarat** Batch 2.

- **Isolasi akun.** Tambahkan identitas pemilik dan generasi auth pada cache dan antrean. Tolak commit hasil HTTP dari generasi yang telah berganti. Terapkan aturan ini ke OAuth callback, disconnect, tes koneksi, profil, dan animelist. Tahan item legacy yang belum punya bukti kepemilikan. Pertahankan kredensial dalam format terenkripsi yang digunakan aplikasi.
- **Laporkan status valid.** Verifikasi tipe dan isi respons OAuth sebelum menyimpan. Tes koneksi hanya memberi status verified saat profil benar-benar terverifikasi, dan logout menyatakan kegagalan apabila auth tidak dapat dibersihkan.
- **Lulus bila** respons akun A yang tertahan tidak mengubah file auth/cache setelah logout atau login akun B. Akun B tidak membaca status atau replay milik A. Settings memakai jalur gagal yang sudah ada saat profil tidak dapat diverifikasi.
- **Verifikasi** `tests.test_crypto`, `tests.test_mal_profile`, `tests.test_mal_scrobble`, `tests.test_integrations_concurrency_b5`. **Rollback** simpan salinan DB v2 beserta antrean dan metadata pemilik. Versi aplikasi yang hanya mendukung skema v1 memerlukan snapshot yang kompatibel. Matikan replay pada versi lama yang belum memeriksa pemilik antrean.

## Batch 6 · Replay MAL dan status sinkronisasi

**Temuan** INT-03, INT-04, INT-09, CT-03. **Prasyarat** Batch 4–5.

- **Urutan mutasi.** Koordinasikan live, manual, dan replay per akun/MAL ID. Gunakan versi row saat ack, batas umur/jumlah kerja in-flight, serta kebijakan yang membedakan progres otomatis dari rewatch dan pengurangan manual. Batasi cache status dengan TTL dan kapasitas. Pindahkan deduplikasi yang perlu persisten ke penyimpanan yang dapat ditulis per item.
- **Offline dan 429.** Terapkan single-flight refresh token, jadwal percobaan ulang, penghentian batch saat rate-limit, dan anggaran kerja per flush. Jangan hapus cache saat mulai force refresh. Teruskan status animelist yang sebenarnya ke halaman profil dan gunakan envelope Settings untuk resync gagal/parsial.
- **Lulus bila** replay lama tidak menurunkan progres yang lebih baru, enqueue baru tidak ikut terhapus oleh ack lama, rate-limit tidak menyebabkan batch melanjutkan request, dan profil tetap dapat memakai cache lama pada kegagalan refresh. Update manual serta rewatch tetap mengikuti aturan yang ada.
- **Verifikasi** `tests.test_mal_profile`, `tests.test_mal_scrobble`, `tests.test_mal_rate_review`, `tests.test_integrations_concurrency_b5`. **Rollback** hentikan worker terlebih dahulu, pertahankan antrean dan deduplikasi per akun, lalu rollback kode yang kompatibel dengan representasi data tersebut.

## Batch 7 · Restore dan maintenance Settings

**Temuan** DB-04, bagian maintenance DB-07, CT-01, CT-04. **Prasyarat** Batch 2, 4, dan 5. Kontrak replay dari Batch 6 berlaku pada hasil restore.

- **Restore yang konsisten.** Validasi backup sebelum mutasi. Tulis section SQLite yang dipilih dalam satu transaksi. Koordinasikan commit settings, JSON mirror dan konfigurasi observer dengan kompensasi terverifikasi. Pulihkan tracker hanya bila pilihannya eksplisit dan owner sesuai. Laporkan section legacy yang ditahan tanpa mengaktifkan replay.
- **Maintenance.** Jalankan VACUUM dalam jalur maintenance terkoordinasi. Saat datastore sibuk, kembalikan status yang dapat dicoba ulang. Gunakan feedback Settings untuk JSON error dan form error. Pastikan respons HTTP non-2xx tidak memicu pengiriman ulang operasi melalui form. Pertahankan summary sukses.
- **Lulus bila** backup lama dan baru dapat diperiksa dengan benar, perubahan playback yang concurrent dipertahankan, kegagalan restore tidak dilaporkan berhasil, dan hanya section yang dipilih yang ikut dipulihkan. VACUUM gagal muncul sebagai error di JSON dan form.
- **Verifikasi** `tests.test_backup_shutdown_cache_b6`, `tests.test_settings_paths`, `tests.test_watch_history`, `tests.test_mal_scrobble`. **Rollback** pertahankan snapshot restore dan informasi kompensasi. Jangan menjalankan restore ulang saat keadaan parsial belum direkonsiliasi.

## Batch 8 · Deadline provider dan query per halaman

**Temuan** INT-05, INT-06, DB-06. **Prasyarat** Batch 4 untuk heartbeat.

- **Deadline dan cache.** Seragamkan backoff AniList untuk seluruh pemanggil, termasuk search dan External. Buat refresh Schedule single-flight dengan snapshot terakhir. Gunakan cache-only pada heartbeat dan delegasikan metadata tambahan ke antrean Batch 9.
- **Profil MAL.** Ambil status watch lokal secara batch untuk memilih target play. Pertahankan urutan kandidat dan fallback URL.
- **Lulus bila** cache hangat dan dingin, offline, timeout, 429, dan request bersamaan memiliki hasil yang dapat dibedakan. Heartbeat tidak menunggu HTTP provider, Schedule melakukan satu refresh per window, dan jumlah query profil tidak bertambah per episode.
- **Verifikasi** `tests.test_watch_history`, `tests.test_mal_profile`, `tests.test_external_anime`, `tests.test_integrations_concurrency_b5`, `tests.test_perf_resilience_b4`. **Rollback** revert per jalur provider, Schedule atau profil. Key dan format cache harus tetap kompatibel.

## Batch 9 · Admission worker, proxy, dan pengujian resource

**Temuan** API-05, API-06.

- **Batas kerja masuk.** Tetapkan batas antrean gambar, poster, recovery, dan debounce. Tolak atau koaleskan kerja sebelum membuat thread. Pada image proxy, gunakan satu fetch per key dan batas koneksi, byte, serta waktu keseluruhan. Simpan respons secara streaming ke cache temporer yang dibersihkan pada semua jalur gagal.
- **Lulus bila** burst judul unik dan request key sama menjaga jumlah thread, tugas pending, dan koneksi dalam batas. Uji putus klien, cache gagal tulis, retry, dan shutdown. Catat baseline dan sesudahnya untuk thread, RSS dan `/proc/<pid>/fd` pada proses Linux terisolasi.
- **Verifikasi** `tests.test_security_b2`, `tests.test_perf_resilience_b4`, `tests.test_episode_thumbnails`, `tests.test_backup_shutdown_cache_b6`. **Rollback** revert perubahan admission per jenis pekerjaan, sambil membersihkan file sementara yang dikenali.

## Batch 10 · Discord IPC dan player desktop

**Temuan** INT-07, INT-08.

- **Ownership IPC.** Worker menjadi pemilik client dan bertanggung jawab menutupnya. Terapkan deadline untuk connect, clearing, dan shutdown. Simpan informasi thread di bawah lock lifecycle, dan gunakan batas waktu yang sama untuk tes koneksi Settings.
- **Deteksi player.** Validasi executable sebelum ditawarkan dan diluncurkan. Biarkan launcher/wrapper yang valid tetap didukung. Pantau child process tanpa mengikat monitor Discord ke request.
- **Lulus bila** socket timeout, disconnect, dan error clear masih mengakhiri worker sesuai deadline. Loop connect/reset/player pada Linux tidak menunjukkan pertumbuhan FD dan thread setelah idle. Fixture deteksi mencakup izin eksekusi, case-sensitive paths, dan pemblokiran skrip Windows.
- **Verifikasi** `tests.test_discord_presence`, `tests.test_desktop`, `tests.test_settings_paths`, `tests.test_security_b1`. **Rollback** pertahankan endpoint status/tes dan revert adapter desktop per platform.

## Batch 11 · Kompatibilitas dan penutupan

**Temuan** CT-05. **Prasyarat** Batch 3 dan 10.

- Inventarisasi kembali pemanggil aplikasi, registrasi route, re-export dan tes. Tandai kontrak legacy secara eksplisit. Penghapusan memerlukan bukti bahwa pemanggil eksternal sudah beralih. Rebuild menjadi operasi repair dengan transaksi yang sudah diverifikasi.
- Ambil hasil verifikasi tiap batch dan periksa ulang temuan audit awal terhadap perilaku yang teramati. Laporkan temuan yang tersisa beserta alasannya dan catat hasil pengukuran kontensi dan lifecycle Linux. Jalankan pemeriksaan rilis proyek di runtime terisolasi setelah batch relevan digabung.
- **Rollback** pertahankan wrapper kompatibilitas selama transisi dan revert penghapusan jalur yang ternyata masih digunakan.
