# M11 — About Page Accent, Atmospheric Glow & Snappy Curtain Scroll Plan

- **Status:** `completed` (Batch A–C selesai, dikonfirmasi visual oleh user, dan About dikunci di `AGENTS.md`)
- **Target surface:** About (`/about`) — `templates/project-overview.html`, `static/css/about.css`, `static/js/about.js`
- **Backend changes:** None (`_build_about_context()` in `anibase/web/routes_pages.py` stays untouched)
- **References:** `AGENTS.md` (§2–§7), `.agents/skills/design-taste-frontend/SKILL.md`, locked v2 patterns in `static/css/home.css`, `static/css/anime-redesign.css`, `static/css/studio-redesign.css`, and `static/css/mal-profile.css`.

---

## 1. Audit Kondisi Saat Ini

Hasil pemeriksaan langsung pada `static/css/about.css` dan `templates/project-overview.html` menunjukkan mengapa halaman About saat ini terasa terlalu monokrom dibanding permukaan v2 lain:

- Total kemunculan variabel `--v2-accent*` di `static/css/about.css` hanya **13 baris**, dan **8 dari 13** hanya aktif saat `:hover` atau `:focus-visible`.
- Pada kondisi diam (*resting state*, tanpa hover), kehadiran warna tema sangat minim di setiap layar:

| Area Halaman | Kondisi Aksen & Glow Saat Ini | Masalah Visual |
| --- | --- | --- |
| **Curtain 01 — Hero** (`about.css:214-484`) | Hanya ikon centang 13px di `MAL connected` / `FFmpeg ready` (jika aktif). Eyebrow `ABOUT`, versi `v1.6.0`, nama tema di stat strip, poster mask, dan `Scroll down` semuanya netral abu/putih. | Saat halaman dibuka pertama kali, nyaris tidak terlihat tema mana yang sedang aktif (Blue/Green/Orange/Crimson Rose). |
| **Curtain 02 — Local & Privacy** (`about.css:490-551`) | Hanya angka `01`, `02`, `03` yang memakai aksen. Latar `#1c1c1e`, eyebrow, dan hairline semuanya abu-abu netral. | Transisi tirai terasa datar karena tidak ada cahaya pemisah atau aksen struktural di tepi atas tirai. |
| **Editorial Sheet — Capabilities & Architecture** (`about.css:557-708`) | Hanya nomor `01`–`07` yang memakai aksen. Sticky left rail, eyebrow, hover baris `.about-cap-item`, separator `·` pada tag, dan tabel Architecture semuanya netral. | Bagian terpanjang di halaman terasa seperti dokumentasi monokrom tanpa identitas tema. |
| **Curtain 03 — Closing** (`about.css:714-786`) | **0% warna aksen** di kondisi diam. Eyebrow `LIBRARY`, heading, tombol, colophon, dan `Back to top` seluruhnya putih/abu-abu. | Bagian penutup terasa paling pucat, padahal seharusnya jadi momen klimaks penutup curtain-reveal. |
| **Bottom-Right Scroll HUD** (`about.css:150-208`) | `.about-hud-fill` memakai `--v2-accent-bright`, tetapi saat `scrollY = 0` nilainya `scaleX(0)` (tidak terlihat). | Indikator scroll di awal halaman tidak menampilkan aksen sama sekali. |
| **Transisi Scroll Antar-Curtain** (`about.js:73-179`) | Scroll murni bebas tanpa *proximity snap* / *settle*; damping `0.14` terasa lambat; Curtain 01 tetap `opacity >= 0.6` sampai benar-benar keluar viewport. | Saat scroll mendekati Section 2 (*Local & Privacy*), sisa atas poster Curtain 01 (~100–140px) masih menggantung terpotong di belakang topbar dan konten Section 2 terasa lambat masuk. |

### Pola Glow & Aksen v2 yang Sudah Terbukti di AniBase (Acuan)

Alih-alih memakai latar warna aksen solid 100% (terlalu silau) atau bola aurora raksasa berdenyut (terkesan AI slop), permukaan v2 terkunci di AniBase menggunakan:
1. **Directional Ambient Radial Wash** (`static/css/home.css:164, 456, 1130-1141`): `radial-gradient` lebar beropasitas rendah (`5.5%–16%`) berbasis `color-mix(in srgb, var(--v2-accent) ...%, transparent)` di atas `--v2-canvas` / `--v2-surface`.
2. **Cursor-Tracked Soft Spotlight** (`static/css/home.css:1143-1162`, `static/css/anime-redesign.css:996-1012`): radial spotlight halus (`~7%–12%` aksen) yang mengikuti pointer di desktop dengan transisi halus, mati otomatis di layar sentuh & `reduced-motion`.
3. **Edge Hairline Accent Glow** (`static/css/anime-redesign.css:1015-1035`): garis tepi `1px–2px` bergradien transparan → `--v2-accent` → transparan sebagai pemisah halus antar blok.
4. **Typographic & State Accents** (`static/css/studio-redesign.css`, `static/css/mal-profile.css`): eyebrow section, badge ringan (`--v2-accent-soft` + `--v2-accent-border`), separator `·`, dan hover highlight halus memakai warna tema aktif.

---

## 2. Prinsip Anti-Slop & Guardrails

1. **Latar dasar tetap Palet D (`--v2-canvas` `#141414` dan `--v2-surface` `#1c1c1e`):** glow berperan sebagai pencahayaan atmosfer halus di atas latar gelap, bukan blok neon solid.
2. **Tanpa elemen slop:** tidak ada `filter: blur(80px)` blob mengambang, tidak ada animasi berdenyut (`breathe`/`pulse`), tidak ada teks gradien metalik, tidak ada grid kotak-kotak, dan tidak ada box-in-box.
3. **100% token `--v2-*`:** semua glow, gradien, bayangan, dan border diturunkan dari `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`, `--v2-canvas`, `--v2-surface`, `--v2-ink`, `--v2-muted` lewat `color-mix(in srgb, ...)`. Nol hex/rgba hardcode, nol token v1.
4. **Kontras & 4-Theme Parity:** semua teks kecil (terutama di atas area glow) tetap memenuhi kontras >= 4.5:1 pada Dark Blue, Dark Green, Dark Orange, dan Crimson Rose. Status non-aktif (`FFmpeg not found`, `MAL not connected`) tetap netral (bukan amber/merah).
5. **Backdrop-filter safety (`AGENTS.md` §3):** layer glow diletakkan di `::before` / `::after` saudara (`pointer-events: none; z-index: 0`), tidak pernah menaruh `opacity` atau `filter` pada leluhur `#aboutScrollHud`.
6. **Aksesibilitas & Performa:** `prefers-reduced-motion: reduce` dan perangkat sentuh (`hover: none`) mematikan mouse spotlight dan animasi transisi; hanya properti komposit (`transform`, `opacity`) yang dianimasikan di JS.

---

## 3. Rencana Desain: Glow & Pengayaan Warna Aksen

### A. Atmospheric Directional Glow (CSS murni pada 3 Curtain)

1. **Curtain 01 — Hero (`::before` pada `.about-curtain-stage--hero`):**
   - Cahaya atmosfer lembut di belakang area masthead kiri-tengah yang meluber tipis ke tepi kiri dinding poster:
     - `radial-gradient(ellipse 56% 52% at 22% 44%, color-mix(in srgb, var(--v2-accent) 16%, transparent) 0%, color-mix(in srgb, var(--v2-accent-bright) 6%, transparent) 38%, transparent 72%)`
   - Wash halus di kanan atas di balik dinding poster (`ellipse 46% 44% at 84% 26%`, `11%` `--v2-accent`) sehingga dinding poster terasa menyatu dengan warna tema aktif.
2. **Curtain 02 — Local & Privacy (`::before` & `::after` pada `.about-curtain-wrap--privacy .about-curtain-stage--surface`):**
   - **Top-edge horizon glow (`::before`):** cahaya tema menyebar lembut dari tepi atas tirai (`radial-gradient(ellipse 68% 42% at 50% 0%, color-mix(in srgb, var(--v2-accent) 15%, transparent) 0%, color-mix(in srgb, var(--v2-accent-bright) 5%, transparent) 42%, transparent 74%)`).
   - **Illuminated seam hairline (`::after`):** garis tipis `1px` di tepi atas tirai (`linear-gradient(90deg, transparent 8%, var(--v2-accent-border) 50%, transparent 92%)`) sehingga saat tirai Hero terkelupas ke atas, muncul garis cahaya tema yang presisi.
3. **Curtain 03 — Closing (`::before` & `::after` pada `.about-curtain-wrap--closing .about-curtain-stage--surface`):**
   - **Bottom-up atmospheric glow (`::before`):** pendaran lembut dari tepi bawah tengah menuju heading penutup (`radial-gradient(ellipse 64% 58% at 50% 100%, color-mix(in srgb, var(--v2-accent) 18%, transparent) 0%, color-mix(in srgb, var(--v2-accent-bright) 6%, transparent) 44%, transparent 76%)`).
   - **Top seam hairline (`::after`):** garis tipis `1px` bergradien aksen seperti Curtain 02.

### B. Pengayaan Warna Aksen Tema pada Tipografi, Hairline & Kontrol

| Elemen | Sebelumnya | Sesudah (Rencana M11) |
| --- | --- | --- |
| **Semua `.about-eyebrow`** (`ABOUT`, `LOCAL & PRIVACY`, `CAPABILITIES`, `ARCHITECTURE`, `LIBRARY`) | `var(--v2-muted)` | `var(--v2-accent-text, var(--v2-accent-bright))` — memberi ritme warna tema konsisten di awal setiap section. |
| **Hero Version Tag (`.about-version`)** | Teks abu polos `v1.6.0` | Badge ramping beraksen: `background: var(--v2-accent-soft)`, `border: 1px solid var(--v2-accent-border)`, `color: var(--v2-accent-text, var(--v2-accent-bright))`, `border-radius: 999px`, `padding: 4px 10px` (tetap `tabular-nums`). |
| **Hero Primary CTA (`.about-btn-primary`)** | Hover solid `--v2-accent-bright` tanpa glow | Hover menambahkan soft ambient shadow `box-shadow: 0 0 28px color-mix(in srgb, var(--v2-accent) 34%, transparent)` dan panah bergeser `translateX(3px)`. |
| **Hero Stat Strip (`.about-stat-strip`)** | Hairline netral, nama tema abu polos | Garis atas strip memakai aksen halus di ujung kiri (`linear-gradient` via `::before` atau accent border top 25% lembut); sub-label tema aktif (`Dark Blue`, dll.) berwarna `var(--v2-accent-text, var(--v2-accent-bright))`; ikon aktif `.about-status-item.is-active svg` diberi `filter: drop-shadow(0 0 6px color-mix(in srgb, var(--v2-accent-bright) 50%, transparent))`. |
| **Curtain 02 Statements (`.about-statement`)** | Border-top netral, tidak ada hover feedback | Aksen `2px` sepanjang `36px` di pojok kiri atas garis hairline tiap kolom (`::before` dengan `background: var(--v2-accent-bright)` + `box-shadow: 0 0 12px color-mix(in srgb, var(--v2-accent) 55%, transparent)`). Saat hover, bar aksen memanjang halus ke `72px`. |
| **Editorial Sheet — Sticky Rail (`.about-section-head`)** | Hanya teks judul tanpa penanda visual | Garis penanda vertikal tipis `2px × 28px` atau horizontal `28px × 2px` beraksen (`var(--v2-accent-bright)` + soft glow) di atas eyebrow agar kolom sticky kiri terasa berkarakter saat scroll. |
| **Capabilities List (`.about-cap-item`)** | Hover abu netral, separator tag abu | Hover mendapat tint aksen lembut (`color-mix(in srgb, var(--v2-accent) 7%, var(--v2-surface))`) + hairline kiri aksen `2px`; nomor `01`–`07` sedikit menyala saat hover; separator `·` pada `.about-cap-tags` memakai `var(--v2-accent-bright)`. |
| **Architecture Table (`.about-kv-row`)** | Statis netral | Hover baris memberi tint lembut (`color-mix(in srgb, var(--v2-accent) 5%, transparent)`) dan `<dt>` bergeser warna ke `var(--v2-accent-text, var(--v2-accent-bright))`. |
| **Curtain 03 Closing CTA & Colophon** | Semua netral | Tombol `Open Library` di closing memakai border aksen (`--v2-accent-border`), tint `--v2-accent-soft`, dan soft accent hover glow; separator `·` colophon memakai `--v2-accent-bright`; `Back to top` panah naik `-2px` dengan warna aksen saat hover. |
| **Scroll HUD (`#aboutScrollHud`)** | Border netral, fill kosong di top | Border ber-tint `color-mix(in srgb, var(--v2-accent-border) 55%, var(--v2-glass-border))`; `.about-hud-fill` diberi subtle glow (`box-shadow: 0 0 10px color-mix(in srgb, var(--v2-accent-bright) 70%, transparent)`) dan nilai skala minimum `0.08` di `scrollY = 0` agar warna tema langsung hadir sejak layar pertama. |

### C. Snappy Curtain Scroll & Anti-Cut-Off Transition (`about.css` + `about.js`)

Mengatasi celah terpotong di tepi atas saat berpindah dari Curtain 01 (Hero) ke Curtain 02 (*Local & Privacy*) maupun saat masuk ke Editorial Sheet / Curtain 03:

1. **CSS Proximity Scroll-Snap (Desktop Only, Non-Blocking):**
   - Pada `@media (prefers-reduced-motion: no-preference) and (min-width: 761px) and (min-height: 681px)`:
     - `html:has(body.about-body)` memakai `scroll-snap-type: y proximity;` (bukan `mandatory`, supaya scroll di dalam Editorial Sheet yang lebih tinggi dari 1 layar tetap bebas tanpa menarik balik).
     - `scroll-snap-align: start;` pada `.about-curtain-wrap--hero`, `.about-curtain-wrap--privacy`, dan `.about-editorial-sheet`.
     - `scroll-snap-align: end;` pada `.about-curtain-wrap--closing`.
2. **Smart Magnetic Curtain Settle (`static/js/about.js`):**
   - Karena ambang `proximity` bawaan browser sering terlalu sempit (~15% layar), tambahkan *idle-settle assist* ringan (debounce ~110ms setelah scroll berhenti; langsung dibatalkan seketika pada `wheel`, `touchstart`, `pointerdown`, `keydown` agar **tidak pernah melawan atau membajak scroll pengguna**):
     - **Batas Curtain 01 ↔ Curtain 02:** bila Curtain 02 sudah masuk lebih dari ~55% viewport (`0 < privacyTop <= viewH * 0.45`), gulir mulus & cepat mengunci Curtain 02 tepat di `top: 0` sehingga sisa poster Hero hilang total tanpa terpotong. Bila hanya tersenggol kecil (`viewH * 0.72 <= privacyTop < viewH`), kembali mulus ke `top: 0` Hero.
     - **Batas Curtain 02 → Editorial Sheet:** bila Editorial Sheet sudah hampir penuh (`0 < sheetTop <= viewH * 0.35`), kunci rapi di puncak Editorial Sheet.
     - **Batas Curtain 03 (Closing):** bila Closing Curtain sudah masuk > 65% tingginya, kunci rapi di dasar halaman.
   - Nonaktif otomatis di `compactCurtain` (`<=760px` / tinggi `<=680px`) dan `prefers-reduced-motion: reduce`.
3. **Kurva Scrub Lebih Cepat & Hero Exit Fade (`static/js/about.js`):**
   - Naikkan respons damping scrub dari `0.14` → `0.24` agar gerak lebih sigap dan padat.
   - Percepat penyelesaian reveal Curtain 02 & 03 (`endY = viewH * 0.14`, stagger lebih rapat `delay = 0.05 + idx * 0.08`, pergeseran `26px`, `easeOutQuart`) sehingga begitu tirai hampir penuh, judul dan 3 kolom pernyataan sudah mendarat tuntas.
   - Pada Curtain 01 (Hero), percepat fade-out bagian poster wall & masthead ketika `out > 0.62` (meluruh halus ke `0` di `out = 0.90`) sehingga tidak ada potongan poster kasar yang menyangkut di belakang topbar selama transisi.

### D. Subtle Cursor-Tracked Accent Spotlight (Desktop Pointer Only — Opsional di Batch B)

Mengikuti pola `.scatter-mouse-spotlight` di `static/css/home.css:1143-1162`:
- Satu elemen `.about-spotlight` (`aria-hidden="true"`) di dalam Curtain 01 & Curtain 02 (atau satu layer global `pointer-events: none` yang hanya aktif di atas curtain).
- Ukuran `560px × 560px`, `radial-gradient(circle, color-mix(in srgb, var(--v2-accent) 9%, transparent) 0%, color-mix(in srgb, var(--v2-accent-bright) 3%, transparent) 38%, transparent 68%)`.
- Digerakkan halus via `transform: translate3d(...)` dalam 1 rAF (auto-sleep saat pointer diam).
- **Nonaktif total** pada layar sentuh (`@media (hover: none), (pointer: coarse)`), viewport `<= 760px`, dan `prefers-reduced-motion: reduce`.

---

## 4. Pecahan Batch Implementasi

| Batch | Ruang Lingkup | File Disentuh | Risiko | Sentuh Backend / Kontrak? |
| --- | --- | --- | --- | --- |
| **Batch A — Directional Glow, Rich Theme Accents & Snappy Curtain Scroll** | Menambahkan ambient radial glow di 3 curtain, seam hairline glow, eyebrow aksen, badge versi aksen, aksen stat strip, accent bar pada 3 statement, hover aksen pada Capabilities & Architecture, Closing CTA glow, Scroll HUD glow + min-fill, serta CSS `y proximity` scroll-snap + magnetic idle-settle + kurva scrub/exit Hero yang lebih cepat agar tidak terpotong di transisi Section 2. | `static/css/about.css`, `static/js/about.js`, `templates/project-overview.html` (bump `?v=`) | **Rendah** (CSS visual + scroll controller terisolasi di `/about`) | Tidak |
| **Batch B — Cursor-Tracked Soft Spotlight (Opsional)** | Menambahkan spotlight aksen halus yang mengikuti kursor di desktop (`hover: hover` & `pointer: fine`) pada Curtain 01 & 02 dengan auto-sleep rAF. | `templates/project-overview.html`, `static/css/about.css`, `static/js/about.js` | **Rendah–Sedang** (perlu pastikan 60fps & zero-paint jank di WebKitGTK/Chromium) | Tidak |
| **Batch C — Verifikasi 4 Tema, Responsif & Finalisasi** | Jalankan `node --check`, `tests.test_about`, `tests.test_seo_meta`, `scripts/release_check.py --project-only`; cek visual 4 tema (Blue, Green, Orange, Crimson Rose) & mobile `<=760px`. Setelah konfirmasi user, pindahkan About ke Locked v2 di `AGENTS.md` dan ubah status plan ke `completed`. | `AGENTS.md`, `docs/m8-about-plan.md`, `docs/m10-about-webgl-curtain-plan.md`, `docs/m11-about-accent-glow-plan.md` | **Rendah** | Tidak |

---

## 5. Cek Token, 4 Tema, Responsif & Test

- **Token:** Hanya memakai `--v2-canvas`, `--v2-surface`, `--v2-glass-bg-strong`, `--v2-glass-border`, `--v2-ink`, `--v2-ink-dark`, `--v2-muted`, `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`, dan fallback `var(--v2-accent-text, var(--v2-accent-bright))`.
- **4 Tema:**
  - **Dark Blue (`#3b82f6` / `#60a5fa`)**: glow biru sinematik dingin di belakang wordmark & tepi tirai.
  - **Dark Green (`#10b981` / `#34d399`)**: glow emerald lembut seperti `home.css` Scatter.
  - **Dark Orange (`#f59e0b` / `#fbbf24`)**: glow amber hangat; tetap dibedakan dari status netral FFmpeg/MAL.
  - **Crimson Rose (`#e11d48` / `#fb7185`)**: glow merah crimson dalam tanpa mengaburkan teks putih.
- **Responsif (`<=1024px`, `<=760px`, `<=480px`):**
  - Opasitas ambient glow sedikit diturunkan di `<=760px` agar teks di layar sempit tetap tajam.
  - Mouse spotlight (Batch B) disembunyikan total di layar sentuh / `<=760px`.
  - Tidak ada overflow horizontal (`overflow: hidden` di `.about-curtain-stage`, `overflow-x: clip` di `.about-page`).
- **Automated Checks:**
  - `tests/test_about.py::test_about_css_uses_v2_tokens_and_balanced_braces` (otomatis menolak hex/rgba hardcode, token v1, dan brace tidak seimbang).
  - `node --check static/js/about.js`.
  - `.venv/bin/python -m unittest tests.test_about tests.test_seo_meta -v`.

---

## 6. Yang Sengaja TIDAK Diubah

- **Palet dasar curtain tetap `#141414` (`--v2-canvas`) & `#1c1c1e` (`--v2-surface`)** — sudah dikonfirmasi oleh user bahwa latar warna aksen solid penuh kurang cocok.
- **Dinding poster 3 kolom di kanan Hero** & efek parallax curtain-reveal tetap dipertahankan apa adanya.
- **Seluruh copy teks terverifikasi & struktur HTML semantik** (termasuk privasi LAN) tidak diubah.
- **Backend `_build_about_context()`** tetap read-only, nol pemanggilan jaringan.
