import pathlib,subprocess,tarfile
archive=pathlib.Path('/work/source/NPB3.4.4.tar.gz');root=pathlib.Path('/tmp');tarfile.open(archive,'r:gz').extractall(root,filter='data');src=root/'NPB3.4.4/NPB3.4-OMP';ep=src/'EP';common=src/'common'
(ep/'npbparams.h').write_text("      integer m\n      parameter (m=24)\n      character class\n      parameter (class='S')\n      character*5 npbversion\n      parameter (npbversion='3.4.4')\n      character*12 compiletime\n      parameter (compiletime='2026-12-07')\n      character*5 cs1,cs2,cs3,cs4,cs5,cs6,cs7\n      parameter (cs1='gfort',cs2='-O2',cs3='none',cs4='none',cs5='none',cs6='none',cs7='none')\n")
sources=[str(ep/x) for x in ('ep_data.f90','verify.f90','ep.f90')]+[str(common/x) for x in ('print_results.f90','randdp.f90','timers.f90')]
subprocess.run(['gfortran','-O2','-fopenmp','-o','/work/bin/npb-ep',*sources],check=True)
