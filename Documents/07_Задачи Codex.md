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

# CODEX-UL-MGUI-TRAY-20261214-001

**14.12.2026 · Codex / Astra · ПОДГОТОВЛЕНО, НЕ ЗАПУЩЕНО.** Владелец поставил системный трей на первое место. Начать после принятия постановки в main, сверки координатором и передачи владельцем. Цель — по ярлыку на HOME открыть Нейрополис Manager, скрыть окно и вернуть его через значок у часов либо тем же ярлыком. Пользователю не нужен диспетчер задач.

**База.** maxrus82gm-svg/local_LLM, HOME x64, M:\GitHub\local_LLM. На подготовке main №221 45208793e0dcc5859f85da2f76b2e2c40b2a592e, GPT_2_local №222 444438fd0f541bae606f7d18ad3ec943c20f05eb. Разница только в документах. На входе записать фактический HEAD принятой постановки, проверить родство, локальный diff и версии зависимостей. Не затирать чужие изменения. Прежний БЛОК 1.1 сохраняет оригинал CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001, архив №219 и №220 указан в №05/09.

BLOCK-READ: 444438fd0f541bae606f7d18ad3ec943c20f05eb / №27 blob 4c0524ef78029ac439837665d91bc3fe6aca3b2c / LEGACY-LIVE-01 и LEGACY-CAPACITY-01 REMOVE PENDING. №000 §5.1.4 и №27 прочитаны. PLAN_READ 2026-12-14T23:32:54+05:00 · SHA-256 e153cd3519b6f52619485fb08d354f328903baf399337b25b64a22844ccb8954. Архив №34.1.1 прочитан, SHA-256 1071b531a3985ecb08d474651f73cedaf5aeb73cec1108b19daf764848fb4102. Обе стороны MVP1 IN_PROGRESS, влияние на общий план отсутствует. На входе и перед сдачей заново прочитать §5.1.4 и №27 на своём HEAD и записать результат.

### Что прочитать

- AGENTS.md, Documents/00_Старт.md, №000 (Workspace, Git, ротация, тесты, передача доказательств), №13 NOW, №07 правила и блоки 1, 1.1, 4, №24, №26 полностью и №26.1. В №03 и №18 сверить разделение ядра и оболочки, профили, штатное закрытие и упаковку. В №25 сверить записи по ярлыкам, MGUI-RESIZE-AND-ZOOM, проверкам рабочего процесса и ядра. Сопоставить их с ID в Test-Desktop.ps1.
- Manager_Ultra_LLM/Desktop/ (далее Desktop) — main.cjs, window.cjs, core-worker.cjs, preload.cjs, core/desktop_host.py, ui/, package.json, Build-Desktop.ps1, Create-DesktopShortcut.ps1, Install-Shortcut.cmd, Test-Desktop.ps1 и qa/. Сверить Dev_Test_manager_client/README.md и .github/workflows/manager-desktop-offline.yml. В main.cjs сейчас последнее окно завершает приложение, second-instance не показывает скрытое окно. В Test-Desktop.ps1 функция Start-Checked после CloseMainWindow ждёт выхода процесса за 15 секунд. Это прежнее ожидаемое поведение, его надо изменить вместе с тестом.

### Что сделать

1. В основном процессе Electron создать один штатный Tray с фирменной иконкой на экземпляр оболочки данного профиля. Первый запуск существующего приложения через .lnk показывает «Обзор» и создаёт значок. Сохранить мастер первого запуска. Никакого автоматического запуска ядра или модели. Подсказка и меню на русском отличают работающую оболочку от состояния её собственного ядра. Показывать только подтверждённое состояние, при отсутствии связи или настройки честно сообщать об этом. Не выдавать статус HOME из Client за статус ядра профиля.
2. Кнопки «Свернуть», крестик и обычное закрытие окна скрывают его в трей, убирают с панели задач и сохраняют страницу, несохранённый ввод и состояние окна. Двойной щелчок по значку, пункт «Открыть» и повторный запуск того же ярлыка возвращают одно существующее окно на экран и передают ему фокус. Для уже видимого окна — активация. Не создавать дублей окна, значка, обработчиков, опроса и ядра, включая быстрые повторные действия при старте.
3. Правая кнопка — «Открыть», «Скрыть» и «Выйти из оболочки». Выход явно завершает оболочку и её вспомогательный процесс, убирает значок и сохраняет независимо запущенное ядро. При работающем ядре объяснить пользователю, что оно останется работать. Штатная отдельная команда остановки ядра остаётся в «Обзоре». После выхода ярлык снова запускает оболочку. Не мешать завершению сеанса Windows. При отказе трея сохранить доступ к окну и выходу, проверить восстановление значка после возврата Проводника. Не перезапускать Проводник пользователя.
4. Штатная переносная поставка и прямой запуск .lnk без консоли. Не менять AppUserModelID и пути профиля без обоснования. Не вводить автозагрузку, Setup, MSI, отдельную программу запуска или обновления. Не менять Client, Bridge, рабочее ядро и его права. Сохранить изоляцию Electron и проверку IPC. Никаких циклических запусков PowerShell/CMD или постоянного перехвата фокуса.

### Где работать

Только локальный проект на HOME. Разрешена реализация в Desktop/main.cjs, window.cjs, при необходимости отдельный модуль трея и его включение в Build-Desktop.ps1, относящиеся к окну подсказки ui/, Test-Desktop.ps1 и qa/. Сохранять штатную точку входа, правила ярлыка и проверки целостности. При необходимости подключить новые проверки к действующему настольному запуску тестов без ослабления CI. №25 — фактические селекторы и результаты автора. №07 — сдача и ротация по №000, БЛОК 4 у координатора.

Сборки, профили, кэши, тестовые .lnk и доказательства — в Test/CODEX-UL-MGUI-TRAY-20261214-001/, проверять пути и reparse points. Разрешён только собственный изолированный экземпляр для QA, без генерации и рабочих профилей. Не трогать действующий ярлык на рабочем столе и его исходную сборку, задачу UltraLLM_Manager_LIVE, профили, процессы и модели владельца, WORK, Server77, реестр и настройки Windows. Никаких Git write, внешней публикации, установки и переключения HOME. Передать точный путь к проверенной новой сборке и тестовому ярлыку. Дать способ перевести существующий ярлык на новую версию после её проверки.

### Как проверить и сдать

- Сначала зафиксировать исходное поведение. Автоматизировать создание, скрытие, возврат, повторный запуск, штатный выход, повторный старт, гонки и отказ трея. На том же окне проверить сохранность ввода, отсутствие дублей и отсутствие команд start/stop/restart ядру при операциях с окном. Негативные контроли должны обнаруживать исчезновение процесса при крестике, невидимое окно после повторного запуска, дубликат и зависание после явного выхода.
- На настоящем x64 HOME собрать Build-Desktop.ps1 и проверить неизменённый ZIP, прямой запуск и настоящий .lnk из изолированного каталога. Обновить проверки MGUI-PACKAGED-EXE и MGUI-SHORTCUT-LAUNCH. После закрытия требовать живой процесс и скрытое окно, после восстановления тот же PID основного процесса, после явного выхода — штатное завершение. Не подменять выход принудительным завершением и не добавлять в продукт тестовый обход. Проверить серию минимум из 10 циклов, быстрый повтор, развёрнутое окно и возврат из трея без второго основного процесса оболочки. Указать, где проверена физическая кнопка мыши и где только событие. При недоступном системном трее указать NOT RUN и оставить ручную проверку владельцу.
- Сохранить все обязательные проверки Test-Desktop.ps1, qa/Test-UiResultGate.ps1, Node Desktop, worker-recovery, test_packaged_core.py, прежние негативные проверки ссылок, узкое меню и масштаб. Проверить сохранность собственного тестового ядра при скрытии и выходе, повторное подключение из того же профиля и отдельную штатную остановку только этого тестового ядра в конце. Разделять штатный ZIP, подменяемый стенд qa.cjs и реальную проверку. Проверить отсутствие фоновых окон и утечек. Зафиксировать точные SHA, тестовые зависимости, команды, коды завершения, первый отказ и все повторы.
- Сдача DONE / CHANGED / DIFF / PROBLEMS / QUESTIONS, DOC IMPACT, OPEN/NEXT. В _transfer/Codex/CODEX-UL-MGUI-TRAY-20261214-001/ передать очищенные от личных данных отчёт, команды, результаты, исходные версии, патч, снимки и manifest.json с размером и SHA-256 каждого файла кроме самого манифеста. Его хеш указать отдельно. Сборку и приватные данные в Git не включать. Прежний оригинал №07 сохранить по постоянному адресу №05/09 до ротации. Итог SUBMITTED / REVIEW PENDING либо PARTIAL с причиной. Владелец публикует, координатор отдельно проверяет Windows Core и Desktop, затем пользователь принимает работу с треем на HOME.

### БЛОК 1.1 — ПОСЛЕДНЯЯ СДАННАЯ ЗАДАЧА (ДОСЛОВНЫЙ ОРИГИНАЛ)

**13.12.2026 · SUBMITTED / REVIEW PENDING.** На HOME x64 исходный отказ воспроизведён. После исправления только QA три раза подряд прошли 10/10 Electron и 10/10 проверок упаковки. Варианты порядка событий и отказы — 13/13 ожидаемых исходов. [Пакет исполнителя](../_transfer/Codex/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001/README.md). BLOCK-READ на №219, оба ID из №27 REMOVE PENDING. Статус подготовки ниже относится к исходной выдаче. Прежняя постановка [CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001](https://github.com/maxrus82gm-svg/local_LLM/blob/651a809e75e41bea10670e12f309e4ad623c4b43/Documents/07_%D0%97%D0%B0%D0%B4%D0%B0%D1%87%D0%B8%20Codex.md#L71-L237) закреплена в №05/09.

# CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001

**12.12.2026 · Codex / Astra · ПОДГОТОВЛЕНО, НЕ ЗАПУЩЕНО.** Начать только после принятия документации в main, сверки координатором и передачи владельцем. Цель — сделать проверку MGUI-RESIZE-AND-ZOOM воспроизводимой на HOME x64 и сохранить чувствительность к реальным дефектам меню.

**База.** maxrus82gm-svg/local_LLM, исходники №218 651a809e75e41bea10670e12f309e4ad623c4b43. Рабочий каталог HOME M:\GitHub\local_LLM. Перед работой сверить фактический HEAD после merge, родство, локальные изменения, версии и хеши. Допустима последующая документация. При пересечении с чужими правками сохранить их, сообщить точный конфликт. Локальные изменения №07 сверять по содержимому, не перезаписывать чужую задачу.

**BLOCK-READ:** 651a809e75e41bea10670e12f309e4ad623c4b43 / №27 blob 4c0524ef78029ac439837665d91bc3fe6aca3b2c / LEGACY-LIVE-01, LEGACY-CAPACITY-01 REMOVE PENDING. На входе и перед сдачей перечитать №000 §5.1.4 и №27 на фактическом HEAD, записать результат. PLAN_READ координатора 2026-12-12T16:15:39+05:00, SHA256 e153cd3519b6f52619485fb08d354f328903baf399337b25b64a22844ccb8954, архив проверен. Обе стороны MVP1 IN_PROGRESS. Задача не меняет границу WUA → Client Bridge v1.0.0 → Manager.

### Что прочитать

- AGENTS.md, Documents/00_Старт.md, №000 (Workspace, Git, ротация, TEST-FULL-CYCLE-01, TEST-REGISTRY-01, TEST-EVIDENCE-EXCHANGE-01), №13 NOW, №07 БЛОКИ 1, 1.1 и 4, №18 раздел о resize, №24, №25 MGUI-UI-RESULT-GATE и MGUI04-RF-REGRESSION, №26 полностью, №26.1 и №27.
- В Manager_Ultra_LLM/Desktop изучить qa/runner.cjs, ui/manager.js, ui/manager.css, Test-Desktop.ps1, qa/Test-UiResultGate.ps1, Build-Desktop.ps1. Сверить условия .github/workflows/manager-desktop-offline.yml.
- В _transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ прочитать README.md, manifest.json, commands.json, WorkEvidence/resize-{base,candidate}.json, uiFinal-ui.json, ui{2,3,4}-ui.json и proposed{1,2,3}-ui.json в WorkEvidence. tools/resize-proposal.diff — проверяемая гипотеза. Сохранить исходные FAIL.

### Работа и границы

1. Разобрать порядок zoom → resize → matchMedia.change → клик → aria-expanded. До клика одного совпадения narrow и закрытого меню оказалось недостаточно. Подтвердить причину на исходном runner и отличить ошибку теста от возможного дефекта приложения. Если воспроизводится потеря штатного клика при устойчивой раскладке, приложить пример и оформить отдельный OPEN.
2. Стабилизировать только тест в Manager_Ultra_LLM/Desktop/qa/runner.cjs. Выбрать доказуемое условие готовности узкой раскладки, проверить вариант двух последовательных кадров. Сохранить исходный предел 1000 мс, явный отказ при неготовности и очистку таймеров/подписок. После одного клика проверить устойчивое открытие и закрытие при переходе в раздел моделей. Не увеличивать тайм-ауты, не повторять клик или упавший тест до успеха, не скрывать позднее закрытие.
3. Постоянную проверку разместить в существующем сценарии runner, отдельные эксперименты — в каталоге задачи. Штатный Test-Desktop.ps1 копирует runner.cjs как qa.cjs только в испытательную копию. Проверить совпадение хешей и отсутствие qa.cjs в ZIP. Штатные 10 ID, проверки переполнения и масштабов, критерии Test-Desktop.ps1 и CI сохранить. Обосновать решение и влияние на длительность. Рабочий UI, ядро, Client, Bridge, WEB, workflow, настройки и защиту не менять.
4. Только изолированная локальная QA на HOME. Писать также в Test/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001/ и _transfer/Codex/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001/ внутри проверенного Workspace. Профили, кэши, временные файлы и сборки изолировать. Использовать имеющиеся проверенные компоненты. Никаких Git write, внешней публикации, скрытых установок, запуска LLM, изменения рабочих установок или остановки чужих процессов. При нехватке компонентов указать конкретный NOT RUN.

### Доказательства и сдача

- RED на базе или точное воспроизведение порядка событий из исходной трассы. GREEN для обоих порядков, позднего перехода и повторного изменения ширины. Негативные контроли обязаны обнаружить отсутствие готовности, сломанный клик и самопроизвольное закрытие после клика. Испытать границу 760 px и возврат из zoom 2. Сохранить фактические времена событий, состояние после клика и причины каждого отказа.
- Проверить исходный состав и хеши. Собрать x64 штатным Build-Desktop.ps1, прогнать Test-Desktop.ps1 на одном неизменном комплекте минимум три раза подряд с отдельными каталогами evidence и всеми 10 ID в каждом прогоне. Зафиксировать и неуспешные попытки. Повторить qa/Test-UiResultGate.ps1, тесты Node Desktop и применимые проверки упаковки. Отделить запуск ZIP от тестового Electron-окна. Новый runner должен попасть именно в испытанную копию. Не выдавать локальные результаты за hosted CI.
- Передать DONE / CHANGED / DIFF / PROBLEMS / QUESTIONS, точные SHA, RED/GREEN, команды, exit codes, все результаты, SKIP/NOT RUN, безопасные логи, diff, source.json и manifest.json с размером и SHA-256 каждого файла пакета кроме самого manifest. Сообщить его SHA-256 отдельно. №25 — только добавить фактически проверенные селекторы. №07 — штатная сдача и ротация по №000 с сохранением прежнего оригинала по адресу №05/09, БЛОК 4 оставляет за собой координатор.
- Результат исполнителя — SUBMITTED / REVIEW PENDING или PARTIAL с причиной. Владелец публикует. Координатор проверяет Core и Desktop на опубликованном SHA, затем выносит отдельный вердикт. MGUI-05A, выпуск и перенос установок сюда не входят.

### БЛОК 2 — ПОСЛЕДНИЕ ПЯТЬ ЗАДАЧ (КОРОТКИЙ ИНДЕКС)

- **CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001 · 13.12.** №220 TECHNICAL PASS. HOME x64, три полных прохода одного ZIP. Windows Core и Desktop SUCCESS. БЛОКИ 1.1 и 4, №25.
- **CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001 · 12.12.** RF-01…04 TECHNICAL PASS. Общий статус PARTIAL. Оригинал в №218, строки 71–237, итоги в №09/25.
- **CODEX-UL-MGUI-04-20261211-001 · 11.12.** Первичная проверка REVISE. Последующая коррекция принята по четырём замечаниям. Оригинал с AMENDMENT 01 в №218, №09.
- **CODEX-UL-MGUI-PACKAGED-CORE-CI-20261210-001 · 10.12.** Исправление №213 принято технически. Core и Desktop SUCCESS. №09/25.
- **CODEX-UL-MGUI-03B2-03C-20261210-001 · 10.12.** Сдача №212 и исправление №213. Проверка владельцем и полный независимый цикл открыты.

**Дополнительные OPEN вне завершённой пятёрки:** `CODEX-UL-MANAGER-R5-SAFE-CUTOVER-20261113-001` — A/B SUBMITTED, Stage B Gate2, C/D NOT RUN/OWNER GO absent; полная задача и AMENDMENT immutable №54. F3 backup provenance pin; F4 Chrome first-run; versioned R5 release/re-stage после source fixes. Все ранние задачи остаются в №09/immutable Git.

### БЛОК 3 — OPEN / NEXT

**Текущий шаг, 14.12.2026.** В БЛОКЕ 1 подготовлена CODEX-UL-MGUI-TRAY-20261214-001 для Астры. До передачи владельцем CODEX NOT STARTED. В первую очередь — трей и возврат в то же окно. Установщик и обновления отложены. Приёмка MGUI-04 владельцем перенесена на сборку с треем, PARTIAL / RELEASE HOLD. Статус SUBMITTED в 1.1 отражает момент прежней сдачи.

Проверка №213 и hosted CI завершена, см. БЛОК 4. Остаются OWNER UX, полный независимый цикл запуска и остановки, причины прежних тайм-аутов Chrome / первого фрагмента. Далее сохранены отдельные более ранние вопросы.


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

## 13.12.2026 — DOC-UL-MGUI-ELECTRON-RESIZE-REVIEW-20261213-001

**CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001 · TECHNICAL PASS.** [№220](https://github.com/maxrus82gm-svg/local_LLM/commit/51d02beea2822bbf80bc8770e30c42869421fca7) 51d02beea2822bbf80bc8770e30c42869421fca7, [Core 49075566330](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/49075566330) и [Desktop 49075566311](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/49075566311) SUCCESS. Изменился только тестовый runner в программном дереве. Из 104 путей отдельно замечен workspace.json Obsidian с изменением активной вкладки и истории. Рабочий UI, Client и Bridge сохранены.

- [Пакет](https://github.com/maxrus82gm-svg/local_LLM/blob/51d02beea2822bbf80bc8770e30c42869421fca7/_transfer/Codex/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001/README.md) проверен по 100 файлам, исходники и документы 95/95. Оба патча восстановлены на базе №219. Оригинал задания в 1.1 сохранён. Все штатные ID и проверки масштаба остались.
- AUTHOR REAL HOME x64 PASS. Исходный отказ на шестой проверке подтверждён, в отдельной трассе потеря открытия через 11,6 мс. На одном ZIP три подряд 10/10 UI и 10/10 упаковки. Матрица 13/13, все шесть отрицательных случаев обнаружены.
- Координатор подтвердил результаты по логам и отдельно проверил поведение функции в модели Node, 16/16. Наблюдение начинается после возврата click. Ограничение синхронного случая описано в №18. Повтор на физическом HOME координатором NOT RUN. Подробности и сохранённые первичные отказы в №09/25.
- RF-01…RF-04 и стабильность проверки меню технически приняты. OWNER UX PENDING, MGUI-04 PARTIAL, RELEASE HOLD. Новая задача не выдана. LOCAL-PLAN-01 требует повторного чтения на HOME. BLOCK-READ 51d02beea2822bbf80bc8770e30c42869421fca7 / №27 4c0524ef78029ac439837665d91bc3fe6aca3b2c / LEGACY-LIVE-01 и LEGACY-CAPACITY-01 REMOVE PENDING. №000 §5.1.4 проверен. Новых ограничений нет.

## 12.12.2026 — DOC-UL-MGUI-04-REACCEPT-20261212-001 / CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001

**RF-01…RF-04 · TECHNICAL PASS. MGUI-04 · PARTIAL. OWNER UX PENDING. RELEASE HOLD.** Сверены №218 651a809e75e41bea10670e12f309e4ad623c4b43 и программный состав de88dcf8e25255fee638d97c7093d38f0c700a4c. Регрессию уже исправленных RF заново не назначать. Оставшийся предмет отдельной задачи — воспроизводимость проверки меню.

- [Пакет](https://github.com/maxrus82gm-svg/local_LLM/blob/651a809e75e41bea10670e12f309e4ad623c4b43/_transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/README.md) проверен по 126/126 файлам. Проверено 160/160 записей source.json с учётом EOL. Независимое применение патча к 44c064f4 в памяти дало все 10 ожидаемых результатов. Сопоставлены RED/GREEN и шесть групп Chrome, включая восстановление после потери обновлений. Подробный независимый отчёт и ссылки на обе постановки в №09, селекторы в №25.
- Core №218 [48950351827](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/48950351827) и [48950283236](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/48950283236) SUCCESS. Desktop на de88dcf8 [48854470793](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/48854470793) и [48840634605](https://github.com/maxrus82gm-svg/local_LLM/actions/runs/48840634605) SUCCESS. Нативный ARM64, физические multi-GPU и WORK/Server77 NOT RUN.
- Два Manager → Client EXE → Chrome на HOME — авторский PASS на повторе. Проверены сохранённые показания обеих карточек. Личного запуска на HOME координатор не выполнял. Штатный Electron дал три отказа и один PASS. В тестовой копии три PASS с прежними 10 ID. Это не исправление штатного runner. См. №18.
- №27 4c0524ef78029ac439837665d91bc3fe6aca3b2c · LEGACY-LIVE-01 и LEGACY-CAPACITY-01 REMOVE PENDING. Новых запретов нет. До решения по повторной проверке MGUI-04 и решения владельца MGUI-05A не назначена.

**История до повторной приёмки.** Сведения о подготовке задачи и ожидании CI ниже отражают дату соответствующего отчёта.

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
