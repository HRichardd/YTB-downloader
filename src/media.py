import json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from io import BytesIO
from PIL import Image

ROOT = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
if not getattr(sys, 'frozen', False): ROOT = ROOT.parent
TOOLS = ROOT/'tools'
os.environ['PATH'] = str(TOOLS) + os.pathsep + os.environ['PATH']
YTD = TOOLS/'downloader'/'downloader.exe'

def duration(t):
    if t is None: return '未知'
    t = int(t)
    return f'{t//3600:02}:{t//60%60:02}:{t%60:02}'

def size(n):
    if not n: return '未知'
    return f'{n/1048576:.1f} MB' if n < 1073741824 else f'{n/1073741824:.2f} GB'

def safe(name):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', name).strip(' .')[:100].rstrip(' .') or '视频'
    return '_'+s if re.match(r'(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)', s) else s

def target(folder, name, ext):
    if not folder or not Path(folder).is_dir(): raise ValueError('请先选择已有的输出目录')
    base = Path(folder)/safe(name)
    p = Path(f'{base}.{ext}')
    i = 1
    while p.exists():
        p = Path(f'{base} ({i}).{ext}')
        i += 1
    return p

def canonical(url):
    u = urlparse(url if '://' in url else 'https://'+url)
    host = u.hostname or ''
    v = ''
    if host == 'youtu.be': v = u.path.strip('/')
    elif host in ('youtube.com','www.youtube.com','m.youtube.com','music.youtube.com'):
        parts = u.path.strip('/').split('/')
        if parts[0] == 'watch': v = parse_qs(u.query).get('v',[''])[0]
        elif len(parts)>1 and parts[0] in ('live','shorts','embed'): v = parts[1]
    if not re.fullmatch(r'[\w-]{11}',v,re.ASCII): raise ValueError('请粘贴有效的 YouTube 单个视频地址')
    return 'https://www.youtube.com/watch?v='+v

class Canceled(Exception): pass
class LoginRequired(RuntimeError): pass

class Job:
    def __init__(self, report=lambda *args:None, cookie_file=None):
        self.cookie_file = cookie_file
        self.report = report
        self.stop = threading.Event()
    def check(self):
        if self.stop.is_set(): raise Canceled()
    def run(self, cmd, callback=None, cwd=None):
        self.check()
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen(list(map(str,cmd)), cwd=cwd, stdout=subprocess.PIPE, stderr=err,
                                 stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            done = threading.Event()
            def guard():
                while not done.wait(.15):
                    if self.stop.is_set() and p.poll() is None:
                        subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
                        if p.poll() is None: p.kill()
                        break
            threading.Thread(target=guard,daemon=True).start()
            try:
                if callback:
                    for line in p.stdout: callback(line.decode('utf8','replace').strip())
                    out = b''
                else: out = p.stdout.read()
                p.wait()
            finally:
                done.set()
                if p.poll() is None: p.kill()
                p.wait()
                p.stdout.close()
            self.check()
            if p.returncode:
                err.seek(0)
                msg = err.read().decode('utf8','replace').strip()
                if re.search(r"sign in to confirm|--cookies-from-browser|please sign in", msg, re.I):
                    raise LoginRequired("YouTube 要求登录验证")
                msg = re.sub(r'https?://\S+', '[链接]',msg)
                raise RuntimeError(msg[-550:] or '任务失败，请检查文件、网络和可用空间')
            return out

def yt():
    if not shutil.which('node'): raise RuntimeError('未找到 Node.js，请检查 tools 目录')
    return [YTD,'--ignore-config','--no-playlist','--js-runtimes','node','--encoding','utf-8',
            '--no-cache-dir','--socket-timeout','18','--retries','3','--no-warnings']

def youtube(job,args,*options):
    cmd = yt()
    if not job.cookie_file:
        return job.run(cmd+args,*options)
    # yt-dlp updates the cookie jar. Never give it the user's original file.
    with tempfile.TemporaryDirectory() as tmp:
        jar = Path(tmp)/'session.txt'
        try:
            lines = Path(job.cookie_file).read_text(encoding='utf-8-sig').splitlines()
        except (OSError,UnicodeError):
            raise ValueError('登录文件无法读取，请重新选择 Netscape 格式的 cookies.txt。') from None
        rows = []
        for line in lines:
            fields = line.removeprefix('#HttpOnly_').split('\t')
            domain = fields[0].lower().lstrip('.')
            if len(fields)==7 and (domain=='youtube.com' or domain.endswith('.youtube.com')):
                rows.append(line)
        if not rows:
            raise ValueError('文件中没有 YouTube 登录记录，请选择 Netscape 格式的 cookies.txt。')
        jar.write_text('# Netscape HTTP Cookie File\n'+'\n'.join(rows)+'\n',encoding='utf8')
        return job.run(cmd+['--cookies',jar]+args,*options)

def public_cover(job,url):
    from urllib.parse import urlencode
    job.check()
    link=canonical(url)
    video_id=link.split('=')[-1]
    endpoint='https://www.youtube.com/oembed?'+urlencode({'url':link,'format':'json'})
    try:
        with urllib.request.urlopen(endpoint,timeout=12) as response:
            title=json.load(response)['title']
    except (OSError,ValueError,KeyError):
        raise ValueError('无法取得公开封面，请检查视频地址和网络。') from None
    job.check()
    return {'title':title,'id':video_id,'cover_only':True,'thumbnails':[
        {'url':f'https://i.ytimg.com/vi/{video_id}/{key}.jpg'}
        for key in ('mqdefault','hqdefault','sddefault','maxresdefault')]}

def parse(job, url):
    data = json.loads(youtube(job,['-J',canonical(url)]))
    if data.get('live_status') in ('is_live','is_upcoming'): raise ValueError('请等待直播结束并生成回放')
    return data

def formats(data):
    video, audio = {}, {}
    for f in data.get('formats',[]):
        if f.get('has_drm'): continue
        v,a = f.get('vcodec') or 'none',f.get('acodec') or 'none'
        direct = f.get('protocol')=='https'
        if v!='none' and f.get('height'):
            key = (f['height'],f.get('fps') or 0)
            rank = (a=='none', v.startswith('avc'), direct, f.get('tbr') or 0)
            if key not in video or rank>video[key][0]: video[key] = rank,f
        elif a!='none' and v=='none':
            key = f.get('language') or 'und'
            rank = (direct, a.startswith('mp4a'), 'drc' not in f['format_id'], f.get('abr') or 0)
            if key not in audio or rank>audio[key][0]: audio[key] = rank,f
    def priority(f):
        return ('original' in str(f.get('format_note','')).lower(),f.get('language_preference') or 0,f.get('language')=='ja')
    return [video[k][1] for k in sorted(video,reverse=True)], sorted([x[1] for x in audio.values()],key=priority,reverse=True)

def covers(data):
    seen = set()
    result = []
    for f in reversed(data.get('thumbnails',[])):
        u = f['url']
        host = urlparse(u).hostname or ''
        if not host.endswith(('.ytimg.com','.youtube.com')) or not u.startswith('https://'): continue
        key = urlparse(u).path.split('/')[-1]
        if key not in seen:
            result.append(f)
            seen.add(key)
    return result

def picture(job, items, index):
    for i in range(index,len(items)):
        job.check()
        try:
            with urllib.request.urlopen(items[i]['url'],timeout=8) as r: raw = r.read(16000000)
            im = Image.open(BytesIO(raw))
            im.load()
            if im.width<=120 and ((items[i].get('width') or 0)>120 or any(k in items[i]['url'] for k in ('maxres','sddefault','hqdefault','mqdefault'))): continue
            return i, raw, im.format.lower().replace('jpeg','jpg'), im.size
        except (OSError,ValueError): continue
    raise ValueError('封面加载失败，请尝试其他尺寸或重新解析')

def save_cover(job, pic, path):
    with tempfile.TemporaryDirectory(dir=path.parent) as d:
        tmp = Path(d)/path.name
        if path.suffix=='.'+pic[2]: tmp.write_bytes(pic[1])
        else: Image.open(BytesIO(pic[1])).convert('RGB').save(tmp,quality=96)
        job.check()
        tmp.rename(path)
    return path

def probe(job,path,kind):
    data = json.loads(job.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',path]))
    streams = data['streams']
    vs = [s for s in streams if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')]
    aus = sorted([s for s in streams if s['codec_type']=='audio'],key=lambda s:-s.get('disposition',{}).get('default',0))
    if kind=='v' and not vs: raise ValueError('此文件没有有效的视频画面')
    if kind=='a' and not aus: raise ValueError('此文件没有音轨')
    for s in vs+aus:
        t = s.get('duration') or data['format'].get('duration')
        s['seconds'] = float(t) if t and t!='N/A' else None
    return vs,aus

def container(mode,v,aus):
    if mode==1: return 'mp4'
    if mode==2: return 'mkv'
    return 'mp4' if v.startswith(('avc','h264')) and all(a.startswith(('aac','mp4a')) for a in aus) else 'mkv'

def preview(job,path):
    return job.run(['ffmpeg','-v','error','-ss','0','-i',path,'-map','0:V:0','-frames:v','1',
                    '-vf','scale=320:-2','-f','image2pipe','-vcodec','png','-'])

def merge(job,vpath,apath,path,mode=0,track=0,keep=False,offset=0,short=False):
    vs,old = probe(job,vpath,'v')
    v = vs[0]
    a = probe(job,apath,'a')[1][track]
    tracks = [a]+(old if keep else [])
    times = [v['seconds'],(a['seconds']+offset/1000) if a['seconds'] else None]
    if times[1] is not None and times[1]<=0: raise ValueError('偏移量超出音频长度')
    total = (min(times) if short else max(times)) if all(times) else None
    with tempfile.TemporaryDirectory(dir=path.parent) as d:
        tmp = Path(d)/('result'+path.suffix)
        cmd = ['ffmpeg','-v','error','-nostdin','-progress','pipe:1','-i',vpath]
        if offset<0: cmd += ['-ss',str(-offset/1000)]
        if offset>0: cmd += ['-itsoffset',str(offset/1000)]
        cmd += ['-i',apath,'-map',f"0:{v['index']}",'-map',f"1:{a['index']}"]
        if keep: cmd += ['-map','0:a?']
        cmd += ['-c:v','libx264' if mode==1 and v['codec_name']!='h264' else 'copy']
        for i,s in enumerate(tracks):
            convert = mode==1 and s['codec_name']!='aac'
            cmd += [f'-c:a:{i}','aac' if convert else 'copy',f'-disposition:a:{i}','default' if not i else '0']
            if convert: cmd += [f'-b:a:{i}','192k']
        if short: cmd += ['-t',str(total)] if total else ['-shortest']
        def progress(line):
            if line.startswith('out_time_us=') and total and line[12:].isdigit():
                job.report('正在合并音视频',min(99,int(int(line[12:])/10000/total)))
        job.run(cmd+[tmp],progress)
        job.report('正在校验成品',99)
        video,audio = probe(job,tmp,'v')
        if len(audio)!=len(tracks) or any(video[0][k]!=v[k] for k in ('width','height')):
            raise ValueError('输出轨道或画面尺寸校验失败')
        actual = max(s['seconds'] or 0 for s in video+audio)
        if total and actual and abs(total-actual)>max(2,total*.002):
            raise ValueError('成品时长与预期不符，请检查输入轨道和偏移量')
        job.check()
        tmp.rename(path)
    return path


def download(job,data,v,a,path):
    folder = path.parent/('.yt-'+data['id']+'-'+safe(v['format_id']+'-'+(a['format_id'] if a else 'mux')))
    if folder.is_symlink() or folder.is_junction(): raise ValueError('请更换保存目录')
    marker = folder/'.assistant'
    if folder.exists() and not marker.is_file(): raise ValueError('暂存目录已存在，请改用其他目录')
    folder.mkdir(exist_ok=True)
    marker.touch()
    parts = [v,a] if a else [v]
    files = []
    with tempfile.TemporaryDirectory() as tmp:
        meta = Path(tmp)/'video.json'
        meta.write_text(json.dumps(data),encoding='utf8')
        for i,f in enumerate(parts):
            filename = ('audio' if i else 'video')+'.'+f['ext']
            label = '下载音频' if i else '下载画面'
            job.report(label,0)
            def on_line(line):
                if line.startswith('STATE|'):
                    _,perc,speed,eta = line.split('|')
                    job.report(f'{label}   {perc.strip()}   {speed.strip()}   剩余 {eta.strip()}',
                               int(float(perc.strip(' %'))) if '%' in perc else 0)
            youtube(job,['--load-info-json',meta,'-f',f['format_id'],'--newline','--progress',
                         '--no-color','--progress-delta','0.25','--progress-template',
                         'download:STATE|%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s',
                         '--no-overwrites','-o',filename],on_line,folder)
            files.append(folder/filename)
    job.report('正在合并音视频',0)
    info = probe(job,files[0],'v')[0][0]
    if info['height']!=v['height'] or (data.get('duration') and info['seconds'] and abs(data['duration']-info['seconds'])>4):
        raise ValueError('下载的画面或时长不完整，请重新解析')
    merge(job,files[0],files[-1],path)
    for p in files: p.unlink(missing_ok=True)
    marker.unlink(missing_ok=True)
    try: folder.rmdir()
    except OSError: pass
    return path

