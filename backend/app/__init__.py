"""Backend AEOS.

Zona waktu proses = WIB. Semua `date.today()` di aplikasi berarti "hari ini"
bagi pengguna di Indonesia; container/VPS berjalan di UTC, sehingga antara
00.00 dan 07.00 WIB absensi masuk, tanggal invoice, dan jatuh tempo tercatat
sebagai hari sebelumnya. Waktu presisi tetap memakai `datetime.now(UTC)`.

Format POSIX (bukan "Asia/Jakarta") supaya tidak bergantung pada paket tzdata
di image. Set env `TZ` untuk memakai zona lain.
"""

import os
import time

os.environ.setdefault("TZ", "WIB-7")
if hasattr(time, "tzset"):  # tidak ada di Windows
    time.tzset()
