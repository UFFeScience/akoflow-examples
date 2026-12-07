The six source text files in this directory were extracted from `data.zip` in
Figshare article 3522362, version 1 (DOI `10.6084/m9.figshare.3522362.v1`).
The article record identifies the archive as CC0 1.0. The original outer
archive was 88,882 bytes and its MD5 was
`837346acc00f93563e93ba22a58ef704`; the per-file SHA-256 values are in
`manifest.json`.

`AmToad.txt` and `SpPeep.txt` encode detections as `1`, nondetections as `0`,
and unsampled days as `-`. `ATPonds.txt` and `SPPonds.txt` use 1 for a distinct
body of water and 0 for other wetland habitat. `ATTemp.txt` and `SPTemp.txt`
contain daily air temperature; zero in a day marked unsampled is a placeholder,
not an observation. Source fields, site order, and daily columns are preserved.
