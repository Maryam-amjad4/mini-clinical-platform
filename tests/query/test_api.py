import duckdb
import pytest
from fastapi.testclient import TestClient

from clinical.api import create_app


@pytest.fixture
def client(store):
    store.add(20)
    store.add(2, diagnosis="rare")
    store.add(30, diagnosis=None, drugs=(), gender="M")
    return TestClient(create_app(store.out_dir))


def ask(client, **filters):
    return client.post("/api/count", json=filters)


def test_answers_a_large_group(client):
    assert ask(client, diagnosis="44054006").json()["count"] == 20


def test_every_small_count_gets_the_same_reply(client):
    two, none = ask(client, diagnosis="rare"), ask(client, diagnosis="missing")
    assert two.json() == none.json()
    assert two.json()["count"] is None


def test_no_reply_contains_a_patient_id(client):
    replies = [
        ask(client, diagnosis="44054006").text,
        client.get("/api/options").text,
        client.get("/api/report").text,
    ]
    assert not any('"p1"' in reply for reply in replies)


def test_choices_use_the_same_names_however_the_store_spells_them(client, store):
    with duckdb.connect(str(store.out_dir / "clinical.duckdb")) as db:
        for table in ("conditions", "observations"):
            db.execute(f"ALTER TABLE {table} RENAME code TO spare")
            db.execute(f'ALTER TABLE {table} RENAME spare TO "CODE"')
    choices = client.get("/api/options").json()
    assert choices["diagnoses"][0]["code"] == "44054006"
    assert choices["labs"][0]["code"] == "4548-4"


def test_choices_leave_out_rare_diagnoses(client):
    codes = [d["code"] for d in client.get("/api/options").json()["diagnoses"]]
    assert codes == ["44054006"]


@pytest.mark.parametrize(
    "body",
    [
        {"patient_id": "secret-value"},
        {"secret-value": 1},
        {"lab_comparison": "secret-value"},
        {"min_age_at_first_drug": "secret-value"},
    ],
)
def test_rejected_requests_do_not_repeat_what_was_sent(client, body):
    reply = client.post("/api/count", json=body)
    assert reply.status_code == 422
    assert "secret-value" not in reply.text


@pytest.mark.parametrize(
    "body",
    [
        {"lab_code": "4548-4"},
        {"min_age_at_first_drug": 18},
        {
            "lab_code": "4548-4",
            "lab_comparison": ">",
            "lab_value": 5,
            "lab_timing": "later_day",
        },
        {"drug": "a"},
    ],
)
def test_incomplete_questions_explain_what_is_missing(client, body):
    assert client.post("/api/count", json=body).status_code == 400


def test_sql_is_treated_as_text(client):
    assert ask(client, drug="x') OR 1=1 --").json()["answered"] is False
    assert ask(client, gender="F' OR '1'='1").status_code == 422


def test_other_websites_cannot_reach_the_service(client):
    assert client.get("/api/report", headers={"host": "example.com"}).status_code == 400


def test_only_the_owners_codespace_is_added(store, monkeypatch):
    store.add(20)
    monkeypatch.setenv("CODESPACE_NAME", "blue-tree")
    monkeypatch.setenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
    client = TestClient(create_app(store.out_dir))

    def status(host):
        return client.get("/api/report", headers={"host": host}).status_code

    assert status("blue-tree-8000.app.github.dev") == 200
    assert status("other-8000.app.github.dev") == 400


def test_private_files_are_not_served(client):
    for path in ("/private/key", "/..%2fprivate/key", "/clinical.duckdb"):
        assert client.get(path).status_code == 404
