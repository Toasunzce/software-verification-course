import json


def req(name, method, path, status, tests=(), body=None, file=None):
    r = {"method": method, "url": "{{base}}" + path}
    if body:
        r["header"] = [{"key": "Content-Type", "value": "application/json"}]
        r["body"] = {"mode": "raw", "raw": body}
    if file:
        r["body"] = {"mode": "formdata", "formdata": [{"key": "file", "type": "file", "src": file}]}
    codes = status if isinstance(status, list) else [status]
    js = [f"pm.test('code {codes}', () => pm.expect(pm.response.code).to.be.oneOf({codes}));", *tests]
    return {"name": name, "request": r, "event": [{"listen": "test", "script": {"exec": js}}]}


def check(name, code):
    return f"pm.test('{name}', () => {{ const j = pm.response.json(); {code} }});"


def save(var):
    return f"pm.collectionVariables.set('{var}', pm.response.json().id);"


def doc(status, var="id"):
    return check("document", "pm.expect(j).to.include.keys('id','filename','status','category','error','chunks_count','created_at'); "
                 f"pm.expect(j.id).to.eql(Number(pm.collectionVariables.get('{var}'))); pm.expect(j.status).to.eql('{status}');")


ID = "Number(pm.collectionVariables.get('id'))"
QUERY = '{"query": "python", "top_k": 3, "document_id": {{id}}}'

positive = [
    req("UC-1 upload", "POST", "/documents", 201, [save("id"), doc("uploaded")], file="sample.txt"),
    req("UC-2 index", "POST", "/documents/{{id}}/index", 200, [doc("indexed"), check("chunks, category", "pm.expect(j.chunks_count).to.be.above(0); pm.expect(j.category).to.be.a('string');")]),
    req("UC-7 get", "GET", "/documents/{{id}}", 200, [doc("indexed"), check("filename", "pm.expect(j.filename).to.eql('sample.txt');")]),
    req("UC-7 list", "GET", "/documents?status=indexed", 200, [check("list", f"pm.expect(j.map(d => d.id)).to.include({ID}); j.forEach(d => pm.expect(d.status).to.eql('indexed'));")]),
    req("UC-3 search", "POST", "/search", 200, [check("hits", f"pm.expect(j).to.not.be.empty; j.forEach(h => {{ pm.expect(h).to.include.keys('text','document_id','chunk_index','score'); pm.expect(h.document_id).to.eql({ID}); }});")], body=QUERY),
    req("UC-4 ask", "POST", "/ask", 200, [check("answer", "pm.expect(j.answer).to.be.a('string').and.not.empty; pm.expect(j.sources).to.not.be.empty;")], body='{"question": "What is Python?", "document_id": {{id}}}'),
    req("UC-5 summary", "GET", "/documents/{{id}}/summary", 200, [check("summary", f"pm.expect(j.document_id).to.eql({ID}); pm.expect(j.summary).to.be.a('string').and.not.empty;")]),
    req("UC-6 classify", "POST", "/classify", 200, [check("category", "pm.expect(j.category).to.be.a('string').and.not.empty; pm.expect(j.score).to.be.a('number');")], body='{"text": "Python is a programming language"}'),
]

negative = [
    req("bad format", "POST", "/documents", 415, file="bad.exe"),
    req("upload without file", "POST", "/documents", 422),
    req("empty file (FR-4)", "POST", "/documents", 422, file="empty.txt"),
    req("file over 10 MB (FR-5)", "POST", "/documents", 413, file="big.txt"),
    req("empty query", "POST", "/search", 422, body='{"query": ""}'),
    req("top_k=21", "POST", "/search", 422, body='{"query": "x", "top_k": 21}'),
    req("unknown document_id (FR-14)", "POST", "/search", 404, body='{"query": "x", "document_id": 999999}'),
    req("empty question", "POST", "/ask", 422, body='{"question": ""}'),
    req("empty text", "POST", "/classify", 422, body='{"text": ""}'),
    req("broken JSON", "POST", "/search", 422, body='{"query": '),
    req("id=abc", "GET", "/documents/abc", 422),
    req("unknown id", "GET", "/documents/999999", 404),
    req("index twice", "POST", "/documents/{{id}}/index", 409),
    req("unknown route", "GET", "/nothing", 404),
    req("wrong method", "PUT", "/documents", 405),
    req("upload non UTF-8", "POST", "/documents", 201, [save("broken_id")], file="broken.txt"),
    req("index error hides paths", "POST", "/documents/{{broken_id}}/index", 200, [
        doc("failed", "broken_id"),
        check("no server paths", r"pm.expect(j.error).to.not.match(/data[\/\\]|uploads|Traceback/i);")]),
]


DENY = [401, 403]
security = [
    req("setup: victim document", "POST", "/documents", 201, [save("victim")], file="sample.txt"),
    req("no auth: list", "GET", "/documents", DENY),
    req("no auth: direct URL", "GET", "/documents/{{id}}", DENY),
    req("IDOR: read other id", "GET", "/documents/{{victim}}", [401, 403, 404]),
    req("IDOR: index other id", "POST", "/documents/{{victim}}/index", [401, 403, 404]),
    req("IDOR: search other id", "POST", "/search", [401, 403, 404], body='{"query": "python", "document_id": {{victim}}}'),
    req("IDOR: archive other id", "POST", "/documents/{{victim}}/archive", [401, 403, 404]),
    req("IDOR: delete other id", "DELETE", "/documents/{{victim}}", [401, 403, 404]),
]

finish = [
    req("UC-8 archive", "POST", "/documents/{{id}}/archive", 200, [doc("archived")]),
    req("summary of archived", "GET", "/documents/{{id}}/summary", 409),
    req("UC-9 delete", "DELETE", "/documents/{{id}}", 204),
    req("get deleted", "GET", "/documents/{{id}}", 404),
    req("cleanup", "DELETE", "/documents/{{broken_id}}", 204),
]


errors = [r"""if (pm.response.code >= 400) {
  pm.test('error: detail, no internals', () => {
    pm.expect(pm.response.json()).to.have.property('detail');
    pm.expect(pm.response.text()).to.not.match(/Traceback|File "|SELECT |INSERT |sqlalchemy|sqlite|data[\/\\]uploads/i);
  });
}"""]

folders = {"1 positive": positive, "2 negative": negative, "3 security": security, "4 finish": finish}
collection = {
    "info": {"name": "DocMind", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "variable": [{"key": "base", "value": "http://127.0.0.1:8080"}],
    "event": [{"listen": "test", "script": {"exec": errors}}],
    "item": [{"name": n, "item": i} for n, i in folders.items()],
}

files = {"sample.txt": b"Python is a programming language used for software.",
         "bad.exe": b"x", "empty.txt": b"", "broken.txt": b"\xff\xfe\xfa",
         "big.txt": b"a" * (10 * 1024 * 1024 + 1)}
for name, content in files.items():
    with open(name, "wb") as f:
        f.write(content)
with open("collection.json", "w", encoding="utf-8") as f:
    json.dump(collection, f, ensure_ascii=False, indent=2)