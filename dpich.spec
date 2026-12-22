# dpich.spec - DPI-CH, the comprehensive DPI checker from
# github.com/hyperion-cs/dpi-checkers, packaged for ALT Linux p11 (AltLinux).
#
# NOTE (ASCII header): rpmbuild in ALT checks the beginning of a spec file
# and refuses it ("does not appear to be a specfile") when it contains
# non-ASCII bytes. This English header is therefore kept longer than 1 KiB
# and all detailed comments in Russian follow below it. Do not shorten it
# and do not put Russian text above the line of dashes.
#
# Package summary: dpich finds out what a provider blocks: CIDR white
# lists, "tcp 16-20" and "siberian" restrictions of hosting providers and
# web services, DNS spoofing and DoH blocking. It has a terminal UI, a web
# UI and a batch mode (--all) that writes a JSON or YAML report. The package
# adds a systemd service and timer that make such a report once a day.
#
# Upstream: https://github.com/hyperion-cs/dpi-checkers, directory
# ru/dpi-ch, tags dpich-vX.Y.Z (Apache-2.0).
# Sources: dpich/ is the upstream directory as is, vendor/ holds the Go
# modules (go mod vendor), node_modules/ holds the build tools of the web UI
# (from package-lock.json). The build needs no network.
#
# Build: ~/aflinux/git/RPM/build-gear.sh dpich (hasher p11).
# Update: ./update-sources.sh [-c]. Maintainer notes: README.md.
# -------------------------------------------------------------------------
# Пакет dpich: проверка, что и как блокирует провайдер (DPI).
# Самообновление программы (go-selfupdate) отключено при сборке признаком
# containerBuild, как в официальном образе Docker: иначе запуск от root
# заменил бы /usr/bin/dpich файлом с GitHub мимо rpm. Справочник подсетей
# (GeoLite) при этом обновляется как обычно, в каталоге данных.
# Служба работает от пользователя _dpich, таймер после установки выключен.

%define modpath github.com/hyperion-cs/dpi-checkers/ru/dpi-ch
%define svcuser _dpich

Name: dpich
Version: 0.15.0
Release: alt1
Summary: Comprehensive checker of DPI restrictions (terminal and web UI)
License: Apache-2.0 and MIT and BSD-3-Clause and MPL-2.0 and ISC
Group: Networking/Other
Url: https://github.com/hyperion-cs/dpi-checkers
Packager: antioff <nobody@altlinux.org>

# rolldown и lightningcss (сборка веб-интерфейса) лежат в node_modules
# готовыми модулями только для x86_64
ExclusiveArch: x86_64

Source0: %name-%version.tar
Source1: %name-vendor-%version.tar
Source2: %name-node_modules-%version.tar
Source3: dpich.yaml
Source4: dpich-check.service
Source5: dpich-check.timer
Source6: dpich.tmpfiles
Patch0: dpich-headless-all.patch

BuildRequires(pre): rpm-macros-systemd
BuildRequires: golang node

# сертификаты для проверок по https и загрузки справочника
Requires: ca-certificates

%description
dpich finds out how a provider restricts the Internet connection:
- whether only a white list of subnets is reachable;
- which web services and hosting providers are blocked or cut by the
  "tcp 16-20" and "siberian" restrictions;
- whether DNS answers are spoofed, DNS servers hijacked or DoH blocked.

It has a terminal interface, a web interface (dpich --ui=web) and a batch
mode (dpich --all) that saves a JSON or YAML report. The package includes
dpich-check.timer for a daily report in /var/lib/dpich/reports (disabled
by default).

%prep
%setup -a1 -a2
%patch0 -p1
# веб-интерфейс ищет модули рядом с собой; win98 это его же каталог
mv node_modules webui/frontend/
ln -s ../src/win98 webui/frontend/node_modules/win98

%build
pushd webui/frontend
node node_modules/vite/bin/vite.js build
popd

export CGO_ENABLED=0 GOFLAGS=-mod=vendor GOPROXY=off GOTOOLCHAIN=local
export GOCACHE=$PWD/.gocache GOPATH=$PWD/.gopath
go build -trimpath -o %name -ldflags "\
	-X %modpath/internal/version.Value=v%version \
	-X %modpath/internal/version.containerBuild=true" .

%install
install -Dpm755 %name %buildroot%_bindir/%name
install -Dpm644 %SOURCE3 %buildroot%_sysconfdir/%name/config.yaml
install -Dpm644 %SOURCE4 %buildroot%_unitdir/dpich-check.service
install -Dpm644 %SOURCE5 %buildroot%_unitdir/dpich-check.timer
install -Dpm644 %SOURCE6 %buildroot%_tmpfilesdir/%name.conf
install -d %buildroot%_sharedstatedir/%name/reports

%check
export CGO_ENABLED=0 GOFLAGS=-mod=vendor GOPROXY=off GOTOOLCHAIN=local
export GOCACHE=$PWD/.gocache GOPATH=$PWD/.gopath
test "$(./%name --version)" = v%version
go test ./...

%pre
groupadd -r -f %svcuser >/dev/null 2>&1 ||:
useradd -r -g %svcuser -d %_sharedstatedir/%name -s /dev/null \
	-c "DPI-CH checker" %svcuser >/dev/null 2>&1 ||:

%post
%post_systemd dpich-check.timer

%preun
%preun_systemd dpich-check.timer dpich-check.service

%files
%doc LICENSE docs/README.md config/default.yaml
%_bindir/%name
%dir %_sysconfdir/%name
%config(noreplace) %_sysconfdir/%name/config.yaml
%_unitdir/dpich-check.service
%_unitdir/dpich-check.timer
%_tmpfilesdir/%name.conf
%attr(750,%svcuser,%svcuser) %dir %_sharedstatedir/%name
%attr(750,%svcuser,%svcuser) %dir %_sharedstatedir/%name/reports

%changelog
* Tue Dec 22 2026 antioff <nobody@altlinux.org> 0.15.0-alt1
- Initial build for p11 (AltLinux) from the upstream tag dpich-v0.15.0.
- Self-update is disabled at build time, the web UI is built from source.
- Added dpich-check.service and dpich-check.timer (daily JSON report).
- Patch: --all with auto-exit works without a terminal (systemd, cron) and
  returns an error when the report was not saved.
