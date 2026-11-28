# Тест-кейсы DocMind

| ID | Пр. | Треб. | Модуль | Заглавие | Исходные данные | Шаги | Ожидаемый результат |
|---|---|---|---|---|---|---|---|
| TC-01 | В | FR-1 | Upload | Загрузка txt | D1 | 1. `POST /documents`, file=`a.txt` | 201, `status="uploaded"`, есть `id` |
| TC-02 | С | FR-2 | Upload | Все поддерживаемые форматы | `a.pdf`, `a.docx`, `a.html`, `a.htm`, `a.md`, `A.TXT` | 1. `POST /documents` для каждого файла | Для всех 201 |
| TC-03 | В | FR-3 | Upload | Неподдерживаемый формат | `virus.exe` | 1. `GET /documents`, запомнить число<br>2. `POST /documents`, file=`virus.exe`<br>3. `GET /documents` | Шаг 2: 415; число документов не изменилось; файла в `data/uploads` нет |
| TC-04 | С | FR-4 | Upload | Пустой файл | `empty.txt`, 0 байт | 1. `POST /documents` | 422 |
| TC-05 | С | FR-5 | Upload | Файл больше 10 МБ (граница) | `big.txt`, 10 МБ + 1 байт | 1. `POST /documents` | 413 |
| TC-06 | С | FR-6 | Read | Список и фильтр по статусу | документ A (`uploaded`), документ B (`indexed`) | 1. `GET /documents`<br>2. `GET /documents?status=indexed` | Шаг 1: A и B; шаг 2: только B |
| TC-07 | С | FR-7, NFR-4 | Read | Документ по id и несуществующий id | загруженный документ; id `999999` | 1. `GET /documents/{id}`<br>2. `GET /documents/999999` | 1: 200; 2: 404 и JSON с `detail` |
| TC-08 | В | FR-8 | Indexing | Индексация `uploaded` -> `indexed` | D1 загружен | 1. `POST /documents/{id}/index` | 200, `status="indexed"` |
| TC-09 | В | FR-9 | Indexing | Результат индексации | D1 проиндексирован | 1. `GET /documents/{id}`<br>2. `POST /search` `{"query":"python","document_id":id}` | `chunks_count > 0`; `category` из списка; поиск возвращает чанки документа |
| TC-10 | В | FR-10 | Indexing | Ошибка индексации | `broken.pdf` с текстом `not a pdf` | 1. Загрузить<br>2. `POST /index` | `status="failed"`, `error` непустой |
| TC-11 | В | FR-11 | Indexing | Повторная индексация `indexed` | проиндексированный документ | 1. `POST /index` | 409 |
| TC-12 | В | FR-12 | Search | `top_k`, поля, порядок | D2 проиндексирован | 1. `POST /search` `{"query":"topic3 data"}`<br>2. то же с `"top_k":2` | 1: ровно 4 результата; 2: ровно 2; поля `text, document_id, chunk_index, score`; `score` по убыванию |
| TC-13 | С | FR-13 | Search | Некорректные параметры | тела: `top_k=0`; `top_k=21`; `query=""` | 1. `POST /search` с каждым телом | Все три: 422 |
| TC-14 | С | FR-14 | Search | `document_id` ограничивает поиск | проиндексированные A (`alpha`) и B (`beta`) | 1. `POST /search` `{"query":"alpha","document_id":B,"top_k":20}` | Только `document_id = B` |
| TC-15 | С | FR-14 | Search, QA | Несуществующий `document_id` | id `999999` | 1. `POST /search` `{"query":"x","document_id":999999}`<br>2. `POST /ask` `{"question":"x","document_id":999999}` | Оба: 404 |
| TC-16 | В | FR-15 | Search | Архивный документ не в поиске | проиндексированный документ | 1. `POST /archive`<br>2. `POST /search` с `document_id`<br>3. `POST /search` `{"query":"python","top_k":20}` | Шаг 2: `[]`; шаг 3: нет результатов с этим `document_id` |
| TC-17 | В | FR-16 | QA | Ответ по документу | D1 проиндексирован, задан `GROQ_API_KEY` | 1. `POST /ask` `{"question":"what is python","document_id":id}` | 200; `answer` и `sources` непустые |
| TC-18 | В | FR-17, FR-15 | QA | Вопрос по архивному документу | архивный документ | 1. `POST /ask` `{"question":"what is python","document_id":id}` | 200; `sources=[]`; стандартный `answer`; обращения к Groq нет |
| TC-19 | В | FR-18 | Summary | Резюме неиндексированного | документ `uploaded` | 1. `GET /documents/{id}/summary` | 409 |
| TC-20 | С | FR-19 | Summary | Резюме создаётся один раз | проиндексированный документ | 1. `GET /summary`<br>2. `GET /summary`<br>3. `GET /documents/{id}` | Тексты 1 и 2 совпадают; `summary` в шаге 3 тот же; к Groq один запрос |
| TC-21 | С | FR-20 | Classifier | Категория и пустой текст | `text="bank loan interest rate and investment"`; `text=""` | 1. `POST /classify` с первым<br>2. `POST /classify` со вторым | 1: 200, `category` из списка, `score` число; 2: 422 |
| TC-22 | В | FR-21 | Lifecycle | Архивация `indexed` | проиндексированный документ | 1. `POST /archive` | 200, `status="archived"` |
| TC-23 | В | FR-21 | Lifecycle | Архивация `uploaded` | документ `uploaded` | 1. `POST /archive` | 409 |
| TC-24 | В | FR-22 | Lifecycle | Удаление документа | загруженный документ; id `999999` | 1. `DELETE /documents/{id}`<br>2. `GET /documents/{id}`<br>3. `DELETE /documents/999999` | 1: 204; 2: 404; 3: 404; файла нет в `data/uploads` |
| TC-25 | Н | FR-23 | History | Запись в `query_logs` | проиндексированный документ, доступ к `data/docmind.db` | 1. Посчитать строки `kind='search'` и `kind='qa'`<br>2. `POST /search`<br>3. `POST /ask`<br>4. Посчитать снова | `search` +1, `qa` +1 |

Приоритеты: высокий 14, средний 10, низкий 1. Покрыто требований: 23 из 23.