"""Convert our fresh neutral KKS calibration card to the KK authoring schema.

Not a general user-card downgrader: only used on the owned Maker probe output.
No card or copyrighted template from a separate KK installation is required.
"""
from card import read_card, write_card, Reader, unpack, pack, blob


def normalize(source, destination):
    card=read_card(source, expected_marker='【KoiKatuCharaSun】')
    blocks=card['blocks']
    custom=Reader(blocks['Custom'])
    face,body,hair=[unpack(custom.blob()) for _ in range(3)]
    if custom.s.read() or len(body['shapeValueBody'])!=44 or len(face['shapeValueFace'])!=52:
        raise ValueError('Unsupported KKS neutral card schema')
    for key in ('hlUpX','hlDownX'): face.pop(key,None)
    blocks['Custom']=b''.join(blob(pack(x)) for x in (face,body,hair))
    coordinates=unpack(blocks['Coordinate'])
    if len(coordinates)!=4: raise ValueError('Expected four KKS neutral coordinates')
    # The exporter replaces every outfit. Seven slots are required by KK;
    # clone the neutral first slot, never invent per-character proportions.
    blocks['Coordinate']=pack([coordinates[0]]*7)
    parameter=unpack(blocks['Parameter'])
    parameter.pop('interest',None);parameter['version']='0.0.5'
    parameter.update(personality=0,clubActivities=0)
    blocks['Parameter']=pack(parameter)
    state=unpack(blocks['Status']);state.update(coordinateType=0,backCoordinateType=0)
    blocks['Status']=pack(state)
    card['header']['lstInfo']=[x for x in card['header']['lstInfo'] if x['name'] in ('Custom','Coordinate','Parameter','Status','KKEx')]
    for row in card['header']['lstInfo']:
        if row['name']=='Parameter': row['version']='0.0.5'
    card['version']='0.0.0'
    write_card(card,destination)
    result=read_card(destination)
    assert len(unpack(result['blocks']['Coordinate']))==7
    return dict(source_format='KKS',output_format='KK',body_parameters=44,face_parameters=52,coordinates=7)
