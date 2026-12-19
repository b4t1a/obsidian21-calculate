# Obsidian21-Calculate

> Архитектура и порог входа: создано как системная интеграция на стыке спецификаций (C++/Qt6, Python/GTK3, X11, Openbox, IPC-сокеты) для Samsung R460 (Core 2 Duo T5750, GeForce 9200M GS, 2 ГБ ОЗУ). Рассчитано на опытных пользователей Linux.

Сборка рабочей среды на базе **Calculate Linux** (Gentoo / OpenRC) и **Openbox** (`#212121` / `#9ee7dc`, шрифт `MesloLGS NF`).

![Рабочий стол](desktop.png?raw=true&v=3)

## Основные модули

* **MPD-комплекс:** карбоновый десклет `mpd_desklet.py`, автопоиск обложек и распознавание треков. Отдельная кросс-дистрибутивная запчасть (Calculate / Arch / Void): [obsidian21-mpd](https://github.com).
* **Бортовой AI (`ussm_local_ai.py`):** локальный GTK3-интерфейс для `llama.cpp` (`Qwen2.5`) и `llama2.c` с озвучкой Piper TTS.
* **Сейф (`ussm_vault.py`):** шифрование папок и файлов (`OpenSSL AES-256-PBKDF2`, без FUSE) в контейнеры `.vault`.
* **Yazi + Kitty:** файловый менеджер с отрисовкой обложек FB2/аудио.
* **Пульт питания (`ussm_power.py`), Wi-Fi (`ussm_wifi_menu.py`) и мониторы.**
