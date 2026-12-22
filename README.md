# dpich: gear-репозиторий для ALT Linux p11 (AltLinux)

DPI-CH (`dpich`): проверка, что и как блокирует провайдер. Upstream:
<https://github.com/hyperion-cs/dpi-checkers>, каталог `ru/dpi-ch`, язык Go,
лицензия Apache-2.0. К программе добавлены служба и таймер, которые раз в сутки
сохраняют отчёт в JSON.

## Описание программы

### Что это и для чего

DPI это оборудование у провайдера, которое разбирает трафик и мешает части
соединений. `dpich` показывает, какие ограничения действуют на этой линии:

| Проверка | Что узнаёт |
|---|---|
| `whoami` | внешний адрес, подсеть, номер сети (AS), провайдер, страна |
| `cidrwhitelist` | не включён ли «белый список»: открываются только разрешённые подсети |
| `webhost` | доступность сервисов и хостингов (YouTube, Telegram, Cloudflare, Hetzner, Selectel и др.), подмена сертификата, ограничения «tcp 16-20» и «siberian» |
| `dns` | подмена ответов DNS, перехват чужих серверов DNS, блокировка DoH, утечка DNS |

«tcp 16-20»: соединение открывается, но замирает после первых 16–20 КБ. «Siberian»:
соединения режутся по признакам браузера в начале TLS.

Хосты для проверки хостингов каждый раз выбираются заново из подсетей провайдера,
поэтому заранее «открыть» их для проверки нельзя.

Режимы работы: меню в терминале, веб-интерфейс и полная проверка с отчётом в файл.
Программа только проверяет и ничего не обходит. Раз хосты каждый раз разные,
результат по одному хостингу может меняться от запуска к запуску: вывод делают по
нескольким отчётам.

### Установка

От root:

```bash
apt-get update && apt-get install dpich
```

Пакет создаёт системного пользователя `_dpich` для службы. Таймер после установки
выключен.

### Настройка

| Кто запускает | Файл настроек | Данные |
|---|---|---|
| пользователь, `dpich` | `~/.config/dpich/config.yaml` (создаётся при первом запуске) | `~/.local/share/dpich/` |
| служба `dpich-check` | `/etc/dpich/config.yaml` | `/var/lib/dpich/` |

В файле пишут только то, что отличается от встроенных настроек. Их полный список:
`/usr/share/doc/dpich-<версия>/default.yaml`, описание ключей там же в `README.md`.

**Проверка должна идти напрямую через провайдера**, мимо VPN и прокси: иначе отчёт
описывает не ту сеть. Проще всего ставить пакет на машину с прямым выходом. Если
интерфейсов несколько, в `/etc/dpich/config.yaml` задают нужный:

```yaml
inetutil:
  iface: eth0        # имя интерфейса или его адрес IPv4
```

Программа только ставит адрес этого интерфейса источником соединений. Маршрут по
нему выбирает ядро, поэтому для второго интерфейса нужно правило (от root):

```bash
ip route add default via ШЛЮЗ dev eth1 table 200
ip rule add from АДРЕС_ETH1 table 200
```

Запросы к системному DNS идут обычным путём, `iface` на них не действует. Каким
путём шла проверка, видно в отчёте: поля `Whoami.Ip` и `Whoami.Org`.

Другие полезные ключи:

| Ключ | Значение |
|---|---|
| `all.checkers` | какие проверки входят в полную: `whoami`, `cidrwhitelist`, `webhost`, `dns` |
| `all.format` | `json` или `yaml` |
| `all.prefix` | начало имени отчёта, вместе с каталогом |
| `checkers.webhost.sections` | свои списки сервисов и хостингов |
| `webui.port` | порт веб-интерфейса, 8080 |

Самообновление отключено при сборке, ключ `--force-update` ничего не делает: новую
версию ставит apt. Справочник подсетей GeoLite (около 55 МБ) программа качает с
GitHub при первом запуске и обновляет раз в сутки.

### Как пользоваться

В терминале, обычным пользователем:

1. Запустить `dpich`.
2. Стрелками выбрать проверку, Enter.
3. В таблице Enter открывает подробности строки, `m` возвращает в меню, `q` выход.

Веб-интерфейс: `dpich --ui=web`, затем открыть `http://127.0.0.1:8080`.
**Осторожно:** он слушает на всех интерфейсах и не спрашивает пароль. На машине с
внешним адресом закройте порт 8080.

Проверка раз в сутки, от root:

1. Проверить `/etc/dpich/config.yaml` (прямой выход, см. выше).
2. Сделать пробный запуск: `systemctl start dpich-check.service`. Команда ждёт конца
   проверки, около пяти минут.
3. Посмотреть отчёт в `/var/lib/dpich/reports/`.
4. Включить таймер: `systemctl enable --now dpich-check.timer`.

Отчёты старше 180 дней удаляет systemd-tmpfiles (`/usr/lib/tmpfiles.d/dpich.conf`;
свой срок: копия файла в `/etc/tmpfiles.d/`).

### Примеры

Полная проверка с отчётом в текущий каталог (`results_ДАТА.json`):

```bash
dpich --all
```

Открыть готовый отчёт в меню (отчёты службы читает только root):

```bash
dpich --import-all /var/lib/dpich/reports/dpich_2026-12-22_20-00.json
```

Что в последнем отчёте недоступно или ограничено (от root, нужен `jq`). `Alive`:
блокировка, `Tcp1620` и `Siberian`: ограничения из таблицы выше:

```bash
jq -r '.Webhost[].Items[]? | select([.Alive.Code, .Tcp1620.Code, .Siberian.Code] | index("DETECTED")) | .Group' "$(ls -t /var/lib/dpich/reports/dpich_*.json | head -1)" | sort | uniq -c
```

Обновить справочник подсетей сейчас:

```bash
dpich --force-inetlookup-update
```

Своя группа хостов в `config.yaml`:

```yaml
checkers:
  webhost:
    sections:
      - name: Мои серверы
        targets:
          - name: Сайт
            filter: host("example.org")
```

### Быстрые команды

| Задача | Команда |
|---|---|
| версия | `dpich --version` |
| проверить сейчас (root) | `systemctl start dpich-check.service` |
| итог последней проверки | `systemctl status dpich-check.service` |
| журнал | `journalctl -u dpich-check.service` |
| когда следующая | `systemctl list-timers dpich-check.timer` |
| включить раз в сутки | `systemctl enable --now dpich-check.timer` |
| выключить | `systemctl disable --now dpich-check.timer` |
| отчёты | `ls -lt /var/lib/dpich/reports/` |

### Что проверено

22.12.2026, версия 0.15.0:

- сборка в hasher p11 без сети, тесты upstream проходят;
- установка в чистый chroot p11, создание пользователя `_dpich`, запуск там без сети;
- полная проверка без терминала на рабочем ПК: 5 минут (предел `farm-timeout`), отчёт
  JSON 140 КБ, команда `jq` из примеров;
- короткая проверка (`whoami`, `cidrwhitelist`) под systemd с основными ограничениями
  из юнита;
- веб-интерфейс открывается.

Не проверялись: сама служба `dpich-check` и таймер на установленной системе, `iface`
со вторым интерфейсом, меню в терминале.

## Что внутри

| Путь | Что это |
|---|---|
| `dpich.spec` | spec |
| `dpich/` | каталог `ru/dpi-ch` upstream по тегу `dpich-v<версия>` без правок, плюс `LICENSE` из корня |
| `vendor/` | зависимости Go (`go mod vendor`) |
| `node_modules/` | инструменты сборки веб-интерфейса, только linux x86_64 |
| `patches/dpich-headless-all.patch` | `--all` без терминала |
| `files/dpich.yaml` | `/etc/dpich/config.yaml` |
| `files/dpich-check.service`, `.timer` | проверка раз в сутки |
| `files/dpich.tmpfiles` | каталог отчётов и срок их хранения |
| `tools/npm-vendor.py` | заполняет `node_modules/` по `package-lock.json` со сверкой sha512, без npm |
| `update-sources.sh` | обновление из upstream |

Наши отличия от upstream:

- `--all` с `auto-exit: true` работает без терминала. Upstream в systemd и cron
  сразу завершается с ошибкой `could not open TTY`. Ещё в этом режиме команда
  печатает путь к отчёту и возвращает ошибку, если он не сохранён.
- Самообновление выключено при сборке признаком `containerBuild` (так собран
  официальный образ Docker), а в `/etc/dpich/config.yaml` ещё и `updater.enabled`.

## Сборка и выкладка

```bash
~/aflinux/git/RPM/build-gear.sh dpich
```

Собирает закоммиченное состояние в hasher p11 без сети: веб-интерфейс (`vite` на
системном `node`), программу (системный `golang`), тесты upstream. Кладёт rpm в
`~/aflinux/repo/x86_64/RPMS.aflinux`, src.rpm в `~/aflinux/repo/srpm`, пересобирает
индексы и пушит на GitHub.

## Обновление

```bash
cd ~/aflinux/git/RPM/dpich
./update-sources.sh        # новый тег upstream: исходники, зависимости, spec
./update-sources.sh -c     # то же, коммит, тег, сборка и выкладка
./update-sources.sh -t dpich-v0.15.0 -f   # взять указанный тег заново
```

Скрипт берёт новейший тег вида `dpich-vX.Y.Z`, проверяет, что `golang` в p11 не
старее, чем просит `go.mod`, и что патчи накладываются. Если патч не подошёл, файлы
не меняются: поправить патч в `patches/` и запустить снова.

Вручную: заменить `dpich/` каталогом `ru/dpi-ch` нужного тега, добавить `LICENSE`,
выполнить в нём `go mod vendor` и перенести `vendor/` в корень репозитория,
`python3 -I tools/npm-vendor.py dpich/webui/frontend node_modules`, в spec
`Version`, `Release: alt1` и `add_changelog`, затем
`git add -A && git add -f dpich vendor node_modules && gear-commit && gear-create-tag`
и сборка.

Правка только упаковки: `Release` +1, `add_changelog`, `gear-commit`,
`gear-create-tag`, сборка.

После обновления сверить с новой версией «Описание программы» и
`config/default.yaml` (раздел `all`, ключи `updater` и `inetutil`).

## Что встроено и почему

- Библиотеки Go собираются внутрь программы из `vendor/`: Go компонует их статически,
  системных разделяемых библиотек для них нет. Версии заданы в `go.mod`.
- Компилятор системный: `golang` из p11 (`GOTOOLCHAIN=local`), `node` тоже из p11.
- `node_modules/` нужен только при сборке, в пакет не входит. Внутри есть готовые
  модули rolldown и lightningcss под x86_64, в p11 их нет; поэтому пакет только для
  x86_64. В программу попадают собранные из исходников страницы с Vue, vue-router и
  yaml.
- Справочник GeoLite в пакет не входит, программа качает его сама.
- Рецепта epm для dpich нет.
