# uvicorn app.main:app --reload --port 8080
# python scripts/run_testcases.py --base http://127.0.0.1:8080 --db data/docmind.db

import argparse
import sqlite3
import sys

import httpx

CASES, CREATED = [], []
CATEGORIES = {"technology", "finance", "medicine", "law", "science", "education", "sports", "business"}
TEXT = "python is a programming language used for software and technology " * 3
LONG = "\n\n".join(f"Paragraph {i}: " + f"topic{i} data " * 25 for i in range(8))
CONTENT = TEXT.encode()

def tc(tc_id, fr, title):
    def wrap(fn):
        CASES.append((tc_id, fr, title, fn))
        return fn
    return wrap


def upload(c, name="a.txt", content=CONTENT):
    r = c.post("/documents", files={"file": (name, content)})
    if r.status_code == 201:
        CREATED.append(r.json()["id"])
    return r


def indexed(c, text=TEXT):
    doc_id = upload(c, content=text.encode()).json()["id"]
    assert c.post(f"/documents/{doc_id}/index").json()["status"] == "indexed", "индексация не удалась"
    return doc_id


class Blocked(Exception):
    """Проверить нельзя: недоступен внешний сервис (Groq)."""


def code(r, expected):
    assert r.status_code == expected, f"ожидался {expected}, получен {r.status_code}: {r.text[:200]}"


def llm_available(r):
    if r.status_code == 502:
        raise Blocked(f"Groq недоступна: {r.text[:200]}")


@tc("TC-01", "FR-1", "Загрузка txt: 201, uploaded, id")
def _(c, db):
    r = upload(c)
    code(r, 201)
    assert r.json()["status"] == "uploaded" and isinstance(r.json()["id"], int), r.text


@tc("TC-02", "FR-2", "Принимаются pdf, docx, html, htm, md, A.TXT")
def _(c, db):
    bad = {n: s for n in ["a.pdf", "a.docx", "a.html", "a.htm", "a.md", "A.TXT"]
           if (s := upload(c, n, b"x").status_code) != 201}
    assert not bad, f"отклонены: {bad}"


@tc("TC-03", "FR-3", "Файл .exe: 415 и документ не создан")
def _(c, db):
    before = len(c.get("/documents").json())
    code(upload(c, "virus.exe", b"MZ"), 415)
    assert len(c.get("/documents").json()) == before, "документ создан"


@tc("TC-04", "FR-4", "Пустой файл (0 байт): 422")
def _(c, db):
    code(upload(c, "empty.txt", b""), 422)


@tc("TC-05", "FR-5", "Файл больше 10 МБ: 413")
def _(c, db):
    code(upload(c, "big.txt", b"a" * (10 * 1024 * 1024 + 1)), 413)


@tc("TC-06", "FR-6", "Список и фильтр по status")
def _(c, db):
    new_id, idx_id = upload(c).json()["id"], indexed(c)
    found = c.get("/documents", params={"status": "indexed"}).json()
    ids = {d["id"] for d in found}
    assert idx_id in ids and new_id not in ids and {d["status"] for d in found} == {"indexed"}, "фильтр неверен"
    assert new_id in {d["id"] for d in c.get("/documents").json()}, "нет в общем списке"


@tc("TC-07", "FR-7", "Документ по id: 200; 999999: 404 с detail")
def _(c, db):
    code(c.get(f"/documents/{upload(c).json()['id']}"), 200)
    r = c.get("/documents/999999")
    code(r, 404)
    assert "detail" in r.json(), "нет detail"


@tc("TC-08", "FR-8", "Индексация uploaded -> indexed")
def _(c, db):
    r = c.post(f"/documents/{upload(c).json()['id']}/index")
    code(r, 200)
    assert r.json()["status"] == "indexed", r.text


@tc("TC-09", "FR-9", "После индексации: chunks_count, category, поиск находит чанки")
def _(c, db):
    doc_id = indexed(c)
    d = c.get(f"/documents/{doc_id}").json()
    assert d["chunks_count"] > 0 and d["category"] in CATEGORIES, f"chunks={d['chunks_count']}, category={d['category']}"
    hits = c.post("/search", json={"query": "python", "document_id": doc_id}).json()
    assert hits and all(h["document_id"] == doc_id for h in hits), "чанки не найдены"


@tc("TC-10", "FR-10", "Битый pdf: failed и заполненный error")
def _(c, db):
    r = c.post(f"/documents/{upload(c, 'broken.pdf', b'not a pdf').json()['id']}/index").json()
    assert r["status"] == "failed" and r["error"], r


@tc("TC-11", "FR-11", "Повторная индексация indexed: 409")
def _(c, db):
    code(c.post(f"/documents/{indexed(c)}/index"), 409)


@tc("TC-12", "FR-12", "Поиск: top_k (по умолчанию 4), поля, убывание score")
def _(c, db):
    indexed(c, LONG)
    default = c.post("/search", json={"query": "topic3 data"}).json()
    two = c.post("/search", json={"query": "topic3 data", "top_k": 2}).json()
    assert (len(default), len(two)) == (4, 2), f"получено {len(default)} и {len(two)}, ожидалось 4 и 2"
    assert {"text", "document_id", "chunk_index", "score"} <= default[0].keys(), "нет полей"
    scores = [h["score"] for h in default]
    assert scores == sorted(scores, reverse=True), f"порядок: {scores}"


@tc("TC-13", "FR-13", "top_k=0, top_k=21, пустой query: 422")
def _(c, db):
    bodies = {"top_k=0": {"query": "x", "top_k": 0}, "top_k=21": {"query": "x", "top_k": 21}, "query=''": {"query": ""}}
    bad = {n: s for n, b in bodies.items() if (s := c.post("/search", json=b).status_code) != 422}
    assert not bad, f"ожидался 422: {bad}"


@tc("TC-14", "FR-14", "document_id ограничивает поиск одним документом")
def _(c, db):
    indexed(c, "alpha alpha alpha " * 10)
    b = indexed(c, "beta beta beta " * 10)
    ids = {h["document_id"] for h in c.post("/search", json={"query": "alpha", "document_id": b, "top_k": 20}).json()}
    assert ids == {b}, f"в выдаче документы {ids}, ожидался {{{b}}}"


@tc("TC-15", "FR-14", "Несуществующий document_id в /search и /ask: 404")
def _(c, db):
    s = c.post("/search", json={"query": "x", "document_id": 999999}).status_code
    a = c.post("/ask", json={"question": "x", "document_id": 999999}).status_code
    assert (s, a) == (404, 404), f"/search {s}, /ask {a}, ожидалось 404 и 404"


@tc("TC-16", "FR-15", "Архивный документ не попадает в /search")
def _(c, db):
    doc_id = indexed(c)
    c.post(f"/documents/{doc_id}/archive")
    assert c.post("/search", json={"query": "python", "document_id": doc_id}).json() == [], "найден"
    hits = c.post("/search", json={"query": "python", "top_k": 20}).json()
    assert doc_id not in {h["document_id"] for h in hits}, "есть в общем поиске"


@tc("TC-17", "FR-16", "/ask по индексированному документу: answer и sources")
def _(c, db):
    r = c.post("/ask", json={"question": "what is python", "document_id": indexed(c)})
    llm_available(r)
    code(r, 200)
    assert r.json()["answer"].strip() and r.json()["sources"], r.text


@tc("TC-18", "FR-17", "/ask по архивному документу: стандартный ответ, sources пуст")
def _(c, db):
    doc_id = indexed(c)
    c.post(f"/documents/{doc_id}/archive")
    r = c.post("/ask", json={"question": "what is python", "document_id": doc_id})
    code(r, 200)
    assert r.json()["sources"] == [] and r.json()["answer"], r.text


@tc("TC-19", "FR-18", "Резюме неиндексированного документа: 409")
def _(c, db):
    code(c.get(f"/documents/{upload(c).json()['id']}/summary"), 409)


@tc("TC-20", "FR-19", "Резюме создаётся один раз и сохраняется")
def _(c, db):
    doc_id = indexed(c)
    first = c.get(f"/documents/{doc_id}/summary")
    llm_available(first)
    code(first, 200)
    second = c.get(f"/documents/{doc_id}/summary").json()["summary"]
    assert second == first.json()["summary"], "тексты различаются"
    assert c.get(f"/documents/{doc_id}").json()["summary"] == second, "не сохранено в документе"


@tc("TC-21", "FR-20", "/classify: категория из списка, score; пустой текст: 422")
def _(c, db):
    r = c.post("/classify", json={"text": "bank loan interest rate and investment"})
    code(r, 200)
    assert r.json()["category"] in CATEGORIES and isinstance(r.json()["score"], float), r.text
    code(c.post("/classify", json={"text": ""}), 422)


@tc("TC-22", "FR-21", "Архивация indexed -> archived")
def _(c, db):
    r = c.post(f"/documents/{indexed(c)}/archive")
    code(r, 200)
    assert r.json()["status"] == "archived", r.text


@tc("TC-23", "FR-21", "Архивация uploaded: 409")
def _(c, db):
    code(c.post(f"/documents/{upload(c).json()['id']}/archive"), 409)


@tc("TC-24", "FR-22", "Удаление: 204, затем GET 404; неизвестный id: 404")
def _(c, db):
    doc_id = upload(c).json()["id"]
    code(c.delete(f"/documents/{doc_id}"), 204)
    code(c.get(f"/documents/{doc_id}"), 404)
    code(c.delete("/documents/999999"), 404)


@tc("TC-25", "FR-23", "/search и /ask пишутся в query_logs")
def _(c, db):
    assert db, "нужен параметр --db"
    doc_id = indexed(c)
    con = sqlite3.connect(db)
    count = lambda kind: con.execute("select count(*) from query_logs where kind=?", (kind,)).fetchone()[0]
    s0, q0 = count("search"), count("qa")
    c.post("/search", json={"query": "log check"})
    c.post("/ask", json={"question": "log check", "document_id": doc_id})
    delta = (count("search") - s0, count("qa") - q0)
    con.close()
    assert delta == (1, 1), f"прирост search/qa = {delta}, ожидалось (1, 1)"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8080")
    p.add_argument("--db", default=None, help="путь к data/docmind.db (нужен для TC-25)")
    args = p.parse_args()

    results = []
    with httpx.Client(base_url=args.base, timeout=120) as c:
        for tc_id, fr, title, fn in CASES:
            try:
                fn(c, args.db)
                status, note = "PASS", ""
            except Blocked as e:
                status, note = "BLOCKED", str(e)
            except AssertionError as e:
                status, note = "FAIL", str(e)
            except Exception as e:
                status, note = "ERROR", f"{type(e).__name__}: {e}"
            results.append(status)
            print(f"{tc_id}  {fr:<6} {status:<5} {title}")
            if note:
                print(f"        -> {note}")
        for doc_id in CREATED:
            c.delete(f"/documents/{doc_id}")

    blocked = results.count("BLOCKED")
    total, ok = len(results) - blocked, results.count("PASS")
    print(f"\nВыполнено: {total}, PASS: {ok}, FAIL: {results.count('FAIL')}, "
          f"ERROR: {results.count('ERROR')}, BLOCKED: {blocked}")
    print(f"Успешное прохождение (T_SP): {ok / total * 100:.0f} %")
    sys.exit(0 if ok == total and not blocked else 1)


if __name__ == "__main__":
    main()
