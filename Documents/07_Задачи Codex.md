# Задачи Codex — рабочая карточка исполнителя Ultra LLM

**Рабочая навигация:** [[08_Задачи Claude|08 — Задачи Claude]].

## OWNER 29.11.2026 — TEST-REGISTRY-01

**ACTIVE / PERMANENT / DO NOT DELETE.** Codex перед началом согласованной TASK сверяет затронутые записи `Documents/25_Реестр программных тестов.md` (№25), точный base/source SHA, тесты/зависимости/fixtures/runner/env и обязательные gates. При сдаче через TEST-EVIDENCE-EXCHANGE-01 передаёт Test ID/selector, diff/test SHA, coverage/oracle, команды/результаты/counts/exit, автора, evidence, OPEN/NEXT; предлагает недостающие/исправленные тесты с обоснованием. Не выдавать INVENTORIED/исторический PASS за новый независимый результат; итоговый реестр ведёт координатор. Собственные тесты AUTHOR, не VERIFIED. Не ослаблять TEST-FULL-CYCLE-01, не менять права Git/LIVE или БЛОК 1/1.1/4. Постоянное правило №000 — не удалять/ослаблять/сокращать с потерей смысла; отмена только отдельным OWNER.


## OWNER 29.11.2026 — TEST-EVIDENCE-EXCHANGE-01

**ACTIVE / PERMANENT / DO NOT DELETE.** Обязательная ссылка: [[000_Задачи для агента|№000, TEST-EVIDENCE-EXCHANGE-01]]. При сдаче выполненной/частично выполненной TASK подготовить санитизированный пакет в `_transfer/Codex/<TASK-ID>/`: фактические команды и логи с exit codes, результаты/FAIL/skip/NOT RUN, диагностические скрипты, новые/изменённые тесты, описание, проблемы, рекомендации, base/tested SHA или diff, manifest.json (полный состав/bytes/SHA-256), OPEN/NEXT. Владелец публикует; исполнитель не делает Git write. Проверять тесты и развивать единую штатную базу, после owner merge получать улучшения координатора. Не удалять пакет самостоятельно до независимой проверки; координатор сохраняет evidence/тесты и адресно очищает обработанную TASK согласно №000. Не менять БЛОК 1/1.1/4 этим распоряжением, не назначать TASK, не расширять LIVE GO. Правило не удалять, сокращать с потерей смысла или делать необязательным; изменение только отдельным распоряжением владельца.


## OWNER RULE 24.11.2026 — NATIVE-TELEMETRY-01 / фоновая телеметрия без окон

Обязательный постоянный регламент Client/Manager: периодический polling, мониторинг RAM/VRAM, TCP и состояния процессов не должен создавать видимые окна, перехватывать фокус или запускать PowerShell/CMD в цикле. Использовать in-process Windows API (GlobalMemoryStatusEx, GetExtendedTcpTable, PDH для WDDM); статические сведения кэшировать, включая неудачный результат. Исключение только для обоснованного однократного скрытого запроса метаданных/штатной операции, с тайм-аутом и CREATE_NO_WINDOW; NVIDIA utility пока скрытый bounded probe, не PowerShell. Не отключать мониторинг ради скрытия окна и не подменять неизвестные значения нулём. Любые новые фоновые subprocess вызовы проверять на частоту, отсутствие окон и утечек; GUI/UX регрессия и проверка дочерних процессов на реальном Windows обязательны при приёмке изменений телеметрии (TEST-FULL-CYCLE-01, REFERENCE-RELEASE-01). CI с mock не доказывает отсутствие окон на физическом ПК. Повторное появление окон — дефект/HOLD. Источник решения: FIX-UL-NATIVE-TELEMETRY-20261124-001, #127; детали и evidence в №18.

**OWNER RULE 24.11.2026 — REFERENCE-RELEASE-01:** полный совместимый release candidate, exact SHA/manifest, тесты и evidence для координатора обязательны для Client/Manager. Не оставлять принятую доработку только локально; никаких смешанных эталонов, Git write/LIVE без полномочий. №000/18, DOC-UL-REFERENCE-RELEASE-20261124-001. БЛОКИ 1/1.1 не изменяются.

**Постоянная приёмка:** `TEST-FULL-CYCLE-01` (№000 §5.1, №18 §18.31) — самостоятельный инженерный разбор и тесты, GitHub CI по применимости, REAL APP и обязательный OWNER UX при значимых внешних изменениях. Действующий БЛОК 1, БЛОК 4, история и OWNER GO не меняются этой записью.


**Назначение:** здесь Codex получает конкретную утверждённую TASK, узнаёт разрешённые границы и сдаёт подтверждаемый отчёт. Карточка — оперативный документ, не личный архив и не разрешение на весь сервер.

**Редакция:** 2026-11-12; после сдачи БЛОК 1 освобождается независимо от приёмки. Указания другого проекта (Web Alarm Ultra) — только примеры, не правила или TASK этого проекта.

[[07.00_История_задач_Codex|История задач Codex]]

[[000_Задачи для агента|Общая координация задач]]

## 1. Рабочие правила Codex


**Workspace / evidence (DEC-UL-20261119-WORKSPACE-EVIDENCE-ENTER-015).** Каноническое правило — [№000, «Не выходить за корень Workspace»](000_Задачи%20для%20агента.md). Для всех проектных записей, TEMP/TMP, профилей и сборок использовать назначенный корень и проверенное место внутри него. Любая внешняя запись требует личного разрешения владельца с точным путём и операцией. Артефакты задачи хранятся в task-local `Test/<TASK-ID>/`; локальный манифест и санитизированный `WorkEvidence/` доступны для независимой проверки. Публикация и удаление в Git выполняются владельцем или уполномоченным координатором. Очистка только после независимого ACCEPTED, сохранения итогового отчёта и явного OWNER cleanup.
**OWNER RULE 15.11:** Codex работает **ТОЛЬКО ЛОКАЛЬНО**, любые `git add/commit/push` и иные Git write запрещены даже при ошибочном старом разрешении. Владелец делает локальный commit/push, ChatGPT только по отдельному поручению меняет `GPT_2_local`, независимо проверяет и пишет БЛОК 4. При сдаче DONE/PARTIAL Codex архивирует старую БЛОК 1.1 и переносит полный БЛОК 1 с AMENDMENT в 1.1, освобождает БЛОК 1. Входной STOP без работы не ротировать. №000/№06.



1. **Источник работы:** только БЛОК 1 с задачей, назначенной владельцем, либо его прямое адресное поручение с указанными границами. План, NEXT, сообщение «можно будет» или отсутствие задач — не назначение. Поправки после назначения фиксировать как AMENDMENT с датой, не заменяя первоначальный текст.
2. **Вход:** изучить этот раздел, БЛОК 1, разрешённые источники из read matrix постановки, нужные узкие фрагменты `00_Старт.md`, `02_Назначение_проекта.md`, `03_Архитектура.md` и `13_Тактический_контекст.md` **только когда это прямо предусмотрено scope**. Не читать автоматически чужие карточки, общие архивы или весь реестр. Если источник недоступен — сообщить `SOURCE UNAVAILABLE`.
3. **Границы:** выполнять только перечисленные read/write/test-действия. Без отдельного разрешения не трогать Git/GitHub, системные настройки, работающие процессы/загрузки, модели и веса, сеть, чужие файлы и рабочее хранилище. Техническая доступность не означает разрешения. Особое согласование требуется для остановки загрузок и любых установок/удалений.
4. **Инженерный подход:** сначала установить существующее состояние, проверить переиспользование и соседние ограничения; выбрать минимальное достаточное решение. Делать проверяемые изменения, фиксировать подтверждённые факты и отдельно гипотезы. Не расширять TASK из-за попутной находки.
5. **Проверки:** выполнять оговорённые тесты в разрешённой среде, указывать команды/результаты и `PASS / FAIL / SKIP / NOT RUN`; для документации проверять содержимое, ссылки, отсутствие потерянных записей и граф Obsidian. Самопроверка Codex — доказательство исполнителя, **не** независимая приёмка.
6. **Сдача:** сохранить полный отчёт и, когда согласовано, manifest/evidence в постоянном разрешённом месте. Ответ в чате содержит `DONE / CHANGED / DIFF / PROBLEMS / QUESTIONS`, фактический статус, тесты, риски, DOC IMPACT, адрес отчёта и предложенный NEXT. Не выдавать черновик за завершённый отчёт.
7. **Приёмка и история:** ChatGPT-координатор отдельно проверяет результат, сохраняет полную исходную постановку и отчёты, заполняет персональную историю, общий реестр/хронологию и тактический контекст. Codex **не пишет себе independent PASS** и не изменяет личный архив.
8. **Ротация:** после отчёта/evidence Codex переносит дословную TASK из БЛОКА 1 в 1.1 со статусом SUBMITTED / REVIEW PENDING и освобождает БЛОК 1. Независимая приёмка не требуется для ротации. Перед заменой прежнего 1.1 его полный оригинал и AMENDMENT должны иметь проверенный постоянный адрес (Git SHA + №05/09); иначе ARCHIVE BLOCKED. БЛОК 4 и архивы меняет только координатор.

### Среда Codex/Desktop — обязательная проверка путей

Codex работает **на компьютере владельца**, поэтому обращается к файлам Ultra LLM по сетевому корню `\\192.168.0.77\Server\Ultra_LLM` (например, к `Documents`, `Colibri`, `Base_LLM\Models`). Путь `C:\Server\Ultra_LLM` — локальный **на сервере**, не предполагаемый диск Codex. Он допустим внутри BAT, который будет исполняться на сервере, но файл BAT агент редактирует через UNC. Запуск BAT с UNC на компьютере агента не запускает его на сервере. Указать фактическую машину, путь, доступ, права, место выполнения и тестовый scope; если нет права удалённого запуска — `NOT RUN`. Правило — `000_Задачи для агента.md` → §3.1.

## 2. Что должна содержать назначенная TASK

- **TASK ID / дата / исполнитель / цель и критерий результата.**
- **Read matrix:** точные пути, разделы и необходимость чтения.
- **Write scope:** перечисление разрешённых каталогов/файлов; что менять нельзя.
- **Ограничения/разрешения:** процессы, сеть, Git, модели, личные данные и системные действия отдельно.
- **План доказательств:** тесты, критерии приёмки, обработка ошибок и границы проверки.
- **Отчётность:** место постоянного отчёта, минимальный состав `DONE/CHANGED/DIFF/PROBLEMS/QUESTIONS`.
- **Границы завершения:** что считается результатом, что требует нового решения владельца.

**Если TASK неполная или противоречит правилам:** уточнить только блокирующие вопросы; не расширять разрешения предположением.

## 3. Рабочие блоки

**БЛОК 1** — действующая дословная постановка (её сюда помещает владелец); **БЛОК 1.1** — последняя сданная дословная постановка для проверки, только после сохранения предыдущих материалов; **БЛОК 2** — краткий фактический результат; **БЛОК 3** — реальные OPEN и предложения NEXT; **БЛОК 4** — отдельное заключение независимого координатора. Это **структура Markdown**, не автоматизированная система переключения слотов.

### БЛОК 1 — ТЕКУЩАЯ ЗАДАЧА

**OWNER ASSIGNED / READY FOR CODEX HANDOFF; CODEX NOT STARTED.** Подготовлено для Astra после независимой проверки MGUI-04. Исполнение начинается только после явной передачи владельцем.

# CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001

**Название:** Адресное исправление и повторная приёмка GPU-телеметрии Manager/Client после независимого review MGUI-04.

**Исполнитель:** Astra / Codex после назначения владельцем.
**Дата:** 11.12.2026.
**Репозиторий:** maxrus82gm-svg/local_LLM.
**Базовый merge SHA:** 44c064f4e735319ae3d402a83711a43869728ce8.
**Код MGUI-04:** 326a9ad651572f3be7ee49b04d52a7739045b543.
**Документный родитель:** 9322076ab04edfbcd71d9cb7a6ec28d6dcf982ae.
**Тип:** узкая корректирующая задача; без расширения функционального scope.

## 1. Статус и исходная проверка

MGUI-04 / AMENDMENT 01 имеет независимый вердикт **PARTIAL / REVISE**. Основная реализация и реальный путь Manager → Client → Chrome подтверждены авторским evidence; четыре дополнительных дефекта воспроизведены координатором на объединённом исходном коде.

После merge:
- main HEAD: 44c064f4e735319ae3d402a83711a43869728ce8.
- GitHub Actions на merge commit: core run 48818839405 SUCCESS.
- На кодовом родителе 326a9ad: Desktop run 48756363228 SUCCESS, core run 48756362982 SUCCESS.
- LOCAL-PLAN-01 прочитан на HOME, exit 0; SHA256 плана e153cd3519b6f52619485fb08d354f328903baf399337b25b64a22844ccb8954. Общий интеграционный план не изменять.

Независимые текущие baseline-повторы на HOME:
- node --test Manager_Ultra_LLM/Desktop/qa/observation.test.cjs — 10/10 PASS.
- python -B -m unittest discover -s Manager_Ultra_LLM -p test_engine_telemetry.py -v — 5/5 PASS.
- python -B -m unittest discover -s Client_Ultra_LLM -p test_manager_telemetry.py -v — 2/2 PASS.

Эти PASS не закрывают отрицательные сценарии ниже.

## 2. Обязательные исправления

### RF-01 — повреждённая запись GPU не должна обрушать UI

Затронутые границы:
- Manager Desktop: Manager_Ultra_LLM/Desktop/observation.cjs, проекция telemetry.devices.
- Client transport normalization: Client_Ultra_LLM/live_client.py, read_telemetry.
- Client browser: Client_Ultra_LLM/web_assets/client.js, отображение telemetry.gpu.value.

Координатор воспроизвёл:
- projectManager() получает массив GPU с null и выбрасывает TypeError: Cannot read properties of null (reading 'device_id').
- Client read_telemetry() передаёт null-элемент дальше без валидации.
- Browser renderer обращается к g.name при обходе массива, поэтому тот же дефект может обрушить обновление карточек.

Требуется:
1. Валидировать каждый GPU-элемент до чтения его полей.
2. Безопасно обрабатывать null, примитивы, массивы вместо объектов, отсутствующие/пустые identity-поля и некорректные числовые показатели.
3. Не допускать исключения в Manager GUI, Client fetch/normalization и браузерном рендерере.
4. Выбрать и документировать fail-closed поведение: изолировать некорректную запись и сохранить валидные соседние устройства, либо признать весь источник неизвестным, если нарушена целостность коллекции. Не подменять неизвестные показатели нулями.
5. Сохранить явное различение live / stale / unavailable / unknown.

Добавить постоянные тесты как минимум для null, string/number, array, объекта без ID/name, некорректных метрик и смеси валидной записи с повреждённой. Проверить Manager и Client отдельно.

### RF-02 — уникальность идентификаторов GPU в одном Manager snapshot

Координатор воспроизвёл: два элемента telemetry.gpu.value с одинаковым device_id проходят в проекцию как два устройства. В Client нормализатор также пропускает оба элемента.

Требуется:
1. Обеспечить уникальность device_id в пределах одного Manager и одного снимка.
2. Не объединять разные физические устройства только по одинаковому имени: две карты с одинаковым name, но разными ID, должны оставаться двумя устройствами.
3. Повтор одного device_id не должен отображаться или учитываться дважды. Для неоднозначных/конфликтующих строк предпочтительно fail-closed для GPU-коллекции; не выбирать произвольную строку молча.
4. Namespace разных Manager независим: одинаковый локальный ID на двух разных Manager не является дублем.
5. Сохранить существующие проверки дублирования в legacy control.gpu.devices; новый telemetry v1 путь должен иметь собственные проверки.

Добавить тесты: одинаковые имена с разными ID сохраняются; дублирующийся ID не даёт две карточки/двойной учёт; конфликтующие значения одного ID не приводят к произвольному результату; одинаковый ID у разных Manager допустим.

### RF-03 — не смешивать NVML и WDDM в одном VRAM tuple

Затронутая проекция: Manager_Ultra_LLM/Desktop/observation.cjs, выбор total / used / free из vram_* и dedicated_*.

Координатор воспроизвёл синтетический partial sample:
- NVML total = 8 GiB, NVML used/free = null.
- WDDM dedicated total = 10 GiB, used = 6 GiB, free = 4 GiB.
- Текущий per-field fallback выдал UI tuple 8 / 6 / 4 GiB, то есть total из NVML и used/free из WDDM.

Это проверка неполного источника; она не утверждает, что штатный NVML вызов в текущем физическом сборщике обычно возвращает частичный tuple.

Требуется:
1. Total/used/free для одной отображаемой ёмкости должны происходить из одного согласованного источника.
2. Приоритет: полный валидный NVML tuple; если он неполон/невалиден — полный валидный WDDM tuple; если ни один источник не даёт полного tuple — значения неизвестны.
3. Не выполнять независимый fallback каждого поля через ??, если он смешивает источники.
4. Явно сохранить provenance (например, memory_source = NVML / WDDM / unknown) в нормализованной проекции.
5. Dedicated/shared usage оставить отдельными измерениями со своей семантикой; не складывать и не выдавать за физическую VRAM без подтверждённого контракта.
6. Сохранить корректный ноль как валидное значение и отклонять отрицательные, бесконечные и превышающие total значения.

Добавить тесты полного NVML, полного WDDM, частичного NVML с fallback на целый WDDM tuple, двух неполных источников, нулевых значений и невалидных границ. Проверить, что ни один результат не смешивает total из одного источника с used/free из другого.

### RF-04 — обязательный детерминированный browser telemetry test в CI

Существующий Client_Ultra_LLM/test_browser_manager_telemetry.mjs — HOME integration test: ему передаются URL/profile, два тестовых Manager и собранный Client. Он не подключён к hosted CI и не должен запускаться в CI как тест реальных Manager/профилей.

Требуется:
1. Добавить отдельный детерминированный Chrome/source/fixture test для браузерного отображения telemetry.
2. Переиспользовать существующие browser_qa_helpers.mjs и fixture harness (offline_stream_host.py или другой уже существующий тестовый механизм), избегать второго параллельного harness без причины.
3. Проверить не менее двух Manager, отдельные identity, одинаковые имена разных GPU с разными ID, malformed rows, duplicate IDs, source-coherent VRAM tuple, unknown/stale/unavailable и удаление просроченных показателей.
4. Убедиться, что браузер не получает JS exceptions, корректно отображает доступные значения и не превращает unknown в 0.
5. Добавить фактический запуск этого deterministic test в .github/workflows/ultra-offline-ci.yml как обязательный Chrome step. Одного node --check недостаточно.
6. Сохранить test_browser_manager_telemetry.mjs как отдельную HOME packaged integration проверку; не подключать его к hosted CI и не заменять им deterministic test.

Новый browser test должен иметь oracle, который падает на исходном коде при воспроизведённых дефектах и проходит после исправления.

## 3. Обязательная тестовая матрица

- RED/GREEN для каждого RF-01…RF-04.
- Существующие Manager_Ultra_LLM/Desktop/qa/observation.test.cjs, Manager_Ultra_LLM/test_engine_telemetry.py и Client_Ultra_LLM/test_manager_telemetry.py сохранить и расширить; не удалять проверки и не ослаблять assertions.
- Новые тесты Client normalization и Manager projection должны покрывать одинаковые malformed/duplicate cases.
- Новый deterministic Chrome test реально выполняется в ultra-offline-ci.yml.
- Полные штатные regression gates Manager, Client, Node, HTTPS, Electron/Desktop, packaged-core и Chrome — без уменьшения существующих порогов и без необъяснённых SKIP. Сравнить с MGUI-04 baseline: Manager 496, Client 120, Node 34, UI gate 28, HTTPS 21, packaged-core 13, Electron UI 10, Chrome 5; записать фактические новые counts.
- Запустить hosted core и Desktop CI на финальном SHA. Указать exact SHA и все job conclusions.
- На HOME после сборки повторить packaged x64 интеграцию: два disposable Manager → собранный Client EXE → Chrome. Проверить реальное отображение валидных CPU/RAM/GPU и отсутствие ошибок. Использовать только изолированные тестовые профили/порты и временные тестовые Manager.
- Не запускать рабочие модели ради этих проверок. Не трогать активные установки, профили и процессы.
- Physical multi-GPU, native ARM64 и WORK/Server77 не выдавать за PASS, если они недоступны; честно отмечать NOT RUN с причиной.

## 4. Read matrix

Обязательно прочитать:
- Documents/000_Задачи для агента.md: TEST-REGISTRY-01, TEST-EVIDENCE-EXCHANGE-01, NATIVE-TELEMETRY-01, TEST-FULL-CYCLE-01, правила Git/ветки.
- Documents/07_Задачи Codex.md: эта TASK, оригинал MGUI-04 в БЛОКЕ 1.1, правила сдачи.
- Documents/25_Реестр программных тестов.md: MGUI04-CORE / MGUI04-CLIENT / MGUI04-GUI / MGUI04-HOME.
- Documents/26_Графический интерфейс Нейрополис Manager.md и Documents/26.1_Рабочий план графического Manager.md.
- Documents/27_Блокировка.md — только read; не добавлять новых блокировок.
- _transfer/Codex/CODEX-UL-MGUI-04-20261211-001/README.md, manifest.json, source.json и application.patch.
- Точные исходники и тесты, перечисленные в RF-01…RF-04; .github/workflows/ultra-offline-ci.yml; существующий browser harness.

## 5. Write scope и ограничения

Разрешённый source/test scope:
- Manager_Ultra_LLM/Desktop/observation.cjs
- Manager_Ultra_LLM/Desktop/qa/observation.test.cjs
- Manager_Ultra_LLM/hardware_telemetry.py и Manager_Ultra_LLM/test_engine_telemetry.py — только если нужен обоснованный фикс источника/контракта
- Client_Ultra_LLM/live_client.py
- Client_Ultra_LLM/test_manager_telemetry.py
- Client_Ultra_LLM/web_assets/client.js
- новый deterministic browser telemetry test и минимально необходимые существующие fixture/helper файлы
- .github/workflows/ultra-offline-ci.yml
- Documents/25_Реестр программных тестов.md — append-only запись реальных новых тестов и selectors
- task-local Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ и _transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ в пределах Workspace.

Не расширять список файлов без объяснения в отчёте и подтверждения координатора.

Запрещено:
- любые git add/commit/push/merge/rebase/force-push и GitHub write;
- изменения Bridge v1.0.0, Studio, WEB-контракта и Studio telemetry projection;
- изменения TLS/auth/grants/ACL/admission/прав и протокола snapshot вне необходимого совместимого telemetry validation;
- изменения production Manager/Client, рабочих установок, моделей/весов, Colibri runtime, Server77/WORK, портов и сетевой инфраструктуры;
- Clarification: the prohibition above applies to deployed/installed production instances and runtime state, not source edits; source edits are allowed only in the explicit Write scope above and only for RF-01?RF-04.
- любые скрытые установки/загрузки/замены runtime или моделей;
- создание искусственных ограничений штатной генерации из-за отсутствия необязательной телеметрии;
- реализация MGUI-05A/CLEAN-ENGINE-01 или MGUI-05B в этой задаче.

Bridge v1.0.0 остаётся неизменным. Studio projection — отдельная согласованная WEB-задача после сохранения совместимости Manager → Client.

## 6. Сдача

Подготовить санитизированный пакет:
_transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/

Включить README, manifest.json, source.json, точные SHA базовых/изменённых исходников и тестов, application.patch, команды, raw safe logs, результаты RED/GREEN, CI job links/conclusions, packaged HOME evidence, NOT RUN, OPEN/NEXT и перечень файлов.

Обновить №25 только после появления реальных тестов. Не переписывать и не удалять предыдущий пакет MGUI-04. Git публикацию выполняет владелец. Astra не пишет БЛОК 4 и не объявляет independent PASS.

## 7. Граница завершения

Задача считается DONE только когда все четыре finding закрыты постоянными тестами, deterministic browser test включён и проходит в обязательном CI, HOME packaged Client integration проходит, полные регрессии не ослаблены, пакет доказательств целостен.

После сдачи статус MGUI-04 остаётся PARTIAL / REVISE до отдельной независимой приёмки координатора. MGUI-05A / CLEAN-ENGINE-01 не начинать до этой приёмки.

### БЛОК 1.1 — ПОСЛЕДНЯЯ СДАННАЯ ЗАДАЧА (ДОСЛОВНЫЙ ОРИГИНАЛ)

# CODEX-UL-MGUI-04-20261211-001

**Название:** Полноценная телеметрия Нейрополис Manager и формирование универсальных границ адаптеров движков.

**Исполнитель:** Astra / Codex.  
**Дата:** 11.12.2026.  
**Репозиторий:** maxrus82gm-svg/local_LLM.  
**Рабочая среда:** HOME, M:\GitHub\local_LLM.  
**Тип задачи:** комплексная инженерная реализация с полным циклом тестирования.

## 1. Исходное состояние

- Базовая программная реализация №213 прошла независимую техническую проверку.
    
- Владелец проверил первоначальную настройку, сохранение параметров, динамическое отображение CPU/RAM, обнаружение KAT и Qwen3.6.
    
- Остановка и повторный запуск тестового ядра подтверждены координатором через Desktop Commander. Новый процесс PID 28204, порт 8443. Основной Manager PID 9200, порт 18443, не затронут.
    
- Реальная генерация через новый Manager пока не проверена.
    
- GPU-телеметрия в новом интерфейсе пока недоступна.
    
- Документационный коммит №216 закрепляет CLEAN-ENGINE-01 и последовательность MGUI-04 → MGUI-05A → MGUI-05B.
    

**Документная база:** №216, `9322076ab04edfbcd71d9cb7a6ec28d6dcf982ae`.

Перед началом подтвердить актуальный локальный HEAD после синхронизации владельцем.

**BLOCK-READ:** №216 / №27 blob `4c0524ef78029ac439837665d91bc3fe6aca3b2c` / LEGACY-LIVE-01, LEGACY-CAPACITY-01 — REMOVE PENDING. Повторно прочитать №27 и №000 §5.1.4.

**PLAN_READ:** HOME, 11.12.2026, 13:23:52 +05:00, exit 0.  
SHA256: `e153cd3519b6f52619485fb08d354f328903baf399337b25b64a22844ccb8954`.

Обе стороны MVP1 IN_PROGRESS. MGUI-04 — самостоятельная задача, без изменения общего интеграционного этапа.

## 2. Цель

Реализовать настоящий функциональный интерфейс наблюдения за оборудованием, движком, моделями и экземплярами LLM.

Сформировать архитектурную основу, позволяющую впоследствии подключать другие движки через собственные двусторонние адаптеры без дублирования Manager.

Не ограничиваться визуальной доработкой или демонстрационными данными.

## 3. Обязательные источники

- №000 — регламент работы.
    
- №03 — архитектура и универсальные адаптеры.
    
- №24 — параметры запуска и оптимизации LLM.
    
- №25 — затронутые программные тесты.
    
- №26 — требования к графическому Manager.
    
- №26.1 — рабочий план.
    
- №27 — действующий реестр блокировок.
    
- №13 — актуальный тактический контекст.
    

Проверить существующие механизмы control_runtime.py, colibri2_runner.py, live_manager.py, resource_catalog.py, windows_process.py и Desktop/core. Использовать существующие рабочие механизмы, избегать дублирования.

## 4. Телеметрия оборудования

### Процессор

- Модель процессора.
    
- Количество физических ядер и логических потоков.
    
- Текущая загрузка.
    
- Доступные подтверждённые дополнительные показатели.
    

### Оперативная память

- Общий объём.
    
- Используемая и доступная память.
    
- Потребление памяти экземплярами LLM.
    
- Различать working set, private commit и другие показатели с разной семантикой.
    

### Видеокарты

- Автоматическое обнаружение всех доступных GPU.
    
- Название каждой видеокарты и стабильный идентификатор.
    
- Общая, используемая и свободная VRAM.
    
- Загрузка GPU.
    
- Dedicated VRAM и shared GPU memory раздельно.
    
- Температура и другие параметры, если доступны из достоверного источника.
    
- Отдельные показатели каждой карты и корректные общие показатели системы.
    
- Привязка использования ресурсов к конкретным экземплярам LLM, где это технически подтверждается.
    

Не ограничивать реализацию одним GPU или конкретной моделью видеокарты.

## 5. Телеметрия движка и моделей

Обеспечить отображение:

- Движка, его версии и подтверждённых возможностей.
    
- Доступных моделей и рабочих слотов.
    
- Фактического режима CPU/CUDA.
    
- Состояния экземпляров и готовности модели.
    
- Фактического размера контекста.
    
- RAM и VRAM экземпляра.
    
- Активных запросов и очередей.
    
- Текущей и средней скорости генерации с указанием семантики измерения.
    
- Времени первого токена, токенов запроса и ответа — при наличии подтверждённых данных.
    
- Ошибок и состояния соединения.
    

Раздельно отображать отсутствие модели, остановленный экземпляр, загрузку, READY, генерацию, ошибку и неизвестное состояние.

Не подменять недоступные показатели нулём. Не оценивать токены по количеству символов.

## 6. Универсальная архитектура

Manager остаётся единым авторитетным ядром.

Выделить типизированные границы получения и нормализации телеметрии движков. Colibri — первый настоящий адаптер.

Предусмотреть:

- Единые типы, единицы и семантику показателей.
    
- Версионирование и расширяемость.
    
- Источник, время получения и актуальность данных.
    
- Capabilities конкретного движка.
    
- Привязку к модели, экземпляру и устройству.
    
- Корректное представление unknown/unsupported/unavailable.
    

Общая аппаратная телеметрия не должна дублироваться внутри каждого адаптера.

Существующий рабочий Colibri supervisor сохранить. Не создавать фиктивный второй движок ради демонстрации универсальности.

Существенные архитектурные изменения обосновывать. Разрешён необходимый рефакторинг с сохранением совместимости и регрессионными тестами.

## 7. Производительность

Соблюдать NATIVE-TELEMETRY-01.

- Предпочитать нативные средства ОС и драйверов.
    
- Исключить периодические видимые окна PowerShell/CMD и перехват фокуса.
    
- Не создавать избыточные процессы и параллельные опросы.
    
- Не блокировать интерфейс при недоступности источника.
    
- Медленный источник не должен останавливать обновление остальных показателей.
    
- Измерить собственную нагрузку Manager и частоту опросов.
    
- Проверить отсутствие накопления процессов и необоснованного роста памяти.
    

Существующий интервал обновления около трёх секунд допускается оптимизировать при наличии измерений и обоснования.

## 8. Подготовка к MGUI-05A — CLEAN-ENGINE-01

При реализации MGUI-04 учитывать, что следующей задачей станет подключение чистой поддерживаемой поставки Colibri.

Архитектура не должна зависеть от заранее созданных пользовательских профилей, абсолютных путей конкретного ПК или фиксированного списка из двух моделей.

Предусмотреть границы определения версии, возможностей и совместимости движка, которые будут развиты в MGUI-05A.

**Саму автоматическую подготовку чистого Colibri в настоящей TASK не реализовывать.** Не расширять задачу до установщика, автоматического оптимизатора, llama.cpp или полноценного управления профилями.

## 9. Совместимость и безопасность

Сохранить:

- Работоспособность существующего Manager и Client.
    
- Штатный жизненный цикл ядра.
    
- Авторизацию, TLS, ACL и проверки принадлежности процессов.
    
- Существующие профили и пользовательские данные.
    
- Bridge v1.0.0 и совместимость со Studio.
    

Не вводить искусственные ограничения штатной генерации вследствие отсутствия необязательных метрик.

Не изменять действующие установки HOME, WORK и Server77.

Реальные испытания проводить на отдельном тестовом экземпляре, с проверенными свободными портами, изолированным профилем и без вмешательства в работающие модели.

Распространённые порты 8443/8001 — отдельное ранее зафиксированное замечание владельца. Массовую миграцию портов в рамках MGUI-04 не выполнять.

## 10. Обязательные испытания

Выполнить полный цикл TEST-FULL-CYCLE-01.

Проверить:

1. Реальные CPU/RAM/GPU на HOME.
    
2. Сопоставление показателей с независимыми системными источниками.
    
3. Несколько GPU — синтетические тесты и реальное оборудование, если доступно в разрешённом scope.
    
4. Работа без GPU или при недоступной телеметрии.
    
5. Остановленные и работающие экземпляры моделей.
    
6. Фактическое обновление показателей во время разрешённой тестовой генерации.
    
7. Потеря связи, устаревшие данные и восстановление.
    
8. Изоляция нескольких экземпляров.
    
9. Продолжительная работа интерфейса, потребление ресурсов и отсутствие видимых консольных окон.
    
10. Сохранение работоспособности мастера настройки, запуска, остановки и повторного запуска ядра.
    
11. Регрессии Manager, Client, HTTPS, Electron, Chrome и существующих контрактов.
    
12. Реальная работа новой portable x64-сборки, а не только исходников.
    

Добавить постоянные автоматические тесты в штатную тестовую систему. Существующие проверки не ослаблять.

Недоступные физические сценарии отмечать NOT RUN с указанием причины. Не выдавать синтетическую проверку за реальное испытание.

## 11. Сдача результата

Сформировать санитизированный пакет:

`_transfer/Codex/CODEX-UL-MGUI-04-20261211-001/`

Включить исходные и итоговые SHA, manifest.json, команды, результаты тестов, логи, измерения, доказательства, перечень изменений, инженерные решения, выявленные проблемы и OPEN/NEXT.

Предоставить новую проверенную portable x64-сборку в отдельном Test/<TASK-ID>/ и её контрольную сумму.

Соблюдать TEST-REGISTRY-01, TEST-EVIDENCE-EXCHANGE-01 и REFERENCE-RELEASE-01.

Зафиксировать фактический результат в предусмотренной регламентом документации. Сохранить предыдущую историю и доказательства.

Git add/commit/push исполнителю запрещены. Публикацию выполняет владелец. Независимую приёмку и БЛОК 4 выполняет координатор.

**Следующая задача после приёмки MGUI-04 — MGUI-05A / CLEAN-ENGINE-01.**

### AMENDMENT 01 — Единая телеметрия Нейрополис

Manager является единым авторитетным источником телеметрии для всех компонентов системы.

- Manager GUI и Client получают нормализованные данные из общего ядра Manager.
- Новые показатели должны быть доступны через защищённый, расширяемый и версионируемый API с учётом прав доступа.
- Client должен получать данные от нескольких Manager, сохраняя идентификацию компьютеров, видеокарт, моделей, слотов и экземпляров.
- Предусмотреть дальнейшую передачу разрешённых показателей из Client через существующий Client Bridge в Студию Нейрополис.
- Не дублировать сбор аппаратной телеметрии в Client или Studio.
- В рамках MGUI-04 обязательно проверить реальную передачу данных Manager → Client.
- Существующий Bridge v1.0.0 сохранить. Его расширение согласовать отдельно с WEB-координатором.
- Добавить постоянные тесты передачи, совместимости, актуальности и достоверности данных.

Не ограничивать реализацию телеметрии исключительно графическим интерфейсом Manager.

**AUTHOR SUBMITTED / INDEPENDENT REVIEW PARTIAL / REVISE · 11.12.2026.** [Отчёт, матрица и evidence](../_transfer/Codex/CODEX-UL-MGUI-04-20261211-001/README.md)

### БЛОК 2 — ПОСЛЕДНИЕ ПЯТЬ ЗАДАЧ (КОРОТКИЙ ИНДЕКС)

- **CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001 / 11.12.** OWNER ASSIGNED / HANDOFF READY; CODEX NOT STARTED: четыре finding MGUI-04 воспроизведены; baseline targeted 10/10 + 5/5 + 2/2 PASS; исправление и CI browser test ожидают назначения владельцем.

- **CODEX-UL-MGUI-04-20261211-001 / 11.12.** AUTHOR SUBMITTED; независимый review PARTIAL / REVISE. Четыре адресных finding; correction task подготовлена отдельно. №07 БЛОК 4 / №09/25.

- **CODEX-UL-MGUI-PACKAGED-CORE-CI-20261210-001 / 10.12.** PARTIAL, SUBMITTED. Проверить hosted Windows по №09/25.

- **CODEX-UL-MGUI-03B2-03C-20261210-001 / 10.12.** SUBMITTED. Единая поставка, мастер и управление ядром проверены на HOME. №09/25, независимая приёмка ожидается.

- **FIX-UL-HOME-RELEASE-DRIFT-20261124-001 / 24.11:** HOME Manager №127 installed 23/23, restart schema/API/history/registrations/native telemetry PASS; Manager442, Client84, Chrome4 PASS. OWNER CPU/UX PASS reported 25.11; independent full lifecycle and CUDA NOT RUN. Оригинал в БЛОКЕ 1.1, report/evidence `Documents/Reports/FIX-UL-HOME-RELEASE-DRIFT-20261124-001/`.






**Дополнительные OPEN вне завершённой пятёрки:** `CODEX-UL-MANAGER-R5-SAFE-CUTOVER-20261113-001` — A/B SUBMITTED, Stage B Gate2, C/D NOT RUN/OWNER GO absent; полная задача и AMENDMENT immutable №54. F3 backup provenance pin; F4 Chrome first-run; versioned R5 release/re-stage после source fixes. Все ранние задачи остаются в №09/immutable Git.

### БЛОК 3 — OPEN / NEXT

CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001 — исправить RF-01…RF-04, выполнить deterministic browser CI и HOME packaged repeat. До independent ACCEPTED MGUI-04 не запускать MGUI-05A / CLEAN-ENGINE-01.

CODEX-UL-MGUI-PACKAGED-CORE-CI-20261210-001 — открыта проверка hosted, №09/25.

**10.12.2026 — CODEX-UL-MGUI-03B2-03C-20261210-001.** Проверить итоговую публикацию, CI, отрицательные сценарии, задержку регистрации запроса Client и OWNER UX. №09/25 и _transfer/Codex/CODEX-UL-MGUI-03B2-03C-20261210-001/README.md. Вне данной задачи остаются MGUI-04 и последующие этапы.

**26.11.2026 — DOC-UL-CONTINUITY-20261126-001:** WEB35 integration preparation per OWNER; no new assignment. #147 visible brand accepted visually by OWNER (running build not independently verified), Windows CI45689521300 FAILURE: Client unit PASS, Manager unit/Chrome legacy/streaming FAIL; root cause UNKNOWN. Separate triage task only after OWNER and fresh LOCAL-PLAN-01. Bridge readiness matrix in №13 §5, M1-10 HOLD at last plan. No runtime/Manager/model changes; BLOCK1/1.1 unchanged. WireGuard and CPU/multi-GPU work deferred.

**ISSUE-UL-CLIENT-CLOSE-RELEASE-20261125-001 — OWNER CLARIFIED / OPEN / OBSERVE ONLY.** 25.11.2026: предыдущая трактовка требования закрытия Client отменена владельцем. Закрытие браузера/Client НЕ останавливает работающие LLM: независимые Manager/instances продолжают работу, другие авторизованные клиенты могут подключаться. Проблема: после явного Stop всех экземпляров интерфейс показывает «Остановлен», счётчик работающих экземпляров 0, но по наблюдению владельца остаются процессы или занятая VRAM. Скриншот WORK (Colibri Work PC, три слота «Остановлен», 0 работающих экземпляров) подтверждает только UI, не остаточные процессы или фактическую VRAM. При повторении сопоставить штатный Stop, точные instance/session/PID, released, Supervisor/runner и дочерние процессы, порты и VRAM конкретного GPU/процесса до/после; отличать нормальное использование GPU другими приложениями и задержку освобождения от настоящего остаточного процесса. Причина ещё UNKNOWN; никаких heartbeat/lease/auto-stop по закрытию Client. Пока наблюдение, короткие скрытые проверки только при воспроизведении, без долгого фонового мониторинга, без новых активных задач, кода или LIVE изменений. История исходной трактовки сохранена в Git #145, но не действует. LOCAL-PLAN-01 недоступен (HOME offline при предыдущей попытке), новая задача не активируется; только уточнение записи.


**DEFERRED / DESIGN — multi-GPU instance placement:** Multi-GPU owner direction, 25.11.2026 (future design, not assigned or validated): WORK RTX4070 Ti SUPER 16 GiB potentially hosts two independent CUDA LLMs; owner considers additional GPU, likely WORK, possibly HOME. Target 3–4 concurrent CUDA instances on expanded WORK if memory, compute, PCIe, PSU and cooling permit, plus distributed CPU/GPU collaboration. Current HOME8 + Server77 8 + WORK16 = 32 GiB across independent devices; example additional 8 GiB gives 40 GiB distributed, not pooled, not confirmed hardware choice. Manager discovers all devices with stable identity, per-GPU VRAM/usage/availability, explicit instance→device selection and launch mapping (verify actual engine/device binding, no assumption of support beyond current --gpu 0); independent budgets, resource collision warnings, optional auto-placement only within permissions/constraints. Same capability schema and UI across hosts; unavailable hardware is explicit, no host-specific build. Multi-GPU and concurrency tests separately after CPU threads/UI task and owner authorization. No new GPU installed/tested, no claim two/four simultaneous instances proven, no WUA integration stage change.


**NEXT / DRAFT — Events panel UX:** OWNER requests token metrics in «События чата» (existing current/average visible in screenshot; audit missing fields, distinguish first fragment/decode/overall, reasoning/output if supported); resizable panel; detachable movable panels including events, remember size/location/docked state per Client, restore on reopen/monitor changes. Verify current feature before adding, no duplicate metrics, preserve chat history and state, no implementation/assignment yet. CPU thread actual measurement remains part of CODEX-UL-CPU-THREADS-20261125-001.



#### NEXT / DRAFT — CPU threads: native discovery, sync and measurements

OWNER benchmark checkpoint: №18 HOME/Server77 compact tables. Verify Colibri actual worker team and engine-specific overrides, phase-specific CPU utilization during inference; test matched thread counts, VRAM budgets and Chain settings separately. Multi-instance goal per №13/18; not part of immediate implementation acceptance.

**TASK ID:** `CODEX-UL-CPU-THREADS-20261125-001` — DRAFT / AWAITING OWNER START; P1 (next performance/UI task). Base #139 doc-only, source #127. Full source work only after OWNER activation in BLOCK 1; use existing test harnesses, no new permanent files without OWNER. Scope: hardware CPU topology/capacity + threads selection/save/sync + native measurement + bounded test design. Do not perform LIVE update/real launch, touch active Qwen, Server77, WORK, WUA, weights, network or change legacy profile defaults; owner real benchmarks separately.

1. **Inventory & discovery.** Verify installed Colibri launch/env paths and engine capabilities; distinguish physical cores, logical CPUs, usable process CPU sets/affinity/job restrictions and groups, topology/P/E hints when reliably available. In-process native Windows APIs, cached static data, no recurrent PS/CMD (NATIVE-TELEMETRY-01). Manager returns host hardware and permitted launch range from verified effective constraints; unknown explicit, never hard-code 12/28/1024 as host capacity. Separate hardware maximum from engine-supported maximum and remaining shared resources; no fake affinity or exclusivity.
2. **Contract & UI.** Common schema Auto (engine selects; omit override and report unknown effective until verified), Manual 1..verified supported/available logical count, Max (resolve to verified maximum at launch, not automatic optimum). Same feature on all machines and both CPU/hybrid CUDA, availability reason where engine cannot support. Per Manager/model/mode/slot launch setting with revision and role/slot permission checks; preserve existing review settings/default/inheritance (2 or unset) unless user explicitly changes. Server authoritative, immediate saved readback and other Client sync via existing refresh/event mechanism, stale revisions rejected, no Client-only duplicate. Desired, applied-at-launch, effective/observed distinct. Live edits save pending, require explicit model Restart; no silent restart. Preserve history, Restart/context/CUDA profiles and auth/ACK.
3. **Runtime verification.** Map explicit resolved value to supported engine launch settings (current four env vars); verify child env/engine contract and startup logs when available. Do not claim all OS threads are compute threads. Add bounded native per-process/job CPU-time delta, observed active-thread CPU-time where safe/supported and actual core-equivalent utilization, separate total thread count; engine-reported team size only if trustworthy. Unknown not zero. No sampling loops that spawn visible shell or leak process data; per-instance identity and stale sample indicators. Tests for native topology, group/affinity edge cases, permission/unknown states, changes during restart and concurrent models; advisory oversubscription, no hard global reservations without design.
4. **Source QA.** Existing full Manager/Client/Chrome/negative suite, tests for 6/12, 20/28, >64 processor groups, restricted/unknown hosts; manual validation, Auto/unset, Max resolution, exact launch env, legacy migration/no changes, two clients concurrent revisions, two managers distinct topology, CPU & CUDA, desired vs actual, restart and cleanup, no recurring windows. Test no accepted function regression and update feature documentation/REFERENCE-RELEASE-01/CONFIG-UI-PARITY-01. Exact Windows CI and separate owner release GO required. No new standalone checker files yet (FEATURE-REGISTRY-01 remains separate).
5. **Owner benchmark after accepted full release.** One model at a time, identical fresh chat/prompt, context (8192 first), thinking, engine and model, CUDA budget5/chain on/rows1024 only when safe and same across CUDA trials. Compare 2, physical core count, logical maximum, Auto, then intermediate if needed. At least three repeat runs per condition when feasible, distinguish cold start/warm prompt, TTFT and decode tok/s, prompt tokens/output, RAM/VRAM peaks, CPU time and CPU-equivalent utilization, disk bytes/read-write paths and pagefile only if relevant. Report median/range and unknowns, stop/release after every trial. No assumption SSD throughput implies faster decode, no promise 6x improvement. User performs actual live tests after separate GO. Pass only with measured, repeatable evidence, not just UI or process thread count.

**Expected submission:** schema/UI and supported launch values/actual-vs-desired, tests and exact evidence, known limitations, no live changes; full task original archived per №07 when executed. Read-only inventory: HOME i5-12400F 6 physical/12 logical, all four CPU/CUDA review launch.threads=2 (earlier direct readback); WORK DESKTOP-43PAEBO i7-14700KF 20 physical/28 logical, both CPU reviews threads absent/null (engine default, effective unknown), both CUDA threads=2 (fresh Win32_Processor/config readback). Server77 unavailable in DC device list, i9 identity and current thread count UNKNOWN. #127 runner sets OMP_NUM_THREADS/OMP_THREAD_LIMIT/OPENBLAS_NUM_THREADS/MKL_NUM_THREADS for explicit threads and removes them for omitted launch.threads; Colibri c/coli explicitly respects OMP_NUM_THREADS via setdefault on reviewed paths. Actual engine compute team, effective CPU affinity and optimal throughput not measured. Native thread count alone does not equal active compute threads. LOCAL-PLAN-01 25.11.2026 00:36:11+05 helper read PASS SHA256 b215ef9882542d5e38590965b8635b8c8039320eaf87f7626f9c7137c97831ee, archive read PASS SHA256 1071b531a3985ecb08d474651f73cedaf5aeb73cec1108b19daf764848fb4102; COLIBRI MVP1 SUBMITTED, WUA IN_PROGRESS, M1-10 HOLD, no plan write. Local checkout main clean, local and GitHub №07 BLOCK1 free. HOME latest Qwen CUDA READY/unreleased, engine 18001 PID14884, no pending restart; KAT all released. Do not stop/restart it. No config/runtime/source change.



- **NOW 24.11 — FIX-UL-HOME-RELEASE-DRIFT-20261124-001:** technical rollout PASS, owner model acceptance OPEN. OWNER вручную выполняет KAT CPU Start8192→answer→Restart16384/new instance/effective context/status/brain/history→second answer→exact Stop/cleanup по процедуре report. До CPU PASS CUDA не запускать; KAT/Qwen CUDA сейчас `runtime_review_required`, отдельный OWNER decision/GO. БЛОК 1 свободен, NEXT не является новой назначенной TASK.
- **NOW 24.11 — CODEX-UL-CHAT-LIVE-STATUS-20261124-001:** AUTHOR TESTED / REVIEW PENDING, индикатор состояния в «События чата» source/Chrome PASS; GitHub CI и LIVE badge/OWNER GUI NOT RUN. Следующее: owner publication → independent review/CI → отдельный OWNER GO на Client rollout.
- **SUSPENDED / PARTIAL, не закрыта:** `CODEX-UL-MANAGER-UI-PROFILES-20261121-001` по явной смене приоритета владельцем освобождена из БЛОКА 1. Полный дословный оригинал со всеми AMENDMENT и checkpoint сохранён [immutable #117, №07 БЛОК 1](https://github.com/maxrus82gm-svg/local_LLM/blob/07029bd3e4fa3498f124d64ba3ceb7e07afb8abd/Documents/07_%D0%97%D0%B0%D0%B4%D0%B0%D1%87%D0%B8%20Codex.md#L51-L114); №05/09 сохраняют TASK ID, незавершённые native Manager UI, HOME CUDA/profile review, global multi-client assignment, средние/пики telemetry и прочие OPEN. Не объявлять DONE и не возобновлять без назначения. Старый БЛОК 1.1 оставлен неизменным.
- **Порядок владельца:** индикатор → HOME Manager update / CPU+CUDA review → третий Manager рабочий ПК → full multi-host Start/Stop/Restart → совместный WUA LIVE после отдельного GO. Скорость Qwen отдельно.



- **Deferred:** CODEX-UL-LLAMACPP-INTEGRATION-20261121-001; P1 OPEN, не текущий БЛОК 1.


- **NOW 20.11 / CODEX-UL-CLIENT-CHAT-COMPOSER-UX-20261120-001:** local P5 full QA PASS; owner F5 visual acceptance, publish remaining corrections, exact-SHA CI; release/cleanup pending.


- **NOW 20.11 / CODEX-UL-R5-MODEL-CONTROL-UI-LIVE-GATE-20261120-001:** source/Chrome локально проверены; installed Manager `owner_go=false`, `home-rex.control_models=false`, reviews отсутствуют. Owner публикация и новый hosted Windows CI, затем отдельный OWNER GO на full Manager package/cutover, private control config и bounded реальный CPU/CUDA/две LLM, защита Qwen/Valheim. До этого LIVE NOT RUN, RELEASE HOLD. Процедура №13.

- **NOW 18.11 / DOC-UL-R5-CHROME-INDEPENDENT-20261118-001:** Chrome F4/P1 test-harness scoped accepted on owner №64, independent [CI attempt2](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/44321179202/attempts/2) PASS (Manager350/1 SKIP, Client49, Chrome legacy/P0/P1 and negatives). Historic upstream `data:null` root UNKNOWN; real ZIP/backup/server C/D still OPEN, RELEASE HOLD. NEXT separate Manager R5 restage + GO → multiple real LLM → Web Alarm bridge; Electron later.

- **F1a/F1b/F1c/F2 source закрыты:** №56 `d79e7fb0aeabb49c96cbbb643376ab910b4a6cb5`, независимый Windows [run 43599309587 attempt 2](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/43599309587/attempts/2) — Manager `337 total (336 PASS/1 SKIP)`, Client49 PASS, five negative controls/Chrome legacy/P0/P1 PASS, 4 старые RED сохранены и теперь PASS.
- **RELEASE HOLD / NEXT по отдельному OWNER GO:** старый original ZIP и серверное staging 21/21 содержат прежний validator; требуется версия нового release + проверка SHA и безопасное staging (не в этой TASK), независимый physical host preflight, F3 trusted private backup provenance pin, оценка F4 Chrome first-run. C/D `CODEX-UL-MANAGER-R5-SAFE-CUTOVER-20261113-001` не разрешены, Qwen/Valheim не трогать.
- **История/согласование:** №05/07.00/09/13/18 и №00 обновлены одним doc-only №57 в `GPT_2_local`, `main` меняет только владелец. §5.3 publication guard / test protocol продолжают действовать, новых UI изменений нет, OWNER UX NOT REQUIRED.

### БЛОК 4 — НЕЗАВИСИМАЯ ПРОВЕРКА (ТОЛЬКО КООРДИНАТОР)

## 11.12.2026 — DOC-UL-MGUI-04-INDEPENDENT-REVIEW-20261211-001 / CODEX-UL-MGUI-04-20261211-001

**VERDICT: PARTIAL / REVISE — MGUI-04 НЕ ПРИНЯТА.** Авторская сдача и evidence сохранены; независимая проверка не подменяет авторские результаты.

База: main merge 44c064f4e735319ae3d402a83711a43869728ce8, code parent 326a9ad651572f3be7ee49b04d52a7739045b543, document parent 9322076ab04edfbcd71d9cb7a6ec28d6dcf982ae. Merge core CI 48818839405 SUCCESS; code parent Desktop 48756363228 SUCCESS и core 48756362982 SUCCESS. LOCAL-PLAN-01 HOME read exit 0, SHA256 e153cd3519b6f52619485fb08d354f328903baf399337b25b64a22844ccb8954; общий план не менялся.

Самостоятельные targeted baseline tests на HOME: Manager Desktop observation 10/10 PASS; Manager engine telemetry 5/5 PASS; Client telemetry 2/2 PASS. Эти тесты сами по себе не закрывают отрицательные случаи.

**Четыре воспроизведённых замечания:**
1. RF-01: null GPU entry в telemetry.devices вызывает TypeError в Manager Desktop projectManager; Client read_telemetry пропускает null дальше, а browser client.js обращается к g.name.
2. RF-02: два telemetry GPU row с одинаковым device_id принимаются как две записи. Legacy duplicate validation для control.gpu.devices не покрывает telemetry v1.
3. RF-03: per-field fallback в observation.cjs смешивает NVML и WDDM. Synthetic partial sample выдал total 8 GiB из NVML и used/free 6/4 GiB из WDDM.
4. RF-04: test_browser_manager_telemetry.mjs — реальная HOME packaged integration, но отдельный deterministic telemetry browser test отсутствует в обязательных шагах ultra-offline-ci.yml.

Полный независимый повтор packaged two-Manager → Client EXE → Chrome в этом review не выполнялся; авторский evidence сохранён как AUTHOR. Physical multi-GPU, native ARM64, WORK/Server77 — NOT RUN. Studio telemetry projection не входит в MGUI-04 correction; Bridge v1.0.0 не менялся.

Новых временных блокировок не вводилось. №27 остаётся с LEGACY-LIVE-01 и LEGACY-CAPACITY-01 / REMOVE PENDING. Следующий этап MGUI-05A ждёт повторной независимой приёмки MGUI-04.

Корректирующая TASK CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001 подготовлена в БЛОКЕ 1 как OWNER ASSIGNED / HANDOFF READY; CODEX NOT STARTED.

**10.12.2026 — DOC-UL-MGUI-213-INDEPENDENT-20261210-001 / CODEX-UL-MGUI-PACKAGED-CORE-CI-20261210-001 / exact №213 9352182706e67f900211f7a08142d6d53855e5b0.** **INDEPENDENT TECHNICAL PASS / SOURCE+ARTIFACT+WINDOWS CI VERIFIED; OWNER UX / production rollout OPEN.** Исправление CODEX-UL-MGUI-PACKAGED-CORE-CI-20261210-001 принято в проверенном техническом scope; предыдущий CODEX-UL-MGUI-03B2-03C-20261210-001 сохраняет исходный AUTHOR REAL PASS и FAIL Desktop №212, устранённый в №213. Полный самостоятельный REAL lifecycle с Colibri/Client и запуск генерации координатором NOT RUN; нативный ARM64 NOT RUN, doctor в авторских последних двух REAL циклах ERROR по RAM, не считать модель готовой к inference. Старый Chrome startup/first fragment OPEN; новые Chrome checks PASS, первопричины исторической нестабильности не закрыты. Новая TASK не назначена. OWNER UX следующим этапом; MGUI-04 после решения владельца.

59/59 package raw, 8/8 changed,158/158 deps,9/9 docs, both ZIP exact, prior package unchanged; [Desktop](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/48617130424) SUCCESS: old №212 false owner mismatch exit1 line59 → new native profile PASS on elevated runner, 13/13, worker recovery PASS; [core](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/48617130504) SUCCESS, Manager490+1 SKIP, Client117+1 SKIP, Chrome5/5. HOME independent 149/149 distribution and nine groups (atomic write/reopen/lock, CREATE_NEW no overwrite, hardlink deny, six binary ACL) PASS exit0. Historical actual SID UNKNOWN; full independent REAL/OWNER UX NOT RUN. №05/09/25/18 evidence; №27 pending two entries. BLOCK1 FREE; archive unchanged.

**25.11.2026 — FIX-UL-HOME-RELEASE-DRIFT-20261124-001 / independent installed readback + OWNER CPU UX acceptance.** OWNER сообщает, что самостоятельно проверил HOME CPU в нескольких сценариях: Restart/изменение контекста, молния, индикатор мозга и освобождение памяти работают правильно. OWNER CPU/UX PASS (устный отчёт); точные instance IDs, токены, размеры памяти, трасса I/O и полный повтор lifecycle координатором NOT RUN. Независимая проверка до OWNER trial: Manager PID22224/18443; 21 payload exact #127, отдельный Manage-ManagerTask.ps1 совпадает после CRLF normalization; Client PID35376/50158, 17 source files LF-normalized exact #127 (не raw byte exact), SQLite quick_check ok, 5 STOPPED/0 unreleased, restart_jobs exists/0 rows, 8016/18001/18002 listeners absent, backup MANIFEST SHA256 exact 6bb4e0dd70f9eab2c884b0a8a8b689a0c6ef4646d1293db61230a6c4cd4603b1. Авторские 442/84 tests totals incl. 1 skip each, four Chrome PASS; full independent rerun NOT RUN. Main #136 published author report; #127→#136 docs-only. HOME release drift fixed / OWNER CPU accepted, CUDA remains separate runtime_review_required / NOT RUN. No new launch/stop or config change by coordinator. LOCAL-PLAN-01 25.11.2026 00:07:08+05: helper read PASS, SHA256 e104b9d12d5775374e556d38ad9addb8335ab080b92660a60cde83b206a6f30f; archive read PASS SHA256 1071b531a3985ecb08d474651f73cedaf5aeb73cec1108b19daf764848fb4102. COLIBRI MVP1 SUBMITTED / WUA IN_PROGRESS; M1-10 HOLD; no plan write. Canonical procedure №18 DEPLOYMENT-01. CUDA / full independent lifecycle / exact client raw manifest / disk I/O NOT RUN; no new assignment, no rotation, no source changes.


**24.11.2026 — DOC-UL-COORDINATOR-RESUME-20261124-001:** owner #119 `1b4e31b32687ffd06ed2228aa229df18d2179bd6` report/diff + exact hosted CI verified, OWNER GUI PASS reported by owner. Manager 436 PASS+1 SKIP, Client 83 PASS+1 SKIP, Chrome control/legacy/P0/independent PASS; P1 DOM deadline second chat FAIL, cause unknown. **INDEPENDENT PARTIAL / CI FAIL**, no LIVE repeat. Coordinator resumes implementation; Codex paused, BLOCK1 free, BLOCK1.1 unchanged. Next FIX-UL-CHAT-STATUS-P1-20261124-001; preserve original report. №05/06/09/13/18.


**20.11.2026 - CODEX-UL-CLIENT-CHAT-COMPOSER-UX-20261120-001:** coordinator reviewed owner commit 85 and resumed P5; corrected model-label collisions and pending Manager submit/draft guards; 58 Python tests, 6 JS syntax checks and 4 Chrome regressions PASS. Local running Client HTML/CSS/JS byte match. Own corrections self-tested, not independent acceptance; user UX and final hosted CI NOT RUN. No production/Manager changes. Verdict: LOCAL SOURCE QA PASS / REVIEW PENDING / OWNER UX PENDING.


**19.11.2026 — DOC-UL-R5-INDEPENDENT-LIVE-PARTIAL-CLOSEOUT-20261119-001 — independent R5 final acceptance.**

**Проверка координатора 19.11.2026, 08:31 +05:** самостоятельно прочитана реальная Windows Scheduled Task `UltraLLM_Manager_LIVE` на `DESKTOP-KT4G5SM`: Running, Manager R5 PID `342152`, listener `192.168.0.77:8443` принадлежит ему, запущен из `C:\Server\Ultra_LLM\Manager_Live`; SHA256 установленного `live_manager.py` = `7dee682ad4fa5cf692a637d3b3a334b74a67dd5707273f9183a095a58e5a406e`. Удержанный прежний Manager SHA256 `e15ef6ccea34fc4a6d7ba2afc2a4a37d6739d9b48884dcd99d0a9baa4584da51`. Qwen gateway/engine PIDs `138268/139516`, Valheim PID `248800`, UDP `2456/2457` сохранялись. Только READ-ONLY, никаких серверных изменений координатором.
**Client independently:** PID `35708`, listener `127.0.0.1:61761`, `/api/status`: manager `online`, `LIVE_HOST`, schema `ultra.manager.live.v1`, streaming/reasoning_events=true, 3 slots.
**Собственные offline QA:** authorization `40/40 PASS` в PS 7.6.9, Stop/WaitFree `31/31 PASS` в PS 7.6.9 и `31/31 PASS` в Windows PS 5.1; **102/102 PASS**. Это не hosted CI и не повторный LIVE cutover.
**S6 по авторскому evidence:** реальная Qwen через Chrome→изолированный Web Client→Manager R5→Colibri: 15 completion tokens / 15 fragments, Chrome TTFT `9057.1 ms`, Colibri first fragment `8601.04 ms`, cancel/reasoning/history-reload PASS. Сам координатор реальную генерацию повторно НЕ запускал. `control_models=false`: новые CPU/CUDA instances, две независимые LLM, parallel chats и stop-one **NOT RUN**. 
**Технический caveat:** первый launcher после удачного switch дал `FAIL:wire_invariants` из-за HTTP 403 `source_not_permitted` вместо ожидавшегося 401. Подтверждённый LIVE read-back показал работающий R5, rollback не выполнялся. Postflight фиксы HTTP/часов recovery прошли 12/12 offline только по авторскому QA, LIVE повторно не проверялись. 
**Документы:** опубликованный owner №77 `cc961accd2907439d015c24af1f9831045cd3cec` менял №07/№13/README. Полный оригинал TASK с amendment №76 дословно перенесён в БЛОК1.1; БЛОК1 свободен. Авторский локальный `Test/CODEX-UL-R5-RELEASE-ROLLOUT-20261118-001/s5-autonomous-review/` проигнорирован Git, координатор прочитал его напрямую; доказательства НЕ опубликованы в Git. Исходный ZIP SHA256 `9759b25689776f3e05698c4e821de71d130712ab17fe2ea2c1610bb854690b17`.
**VERDICT:** `S5 LIVE PASS (INDEPENDENT HOST CHECK) / S6 PARTIAL (real Qwen evidence; multi-model NOT RUN) / S7 ARCHIVE ACCEPTED / TASK CLOSED AS PARTIAL`. HOLD для самого Manager R5 снят, модельные control-разрешения не включались и не подразумеваются.

---


**18.11.2026 — DOC-UL-R5-CHROME-INDEPENDENT-20261118-001: independent review `CODEX-UL-R5-CHROME-STABILITY-20261117-001`.** Owner №63 `7a3f7355` introduced synthetic FIFO fault misdelivery, P1 [run 44309630442 FAIL](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/44309630442); owner №64 `1fa6ea9bbfcc` repairs only offline fixture/P1 and append-only README with addressed probe/409 replay. Coordinator reviewed exact diff and personally reran [CI attempt2](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/44321179202/attempts/2) on same SHA: first/second CI PASS, Manager 351=350 PASS/1 SKIP, Client 49 PASS, Chrome legacy/P0/P1/5 negatives PASS. **OFFLINE SOURCE ACCEPTED / INDEPENDENT WINDOWS CI PASS / REAL NOT RUN / RELEASE HOLD**. Original P1 upstream transient reason UNKNOWN; original F4 delay unproven; no product/GUI changes, OWNER UX NOT REQUIRED. No live Manager/Client or SAFE-CUTOVER GO. БЛОК1 свободен, 1.1 original preserved.


**15.11.2026 — F3 independent source+CI review:** опубликован владельцем `main` №59 `e8f001cb` с четырьмя файлами (`backup_provenance.py`, +14 F3 methods в `test_gate2_hardening.py`, README append-only, локальная ротация №07). Полный оригинал F3+OWNER AMENDMENT сохранён 1.1, БЛОК1 свободен. Verifier принимает explicit trusted SHA raw manifest, проверяет файлы/size/hash, tree inventory, task XML, links/reparse/junctions/hardlinks и observed races. Joint substitution backup+manifest: legacy PASS, new `trusted_manifest_mismatch`. ChatGPT самостоятельно вызвал Windows CI rerun job `132561640722` → `132562679546`, [attempt2](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/43632378345/attempts/2) `completed/success`: Manager351=350 PASS/1 SKIP, Client49 PASS, Chrome/controls PASS. Локальные Test evidence напрямую не читались (Desktop Commander offline), собственных новых методов reviewer не добавлял. **TECHNICAL OFFLINE SOURCE PASS / CI WINDOWS PASS / REAL BACKUP NOT RUN / INITIAL AUTHENTICITY NOT PROVEN / USER UX NOT REQUIRED / RELEASE HOLD**. F4, ZIP/re-stage, физический server/SAFE-CUTOVER C/D OPEN.


**14.11.2026 — независимая приёмка `CODEX-UL-R5-GATE2-REGRESSION-FIX-20261114-001` (№56):** лично проверены Git diff №55→№56 и точный whitelist 5/5 файлов (никакого `.obsidian/**`), source `stage_b_complete_readonly.py` и `manager_release.py` по F1a/F1b/F1c/F2, тесты, README append-only. Все четыре оригинальные regression test methods **дословно равны №54**, без `skip`/`expectedFailure`; новые positive/negative и Python `-O` checks присутствуют. Авторский hosted [CI run 43599309587 attempt 1](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/43599309587) PASS. **Координатор лично инициировал повтор GitHub Actions job `132460435835` → новый job `132547140934`, [attempt 2](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/43599309587/attempts/2) на том же SHA `d79e7fb0aeabb49c96cbbb643376ab910b4a6cb5` — `completed/success`, `Ran 337 tests OK (skipped=1)`, Client `Ran 49 tests`, negative controls, Chrome legacy/P0/P1 PASS, failure/error 0.** Отдельного собственного нового test-файла не добавлялось; независимый повторяет уже опубликованные suites на новом hosted runner. Вердикт: `AUTHOR QA READY / INDEPENDENT TECHNICAL PASS (SOURCE SCOPE) / CI WINDOWS PASS (ATTEMPT 2) / REAL APPLICATION NOT RUN / USER UX NOT REQUIRED / SOURCE TASK CLOSED / RELEASE HOLD`. **Релизный ZIP оригинал проверен автором локально, hosted exact ZIP NOT RUN; сервер/стадии C/D запрещены и не проверялись.** F3/F4 и rebuild/re-stage отдельно OPEN.

**14.11.2026 — `CODEX-UL-R5-CI-GATE2-HARDEN-20261114-001`: независимая инженерная приёмка PARTIAL.** Прочитаны код и настоящий GitHub-hosted Windows CI `43581579523` на №54 `f324513cac5a270ac620acdf2466c0f27efb6593`: 330 Manager (325 PASS, 4 FAIL, 1 SKIP), 49 Client PASS, Chrome legacy/P0/P1 и 5 negative controls PASS. Подтверждены F1a listener PID mismatch, F1b truthy `'false'`, F1c чужая 403 reason, F2 `__import__('qa_unavailable_dependency')` в корректном synthetic manifest. Это **INDEPENDENT CODE + CI LOG REVIEW CONFIRMED / CI WINDOWS FAIL / TECHNICAL PARTIAL / OWN FRESH TEST RUN NOT RUN / LIVE NOT RUN / RELEASE HOLD**. Авторский exact ZIP SHA+21 PASS, hosted exact ZIP NOT RUN. `main` №54 уже содержит единственную test-публикацию, но среди шести файлов был вне scope `Documents/.obsidian/workspace.json` (ранее изменён, входил также в №48–51); точный инициатор staging неизвестен. Ротация в БЛОК 1.1 не равна PRODUCT PASS. Новая `CODEX-UL-R5-GATE2-REGRESSION-FIX-20261114-001` ожидает старта владельцем.

**14.11.2026 — CODEX-UL-MANAGER-R5-SAFE-CUTOVER-20261113-001, checkpoint B:** независимый code/evidence review авторских pre/post 24/24, SHA, TLS/ACL/backup/staging, защищённых Manager/Qwen/Valheim: `EVIDENCE REVIEW PASS / OWN PHYSICAL SERVER RERUN NOT RUN`. Самостоятельно изучен Windows Actions run `43572399891` (№52: 311 Manager, 1 SKIP; 49 Client; Chrome SOURCE P0/P1 PASS). Это **CI WINDOWS SOURCE PASS**, не LIVE cutover/rollback/real Qwen; этап C/D не разрешён. Ротация в БЛОК 1.1 не закрывает SAFE-CUTOVER. Новая `CODEX-UL-R5-CI-GATE2-HARDEN-20261114-001` пока **AWAITING OWNER START**, её тесты ещё NOT RUN.

**13.11.2026 — CODEX-UL-MANAGER-R5-COMPAT-RELEASE-20261113-001: INDEPENDENT CODE/EVIDENCE REVIEW PASS / OWN WINDOWS+ZIP RERUN NOT RUN / LIVE DEPLOY NOT RUN.** Координатор независимо прочитал `main` `b484bd67f4ff6506390860efd87731cced328cad`, `Manager_Ultra_LLM/manager_release.py` (21 член/allowlist/sha/depcheck, отказ от path traversal, symlink, injected/private files, staging только в новый каталог), `test_manager_release.py`, `Documents/Reports/CODEX-UL-MANAGER-R5-COMPAT-RELEASE-20261113-001/{qa.json,qa_regression.json,acceptance.json,rollback_qa.json,release_manifest.json}`, README и рабочую Git-историю. По авторским evidence: Manager 310 PASS+1 SKIP, Client 49 PASS, Chrome legacy/P0/P1 PASS, rollback 66/2 PASS. Первые QA ошибки synthetic config и отсутствующего VBS в тестовой копии сохранены в `qa.json`, повторные тесты прошли в `qa_regression.json`. **Повторный прогон координатора и байтовая SHA ZIP НЕ ВЫПОЛНЕНЫ**: Desktop Commander после начального чтения локальных отчётов перестал отвечать; новый hosted CI также NOT RUN. Реальный LIVE Manager/API/TLS/LLM/rollback NOT RUN. Verdict касается подготовленного SOURCE кандидата, **не** самостоятельной runtime-проверки и не разрешает серверные изменения. `main` уже содержит код/evidence `b484bd6`; не создавать дублирующий Codex-коммит. Независимый runner и SERVER OWNER GO — отдельные открытые этапы, см. №05/09/13/18 §18.30.



**13.11.2026 — CODEX-UL-ROOT-CLIENT-MIGRATION-20261112-001: INDEPENDENT EVIDENCE REVIEW PASS / HOST NOT RE-RUN.** Прочитаны `main` №45 `71462bd` и `Documents/Reports/CODEX-UL-ROOT-CLIENT-MIGRATION-20261112-001/` (report, Stage D JSON preflight/transaction/rollback/lifecycle/UI/integrity). Подтверждены согласованные 73/73 SHA в `M:\GitHub\local_LLM\Production\Client`, одно переключение ярлыка, Chrome/Manager ONLINE, 34 сообщения и SHA профиля без изменений, однократный процесс и exit 0; старые пути и backups сохранены, сервер не менялся. Домашний ПК в Desktop Commander OFFLINE: независимый запуск на нём NOT RUN. `AUTHOR LIVE PASS` не является повторной runtime-проверкой ChatGPT. Область приёмки — миграция Client; server streaming/dynamic slots/CPU-CUDA/вторая LLM, второй ПК и privacy cleanup OPEN. Итоговый Codex-коммит №45 уже есть в `main`, координатор оформляет отдельный документный №46 в `GPT_2_local`. См. №05/09/13/18 §18.29.

**CI UPDATE 12.11.2026:** Windows hosted GitHub Actions run 43173172619 SUCCESS; независимые P0+P1 Chrome SOURCE mocks PASS (включая two same-model CPU, two same-model CUDA, STOP one preserves other), Client 49/49 и JS/Python syntax PASS. С учетом ранее независимого Windows Manager 302/302: **P0/P1 SOURCE OFFLINE PASS**, но **PRODUCT LIVE NOT RUN**. Full Manager suite в hosted CI NOT RUN из-за S: fixture. https://github.com/maxrus82gm-svg/local_LLM/actions/runs/43173172619 . Не разрешает самовольную установку или runtime START/STOP.



**12.11.2026, CODEX-UL-STREAM-SLOTS-20261112-001: P0 SOURCE OFFLINE PASS / P1 SOURCE PARTIAL / LIVE NOT RUN.** Прочитаны SOURCE commit 9900ccd, отчёт и evidence. На DESKTOP-SC96D3U независимо из этого HEAD: Manager verify_offline.ps1 **302/302 PASS**; Client unittest **49/49 PASS**; Chrome test_browser_stream_source.mjs **PASS** (SOURCE Client → TLS Manager → fake Colibri, первый фрагмент до DONE, reasoning отдельно, сохранение); node --check client.js **PASS**, общий exit 0. Для P1 Chrome только авторские mock evidence. Реальный GPU/KAT/Colibri/START/STOP и LIVE latency НЕ проверены. Никакого PROD PASS/OWNER GO из этого вердикта не следует.

Исторические старые БЛОКИ 2–4 сохранены дословно в №09, чтобы не терять прежние независимые проверки.







## 4. Отчёт исполнителя — минимальная форма

```text
TASK ID:
RESULT: RESULT READY / PARTIAL / BLOCKED / DRAFT
DONE: что фактически получилось
CHANGED: точные изменённые файлы
DIFF: краткая суть изменений / адрес diff
TESTS: PASS / FAIL / SKIP / NOT RUN + evidence
PROBLEMS: ошибки, ограничения и неподтверждённое
QUESTIONS: блокирующие вопросы, если остались
DOC IMPACT: что требуется обновить в документации
REPORT: постоянный проверяемый путь
NEXT: предложение, не новая назначенная TASK
```

**Правило передачи между чатами:** живое состояние и подтверждённые NEXT сохраняет ChatGPT в `13_Тактический_контекст.md` после каждого результата или значимого решения; переписка и память исполнителя не являются постоянным архивом.
