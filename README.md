# BLAZAR Installer

Установщик игры BLAZAR. Скачивает актуальную сборку по манифесту `latest.json`, проверяет SHA-256 и распаковывает в `%LOCALAPPDATA%\BLAZAR`.

## Сборка

Нужны Python 3.13+, `pyinstaller`, `pillow`.

```
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

Результат: `dist_setup\BLAZARSetup.exe` (+ `icon.png` рядом).

Скрипт собирает `--onefile --windowed` с иконкой из `installer\assets\icon.ico` и данными версии из `installer\version_info.txt`.

## Публикация

1. Создать пустой репозиторий `BLAZAR-Installer`.
2. Задать ник в `publish.json` (или передать параметром).
3. Запустить:

```
powershell -ExecutionPolicy Bypass -File tools\publish.ps1 -Owner <ник>
```

Скрипт подставит ник в `installer_core.py`/`config.json`, запушит `main` и поставит тег. GitHub Actions соберёт `BLAZARSetup.exe` и приложит к релизу.

Тег — в формате `v4.1` (major.minor, без третьего числа).

## Как работает установщик

1. Читает `latest.json` из релизов игры BLAZAR.
2. Скачивает `BLAZAR.zip` и сверяет `sha256`/`size`.
3. Распаковывает в `%LOCALAPPDATA%\BLAZAR`.
4. Пишет `version.json` и `update.json` для автообновлений игры.

## Структура

```
installer/       исходники и ассеты установщика
tools/publish.ps1 публикация релиза
publish.json     owner/repo/tag
.github/         workflow сборки установщика
```
