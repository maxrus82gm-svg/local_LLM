# Ultra LLM Client

> **Актуальные инструкции:** [№18 — техническая документация и обновление HOME](../Documents/18_Техническая_документация.md), [№23 — подключение и настройка Client, Manager и VPN](../Documents/23_Подключение%20и%20настройка%20Client,%20Manager%20и%20VPN.md). HOME использует source-запуск; записи от 11.11.2026 ниже — исторические сведения о прежних portable/source выпусках, не действующий порядок обновления HOME. Не использовать старые пути и не собирать EXE для обычного HOME-обновления. Актуальные процедуры ведутся в утверждённых документах №18 и №23.

## Client Bridge v1 — OFFLINE source candidate (MVP-1)

Canonical API: `../Contracts/ClientBridge/v1/`, pinned v1.0.0 at #107 2d9e7f6fb860fdd53747f4ba75350d15bab27877. Bridge is an opt-in backend of the existing browser Client, not a second application. The normal launch path is unchanged; a new profile is OFF. #171 source candidate adds owner UI «Подключение к Студии», explicit opt-in and protected persisted boolean in the same process. No restart required. Legacy explicit `--enable-bridge` applies only when no saved decision exists. New identity is read-only; existing grants preserved. Use Documents/23 after accepted CI and controlled rollout. M1-10 READ_ONLY and separate GO; no second process, inference, or Manager changes.

Default Windows protected Client profile: `%LOCALAPPDATA%\UltraLLM\Client\`. Explicit --config-dir is supported; WUA must use the same configured profile. The Client writes protected `bridge-discovery.json` after binding its existing loopback port. Descriptor fields: bridge_id, protocol_version, origin (http://127.0.0.1:<port>), credential_ref (fixed relative filename bridge-wua.token), launch_identity. The backend reads this exact descriptor and separate token file under the protected same-user profile; verifies loopback origin, protocol, expected bridge_id and authenticated /bridge/v1/health, refuses redirects and browser/URL secret exposure. Never enumerate LAN or expose Manager credentials. Identity/principal persist across restart, token rotation can preserve principal. Descriptor is removed on clean shutdown; stale descriptor requires authenticated health check, not starting another Client. Health indicates bridge readiness (DEGRADED if a known Manager snapshot fails); query /models for actual available READY targets. Only READY + chat allowed selectable. Manager snapshots are refreshed at admission; final Manager revalidates exact instance. Existing GUI labs remain independent.

For HTTP transport, use bearer and JSON, not GUI CSRF or browser origin. If no verified Manager meta after an ambiguous dispatch error, HTTP JSON 503 with request_id can correspond to journal UNKNOWN: query /requests/{request_id} before any deliberate fresh attempt; never auto-resend. Cancel forwards original mapped Manager ID, only pre-dispatch proven cancellation reports confirmed; upstream cancellation without proven stop is UNKNOWN. SSE done authoritative when present; preserve partial WUA content otherwise. No system/tool roles, no automatic prompt injection or history. Explicit bridge request HTTP body safety limit 9 MiB, plus actual Manager byte/character/context/output policies; no arbitrary token ceiling. Current Manager supplies exact usage counters if present, derived total labelled partial, cache/phase unknown. No synthetic prices or decode speed.

Source checks: `python -B -m unittest discover -v` in Client_Ultra_LLM (optional schema check uses jsonschema and canonical contract present; existing CI may skip optional schema check if dependencies absent; HOME author check did not skip). Use separate protected temporary profile and fake Manager for offline work; never start actual models or alter running Client without explicit GO.


## Независимые чаты

В разделе «Чаты» нажмите «Новый чат», затем выберите Manager, слот и модель. Можно создать несколько чатов с тем же назначением. Выбранную модель можно сменить в существующем чате. История доступна, пока Manager и модель выключены. Кнопка «Открепить окно» открывает копию интерфейса с тем же постоянным chat_id.

«Сообщений истории 0» отправляет только текущую реплику. «Сбросить контекст» сохраняет историю для просмотра и начинает контекст со следующих реплик. «Вернуть полный контекст» снова разрешает использование старых реплик в пределах установленных лимитов. «Очистить переписку» требует подтверждения и позволяет вернуть историю через «Восстановить переписку». «Удалить чат» удаляет переписку и измерения из текущей базы. Рассуждения можно открыть у каждого ответа. Они хранятся в отдельной таблице и исключаются из последующих запросов.

Поток автоматически прокручивается вниз, пока читатель находится около конца. После прокрутки вверх следование можно возобновить кнопкой «К последнему сообщению». Таймер показывает ожидание, генерацию и полное время. После завершения под запросом пользователя и ответом LLM остаётся строка с этими замерами, входными и выходными токенами и скоростью маршрута Colibri при наличии данных. Обе строки показывают замеры одного запроса и сохраняются после перезапуска. При отсутствии usage видна отметка «нет данных».

При первом открытии SQLite v3 связывает реплики с сохранёнными замерами. Для истории v2 связь восстанавливается по однозначному совпадению начала и конца запроса. Если замеры не записывались или связь не удаётся восстановить однозначно, строка реплики показывает «Замеры запроса недоступны». Резервная копия прежней SQLite остаётся в защищённой папке профиля. Используйте защищённый профиль. При старте Client с новым --config-dir ACL создаётся для указанного каталога. [Отчёт и сценарии проверки](../Documents/Reports/CODEX-UL-CHAT-CONTEXT-REASONING-UX-20261119-001/Final/report.md)

## История — URLFIX-R4 LIVE — исправление локального 404 и повторного ярлыка (11.11.2026)

Причина: ссылка на локальный Client была дополнена ?utm_source=chatgpt.com. До R4 роутер сравнивал полный URL с /, поэтому отвечал 404 not_found. Теперь домашняя страница допускает query, но API и POST/CSRF остались строго защищены. Отдельно устранена зависимость открытия браузера от фонового Python: Start_Ultra_LLM_Client.vbs запускает EXE с --no-browser, проверяет localhost HTTP 200, Server: UltraLLMWeb/ через прямой WinHTTP и открывает системный браузер через ShellExecute.

QA: 35/35 Client PASS; изолированный R4 EXE GET / и /?utm_source=chatgpt.com HTTP 200, запросы с query к служебному API 404; CScript VBS exit 0. Сборка 69/69 файлов SHA256 PASS. R4 установлена в постоянную M:\UltraLLM_Client и запущена старым ярлыком. R3 сохранена в M:\UltraLLM_Builds\Stable_Backups\UltraLLM_Client_before_URLFIX_R4_20261111. Повторный запуск VBS exit0, Client остаётся одним экземпляром. Manager server77 ONLINE, 3 слота, истории/профили остались в защищённой пользовательской папке. Серверный Manager, Colibri и Valheim не изменены.

## История — PERMANENT LAUNCH POLICY — единый ярлык и рабочая папка (11.11.2026)

**Постоянная инсталляция на 11.11 (исторический путь, не применять к текущему HOME):** \`M:\UltraLLM_Client\` (программа \`UltraLLMClient.exe\`, штатный \`Start_Ultra_LLM_Client.vbs\`). **Один существующий значок** \`C:\Users\REX\Desktop\Ultra LLM Client.lnk\` ссылается на \`wscript.exe "M:\UltraLLM_Client\Start_Ultra_LLM_Client.vbs"\` и **больше не перенастраивается при выпуске новых версий**. Версионные папки \`M:\UltraLLM_Client_CHAT01_R2\`, \`M:\UltraLLM_Client_UI01_R3\`, архивы \`M:\UltraLLM_Builds\Release\` — staging/история, не цели ярлыка.

**Исторический цикл обновлений portable R4 (только для этого варианта поставки):** (1) собрать выпуск в отдельную версионную папку и проверить полный SHA256SUMS; (2) только по согласованию штатно закрыть локальный Client, **не** Manager/Colibri; (3) перенести текущую \`M:\UltraLLM_Client\` в уникальную резервную папку; (4) скопировать новый выпуск на тот же постоянный адрес, сверить 100% SHA256 и проверить интерфейс/менеджеров; (5) открыть через **прежний, неизменённый ярлык**; при проблеме вернуть резервную папку. Никогда не заменять только EXE: нужен весь \`_internal\`. Секреты, профили Manager и история хранятся отдельно в \`%LOCALAPPDATA%\UltraLLM\Client\` и не переносятся в пакет.

**Выполнено 11.11:** после однократного возвращения ярлыка на постоянный адрес R3 установлена в \`M:\UltraLLM_Client\`; прежний WEB02 из этой папки сохранён в \`M:\UltraLLM_Builds\Stable_Backups\UltraLLM_Client_before_UI01_R3_20261111\`; прежний ярлык — в \`M:\UltraLLM_Builds\Shortcut_Backups\Ultra LLM Client_before_STABLE_UI01_R3_20261111.lnk\`. R2 завершён штатным /api/shutdown. Новый Client стартовал **через тот же ярлык**, localhost HTTP 200, новый UI с CPU/CUDA, старой таблицы нет; Manager server77 ONLINE, 3 слота, профиль сохранён. Серверный Manager LIVE не менялся: DDR-поля появятся после отдельного обновления Manager. Новую привязку ярлыка к версиям **не делать**.

## История — UI-01 — компактный обзор по Manager (SOURCE, 11.11.2026)

На странице «Обзор серверов» оставлены три общесистемных счётчика: Manager, работающие модели и доступные для запросов слоты. Общая свободная RAM убрана (это характеристика конкретного Manager). У каждой карточки рядом с ONLINE добавлены тип DDR, установленная и свободная RAM, когда Manager возвращает проверенные read-only значения. Вместо двух дублирующих секций — один прокручиваемый список моделей: название и API/диск-статус, затем ровные столбцы **Старт CPU · Старт CUDA · Стоп**. До появления безопасных серверных действий все кнопки disabled, с поясняющим title. Поддерживается произвольное число Manager и моделей, без жёстких привязок. Прокрутка добавлена и для панели слотов в чатах.

**Статус:** проверка статического JS и реальный Chrome DOM fake-Manager 11/11 PASS; 33 Client regression PASS. В installed CHAT01_R2 эти правки пока отсутствуют; отдельно собрать и проверить новый portable release. Реальный START/STOP не создан.

## История — CHAT-01 LIVE 11.11.2026 — работающая R2-сборка и настоящий Qwen3.6

**Установлено:** `M:\UltraLLM_Client_CHAT01_R2\UltraLLMClient.exe`, домашний ярлык `Ultra LLM Client.lnk` ссылается на `M:\UltraLLM_Client_CHAT01_R2\Start_Ultra_LLM_Client.vbs`. WEB-03 и первая CHAT01 сборка не удалялись; резервные ярлыки `M:\UltraLLM_Builds\Shortcut_Backups\Ultra LLM Client_before_CHAT01_20261111.lnk` и `Ultra LLM Client_before_CHAT01_R2_20261111.lnk`. ZIP R2: `M:\UltraLLM_Builds\Release\UltraLLM_Client_CHAT01_R2_Win64.zip`, SHA256 `776275F1B720635BCDBE2EBA55839CB065DF7B5B6D2A6BA6503C17B218FDF3E3`; 69/69 хешей PASS. Токены остаются исключительно в существующем пользовательском профиле; новая регистрация не понадобилась.

**Как пользоваться:** двойной щелчок по привычному ярлыку → боковая кнопка **«Чаты LLM»** → список слотов, обнаруженных на любом текущем подключённом Manager. Сейчас видны `slot1` (Qwen3.6 ready), `slot2` и `slot3` (not_running, отправка отключена). Выбрать slot1, отправить сообщение и получить настоящий ответ. Открепление выбранного чата в отдельное окно работает через URL-фрагмент `#chat=...`, а не через запрос `?chat` (прежде возвращал 404). История хранится в `%LOCALAPPDATA%\UltraLLM\Client\chat_history.sqlite3` и загружается при повторном открытии.

**LIVE QA:** краткий ответ `READY` через установленный Web Client за 4,51 с, второе сообщение в R2 за 7,75 с; история сохранила 4 реплики. Проверка реальным Chrome headless (исполненный JS/DOM): 3 кнопки слотов, 4 сообщения и корректная модель/видимый чат. Один процесс Client после повторного запуска ярлыка; локальный HTTP только 127.0.0.1. Python unittest 33/33 PASS, node --check PASS. Пока нет потоковой генерации и пользовательского отображения reasoning, многосерверный LIVE/N:M QA и 2–3 работающих Colibri OPEN. Подробности №18 §18.23.


## История — CHAT-01 — исходники веб-чатов подготовлены, рабочая portable-сборка ещё старая (11.11.2026)

В интерфейсе исходников появилась отдельная вкладка **«Чаты LLM»**. Список автоматически строится по онлайн Manager и реально объявленным слотам; числа «3» в логике нет. Остановленные слоты показываются как недоступные, без имитации ответов и без запуска модели. При доступной модели можно отправить текст, получить полный реальный ответ, читать локальную историю и открыть выбранный чат в отдельном окне браузера.

Транспорт: браузер POST `/api/chat/send` → локальный защищённый Web Client (проверки Host/Origin/CSRF, секреты вне браузера) → HTTPS Manager `/v1/chat` с текущим персональным токеном и проверкой CA → выбранный локальный Colibri API. История отдельно по Manager/slot/model в `%LOCALAPPDATA%\UltraLLM\Client\chat_history.sqlite3` (защищённая папка), ограничена последними 100 сообщениями для каждого адресата; до модели передаются только ограниченные по размеру последние реплики. `GET /api/chat/history` загружает историю. Нынешняя версия **не потоковая**; streaming, отдельное отображение reasoning, несколько разговоров с одной моделью, более широкий чатовый интерфейс и мост к Web Alarm Ultra остаются следующими улучшениями.

**Статус:** исходники и синтетические тесты PASS; установленный `M:\UltraLLM_Client_WEB03` не перезаписан, серверный Manager не обновлялся, настоящая генерация через новый маршрут ещё **NOT RUN**. Сначала owner review нового коммита, затем отдельный защищённый деплой/rollback и короткий тест «Привет» с Colibri1/Qwen3.6. Не копировать токены в репозиторий.


## История — WEB-03 — установленная домашняя переносимая версия (11.11.2026)

Используемая сборка: `M:\UltraLLM_Client_WEB03`, запуск из существующего ярлыка **Ultra LLM Client**. Архив для переноса: `M:\UltraLLM_Builds\Release\UltraLLM_Client_WEB03_Win64.zip`, SHA256 `D5AAB605599168249058E4A399458D71F28DC551857A4DAFB2176E295C15D735`, 67/67 файлов проверено, без пользовательских token/config. Старая версия `M:\UltraLLM_Client` сохранена; резервный shortcut `M:\UltraLLM_Builds\Shortcut_Backups\Ultra LLM Client_before_WEB03_20261111.lnk`. В локальной установленной версии real Manager ONLINE, три слота и RAM, новый pairing UI загружен, повторный запуск не плодит процессы. Чистый запуск без настроек (отдельная QA-папка) и protected ACL PASS.

Manager на сервере также обновлён до WEB-03. **НО** роль `pairing_admin` текущему `home-rex` не назначена; настоящий approve нового Client не испытывался. Не пытаться обходить роль, IP allowlist или проверку TLS. START/STOP ещё не работают. Полный evidence и rollback №18 §18.21.

## WEB-03 — заявки через Web UI, без передачи SHA-256 вручную (код готов, LIVE DEPLOY OPEN)

Новый `pairing_live.py` и расширенный `web_client.py`: при первом подключении клиент создаёт локальный закрытый токен, а затем **по подтверждённому HTTPS** передаёт Manager только SHA-256 этого токена и Client ID. В интерфейсе показывается «заявка отправлена», ожидание решения, повторная отправка после временной недоступности. Сам токен не отправляется ни администратору, ни в JavaScript. Когда Manager подтверждает, обычный `/api/status` начинает показывать ONLINE.

На стороне Manager предусмотрен владелец **pairing_admin** (роль по умолчанию выключена), который может открыть новую вкладку «Заявки на доступ» в Web Client, увидеть IP и ID новых заявителей, выбрать слоты и явно одобрить или отклонить. Все решения выполняются **сервером**, а не JavaScript. Токен нового клиента не раскрывается. Изменение manager.json защищено Windows ACL, межпроцессной блокировкой и атомарной записью. Для выдачи роли admin требуется разовая **отдельная владельческая операция на Manager**. Новый клиент сам назначить её не может. Новые IP адреса также требуют отдельной политики allowlist/Firewall.

**Важная текущая граница:** это опубликованный код и изолированные тесты, не включённая на действующем сервере функция. Домашняя установленная папка `M:\UltraLLM_Client` продолжает работать на WEB-02 и без обновления. Manager service на 192.168.0.77 не перезапускался; администратор pairing_admin не назначался. Прежде чем реально включать WEB-03, владелец должен принять коммит и разрешить серверное обновление/роль. Упакованный тестовый WEB-03 ZIP хранится отдельно; нельзя заменять работающую сборку без приёмки.

**Тесты:** Manager HTTP/права/ожидание/TTL/rate-limit/admin approval/refuse/concurrent grants на изолированной `127.0.0.1` без production credentials и без Colibri; клиентские HTTP/CSRF/proxy tests. Это пока **не** реальное TLS end-to-end pairing нового физического компьютера. WEB-04, WEB-05/06 и Internet остаются открыты.



## История — WEB-02 — установлено и используется на домашнем ПК (11.11.2026)

**Основная текущая домашняя копия:** `M:\UltraLLM_Client` — это распакованный переносимый Win64 Client со своим `UltraLLMClient.exe` и Python runtime. Обычный ярлык `C:\Users\REX\Desktop\Ultra LLM Client.lnk` уже перенастроен на `M:\UltraLLM_Client\Start_Ultra_LLM_Client.vbs` с помощью штатного `Install_Ultra_LLM_Client.vbs`. Прежний shortcut сохранён в `M:\UltraLLM_Builds\Shortcut_Backups\Ultra LLM Client_before_portable_WEB02.lnk`. Git исходники и ZIP не трогать. Чтобы открыть: **двойной щелчок по «Ultra LLM Client» на рабочем столе**; появляется браузерная веб-панель, без CMD/PowerShell. Повторный запуск не плодит процессы; выход — из интерфейса кнопкой «Завершить Web Client» (Manager/LLM не затрагивает).

**Новый профиль на этом же ПК испытан отдельно:** упакованный EXE с временным изолированным LOCALAPPDATA (без обращения к рабочему token) → localhost HTTP200, мастер первого подключения присутствует, configured=false, защищённые ACL созданы. QA-папка удалена. При обычном запуске на домашнем ПК **мастер не появляется**, поскольку уже существует разрешённый `%LOCALAPPDATA%\UltraLLM\Client\managers.json`. Клиент автоматически использует его без изменений, показывает `manager-server77 ONLINE`, live RAM и 3 слота. Чтобы добавить ещё один Manager, нажать **«Подключить сервер»** внутри веб-панели, но новой машине по-прежнему потребуется отдельное разрешение администратора (WEB-03).

**Статус:** домашняя установка и реальное подключение PASS; визуальный осмотр владельца ожидается, испытания на втором физическом ПК пока отложены по его решению. Смотри №18 §18.19.

## История — WEB-02 — готовая переносимая папка без установленного Python (11.11.2026)

**Проверенный пакет на домашнем ПК:** `M:\UltraLLM_Builds\Release\UltraLLM_Client_WEB02_Win64.zip` (~9,3 MB). Рядом лежит уже распакованная папка `M:\UltraLLM_Builds\Release\UltraLLM_Client_WEB02_Win64`. Оба артефакта вне GitHub, содержат исполняемый `UltraLLMClient.exe`, всю папку `_internal` со встроенным Python 3.12, веб-ресурсами, `Start_Ultra_LLM_Client.vbs`, `Install_Ultra_LLM_Client.vbs`, `PORTABLE_README.txt`, Python license и `SHA256SUMS.txt`. **Не копировать только EXE:** требуется вся папка.

**Как использовать:** распаковать ZIP на Windows x64 → дважды нажать `Install_Ultra_LLM_Client.vbs` → появится обычный ярлык `Ultra LLM Client` → двойной щелчок открывает веб-панель без консоли. Можно просто запустить `Start_Ultra_LLM_Client.vbs` без ярлыка. Если скопировали папку на другой диск, снова запустить установщик ярлыка: он обновит только свой собственный ярлык. Не пытаться переносить конфигурации/токены/закрытые ключи вместе с программой; личные данные всегда в защищённом `%LOCALAPPDATA%\UltraLLM\Client`.

**Новая машина:** на первом запуске автоматически создаётся защищённая папка и открывается мастер. Для подключения нужно получить у администратора `Manager ID`, HTTPS `IP/DNS:port`, *публичный* сертификат TLS и разрешение `Client ID`/IP/слотов. Мастер может создать локальный профиль и вывести лишь SHA-256 для администратора, но завершение регистрации на Manager по-прежнему **ручное (WEB-03 OPEN)**. Если Manager не разрешил адрес нового ПК, появится отказ/ошибка, а не поддельный ONLINE.

**Факт испытаний:** Python 3.12 + PyInstaller 6.16.0 (изолированное окружение сборщика). Windows 11 x64: ZIP распакован в отдельную папку; запущенный оконный EXE **без Python в PATH** слушает только `127.0.0.1`, отдаёт HTML HTTP 200 и `configured=false` при чистом профиле, создаёт защищённую папку с ACL. Отдельно из распакованного комплекта через VBS запускатор получено реальное `manager-server77: ONLINE` по HTTPS, `source=LIVE_HOST`, все три слота и RAM; старый рабочий клиент затем восстановлен. ZIP включает 67 файлов, **67/67** контрольных SHA-256 совпадают. Последняя контрольная сумма архива: `E2E7ACC09A14BE2BF02CEBED6711CF8BDC609DD433973CFD1C7216EB081AD060`. **На втором физическом ПК без Python пока НЕ проверено**. Автоматическая регистрация нового клиента в упакованном приложении не проводилась из-за ограничения безопасности; проверены только чистый запуск и отдельные unit tests создания профиля.

**Сборка из исходников (для разработчика):** `Build-Portable.ps1 -BuilderPython <путь_к_python_venv> -OutputRoot <папка_вне_репозитория>`. Нужны Windows x64, Python 3.12 x64 и точно PyInstaller 6.16.0 (изолированное окружение, для конечного пользователя не нужно). При попытке перезаписать уже созданный пакет скрипт откажется; релиз собирается вне GitHub и не включает личные файлы. Упаковка не подписана сертификатом издателя: Windows SmartScreen может запросить проверку — не отключать защиту, сверять источник и SHA-256.

**START/STOP/lease всё ещё отсутствуют**: это рабочий Web-мониторинг, не управление процессами. Действующий Manager/Colibri1/Valheim при упаковке не изменялись.

---

## Запуск из исходников WEB-01 (требуется Python 3.12)

**Для владельца:** на домашнем компьютере `DESKTOP-SC96D3U` на рабочем столе уже создан обычный ярлык **Ultra LLM Client**. Двойной щелчок открывает **веб-панель** в браузере; локальный Python Web Client слушает только `127.0.0.1` на автоматически выбранном порту, токен находится в `%LOCALAPPDATA%\UltraLLM\Client`. Повторный щелчок открывает уже работающий клиент, а не дублирует процесс. Кнопка **«Завершить Web Client»** останавливает локальную программу, не Manager и не Colibri.

**Если папку перенесли на другой Windows-ПК:** скопировать `Client_Ultra_LLM` целиком (включая `web_assets`, `live_client.py`, `pairing_client.py`, `Prepare-ClientPrivate.ps1`, `web_client.py`, VBS). Двойной щелчок `Install_Ultra_LLM_Client.vbs` создаёт обычный ярлык на текущем рабочем столе; `Start_Ultra_LLM_Client.vbs` запускает без установки ярлыка. Все скрипты используют пути относительно своей папки. При переносе нужно снова установить ярлык, его абсолютный путь обновляется. **В этой первой версии требуется установленный Python 3.12** с `pyw.exe` (обычно `C:\Windows\pyw.exe`); независимый дистрибутив без Python — WEB-02 следующая задача. Текущий ярлык домашнего ПК пока ссылается на `M:\GitHub\local_LLM_GPT_docs\Client_Ultra_LLM` (GPT worktree).

**Первоначальная настройка:** если на новом ПК нет локального `managers.json`, автоматически открывается веб-мастер. Нужно знать **имя/ID Manager**, **ID нового клиента**, IP-адрес или DNS-имя Manager, HTTPS-порт (например, `192.168.0.77:8443`), иметь **публичный TLS-сертификат от доверенного администратора**. Серверные пути Colibri/Models для Client **не нужны**. Программа создаёт защищённый каталог пользователя (Windows ACL), генерирует личный токен **локально**, а в браузере показывает **только SHA-256** для администратора. Он должен отдельно зарегистрировать клиента, разрешить ему слоты и IP в Manager. Сам факт создания профиля ещё не подтверждает онлайн-доступ — это WEB-03 для более удобного pairing.

**Рабочая панель:** список всех настроенных Manager, ONLINE/OFFLINE, доступные через API модели, не подтверждённые каталоги моделей отдельно, реальные состояния слотов и RAM, кнопка «Обновить» и автообновление каждые 25 секунд. START/STOP показаны отключёнными **осознанно**, пока нет серверных атомарных резервов и авторизованных команд; не делать вид, что они работают. Tkinter `live_client_gui.py` — исторический диагностический инструмент, не развивать.

**Безопасность:** клиентская веб-часть доступна только на `127.0.0.1`, без WebSockets, без LAN/WAN-портов, отдельные Origin/Host/CSRF ограничения для изменения профиля, строго проверенный HTTPS на стороне Python. JavaScript НЕ получает bearer token, путь к токену или содержимое приватного `managers.json`; все конфиги/ключи/секреты в `%LOCALAPPDATA%\UltraLLM\Client` вне Git с защищённым ACL. При копировании папки на другой ПК эти секреты **не переносить**, а зарегистрировать новый клиент.

**Реальные проверки 11.11.2026:** 18/18 Client tests PASS, 231/231 Manager tests PASS; Node `client.js --check` PASS. HTTP на `127.0.0.1:18479` вернул HTML200, `/api/status` = действующий `manager-server77` ONLINE, `source=LIVE_HOST`, slot1 ready/Qwen3.6, slot2/3 not_running, без прямого чтения секретов браузером. Фактический запуск с домашнего ярлыка проверен: локальный браузерный endpoint ONLINE, повторный щелчок — ровно один `pythonw.exe`. Исходный 16-файловый `manager_dev` и работающий сервер/Valheim не изменялись.

---

## Исторический P0 — автономный HTML-макет (не путать с действующим Web Client)



**Статус:** демонстрационный, не рабочий клиент. `index.html` — рабочая **копия существовавшего UL-MGR-0A HTML-макета** из `Manager_Ultra_LLM/index.html`, с минимально изменённым названием, бейджем `UL-CLIENT-P0` и отдельным ключом языка. Сам оригинал среди 16 файлов Manager оставлен неизменным.

Можно открыть `index.html` в браузере как локальный файл. Работают только переключатели RU/EN. Показания моделей — исторические/синтетические, текущей телеметрии **нет**. Кнопки START/STOP/CHAT, выбор backend/model отключены. Нет `fetch`, WebSocket, локального HTTP-порта, WinRM, доступа через SMB к моделям и сохранения секретов. Параметр языка сохраняется только в localStorage браузера.

Проверка статического каркаса (на домашнем ПК):

```powershell
py -3.12 -B -m unittest discover -s Client_Ultra_LLM -p 'test_*.py' -q
```

**План следующей итерации:** согласовать безопасный read-only контракт клиент ↔ серверный Manager и способ авторизации. Только затем заменять mock-состояния реальной телеметрией. Не подключать существующий WinRM напрямую к браузеру, не включать сетевой listener без отдельного USER GO.


## Live Client P1 — несколько Manager, реальные данные

Реальные клиентские программы `live_client.py` (CLI) и `live_client_gui.py` (Tkinter GUI) работают на Windows с Python 3.12. Они читают **любой набор** заранее настроенных Manager из личного `managers.json`, индивидуальные локальные файлы CA-сертификатов и токенов клиента, затем делают настоящие `GET /v1/snapshot` по HTTPS с проверкой сертификата. Прокси ОС намеренно игнорируется, чтобы приватный токен не отправлялся на внешний HTTP/SOCKS proxy. **Нет ни симулированных серверов, ни вымышленных статусов**: при недоступности Manager показывается ошибка, а не мнимая доступность.

Конфиг вне Git с форматом `{"managers":[{"manager_id":"my-node","client_id":"local-client-1","display_name":"Домашний сервер","endpoint":"https://server.example:8443","ca_cert":"server-cert.pem","token_file":"client-token.txt"}]}`. `ca_cert` и `token_file` разрешаются относительно каталога личного `managers.json`; в репозиторий **не** добавлять токены, приватные ключи и любые реальные секреты. Для каждого компьютера-клиента менеджер должен выдать **отдельный** токен/доступ. Публичный сертификат не заменяет авторизацию.

Запуск после настройки `python -B live_client.py --config <private_managers.json>` или `python -B live_client_gui.py --config <private_managers.json>`. Чтение будет работать через LAN; выход в интернет предполагается **только позднее** при защищённой публикации, не при текущем запуске. У клиента нет SMB-доступа к серверным моделям и права самому завершать или запускать серверные процессы.

**Текущий статус:** исходники CLI/GUI созданы и проверены; клиент сверяет в HTTPS-ответе одновременно `manager_id` и `viewer_id` с `client_id` соответствующего профиля. Защищённое сетевое соединение домашний Client→Manager по LAN пока **NOT RUN** из-за незавершённого безопасного credential/bootstrap. На сервере отдельно прошёл настоящий локальный HTTPS-smoke (не LAN). Упакованного Windows-инсталлятора ещё нет. Статический P0 `index.html` — исторический макет, рабочая линия теперь `live_client_gui.py`.


## Подключение нового Client / индивидуальная регистрация

На компьютере клиента сначала выполнить `Prepare-ClientPrivate.ps1` (настройка каталога `%LOCALAPPDATA%\UltraLLM\Client` с ограниченными ACL). Для домашнего DESKTOP-SC96D3U это **уже выполнено**, каталог и его ACL проверены. Туда также доставлен **только публичный** TLS-сертификат сервера `source-server77.pem`, его SHA-256 совпадает с серверным; приватный ключ не копировался.

Следующее **одно локальное действие владельца на домашнем ПК** — создать собственный токен в защищённом каталоге. Программа `pairing_client.py` не печатает токен в консоль, а выводит только его SHA-256 для сервера:

```powershell
$private=Join-Path $env:LOCALAPPDATA 'UltraLLM\Client'
py -3.12 -B 'M:\GitHub\local_LLM\Client_Ultra_LLM\pairing_client.py' `
 --private-dir $private --manager-id manager-server77 `
 --client-id home-rex --display-name 'Ultra LLM Server 77' `
 --endpoint 'https://192.168.0.77:8443' `
 --ca-public-cert (Join-Path $private 'source-server77.pem')
```

Не вставлять в чат/репозиторий содержимое `.token`, `managers.json`, приватные TLS-ключи. SHA-256 — не исходный токен, его можно передать администратору для команды Manager `create/grant`. Новый Manager добавляется отдельным профилем; несколько Manager поддерживаются одновременно. После запуска защищённого LAN listener и разрешения IP проверка: `py -3.12 -B Client_Ultra_LLM/live_client.py --config "$private\managers.json"` и графический `live_client_gui.py`. Сейчас реальные постоянные credentials ещё НЕ созданы, а LAN Client→Manager ещё NOT VERIFIED.
