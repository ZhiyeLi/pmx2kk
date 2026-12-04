"""KK schema output from a synthetic KKS neutral card, with no game assets."""
import sys,tempfile,unittest
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'pmx2kk_export'
sys.path[:0]=[str(root/'engine'),str(root/'setup')]
from card import pack,blob,string,write_card,read_card,unpack
from kk_card import normalize

class CardTests(unittest.TestCase):
    def source(self,path,slots=4):
        blocks=dict(Custom=b''.join(blob(pack(x)) for x in [dict(shapeValueFace=[.5]*52,hlUpX=.5,hlDownX=.5),dict(shapeValueBody=[.5]*44),dict(parts=[])]),Coordinate=pack([b'neutral']*slots),Parameter=pack(dict(version='0.0.6',sex=1,personality=8,interest={})),Status=pack(dict(coordinateType=3,backCoordinateType=3)),About=pack({}))
        c=dict(png=b'\x89PNG\r\n\x1a\n'+b'\0\0\0\0IEND'+b'\0'*4,face_png=b'',version='0.0.0',blocks=blocks,header=dict(lstInfo=[dict(name=n,version='0.0.6' if n=='Parameter' else '0.0.0',pos=0,size=0) for n in blocks]))
        write_card(c,path);path.write_bytes(path.read_bytes().replace(string('【KoiKatuChara】'),string('【KoiKatuCharaSun】'),1))
    def test_output_is_original_format_and_seven_coordinates(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'source.png';out=Path(d)/'out.png';self.source(src);normalize(src,out);c=read_card(out)
            self.assertEqual(len(unpack(c['blocks']['Coordinate'])),7)
            self.assertEqual(unpack(c['blocks']['Parameter'])['version'],'0.0.5')
            self.assertNotIn('About',c['blocks'])
            self.assertNotIn('interest',unpack(c['blocks']['Parameter']))
    def test_unknown_coordinate_schema_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'source.png';self.source(src,5)
            with self.assertRaisesRegex(ValueError,'four KKS'):normalize(src,Path(d)/'out.png')
    def test_native_kks_is_not_accepted_as_kk(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'source.png';self.source(src)
            with self.assertRaises(ValueError):read_card(src)
if __name__=='__main__':unittest.main()
