from media import *
from tempfile import TemporaryDirectory
j=Job(lambda *x:print(*x))
with TemporaryDirectory(dir=ROOT/'tests',prefix='测试 目录') as t:
    p=Path(t)
    def ff(*args): j.run(['ffmpeg','-v','error','-f','lavfi','-i',*args])
    ff('color=blue:s=320x180:d=4','-c:v','libx264',p/'画面.mp4')
    ff('sine=duration=4','-c:a','aac',p/'音频.m4a')
    ff('sine=duration=6',p/'原声.wav')
    ff('color=blue:s=320x180:d=4','-c:v','libvpx-vp9',p/'v.webm')
    ff('sine=duration=4','-c:a','libopus',p/'a.webm')
    def test(v,a,out,**kw):
        r=merge(j,p/v,p/a,p/out,**kw)
        print(out,[(s['codec_name'],s['seconds'],s.get('start_time')) for part in probe(j,r,'v') for s in part])
    test('画面.mp4','音频.m4a','1.mp4')
    test('1.mp4','原声.wav','2.mp4',mode=1,keep=True,short=True)
    test('v.webm','a.webm','3.mkv')
    test('1.mp4','音频.m4a','4.mp4',offset=500)
    test('1.mp4','音频.m4a','5.mp4',offset=-500)
    assert target(t,'1','mp4').name=='1 (1).mp4'
    if '--online' in sys.argv:
        data=parse(j,sys.argv[sys.argv.index('--online')+1])
        vs,aus=formats(data)
        print([v['format_id'] for v in vs],aus[0].get('language') if aus else '默认')
        pic=picture(j,covers(data),0)
        for ext in [pic[2],'jpg','png']:
            assert Image.open(save_cover(j,pic,p/('test.'+ext))).size==pic[3]
        download(j,data,vs[0],aus[0] if aus else None,p/'测试.mp4')
        print(probe(j,p/'测试.mp4','v')[0][0]['height'])
print('PASS')

