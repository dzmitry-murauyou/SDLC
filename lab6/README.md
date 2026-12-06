# Лабораторная работа №6 — статическая структура Guardian в UML

Каталог содержит результаты ЛР №6: три статические UML-диаграммы, выполненные в Visio (`.vsdx`) по предоставленному шаблону, и учебную реализацию основного функционала Guardian 1.0 по плану V3 (итерации 1–4).

## 1. Диаграммы

| Представление SDD | Файлы | Что показывает |
|---|---|---|
| `DES-STAT-CLASS-001` | `diagrams/Диаграмма классов.vsdx` (+ `.svg`, `.png`, `.pdf`) | Классы по слоям `ui → application → domain ← security`, порты, отношения |
| `DES-STAT-CMP-001` | `diagrams/Диаграмма компонентов.vsdx` (+ `.svg`, `.png`, `.pdf`) | Компоненты, интерфейсы-«леденцы», внешние системы |
| `DES-STAT-DEP-001` | `diagrams/Диаграмма развертывания.vsdx` (+ `.svg`, `.png`, `.pdf`) | Узлы, JRE 21, артефакт `Guardian.jar`, файлы `vault.gvault` / `backup-*.gvb` |

Все три листа — A3, альбомная ориентация, масштаб печати 1:1. Мастера, стили и шрифт (`GOST type B`) перенесены из шаблонов в корне репозитория:

- `Диаграмма классов и диаграмма компонентов.vsdx` — 2 страницы (классы, компоненты);
- `Диаграмма развертывания.vsdx` — 1 страница.

Описание представлений и трассировка — в SDD, §3.8–3.10; обоснование состава и механизм сборки — в ADR-0005.

### Пересборка диаграмм

```bash
python3 lab6/scripts/build_static.py      # → lab6/diagrams/*.vsdx, *.svg
cd lab6/scripts && npm install             # @resvg/resvg-js + dejavu-fonts-ttf
python3 lab6/scripts/render_previews.py    # → *.png (3000 px) и *.pdf (A3)
```

Координаты общие для Visio, SVG и PNG/PDF, поэтому рецензируемые копии совпадают с файлом, открываемым в Visio.

## 2. Реализация основного функционала

Учебная реализация на Java 17+ без внешних зависимостей (`src/main/java/com/guardian`):

| Пакет | Содержимое |
|---|---|
| `domain` | `Vault`, `VaultRecord`, `Note`, `WalletRecord`, `Category`, `TotpSecret`, `Origin`, `Secret`, `RecordId`, `RecordKind`, `VaultState`, `RecordView`, `VaultSnapshot` |
| `security` | `CryptoProvider` (порт), `JceCryptoProvider` (AES-256/GCM + PBKDF2-HMAC-SHA-256), `MasterPasswordVerifier`, `Fido2Authenticator`, `InMemoryFido2Authenticator`, `Assertion` |
| `application` | `VaultService`, `RecordService`, `BackupService`, `AutofillService`, `TotpService`, `TotpGenerator`, `PasswordGenerator`, `RecordDraft` |
| `infrastructure` | `FileVaultRepository` (атомарная запись), `BackupCodec` (`GUARDIAN-BACKUP`), `ClipboardGuard`, `WindowsSessionListener`, `BrowserAutofillAdapter` |
| `cli` | `GuardianCli` — интерактивная сессия и демонстрация сценария |

Реализовано: создание хранилища с MFA (мастер-пароль + USB-ключ FIDO2), разблокирование, блокировка с затиранием секретов, CRUD записей, поиск только по несекретным полям, генерация паролей, TOTP по RFC 6238, безопасное автозаполнение с точной проверкой источника, wallet-данные со скрытым по умолчанию секретом, собственная резервная копия с проверкой до восстановления, реакция на блокировку сеанса Windows и очистка буфера обмена.

### Сборка и проверки

```bash
lab6/scripts/build.sh          # компиляция + демонстрация
lab6/scripts/build.sh test     # + проверки требований (src/test/java)
```

Скрипт использует `javac` из JDK. Если доступен только JRE, можно передать компилятор Eclipse JDT:

```bash
ECJ_JAR=/path/org.eclipse.jdt.core.compiler.batch-3.45.0.jar lab6/scripts/build.sh test
```

Проверки соответствуют требованиям SRS: REQ-FUNC-001…008, REQ-SEC-003…006, REQ-REL-001…002; недоступный второй фактор, подменный домен, повреждённая копия и неверный пароль проверяются как негативные сценарии.

### Интерактивный режим

```bash
java -Dguardian.vault=./guardian-vault.dat -cp lab6/build/classes com.guardian.cli.GuardianCli
guardian> create master-password
guardian> unlock master-password
guardian> add Mail https://mail.example.org ivan Работа
guardian> list
guardian> lock
```

## 3. Ограничения учебной реализации

- Алгоритмы и параметры криптографии черновые до утверждения ADR-0002 (статус `proposed`).
- USB-ключ FIDO2 имитируется адаптером `InMemoryFido2Authenticator`: протокол CTAP2 не реализуется, контракт порта сохранён для будущей замены (REQ-PORT-001).
- UI — консольная сессия; Swing-представление из диаграммы классов не реализуется в объёме ЛР №6.
- Автозаполнение передаёт поля в адаптер-заглушку; матрица поддерживаемых браузеров остаётся открытым вопросом SDD §5.1.
