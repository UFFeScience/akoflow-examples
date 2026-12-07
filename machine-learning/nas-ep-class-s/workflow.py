import hashlib,json,pathlib,subprocess,tarfile,sys
BASE=pathlib.Path('/app'); ARCHIVE=BASE/'source/NPB3.4.4.tar.gz'; EXPECTED='1ae219398e02a0a79ad51b7460fcffbf7b5df83a69d5d3d3a9dc2d8acf523549'
def main(out):
 out=pathlib.Path('.') if str(out)=='/output' else pathlib.Path(out); out.mkdir(parents=True,exist_ok=True)
 digest=hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
 if digest!=EXPECTED: raise ValueError(f'archive hash mismatch {digest}')
 exe='/app/bin/npb-ep'
 cp=subprocess.run([exe],cwd='/tmp',capture_output=True,text=True,check=True)
 (out/'npb-class-s.log').write_text(cp.stdout+cp.stderr)
 checks={'archive_sha256':digest,'source':'NASA NPB 3.4.4 NPB3.4-OMP EP, unmodified numerical sources','class':'S','m':24,'attempted_pairs':2**24,'expected_accepted_pairs':13176389,'expected_sx':1.051299420395306e7,'expected_sy':1.051517131857535e7,'tolerance_relative':1e-8,'compiled_with':'gfortran 12.2 -O2 -fopenmp; binary SHA-256 '+hashlib.sha256(pathlib.Path(exe).read_bytes()).hexdigest(),'verifier_passed':'Verification    =               SUCCESSFUL' in cp.stdout,'reported_pairs':'No. Gaussian Pairs =      13176389.' in cp.stdout,'reported_sums':'1.051299420395299D+07' in cp.stdout and '1.051517131857480D+07' in cp.stdout}
 (out/'verification.json').write_text(json.dumps(checks,indent=2)+'\n')
 if not all(checks[k] for k in ('verifier_passed','reported_pairs','reported_sums')): raise RuntimeError('NASA reference verification/report did not pass')
if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else '/output')
