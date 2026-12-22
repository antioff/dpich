#!/bin/sh -eu
# Обновить исходники dpich из github.com/hyperion-cs/dpi-checkers.
#
#  1) находит новейший тег dpich-vX.Y.Z (кривые теги вроде dpich-v.0.3.0
#     и dpich-dev-* не подходят под шаблон) или берёт тег из -t;
#  2) если он не новее Version в spec: сообщает и ничего не меняет
#     (-f: заново скачать текущую версию);
#  3) проверяет, что golang в p11 (apt-cache) не старее, чем просит go.mod;
#  4) заменяет dpich/ каталогом ru/dpi-ch этого тега (плюс LICENSE из корня),
#     vendor/ заполняет go mod vendor, node_modules/ заполняет
#     tools/npm-vendor.py по package-lock.json (npm на машине не нужен);
#  5) проверяет, что патчи из patches/ накладываются;
#  6) ставит Version, Release alt1, запись в changelog;
#  7) с -c: коммит, gear-create-tag, сборка и выкладка (../build-gear.sh).
#
# Запуск: ./update-sources.sh [-f] [-c] [-t ТЕГ]
URL=https://github.com/hyperion-cs/dpi-checkers.git
SUBDIR=ru/dpi-ch
FORCE=0; COMMIT=0; TAG=""
while getopts fct: o; do
	case "$o" in
		f) FORCE=1 ;;
		c) COMMIT=1 ;;
		t) TAG="$OPTARG" ;;
		*) echo "usage: $0 [-f] [-c] [-t TAG]" >&2; exit 2 ;;
	esac
done
G="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
SPEC="$G/dpich.spec"
cd "$G"
[ "$COMMIT" = 0 ] || [ -z "$(git status --porcelain)" ] || { echo "uncommitted changes, commit them first" >&2; exit 1; }

# 1) тег upstream
if [ -z "$TAG" ]; then
	TAG="$(git ls-remote --tags --refs "$URL" 'dpich-v*' | sed 's|.*refs/tags/||' |
		grep -E '^dpich-v[0-9]+(\.[0-9]+)*$' | sort -V | tail -1)"
	[ -n "$TAG" ] || { echo "no dpich-vX.Y.Z tags in $URL" >&2; exit 1; }
fi
NEW="${TAG#dpich-v}"
OLD="$(sed -n 's/^Version:[[:space:]]*//p' "$SPEC" | head -1)"
echo "dpich: spec $OLD, upstream $NEW"

# 2) не новее: ничего не делать
if [ "$FORCE" = 0 ] && [ "$(rpmvercmp "$NEW" "$OLD")" -le 0 ]; then
	echo "already up to date"
	exit 0
fi

T="$(mktemp -d "${TMPDIR:-/tmp}/dpich-src.XXXXXX")"
trap 'rm -rf "$T"' EXIT
git -c advice.detachedHead=false clone -q --depth 1 --branch "$TAG" "$URL" "$T/src"
S="$T/src/$SUBDIR"
cp "$T/src/LICENSE" "$S/LICENSE"

# 3) хватает ли golang из p11
WANT="$(sed -n 's/^go //p' "$S/go.mod")"
HAVE="$(apt-cache policy golang | sed -n 's/^[^:]*Кандидат: *//p; s/^[^:]*Candidate: *//p' | sed 's/^[0-9]*://; s/-.*//')"
echo "go.mod: go $WANT, golang in the repository: ${HAVE:-unknown}"
if [ -n "$HAVE" ] && [ "$(rpmvercmp "$HAVE" "$WANT")" -lt 0 ]; then
	echo "golang is older than go.mod requires, wait for a newer golang" >&2
	exit 1
fi

# 4) зависимости
(cd "$S" && GOTOOLCHAIN=local GOFLAGS=-mod=mod go mod vendor)
mv "$S/vendor" "$T/vendor"
(cd "$T/src" && git checkout -q -- "$SUBDIR/go.mod" "$SUBDIR/go.sum")
python3 -I tools/npm-vendor.py "$S/webui/frontend" "$T/node_modules"

# 5) патчи
for p in patches/*.patch; do
	patch -d "$S" -p1 --dry-run -s < "$p" ||
		{ echo "$p does not apply to $TAG, fix it first" >&2; exit 1; }
done

rm -rf dpich vendor node_modules
mv "$S" dpich
mv "$T/vendor" "$T/node_modules" .

# 6) spec
if [ "$NEW" != "$OLD" ]; then
	sed -i "0,/^Version:.*/s//Version: $NEW/; 0,/^Release:.*/s//Release: alt1/" "$SPEC"
	add_changelog -e "- New version $NEW (upstream tag $TAG)." "$SPEC"
fi
# -f: внутри зависимостей есть свои .gitignore
git add -A
git add -f dpich vendor node_modules
echo "updated: $OLD -> $NEW"

# 7) сборка
if [ "$COMMIT" = 1 ]; then
	git diff --cached --quiet || git commit -q -m "$NEW-alt1" -m "update to upstream tag $TAG"
	gear-create-tag
	"$G/../build-gear.sh" dpich
else
	echo "next: git commit && gear-create-tag && ../build-gear.sh dpich"
fi
