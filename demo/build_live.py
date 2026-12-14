"""Produce an annotated copy of the pipeline with the common ROM already loaded."""
from pathlib import Path
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[1]
circuit=ET.parse(root/'circuits/rv16_pipelined.circ')
top=circuit.find("circuit[@name='main']")
rom=circuit.find("circuit[@name='RV16_Pipe_Core']/comp[@name='ROM']/a[@name='contents']")
rom.text='addr/data: 12 16\n'+' '.join((root/'demo/imem.hex').read_text().splitlines()[1:])+'\n'
# Align each port with its endpoint and replace duplicate tunnels with direct wires.
for node in list(top):
    if node.tag == 'wire' or node.get('name') == 'Tunnel':
        top.remove(node)

appearance=circuit.find("circuit[@name='RV16_Pipe_Core']/appear")
appearance.find('rect').attrib.update(width='280',height='640')
appearance.find('circ-anchor').attrib.update(x='330',y='370')
appearance.find('text').attrib.update(x='140',y='434',**{'font-size':'18'})
appearance.find('text').text='RV16-Pipe'
top.find("comp[@name='RV16_Pipe_Core']").set('loc','(660,390)')
inputs=top.findall("comp[@name='Constant']")
outputs=top.findall("comp[@name='Pin']")
ports=appearance.findall('circ-port')
labels=appearance.findall('text')[1:]
assert len(inputs)==5 and len(outputs)==15 and len(ports)==len(labels)==20
for i,(port,label) in enumerate(zip(ports,labels)):
    incoming=i<5
    index=i if incoming else i-5
    y=100+index*(50 if incoming else 40)
    if not incoming and index>=7:
        y+=20
    port.set('y',str(y-20))
    port.set('x','50' if incoming else '330')
    label.attrib.update(x='66' if incoming else '314',y=str(y-15),
                        **{'font-size':'15','font-weight':'bold'})
    endpoint=inputs[index] if incoming else outputs[index]
    if not incoming:
        assert endpoint.find("a[@name='label']").get('val')==label.text
    endpoint.set('loc',f'({330 if incoming else 730},{y})')
    left,right=(330,380) if incoming else (660,730)
    ET.SubElement(top,'wire',{'from':f'({left},{y})','to':f'({right},{y})'})

for x,y,label,size in [
    (185,44,'Processor settings',19),
    (520,44,'RV16-Pipe',22),
    (790,44,'Pipeline outputs',19),
    (167,100,'Data forwarding',16),
    (167,150,'Branch prediction mode',16),
    (167,200,'Branch target buffer',16),
    (167,250,'Multi-cycle multiplier',16),
    (167,300,'Data cache',16),
    (185,382,'Four passes through the loop',19),
    (185,430,'Start with x1 = 4 and x5 = 0',16),
    (185,470,'Add 6 to x5 and subtract 1 from x1',16),
    (185,510,'Repeat until x1 reaches zero',16),
    (185,550,'Store x5 at word 20, then load x2',16),
    (185,615,'At halt, x2 and x5 both hold 24',17),
    (185,652,'Binary 00011000   /   Hex 0018',15),
    (185,688,'OutPort stays zero for a RAM store',15)]:
    comp=ET.SubElement(top,'comp',lib='8',loc=f'({x},{y})',name='Text')
    ET.SubElement(comp,'a',name='text',val=label)
    ET.SubElement(comp,'a',name='font',val=f'SansSerif bold {size}')
ET.indent(circuit)
circuit.write(root/'demo/Live.circ',encoding='utf-8',xml_declaration=True)
