"""Offline Qt smoke test. Pass --screenshots to refresh the README images."""
import os
import sys
import tempfile
import time
import traceback
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

if "--screenshots" not in sys.argv:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication
from PIL import Image, ImageDraw
from main import Window
import media as m


def fixture():
    image = Image.new("RGB", (1280, 720))
    pen = ImageDraw.Draw(image)
    for y in range(720):
        pen.line((0,y,1280,y), fill=(25+y//4,79+y//5,130+y//8))
    pen.ellipse((825,105,1075,355), fill="#ffe5a6")
    for start, color, points in [
        (280,"#6aa9b1",[150,10,100,-5,140,70,150,38,130]),
        (395,"#327789",[70,-95,20,85,-35,55,100,-40,65]),
        (500,"#16485f",[-140,-56,50,-30,60,95,30,-40,-110]),
        (590,"#0c2a40",[-55,25,90,80,25,50,-40,-100,-155]),
    ]:
        pen.polygon([(i*160,start+y) for i,y in enumerate(points)]+[(1280,720),(0,720)],fill=color)
    buf=BytesIO()
    image.save(buf,"PNG")
    return 0,buf.getvalue(),"png",image.size


app=QApplication([])
app.setStyle("Fusion")
errors=[]
sys.excepthook=lambda *x:errors.append("".join(traceback.format_exception(*x)))
pic=fixture()
data=dict(title="山间日出  /  演示视频",duration=180,formats=[
    dict(width=w,height=h,fps=30,vcodec="avc1",acodec="none",filesize=mb*1048576)
    for w,h,mb in [(1920,1080,120),(1280,720,63),(854,480,36),(640,360,18)]
]+[dict(format_id=lang,language=lang,format_note=note,vcodec="none",acodec="mp4a",filesize=3*1048576)
   for lang,note in [("ja","original"),("en","dubbed")]],
   thumbnails=[dict(url="https://i.ytimg.com/demo/maxresdefault.png")])


def wait():
    end=time.monotonic()+30
    while w.task and time.monotonic()<end:
        app.processEvents()
        time.sleep(.02)
    app.processEvents()
    assert not w.task and not errors,errors


def capture(name):
    if "--screenshots" in sys.argv:
        assert w.grab().save(str(m.ROOT/"docs"/(name+".png")))


with tempfile.TemporaryDirectory() as folder:
    p=Path(folder)
    settings=QSettings(str(p/"test.ini"),QSettings.IniFormat)
    with patch("main.QSettings",return_value=settings), patch.object(m,"parse",return_value=data), patch.object(m,"picture",return_value=pic):
        w=Window()
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.error=lambda e:errors.append(str(e))
        for d in w.dirs: d.setText("D:/Videos")
        w.link.setText("https://youtu.be/DEMO_VIDEO_")
        w.resolve.click()
        wait()
        w.table.selectRow(1)
        w.lang.setCurrentIndex(1)
        w.lang.setCurrentIndex(0)
        wait()
        assert w.actions[0].isEnabled() and "720p" in w.video_name()
        capture("video")
        w.tabs.setCurrentIndex(1)
        wait()
        capture("cover")
        w.dirs[1].setText(folder)
        w.actions[1].click()
        wait()
        assert w.out.read_bytes()==pic[1]
        w.tabs.setCurrentIndex(2)
        j=m.Job()
        (p/"poster.png").write_bytes(pic[1])
        j.run(["ffmpeg","-v","error","-loop","1","-i",p/"poster.png","-t","2","-c:v","libx264","-pix_fmt","yuv420p",p/"sample.mp4"])
        j.run(["ffmpeg","-v","error","-f","lavfi","-i","sine=duration=2","-c:a","aac",p/"audio.m4a"])
        for k,file in [("v","sample.mp4"),("a","audio.m4a")]:
            w.load_file(k,str(p/file))
            wait()
            w.paths[k].setText("D:/Videos/"+file)
        wait()
        capture("merge")
        w.paths["v"].setText(str(p/"sample.mp4"))
        w.paths["a"].setText(str(p/"audio.m4a"))
        w.dirs[2].setText(folder)
        w.actions[2].click()
        wait()
        assert w.out.suffix==".mp4" and len(m.probe(j,w.out,"v")[1])==1
        w.link.clear()
        wait()
        assert not w.actions[0].isEnabled()
        w.close()
print("GUI PASS")
