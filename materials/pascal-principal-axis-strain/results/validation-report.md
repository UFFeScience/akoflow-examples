# Validation report (synthetic data)

- PASS R1 temperature orthorhombic clean within 5%: max rel err 0.0000
- PASS R1 temperature orthorhombic noisy within 3 sigma: abs diff 0.034/0.086/0.011 sigma 0.036/0.042/0.028
- PASS R1 temperature monoclinic clean within 5%: max rel err 0.0091
- PASS R1 temperature monoclinic noisy within 3 sigma: abs diff 0.053/0.053/0.055 sigma 0.073/0.032/0.029
- PASS R2 pressure orthorhombic clean within 5% and sign: max rel err 0.0021, signs ok True
- PASS R2 pressure orthorhombic noisy within 5% and sign: max rel err 0.0020, signs ok True
- FAIL R2 pressure monoclinic clean within 5% and sign: max rel err 0.1059, signs ok True
- FAIL R2 pressure monoclinic noisy within 5% and sign: max rel err 0.1078, signs ok True
- PASS R3 null |strain|<=1e-6: max 6.02e-30
- PASS R4 temperature orthorhombic sum vs volumetric within 2%: sum 38.999 vol 39.152
- PASS R4 temperature monoclinic sum vs volumetric within 2%: sum 40.091 vol 40.160
- FAIL R4 pressure orthorhombic sum vs volumetric within 2%: sum 74.862 vol 77.820
- FAIL R4 pressure monoclinic sum vs volumetric within 2%: sum 62.873 vol 67.853
- PASS R5 all outputs exist and non-empty: 16 files
