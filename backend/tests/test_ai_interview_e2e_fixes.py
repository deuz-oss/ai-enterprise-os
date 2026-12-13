"""Regresi uji end-to-end AI Interview suara (2026-11-30).

- Petugas bisa memperoleh tautan kandidat dari daftar respons selama undangan
  masih berlaku (dulu hanya lewat email; tanpa SMTP tautan tidak bisa diambil).
- Kutipan bukti dari beberapa run penilaian tidak tampil dobel.
"""

from tests.conftest import _auth_header
from tests.test_ai_interview import _create_active_template, _create_candidate, _invite


def _response(client, headers, response_id: str) -> dict:
    resp = client.get(f"/api/v1/ai-interview/responses/{response_id}", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_tautan_undangan_tersedia_selama_undangan_berlaku(client):
    admin = _auth_header(client)
    template = _create_active_template(client, admin)
    cand_id = _create_candidate(client, admin)
    invited = _invite(client, admin, template["id"], cand_id, consent=False)
    assert invited["email_sent"] is False  # SMTP tidak diatur di tes

    body = _response(client, admin, invited["response_id"])
    assert body["invite_token"] == invited["invite_token"]

    listed = client.get(
        f"/api/v1/ai-interview/responses?template_id={template['id']}", headers=admin
    ).json()
    assert any(r["invite_token"] == invited["invite_token"] for r in listed)


def test_tautan_disembunyikan_setelah_persetujuan_ditarik(client):
    admin = _auth_header(client)
    template = _create_active_template(client, admin)
    cand_id = _create_candidate(client, admin)
    invited = _invite(client, admin, template["id"], cand_id)
    withdrawn = client.post(
        f"/api/v1/ai-interview/session/{invited['invite_token']}/withdraw-consent"
    )
    assert withdrawn.status_code == 204, withdrawn.text

    assert _response(client, admin, invited["response_id"])["invite_token"] is None


def test_kutipan_potongan_dari_run_lain_tidak_dobel():
    from app.modules.ai_interview.service import merge_scoring_runs

    def item(evidence):
        return {
            "criterion_key": "a",
            "weight": 1.0,
            "score": 80,
            "reasoning": "",
            "evidence": evidence,
            "dropped_quotes": 0,
            "supported": True,
        }

    long = "Saya sudah 3 tahun bekerja sebagai operator di lini produksi pabrik plastik"
    short = "saya sudah 3 tahun bekerja sebagai operator di lini produksi"
    other = "Target saya 800 unit per shift."
    merged, _ = merge_scoring_runs(
        [[item([short, other])], [item([long, "Target saya 800 unit per shift"])]],
        [{"key": "a", "weight": 1}],
    )
    assert merged[0]["evidence"] == [long, other]
