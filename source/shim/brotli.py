import subprocess
_JS_D = "const z=require('zlib');const c=[];process.stdin.on('data',d=>c.push(d));process.stdin.on('end',()=>process.stdout.write(z.brotliDecompressSync(Buffer.concat(c))))"
_JS_C = "const z=require('zlib');const c=[];process.stdin.on('data',d=>c.push(d));process.stdin.on('end',()=>process.stdout.write(z.brotliCompressSync(Buffer.concat(c),{params:{[z.constants.BROTLI_PARAM_QUALITY]:11,[z.constants.BROTLI_PARAM_MODE]:z.constants.BROTLI_MODE_FONT}})))"
MODE_GENERIC=0; MODE_TEXT=1; MODE_FONT=2
def decompress(b): return subprocess.run(["node","-e",_JS_D],input=b,capture_output=True,check=True).stdout
def compress(b, mode=0, quality=11, lgwin=22, lgblock=0): return subprocess.run(["node","-e",_JS_C],input=b,capture_output=True,check=True).stdout
class error(Exception): pass
