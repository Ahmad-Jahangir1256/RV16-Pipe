"""Produce an annotated copy of the pipeline with the common ROM already loaded."""
from pathlib import Path
import xml.etree.ElementTree as ET

root=Path(__file__).resolve().parents[1]
circuit=ET.parse(root/'circuits/rv16_pipelined.circ')
top=circuit.find("circuit[@name='main']")
rom=circuit.find("circuit[@name='RV16_Pipe_Core']/comp[@name='ROM']/a[@name='contents']")
rom.text='addr/data: 12 16\n'+' '.join((root/'demo/imem.hex').read_text().splitlines()[1:])+'\n'
for x,y,label,size in [
    (340,45,'RV16-Pipe     /     Four passes through the loop',18),
    (352,382,'1.   Start with x1 = 4 and x5 = 0',16),
    (352,424,'2.   Add 6 to x5 and decrement x1',16),
    (352,466,'3.   Repeat while x1 is nonzero',16),
    (352,508,'4.   Store x5 at word 20, then load x2',16),
    (352,573,'Check x2 and x5 at halt',18),
    (352,610,'Both should read 0x0018 (24 decimal)',15),
    (352,649,'OutPort stays zero for a RAM store',14),
    (760,48,'Pipeline probes',16)]:
    comp=ET.SubElement(top,'comp',lib='8',loc=f'({x},{y})',name='Text')
    ET.SubElement(comp,'a',name='text',val=label)
    ET.SubElement(comp,'a',name='font',val=f'SansSerif bold {size}')
ET.indent(circuit)
circuit.write(root/'demo/Live.circ',encoding='utf-8',xml_declaration=True)
