

## 11.12.2026 — CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001 · AUTHOR TESTED / REVIEW PENDING

База GPT_2_local `44c064f4e735319ae3d402a83711a43869728ce8`. Испытанная программная разница SHA-256 `88f9c8ba9186eaa9431c50da91029e32423570fafd1b80a2bc866b565ea36789`. Исполнитель Codex. Независимую приёмку ведёт координатор. [Матрица, команды, логи и сборки](../_transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/README.md).

| Test ID | Точный selector | Оракул и результат на HOME |
|---|---|---|
| MGUI04-RF-01-MALFORMED-GPU / MGUI04-RF-02-UNIQUE-GPU-ID | `node --test Manager_Ultra_LLM/Desktop/qa/observation.test.cjs`; `python -B -m unittest discover -s Client_Ultra_LLM -p test_manager_telemetry.py -v` | Некорректная запись или повтор ID переводят только GPU-источник данного Manager в unknown. Одноимённые карты с разными ID и одинаковые ID у разных Manager различимы. Есть RED исходного кода, GREEN 14/14 и 6/6. |
| MGUI04-RF-03-VRAM-SOURCE-TUPLE | Те же два селектора и `python -B -m unittest discover -s Manager_Ultra_LLM -p test_engine_telemetry.py -v` | Полный NVML, полный WDDM или unknown. Проверены конфликтующие бюджеты, границы счётчиков, ноль, отдельные dedicated/shared и идентичность источника. Engine 7/7. |
| MGUI04-RF-04-CHROME-SOURCE | `node Client_Ultra_LLM/test_browser_telemetry_source.mjs` | Сервер offline_stream_host, реальный Chrome, синтетические данные двух Manager. Тот же финальный тест на базовом JS дал TypeError; исправленный JS прошёл шесть групп проверок, включая исчезновение устаревших чисел без доступа к статусу. Обязательный шаг Windows source-windows; hosted RF NOT RUN до публикации владельцем. |
| MGUI04-RF-HOME-PACKAGED | `Manager_Ultra_LLM/Desktop/qa/telemetry-home.py` с packaged Python и `--client-exe`, точные аргументы в commands.json | Два отдельных Manager → собранный Client EXE → Chrome на одном физическом HOME. Эталонные CPU/RAM/GPU, отзыв и восстановление доступа, readback NVML и ID обеих карточек PASS. Генерация исключена из этого аппаратного сценария. |
| MGUI04-RF-REGRESSION | Штатные Manager/Client suite, Node, HTTPS, packaged-core, Desktop gate, Chrome | Manager 498/498, Client 124/124, Node 38, HTTPS 21, packaged-core 13, UI gate 28 и 6 Chrome-сценариев прошли. Штатный Electron x64 нестабилен: один прогон 10/10, три FAIL в MGUI-RESIZE-AND-ZOOM. На базе воспроизведено позднее событие matchMedia после клика. Отдельная диагностическая поправка к ожиданию прошла 3/3 в task-local копиях; в исходный runner не включена. |

Физические multi-GPU, ARM64 и WORK/Server77 — NOT RUN. ARM64 ZIP/PE проверены статически. Hosted core/Desktop по исправленному SHA, независимый повтор и решение о стабильности Electron остаются открытыми. Состояние MGUI-04 — PARTIAL / REVISE.
