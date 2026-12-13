"""Generate CPU Sim 4 machines using the DTD from the distributed Wombat example."""
from pathlib import Path
import xml.etree.ElementTree as ET
from .assembler import assemble

ROOT = Path(__file__).resolve().parents[1]
OPS = 'ALU MUL ADDI ANDI ORI SLTI LW SW BEQ BNE JALR LUI BLT JAL J HALT'.split()


def build_cpusim_xml(out_path, data=(), readback=False):
    root = ET.Element('Machine', name='RV16')
    def add(tag, key, **attrs):
        ET.SubElement(root, tag, name=key, id=key, **{k:str(v) for k,v in attrs.items()})
    for key, n in [('op',4), ('operand',12)]:
        add('Field',key,type='required',numBits=n,relativity='absolute',signed='false',defaultValue=0)
    widths = dict(pc=12, ir=16, **{f'x{i}':16 for i in range(8)}, left=16,
                  right=16, result=16, imm=16, offset=12, mar=12, mdr=16,
                  status=1, initialized=1, wideA=17, wideB=17, diff=17)
    for key,n in widths.items():
        add('Register',key,width=n,initialValue=0,readOnly='false')
    add('ConditionBit','stopbit',bit=0,register='status',halt='true')
    for key in ['IMEM','DMEM']:
        add('RAM',key,length=4096,cellSize=16)
    micro = {}
    def op(tag,**kw):
        key=(tag,tuple(kw.items()))
        if key not in micro:
            micro[key]='u'+str(len(micro))
        return [micro[key]]
    def setval(r,v):
        return op('Set',register=r,start=0,numBits=widths[r],value=v)
    def move(a,b,n=16,i=0,j=0):
        return op('TransferRtoR',source=a,srcStartBit=i,dest=b,destStartBit=j,numBits=n)
    def when(r,i,n,v,actions,cmp='NE'):
        if v >= (1 << (n-1)):
            v -= 1 << n
        return op('Test',register=r,start=i,numBits=n,comparison=cmp,value=v,omission=len(actions))+actions
    def calc(t,a='left',b='right',d='result'):
        return op('Logical' if t in ('AND','OR','XOR') else 'Arithmetic',
                  type=t,source1=a,source2=b,destination=d)
    def select(index,d):
        return sum((when('ir',index,3,k,move(f'x{k}',d)) for k in range(8)),[])
    def extend(r,i,d):
        return setval(d,0)+when(r,i,1,1,setval(d,-1))+move(r,d,widths[r]-i,i,widths[d]-widths[r]+i)
    def shift(direction):
        seq=move('left','result')
        for k in range(4):
            seq+=when('right',15-k,1,1,op('Shift',source='result',destination='result',
                      type='logical',direction=direction,distance=1<<k))
        return seq
    read=select(7,'left')
    pair=read+select(10,'right')
    sb=read+select(4,'right')
    wb=sum((when('ir',4,3,k,move('result',f'x{k}')) for k in range(1,8)),[])
    signed=extend('ir',10,'imm')
    compare=extend('left',0,'wideA')+extend('right',0,'wideB')+calc('SUBTRACT','wideA','wideB','diff')
    slt=compare+setval('result',0)+move('diff','result',1,0,15)
    alu=[]
    for k,action in enumerate([calc(t) for t in ('ADD','SUBTRACT','AND','OR','XOR')]+[slt,shift('left'),shift('right')]):
        alu+=when('ir',13,3,k,action)
    execute=[pair+alu+wb,pair+calc('MULTIPLY')+wb]
    for action in [calc('ADD'),calc('AND'),calc('OR'),slt]:
        execute.append(read+signed+move('imm','right')+action+wb)
    addr=signed+calc('ADD','left','imm')+move('result','mar',12,4)
    def ram(direction):
        return op('MemoryAccess',direction=direction,memory='DMEM',data='mdr',address='mar')
    output=op('IO',direction='output',type='integer',buffer='mdr',connection='[Console]')
    execute.append(read+addr+ram('read')+move('mdr','result')+wb+(output if readback else []))
    execute.append(sb+addr+move('right','mdr')+when('mar',0,12,4095,output)+when('mar',0,12,4095,ram('write'),'EQ'))
    jump=calc('ADD','pc','offset','pc')
    branch=sb+compare+signed+move('imm','offset',12,4)
    link=setval('result',0)+move('pc','result',12,0,4)
    target=move('ir','pc',12,4)
    execute += [branch+when('diff',0,17,0,jump),branch+when('diff',0,17,0,jump,'EQ'),
                read+addr+link+move('mar','pc',12)+wb,
                setval('result',0)+move('ir','result',9,7)+wb,
                branch+when('diff',0,1,1,jump),link+move('result','x7')+target,target,
                op('SetCondBit',bit='stopbit',value=1)]
    init=[]
    for i,v in enumerate(data):
        if v:
            init+=setval('mar',i)+setval('mdr',v)+ram('write')
    fetch=when('initialized',0,1,0,init+setval('initialized',1)) if init else []
    fetch+=op('MemoryAccess',direction='read',memory='IMEM',data='ir',address='pc')
    fetch+=op('Increment',register='pc',delta=1)+op('Decode',ir='ir')
    order='Set Test Increment Shift Logical Arithmetic TransferRtoR Decode SetCondBit IO MemoryAccess'.split()
    for (tag,attrs),key in sorted(micro.items(),key=lambda item:order.index(item[0][0])):
        a=dict(attrs)
        add(tag,key,**a)
        root[-1].set('name',key+' '+tag+' '+' '.join(map(str,a.values())))
    ET.SubElement(root,'End',id='end')
    def sequence(parent,seq):
        for key in seq:
            ET.SubElement(parent,'Microinstruction',microRef=key)
    sequence(ET.SubElement(root,'FetchSequence'),fetch)
    for code,seq in enumerate(execute):
        elem=ET.SubElement(root,'MachineInstruction',name=OPS[code],opcode=f'{code:x}',
                           instructionFormat='op operand',assemblyFormat='op operand',
                           instructionColors='#acd0a5 #b68699',assemblyColors='#acd0a5 #b68699')
        sequence(elem,seq+['end'])
    ET.SubElement(root,'LoadingInfo',ram='IMEM',startingAddress='0')
    ET.SubElement(root,'IndexingInfo',indexFromRight='false')
    ET.SubElement(root,'ProgramCounterInfo',programCounter='pc')
    ET.indent(root)
    Path(out_path).write_text(Path(__file__).with_name('cpu_header.xml').read_text()+ET.tostring(root,encoding='unicode'),encoding='utf8')


def export(src,folder):
    a=assemble(src.read_text(encoding='utf8'))
    folder.mkdir(exist_ok=True,parents=True)
    base=folder/src.stem
    base.with_suffix('.a').write_text(''.join(f'{OPS[w>>12]} {w&4095}\n' for w in a.imem[:a.program_size]))
    if any(a.dmem):
        build_cpusim_xml(base.with_suffix('.cpu'),a.dmem)


if __name__=='__main__':
    build_cpusim_xml(ROOT/'circuits/rv16_cpusim.cpu')
    build_cpusim_xml(ROOT/'demo/RV16.cpu',readback=True)
    export(ROOT/'demo/common.asm',ROOT/'demo')
    for src in (ROOT/'programs').glob('*.asm'):
        export(src,ROOT/'demo/cpusim')


