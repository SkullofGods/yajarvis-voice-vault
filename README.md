# Личное хранилище YaJarvis

На Linux-сервере создаётся `/opt/yajarvis-voices` с доступом только владельцу root (0700). Существующие файлы не заменяются. Установка останавливается, если в разделе `/opt` меньше 1 ГиБ свободного места. Место заранее не резервируется.

В PowerShell из папки проекта: `powershell -NoProfile -File .\setup.ps1 -Server АДРЕС`. Сверьте отпечаток SSH с консолью хостера. Введите пароль в запросе SSH.

Для загрузки откройте `sftp root@АДРЕС`, затем `cd /opt/yajarvis-voices`. Загружайте файлы командами `put voice.wav samples/`, `put demo.wav previews/`, `put model.bin models/`. Начальный каталог — `catalog/voices.json`. Для проверки свободного места: `df -h .` в SFTP.

## Каталог для WireGuard

После установки хранилища запустите `powershell -NoProfile -File .\connect.ps1 -Config ПУТЬ_К_ПРОФИЛЮ_КОЛОНКИ -Server АДРЕС`. Понадобятся Node.js на ПК, Python 3, iproute2 и systemd на сервере. В случае Docker используются `nsenter` и сетевое пространство контейнера. Сценарий использует только адрес клиента и при отсутствии `-Server` имя хоста Endpoint. Закрытый ключ WireGuard не передаётся. Публичной сборке плагина адрес хранилища не сообщается.

В соседнем проекте `yajarvis-plugin-multi-llm` создаётся `dist/jarvis-plugin-private.zip`. Установите именно этот архив, укажите токен из `/opt/yajarvis-voices/token` в настройках «Личное хранилище». Не публикуйте личный архив и токен. Нужен включённый Gemini TTS. Откройте профиль → Голос. При переключении запрашивается только выбранный пресет. В памяти плагина остаётся один пресет до пяти минут, файлы на колонке не создаются.

Служба `yajarvis-vault` слушает TCP 18765 только на внутреннем интерфейсе WireGuard. Транспорт защищает туннель; сервер дополнительно проверяет адрес клиента и токен. API читает только `catalog/voices.json`, GET `/v1/voices` даёт названия и ID, GET `/v1/voices/<id>` даёт описание одного голоса. Не публикуйте порт через reverse proxy или Docker. Для остановки: `systemctl disable --now yajarvis-vault`. После пересоздания VPN-контейнера перезапустите `systemctl restart yajarvis-vault`.

Формат каталога см. `voices.json`. Обновляйте через SFTP заменой файла с сохранением прав 0600. Изменения считываются при следующем запросе. Для этих пресетов синтез выполняет Gemini. Синтез голосов персонажей на VPS работает отдельно.

## Движок персонажей

`POST /v1/voices/speak` принимает JSON с `hero` (`pudge` или `windranger`) и `text` (1–240 символов), требует тот же токен и адрес клиента. Возвращает PCM16 mono LE 24000 Гц. Изолированная служба `yajarvis-tts` отвечает через Unix-сокет, не слушает TCP. Использует один базовый голос одновременно. Проверка: `systemctl status yajarvis-tts`, тест синтеза: `python3 engine/preview.py`. Остановить только движок: `systemctl disable --now yajarvis-tts`.

Для развёртывания в `/opt/yajarvis-tts` нужны Python 3.10, `env` с `piper-tts==1.3.0 onnxruntime==1.22.1 numpy==1.26.4`, `engine.py` и веса из `engine/models.sh`. Референсы: `pudge.raw` и `windranger.raw` (mono PCM16 LE 22050 Гц, до 40 с речи, без заголовков). Использованы [Intod/Pudge_voice](https://huggingface.co/Intod/Pudge_voice) и [KotolGiffMeMana/WindrangerDataset](https://huggingface.co/KotolGiffMeMana/WindrangerDataset). Файлы должны читаться DynamicUser. Установите `engine/yajarvis-tts.service` в `/etc/systemd/system/`, выполните `systemctl daemon-reload` и `systemctl enable --now yajarvis-tts`. Архивы RVC не используются.

## Реплики Dota 2

`download_dota.py` сохраняет семь архивов сообщества из Hugging Face в `models/dota2` с проверкой SHA-256. Не загружает веса в процесс и не запускает содержимое архивов. `prepare_clips.py <каталог>` на ПК с Python и miniaudio подготавливает 13 реплик из [Sqls1/dota2-sounds](https://huggingface.co/datasets/Sqls1/dota2-sounds) для личного прослушивания. Скопируйте `listen.html` к WAV, а файлы `.pcm` — в `/opt/yajarvis-voices/samples/dota2/` с правами 0600. Запрос `/v1/voices/clip/<id>` возвращает только один PCM16 mono 24 кГц, авторизация та же. Файлы моделей и токен не входят в ZIP плагина.
