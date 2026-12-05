#!/usr/bin/env bash

# @author: anovsiradj;
# @version: 20261204225328;
# @reference
# https://www.gnu.org/software/tar/manual/tar.html
# https://linux.die.net/man/1/unzip
# https://linux.die.net/man/1/7z

set -euo pipefail

# extract supported archive directly into "<output_root>/"
# example: tux/archive-extract.sh photo.zip output_root
#          result: output_root/photo.png (files from photo.zip, flat)

if [[ $# -ne 2 ]]; then
	echo "Usage: $(basename "$0") <archive> <output_root>" 1>&2
	exit 1
fi

input=$1
output_root=$2

if [[ ! -f "$input" ]]; then
	echo "file not found: ${input}" 1>&2
	exit 1
fi

# extract flat into output_root (layout follows the archive's internal paths)
target="${output_root}"
mkdir -p "$target"

case $input in
*.tar.gz | *.tgz)
	tar -xzf "$input" -C "$target"
	;;
*.tar.xz | *.txz)
	tar -xJf "$input" -C "$target"
	;;
*.tar.bz2 | *.tbz2)
	tar -xjf "$input" -C "$target"
	;;
*.tar.zst | *.tzst)
	tar --zstd -xf "$input" -C "$target"
	;;
*.tar)
	tar -xf "$input" -C "$target"
	;;
*.zip)
	unzip -q "$input" -d "$target"
	;;
*.tar.7z)
	# no progress flag here: -so pipes the archive to stdout, progress would
	# have to go to stderr, but 7z emits no progress indicator in -so mode.
	7z x -so "$input" | tar -x -C "$target" -f -
	;;
*.7z)
	# -bsp1 forces the native progress indicator to stdout (hidden when piped)
	7z x -bsp1 "$input" -o"$target"
	;;
*)
	echo "unsupported archive: ${input}" 1>&2
	exit 1
	;;
esac

echo "extracted into: ${target}"