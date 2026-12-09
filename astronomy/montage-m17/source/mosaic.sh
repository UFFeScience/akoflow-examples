#!/bin/sh
set -eu
mkdir -p outputs
montage() {
    result=$("$@")
    printf '%s\n' "$result"
    case "$result" in
        *'stat="OK"'*) ;;
        *) exit 1 ;;
    esac
}
case "${1:?choose project or coadd}" in
    project)
        frame=${2:?frame required}
        mkdir -p outputs/projected
        montage mProject "/m17/frames/$frame.fits" "outputs/projected/$frame.fits" /m17/region.hdr
        test -s "outputs/projected/$frame.fits"
        test -s "outputs/projected/${frame}_area.fits"
        exit 0 ;;
    coadd) ;;
    *) exit 64 ;;
esac
projected=outputs/projected
set -- "$projected"/ji*.fits
test "$#" -eq 6
montage mImgtbl "$projected" images.tbl
montage mAdd -p "$projected" images.tbl /m17/region.hdr outputs/m17-j.fits
montage mViewer -gray outputs/m17-j.fits -1s max gaussian-log -out outputs/m17-j.png
test -s outputs/m17-j.png
