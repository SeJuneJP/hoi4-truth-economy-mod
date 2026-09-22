"""Local read-only crash inspection; optional dependencies live in .debug-deps."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / '.debug-deps'))
from minidump.minidumpfile import MinidumpFile
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

dump = MinidumpFile.parse(sys.argv[1])
print(dump.exception)
module = next(m for m in dump.modules.modules if m.name.lower().endswith('hoi4.exe'))
print(module)
thread_id = dump.exception.exception_records[0].ThreadId
thread = next(t for t in dump.threads.threads if t.ThreadId == thread_id)
from minidump.streams.ContextStream import CONTEXT
record = dump.exception.exception_records[0]
with open(sys.argv[1], 'rb') as stream:
    stream.seek(record.ThreadContext.Rva)
    ctx = CONTEXT.parse(stream)
for field in ('Rip','Rsp','Rax','Rbx','Rcx','Rdx','Rsi','Rdi','Rbp','R8','R9','R10','R11','R12','R13','R14','R15'):
    print(field, hex(getattr(ctx,field)))
import struct
reader=dump.get_reader()
for offset in (-0x45,-0x41,-0x3d,0x77,0x7f):
    print('local',hex(offset),struct.unpack('<I',reader.read(ctx.Rbp+offset,4))[0])
start_buffer=struct.unpack('<Q',reader.read(ctx.Rbp-0x11,8))[0]
print('buffer start',hex(start_buffer),'written bytes',ctx.R12-start_buffer)
pe = pefile.PE(module.name)
rva = ctx.Rip - module.baseaddress
print('RVA', hex(rva))
function = next(e.struct for e in pe.DIRECTORY_ENTRY_EXCEPTION if e.struct.BeginAddress <= rva < e.struct.EndAddress)
start = function.BeginAddress
code = pe.get_data(start, function.EndAddress-start)
decoder = Cs(CS_ARCH_X86, CS_MODE_64)
for instruction in decoder.disasm(code,module.baseaddress+start):
    print(hex(instruction.address),instruction.mnemonic,instruction.op_str)
