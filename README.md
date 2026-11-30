# DocMind

> Работу выполнил Мялик Арсений, гр. 453501 \
> на данный момент зачтены задания №1-3.
#
> Заданиям 4-5 соответствуют следующие файлы: \
\
\- [Тестирование API (задание 4)](#тестирование-api-postman--newman) \
   1 `postman/gen.py` - генерация json-ов и вспомогательных файлов, загружаемых в систему \
   2 `postman/report.html` - отчёт, генерируемый postman \
   3 `docs/api_testing.md` - отчет о проведенном тестировании api \
\
\- [Нагрузочное тестирование (задание 5)](#нагрузочное-тестирование) \
   1 `docs/load_testing.md` - план и ход нагрузочного тестирования \
   2 `docs/defects.md` - дефекты, обнаруженные ранее и добавленные к ним \
   3 `loadtest/*.py` - файлы, относящиеся проведению нагрузочного тестирования посредством **locust** \
   4 `loadtest/results/**` - **.csv** файлы и файлы отчетов, сгенерированные автоматически в результате тестирования \
   5 `img/load/*.img` - изображения, связанные с проведением нагрузочного тестирования \
   --- \
   1 `docs/lint/*.txt` - результаты работы линтера **ruff** до и после исправления ошибок \
   2 `docs/traceability.md` - матрица трассируемости


Бэкенд-сервис для работы с загруженными документами: семантический поиск, ответы на вопросы по содержимому (RAG), резюме и автоматическое определение темы. Все ML-компоненты расчитаны для работы на CPU.

Сервис расчитан на  получение информации из набора документов: пользователь загружает файлы, сервис индексирует их и позволяет искать фрагменты по смыслу, задавать вопросы на естественном языке и получать резюме. По сути, система представляет собой набор инструментов для дополнения языковой модели контекстом из реальных данных, что используется для точных ответов на поставленные вопросы.

## Целевые пользователи

- Студенты и исследователи (конспекты, статьи, отчеты).
- Сотрудники, работающие с внутренней документацией.
- Разработчики, подключающие поиск по документам через REST API.

## Стек

- **Язык:** Python 3.12
- **Фреймворки:** FastAPI, Uvicorn, LangChain
- **БД:** SQLite (SQLAlchemy), ChromaDB
- **ML:** sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`), LLM (`Llama 3.1 8B`)

## Архитектура

Сервис представляет собой воплощение чистой архитектурой, с возможным внедрением зависимостей: роутеры вызывают сервисы, сервисы получают репозиторий, эмбеддер, векторное хранилище и LLM-клиент через конструктор в виде интерфейсов.

![Servicec architecture](img/architecture-diagram.png)

## Модули

Сервис корректно разбит на модули - модуль файлов конфигурации, 

| Модуль | Ответственность |
|---|---|
| `app/main.py` | Создание приложения, роутеры, преобразование ошибок в HTTP-коды |
| `app/api/` | HTTP-эндпоинты и схемы запросов и ответов |
| `app/core/` | Конфигурация, исключения, сборка зависимостей (DI) |
| `app/db/` | Подключение к БД, модели, статусы документа и правила переходов |
| `app/repositories/` | Доступ к данным SQLite |
| `app/services/document_service.py` | Загрузка, архивация, удаление документов |
| `app/services/indexing.py` | Индексация: чтение, чанкование, эмбеддинги, запись в ChromaDB |
| `app/services/search.py` | Семантический поиск |
| `app/services/qa.py` | Ответы на вопросы (RAG) |
| `app/services/summary.py` | Резюме документа |
| `app/services/classifier.py` | Определение темы по эмбеддингам |
| `app/services/loaders.py` | Выбор загрузчика по расширению файла |
| `app/ml/` | Интерфейсы и реализации `Embedder` и `VectorStore` |
| `app/clients/llm.py` | Интерфейс `LLMClient` и клиент Groq |

- **SQLite** (`data/docmind.db`): метаданные документов, статусы, история запросов.
- **ChromaDB** (`data/chroma`): векторы и тексты чанков.
- **Файловая система** (`data/uploads`): загруженные файлы.
- **Groq API** (HTTPS): генерация ответов и резюме.
- **Hugging Face Hub**: скачивание модели эмбеддингов при первом запуске.

## Жизненный цикл сущностей (DicymentRecord)

![State cycle](img/state-diagram.png)


## Запуск

```bash
python -m venv .venv
source .venv\Scripts\activate
pip install -r requirements.txt

copy .env.example .env     # указать GROQ_API_KEY

uvicorn app.main:app --reload --port 8080
```

Swagger UI: http://127.0.0.1:8080/docs





## Тестирование API (Postman / Newman)


Терминал 1:

```bash
uvicorn app.main:app --port 8080 > server.log 2>&1
```

Терминал 2:

```bash
npm install -g newman newman-reporter-htmlextra
cd postman
python gen.py
newman run collection.json -r "cli,htmlextra" --reporter-htmlextra-export report.html
```

Результаты: [docs/api_testing.md](docs/api_testing.md).


## Нагрузочное тестирование 

```bash
pip install locust pandas matplotlib
mkdir loadtest\results
```

Терминал 1:

```bash
python loadtest/llm_stub.py
```

Терминал 2:

```bash
$env:GROQ_URL="http://127.0.0.1:9000"
$env:GROQ_API_KEY="stub"
$env:DATABASE_URL="sqlite:///./data_load/load.db"
$env:CHROMA_PATH="./data_load/chroma"
$env:UPLOAD_DIR="./data_load/uploads"
uvicorn app.main:app --port 8080 --no-access-log *> server_load.log
```

Терминал 3:

```bash
locust -f loadtest/locustfile.py --headless -u 1 -r 1 -t 5m -H http://127.0.0.1:8080 --csv loadtest/results/base --html loadtest/results/base.html

locust -f loadtest/locustfile.py --headless -u 10 -r 1 -t 10m -H http://127.0.0.1:8080 --csv loadtest/results/load --html loadtest/results/load.html

locust -f loadtest/stress.py --headless -H http://127.0.0.1:8080 --csv loadtest/results/stress --html loadtest/results/stress.html

python loadtest/plot.py
```


## linter ruff

ruff check . --select E,F,W,B,I,UP --line-length 100 --output-format concise | Out-File -Encoding utf8 docs\lint\before.txt