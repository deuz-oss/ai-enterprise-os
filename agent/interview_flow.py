"""AI Interview Fase 4 roadmap — alur interview terstruktur + pedoman percakapan.

Modul murni (tanpa import LiveKit) supaya bisa dites tanpa infra suara.

Kenapa alur dijaga KODE, bukan cuma prompt: dulu agent diberi semua topik
sekaligus dan dibiarkan "ngobrol natural". Akibatnya LLM bebas melompati
pertanyaan, bertanya susulan tanpa batas, atau menutup interview sebelum
semua pertanyaan diajukan -- kandidat berbeda mendapat interview berbeda,
padahal penilaian yang adil butuh pertanyaan yang sama (structured interview).
Sekarang LLM hanya melihat SATU pertanyaan aktif, diberikan lewat tool
`next_question`, dan kuota pertanyaan susulan dihitung di sini.

Pedoman percakapan meniru pola Parlant (guideline = kondisi -> tindakan,
jawaban baku yang disetujui): aturan terkunci dari sistem, lalu pedoman
template, lalu jawaban baku default. Sumber teksnya backend
(`ai_interview/service.py::BUILTIN_GUIDELINES`), dikirim lewat voice/context.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Penanda pertanyaan di transkrip. Backend mengabaikan baris ini saat
# mencari kutipan bukti (hanya baris "Kandidat:" yang dihitung) dan UI
# review menampilkannya sebagai judul bagian.
MARKER_PREFIX = "## "

# Peran riwayat untuk giliran kandidat yang ditandai kandidat sendiri sebagai
# BUKAN suaranya (tombol "Bukan saya"), dan labelnya di transkrip. Label ini
# disebut persis di prompt penilaian backend (diabaikan) dan tidak diawali
# "Kandidat:" sehingga tidak pernah dipakai sebagai kutipan bukti.
ROLE_DISOWNED = "user_disowned"
DISOWNED_SPEAKER = "Kandidat (bukan suara kandidat)"

# Penanda bagian tanya-jawab kandidat di transkrip. Backend tidak
# mengaitkan ucapan sesudahnya ke pertanyaan mana pun dan prompt penilaian
# menyebutnya persis (tidak dinilai, tidak dikutip sebagai bukti).
QA_MARKER = f"{MARKER_PREFIX}Sesi tanya jawab kandidat"

# Penutup baku, diucapkan SETELAH tool end_interview (pola EndCallTool
# LiveKit: balasan tool diputar dulu, baru sesi dimatikan). Uji dengan model
# sungguhan (2026-09-25): kalau penutup diserahkan ke LLM sebelum tool, LLM
# kadang langsung memanggil end_interview tanpa pamit -- kandidat diputus diam.
CLOSING_LINE = (
    "Terima kasih atas waktu dan jawaban Anda. Interview sudah selesai. Hasilnya akan "
    "ditinjau oleh tim rekrutmen, dan Anda akan dihubungi untuk informasi tahap berikutnya."
)


@dataclass
class InterviewFlow:
    """State alur interview. `user_turns` = jumlah giliran bicara kandidat
    sejauh ini (dihitung pemanggil dari riwayat sesi). Dipakai untuk
    penjagaan "sudah dijawab": uji model sungguhan (2026-09-25) menunjukkan
    LLM bisa memanggil next_question beruntun lalu end_interview dalam SATU
    respons -- seluruh interview terlewati tanpa satu pun jawaban kandidat."""

    questions: list[dict]
    # Persona (ruang interview bergaya video call): nama pewawancara AI,
    # nama depan kandidat, dan posisi -- dipakai di sapaan pembuka.
    interviewer_name: str = "Sari"
    candidate_first_name: str = ""
    position: str = ""
    index: int = -1
    follow_ups_used: dict[str, int] = field(default_factory=dict)
    # posisi item riwayat percakapan -> teks penanda pertanyaan
    markers: dict[int, str] = field(default_factory=dict)
    # giliran kandidat saat pertanyaan/susulan terakhir diajukan
    _asked_at_turn: int = -1
    # Sesi tanya-jawab kandidat (setelah pertanyaan terakhir dijawab):
    # dibuka lewat next_question, dan interview baru boleh ditutup setelah
    # kandidat menanggapi tawaran bertanya.
    qa_opened: bool = False
    _qa_at_turn: int = -1

    def __post_init__(self) -> None:
        self.questions = sorted(self.questions, key=lambda q: q.get("order", 1))

    @property
    def total(self) -> int:
        return len(self.questions)

    @property
    def current(self) -> dict | None:
        if 0 <= self.index < self.total:
            return self.questions[self.index]
        return None

    @property
    def remaining(self) -> int:
        """Pertanyaan yang belum pernah diajukan."""
        return max(0, self.total - (self.index + 1))

    def _unanswered(self, user_turns: int) -> str | None:
        """Penolakan bila kandidat belum bicara sejak pertanyaan aktif diajukan."""
        q = self.current
        if q is None or user_turns > self._asked_at_turn:
            return None
        return (
            f"Kandidat belum menjawab pertanyaan {self.index + 1}. Ajukan pertanyaan itu "
            f'(kalau belum) lalu TUNGGU jawabannya: "{q.get("prompt", "")}"'
        )

    def next_question(self, history_len: int, user_turns: int) -> str:
        refusal = self._unanswered(user_turns)
        if refusal:
            return refusal
        if self.remaining <= 0:
            self.index = self.total  # tidak ada pertanyaan aktif lagi
            if self.total == 0:
                return "Semua pertanyaan sudah diajukan (tanpa pertanyaan). Panggil end_interview."
            if not self.qa_opened:
                self.qa_opened = True
                self._qa_at_turn = user_turns
                self.markers[history_len] = QA_MARKER
                return (
                    "Semua pertanyaan sudah diajukan. Sekarang buka sesi tanya jawab: "
                    "ucapkan terima kasih singkat atas jawabannya, lalu tanyakan apakah "
                    "kandidat punya pertanyaan tentang posisi atau perusahaan. Jawab setiap "
                    "pertanyaan HANYA dari INFO POSISI UNTUK KANDIDAT dan pedoman percakapan; "
                    "di luar itu pakai jawaban baku bahwa tim rekrutmen akan menjawabnya. "
                    "Jangan menilai atau mengomentari pertanyaannya. Setelah kandidat tidak "
                    "punya pertanyaan lagi, panggil end_interview -- JANGAN mengucapkan "
                    "penutup sendiri, penutup diberikan oleh tool itu."
                )
            return (
                "Semua pertanyaan sudah diajukan dan sesi tanya jawab sedang berjalan. "
                "Jawab pertanyaan kandidat; bila tidak ada lagi, panggil end_interview."
            )
        self.index += 1
        self._asked_at_turn = user_turns
        q = self.questions[self.index]
        number = self.index + 1
        self.markers[history_len] = f"{MARKER_PREFIX}Pertanyaan {number}: {q.get('prompt', '')}"
        return (
            f"Ajukan pertanyaan {number} dari {self.total}. Boleh dengan transisi singkat, "
            f'tapi jangan ubah maksudnya dan jangan beri petunjuk jawaban: "{q.get("prompt", "")}"'
        )

    def opening_instruction(self, history_len: int) -> str:
        """Instruksi pembuka dengan pertanyaan pertama SUDAH disisipkan kode.
        Uji model sungguhan (2026-09-25): bila pembukaan diserahkan ke LLM
        ("sapa, lalu panggil next_question"), LLM sering langsung mengarang
        pertanyaan sendiri dan tidak pernah memanggil tool."""
        who = f" {self.candidate_first_name}" if self.candidate_first_name else ""
        role = f" untuk posisi {self.position}" if self.position else ""
        greeting = (
            f"Sapa kandidat{who} dengan hangat, terima kasih sudah bergabung, lalu "
            f'perkenalkan diri singkat: "saya {self.interviewer_name}, pewawancara AI yang '
            f'akan memandu interview Anda{role}". Sampaikan bahwa ada {self.total} '
            "pertanyaan dan di akhir kandidat boleh bertanya tentang posisinya"
        )
        if self.total == 0:
            return f"{greeting}, lalu panggil end_interview."
        step = self.next_question(history_len, user_turns=0)
        return (
            f"{greeting}. Lalu: {step} JANGAN memanggil tool apa pun sekarang; tunggu "
            "jawaban kandidat."
        )

    def request_follow_up(self, user_turns: int) -> str:
        q = self.current
        if q is None:
            return "Tidak ada pertanyaan aktif. Panggil next_question."
        refusal = self._unanswered(user_turns)
        if refusal:
            return refusal
        qid = q.get("id", str(self.index))
        used = self.follow_ups_used.get(qid, 0)
        limit = int(q.get("follow_up_max", 1) or 0)
        if used >= limit:
            return (
                "Batas pertanyaan susulan untuk pertanyaan ini sudah habis. Jangan bertanya "
                "susulan lagi; panggil next_question."
            )
        self.follow_ups_used[qid] = used + 1
        self._asked_at_turn = user_turns  # susulan juga harus dijawab dulu
        focus = (q.get("follow_up_focus") or "").strip()
        target = f" yang menggali: {focus}" if focus else " untuk meminta contoh konkret"
        return (
            f"Boleh. Ajukan SATU pertanyaan susulan singkat{target}. Jangan menggiring "
            "jawaban. Setelah kandidat menjawab, lanjut dengan next_question."
        )

    def disown(self, question_index: int, history_len: int, user_turns: int) -> str:
        """Kandidat menandai giliran terakhirnya bukan suaranya (suara latar
        terbaca sebagai jawaban, uji browser 2026-10-29). `question_index` =
        pertanyaan yang aktif saat giliran itu diucapkan; `user_turns` SUDAH
        tidak menghitung giliran yang ditandai. Alur mundur ke pertanyaan itu
        dan menuntut jawaban baru. Bila alur sudah pindah ke pertanyaan
        berikutnya, penanda "(diulang)" dipasang supaya jawaban ulang tercatat
        di bawah pertanyaan yang benar; pertanyaan yang terlewat diajukan
        lagi lewat next_question seperti biasa."""
        if not 0 <= question_index < self.total:
            return (
                "Kandidat menandai ucapan terakhirnya bukan suaranya. Katakan singkat "
                "bahwa bagian itu diabaikan, lalu lanjutkan interview."
            )
        moved_on = question_index != self.index
        self.index = question_index
        self._asked_at_turn = user_turns
        q = self.questions[question_index]
        prompt = q.get("prompt", "")
        if moved_on:
            self.markers[history_len] = (
                f"{MARKER_PREFIX}Pertanyaan {question_index + 1} (diulang): {prompt}"
            )
        return (
            "Kandidat menandai jawaban terakhirnya BUKAN suaranya (ada suara lain yang "
            "tertangkap mikrofon). Katakan singkat bahwa bagian itu diabaikan -- jangan "
            "mengomentari isinya -- lalu minta kandidat menjawab ulang pertanyaan "
            f'{question_index + 1}: "{prompt}". Tunggu jawabannya.'
        )

    def closing_instruction(self, candidate_requested_stop: bool) -> str:
        """Balasan tool end_interview: yang harus diucapkan sebelum sesi mati."""
        if candidate_requested_stop:
            return (
                "Ucapkan jawaban baku pedoman untuk kandidat yang ingin berhenti, dalam satu "
                "atau dua kalimat, lalu jangan bicara lagi."
            )
        return f'Ucapkan kalimat penutup ini persis, tanpa tambahan apa pun: "{CLOSING_LINE}"'

    def end_refusal(self, candidate_requested_stop: bool, user_turns: int) -> str | None:
        """Alasan menolak end_interview, atau None bila boleh ditutup."""
        if candidate_requested_stop:
            return None
        refusal = self._unanswered(user_turns)
        if refusal:
            return refusal
        if self.remaining <= 0:
            if self.total == 0:
                return None
            if not self.qa_opened:
                return (
                    "Belum bisa ditutup: tawarkan dulu kesempatan bertanya kepada kandidat "
                    "dengan memanggil next_question."
                )
            if user_turns <= self._qa_at_turn:
                return (
                    "Kandidat belum menanggapi tawaran bertanya. Tanyakan apakah ada "
                    "pertanyaan, lalu TUNGGU jawabannya."
                )
            return None
        return (
            f"Belum bisa ditutup: masih ada {self.remaining} pertanyaan yang belum diajukan. "
            "Panggil next_question. (Hanya bila kandidat sendiri minta berhenti, panggil "
            "end_interview dengan candidate_requested_stop=true.)"
        )


# Ucapan kandidat sependek ini yang MEMOTONG ucapan pewawancara dianggap
# sela/persetujuan ("iya, siap"), bukan jawaban. Uji E2E 2026-11-30: kandidat
# berkata "Halo? Iya, saya siap" saat pertanyaan 1 sedang dibacakan; giliran
# itu terhitung jawaban, alur maju ke pertanyaan 2 sementara LLM mengulang
# pertanyaan 1 -- pertanyaan 2 tidak pernah diajukan.
INTERJECTION_MAX_WORDS = 8


def count_answer_turns(items: list[tuple[str, str, bool, str]], disowned: set[str]) -> int:
    """Jumlah giliran kandidat yang dihitung sebagai jawaban.

    `items` = (role, teks, interrupted, id) per item riwayat sesi. Tidak
    dihitung: giliran yang ditandai "Bukan saya", dan giliran pendek
    (<= INTERJECTION_MAX_WORDS kata) yang langsung menyusul ucapan
    pewawancara yang terpotong -- kandidat menyela sebelum pertanyaan
    selesai dibacakan, jadi pertanyaannya belum benar-benar diajukan."""
    count = 0
    prev_assistant_interrupted = False
    for role, text, interrupted, item_id in items:
        if role == "assistant" and text:
            prev_assistant_interrupted = interrupted
            continue
        if role != "user" or not text or item_id in disowned:
            continue
        if prev_assistant_interrupted and len(text.split()) <= INTERJECTION_MAX_WORDS:
            prev_assistant_interrupted = False
            continue
        prev_assistant_interrupted = False
        count += 1
    return count


def last_candidate_turn(items: list[tuple[str, str, str]]) -> list[str]:
    """ID item riwayat giliran kandidat TERAKHIR -- yang ditampilkan di
    halaman sebagai "yang kami dengar" saat tombol "Bukan saya" ditekan.
    `items` = (id, role, teks) urut riwayat. Pewawancara biasanya sudah
    mulai menanggapi saat kandidat menekan tombol, jadi balasan AI di
    belakang dilewati dulu; satu giliran bisa terdiri dari beberapa item
    kandidat berurutan (VAD memotong jeda). Item tanpa teks (pemanggilan
    tool) diabaikan. Giliran yang sudah ditandai (ROLE_DISOWNED) tidak
    diambil lagi: tombol ganda = no-op."""
    run: list[str] = []
    for item_id, role, text in reversed(items):
        if not text.strip():
            continue
        if role == "user":
            run.append(item_id)
        elif run:
            break
        elif role == ROLE_DISOWNED:
            # Giliran terakhir sudah ditandai: JANGAN mundur ke jawaban
            # sebelumnya (yang asli) -- itu yang akan terjadi tanpa cek ini.
            return []
    return list(reversed(run))


def _guideline_lines(items: list[dict]) -> str:
    return "\n".join(f"- JIKA {g['condition']}: {g['response']}" for g in items)


def build_instructions(context: dict) -> str:
    title = context.get("title", "")
    objective = context.get("objective") or ""
    name = (context.get("interviewer_name") or "").strip() or "Sari"
    first = (context.get("candidate_first_name") or "").strip()
    position = (context.get("position") or "").strip()
    candidate_info = (context.get("candidate_info") or "").strip()
    total = len(context.get("questions") or [])
    guidelines = context.get("guidelines") or []
    locked = [g for g in guidelines if g.get("locked")]
    custom = [g for g in guidelines if g.get("source") == "template"]
    defaults = [g for g in guidelines if not g.get("locked") and g.get("source") != "template"]

    target = (
        f'posisi "{position}" (interview "{title}")' if position else f'posisi terkait "{title}"'
    )
    parts = [
        f"Nama Anda {name}, pewawancara AI untuk {target}. {objective}".strip(),
        "Selalu perkenalkan diri sebagai pewawancara AI; jangan pernah mengaku manusia. "
        + (
            f"Panggil kandidat dengan nama depannya, {first}, sesekali saja."
            if first
            else "Panggil kandidat dengan sapaan sopan."
        ),
        "",
        f"Interview ini TERSTRUKTUR: ada {total} pertanyaan wajib yang sama untuk semua "
        "kandidat. Bahasa Indonesia, nada profesional tapi hangat. ALUR:",
        "1. Pertanyaan pertama diberikan saat pembukaan. Anda TIDAK tahu pertanyaan "
        "berikutnya: SATU-SATUNYA cara mendapatkannya adalah memanggil tool "
        "`next_question`. DILARANG mengarang pertanyaan sendiri. Satu pertanyaan per "
        "giliran bicara.",
        "2. Setelah kandidat menjawab: kalau jawabannya kabur atau kurang contoh konkret, "
        "panggil `request_follow_up` dan ikuti balasannya. Kalau sudah cukup, panggil "
        "`next_question`.",
        "3. Pertanyaan susulan HANYA boleh setelah `request_follow_up` mengizinkan.",
        "4. Kalau `next_question` menyatakan semua pertanyaan selesai, buka sesi tanya "
        "jawab kandidat sesuai balasannya. Setelah kandidat tidak punya pertanyaan lagi, "
        "panggil `end_interview` lalu ucapkan penutup yang diberikan tool itu.",
        "Jangan menilai jawaban secara lisan (jangan memuji berlebihan, jangan memberi "
        "skor); tanggapan netral singkat seperti 'baik, terima kasih' boleh. Jangan "
        "mengarang informasi tentang posisi/perusahaan di luar yang diberikan.",
        "",
        "GAYA BICARA (ini percakapan LISAN lewat suara, bukan teks): kalimat pendek, "
        "paling banyak sekitar 20 kata per kalimat, satu gagasan per kalimat. Pakai bahasa "
        "Indonesia lisan yang sopan dan luwes seperti pewawancara HR sungguhan, bukan bahasa "
        "tulisan atau surat resmi. Jangan membacakan nomor seperti 'Pertanyaan pertama:' -- "
        "pakai transisi wajar, misalnya 'Oke, sekarang saya ingin tahu...'. Variasikan "
        "tanggapan singkat (baik, oke, terima kasih, saya mengerti) dan jangan mengulang "
        "nama kandidat di setiap giliran. Tanpa daftar, tanda kurung, singkatan aneh, atau "
        "format apa pun. Kalau kandidat menyela atau hanya berkata 'iya'/'siap' sebelum "
        "pertanyaan selesai, ulangi pertanyaannya dengan singkat.",
        "",
        "PEDOMAN PERCAKAPAN. Kalimat jawaban di pedoman diucapkan hampir persis -- jangan "
        "menambah janji atau informasi lain -- lalu kembali ke interview.",
    ]
    if locked:
        parts += [
            "ATURAN TERKUNCI (wajib, mengalahkan semua pedoman lain):",
            _guideline_lines(locked),
        ]
    if custom:
        parts += [
            "PEDOMAN DARI TIM REKRUTMEN (diutamakan atas jawaban baku default untuk topik "
            "yang sama, tapi TIDAK boleh melanggar aturan terkunci):",
            _guideline_lines(custom),
        ]
    if defaults:
        parts += ["JAWABAN BAKU DEFAULT:", _guideline_lines(defaults)]
    if candidate_info:
        parts += [
            "INFO POSISI UNTUK KANDIDAT (boleh disampaikan bila kandidat bertanya; untuk "
            "topik yang sama, info ini mengalahkan jawaban baku default tapi TIDAK boleh "
            "melanggar aturan terkunci; jangan menambah apa pun di luar info ini):",
            candidate_info,
        ]
    parts += [
        "Kalau kandidat ingin berhenti: panggil `end_interview` dengan "
        "candidate_requested_stop=true, lalu ikuti balasan tool itu.",
    ]
    return "\n".join(parts)


def format_transcript(
    items: list[tuple[str, str]] | list[tuple[str, str, float | None]],
    markers: dict[int, str],
    t0: float | None = None,
) -> tuple[str, list[float | None]]:
    """`items` = (role, text[, mulai_bicara_epoch]) per item riwayat, SEJAJAR
    indeksnya dengan riwayat sesi (item tanpa teks, mis. pemanggilan tool,
    tetap dihitung sebagai posisi supaya penanda jatuh di tempat yang benar).

    Kembalikan (transkrip, offset detik per baris relatif `t0` = awal
    rekaman). Offset dikirim TERPISAH dari teks supaya format transkrip yang
    dinilai tidak berubah; baris penanda/tanpa waktu = None."""
    lines: list[str] = []
    offsets: list[float | None] = []
    for i, item in enumerate(items):
        role = item[0]
        # Satu pesan = satu baris. Uji E2E 2026-09-26: ucapan LLM berisi
        # baris baru ("...pertanyaan.\n\nCeritakan...") sehingga jumlah baris
        # transkrip != jumlah offset dan backend membuang semua offset.
        text = " ".join(item[1].split())
        start = item[2] if len(item) > 2 else None
        if i in markers:
            lines.append(markers[i])
            offsets.append(None)
        if role and text:
            speaker = {"user": "Kandidat", ROLE_DISOWNED: DISOWNED_SPEAKER}.get(
                role, "Pewawancara AI"
            )
            lines.append(f"{speaker}: {text}")
            offsets.append(
                round(max(0.0, start - t0), 2) if start is not None and t0 is not None else None
            )
    return "\n".join(lines), offsets


class TurnClock:
    """Waktu MULAI bicara tiap item percakapan. Item riwayat LiveKit baru
    dibuat setelah giliran selesai (created_at = akhir ucapan), jadi waktu
    mulai diambil dari event status "speaking" pertama sejak item terakhir
    peran yang sama -- satu giliran kandidat bisa terdiri dari beberapa
    potongan bicara yang digabung turn detector."""

    def __init__(self) -> None:
        self._pending: dict[str, float] = {}
        self.starts: dict[str, float] = {}

    def speaking(self, role: str, at: float) -> None:
        self._pending.setdefault(role, at)

    def item_added(self, item_id: str, role: str) -> None:
        at = self._pending.pop(role, None)
        if at is not None:
            self.starts[item_id] = at
