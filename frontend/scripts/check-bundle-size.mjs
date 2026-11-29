// Anggaran ukuran bundle (audit 2026-11-11 §13 "No bundle budget in CI").
// Jalankan setelah `vite build`. Gagal bila chunk entry atau chunk mana pun
// melewati batas gzip di bawah. Naikkan batas dengan sengaja (dan catat
// alasannya di CHANGELOG), jangan diam-diam.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";

const DIST = new URL("../dist/", import.meta.url).pathname;
const ENTRY_LIMIT_KB = 120; // diukur 2026-11-29: 100 KB
const CHUNK_LIMIT_KB = 175; // terbesar: AIInterviewSession (LiveKit) 151 KB

const html = readFileSync(join(DIST, "index.html"), "utf8");
const entry = /src="\/assets\/([^"]+\.js)"/.exec(html)?.[1];
if (!entry) {
  console.error("Chunk entry tidak ditemukan di dist/index.html");
  process.exit(1);
}

const kb = (file) => gzipSync(readFileSync(join(DIST, "assets", file))).length / 1024;
const failures = [];
const entryKb = kb(entry);
if (entryKb > ENTRY_LIMIT_KB) failures.push(`entry ${entry}: ${entryKb.toFixed(1)} KB > ${ENTRY_LIMIT_KB} KB`);
for (const file of readdirSync(join(DIST, "assets")).filter((f) => f.endsWith(".js"))) {
  const size = kb(file);
  if (size > CHUNK_LIMIT_KB) failures.push(`${file}: ${size.toFixed(1)} KB > ${CHUNK_LIMIT_KB} KB`);
}

console.log(`Entry ${entry}: ${entryKb.toFixed(1)} KB gzip (batas ${ENTRY_LIMIT_KB} KB)`);
if (failures.length) {
  console.error("Melewati anggaran bundle:\n  " + failures.join("\n  "));
  process.exit(1);
}
console.log(`Semua chunk ≤ ${CHUNK_LIMIT_KB} KB gzip.`);
